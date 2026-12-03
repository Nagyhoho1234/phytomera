#include "cropsim/sim/w4_plant.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <map>
#include <set>
#include <stdexcept>
#include <tuple>

#include "research/a2_008_growth_detail.hpp"
#include "w4_controlled_detail.hpp"

namespace cropsim::sim::w4_plant_v1 {
namespace detail {
void resolve_opening_light(const ProfileConfig&, const State&, const DayInput&, DayDiagnostics&);
}
namespace {
namespace arithmetic = research::a2_008_internode_experiment_v1::growth_detail;
using arithmetic::AmountSum;

constexpr double base_temperature_c = 5.7;
constexpr double tolerance = 1e-10;
constexpr GrowthCurve main_curve{203, 228, 513}, branch_curve{81.2, 228, 513};
constexpr GrowthCurve main_leaf_curve{547, 271, 464}, first_leaf_curve{111, 15, 298},
    branch_leaf_curve{111, 271, 464};
constexpr GrowthCurve truss_curve{488, 0, 400}, fruit_curve{1060, 149, 481};
constexpr std::array<std::uint32_t, 4> axis_ids{0, 1, 2, 7};
constexpr auto mass_fields =
    std::array{&StructuralMass::root_dm_mg, &StructuralMass::stem_dm_mg, &StructuralMass::leaf_dm_mg,
               &StructuralMass::truss_support_dm_mg, &StructuralMass::fruit_dm_mg};

void nonnegative(double value, const char* field) {
  if (!std::isfinite(value) || value < 0.0)
    throw std::invalid_argument(std::string(field) + " must be finite and nonnegative");
}

double finite_amount(double value, const char* field) {
  if (!std::isfinite(value) || value < 0.0)
    throw std::overflow_error(std::string(field) + " is not a representable nonnegative amount");
  return value == 0.0 ? 0.0 : value;
}

double positive_product(double a, double b, const char* field) {
  const double product = finite_amount(a * b, field);
  if (a > 0.0 && b > 0.0 && product == 0.0)
    throw std::overflow_error(std::string(field) + " rounds positive material to zero");
  return product;
}

double increment(double opening, double gain, const char* field) {
  const double closing = finite_amount(opening + gain, field);
  if (gain > 0.0 && closing == opening)
    throw std::overflow_error(std::string(field) + " cannot represent the positive increment");
  return closing;
}

double debit(double opening, double loss, const char* field) {
  const double closing = finite_amount(opening - loss, field);
  if (loss > 0.0 && closing == opening)
    throw std::overflow_error(std::string(field) + " cannot represent the positive debit");
  return closing;
}

void balance(std::initializer_list<double> left, std::initializer_list<double> right, const char* field) {
  double scale = 1.0;
  for (const double value : left) scale = std::max(scale, value);
  for (const double value : right) scale = std::max(scale, value);
  const auto sum = [scale](std::initializer_list<double> list) {
    double result = 0.0;
    for (const double value : list) result += value / scale;
    return result;
  };
  const double a = sum(left), b = sum(right);
  if (std::abs(a - b) > tolerance / scale + tolerance * std::max(a, b))
    throw std::overflow_error(std::string("cannot close ") + field);
}

bool foliage(OrganKind kind) {
  return kind == OrganKind::leaf || kind == OrganKind::cotyledon;
}
bool shoot_vegetative(OrganKind kind) {
  return foliage(kind) || kind == OrganKind::internode;
}

double StructuralMass::* mass_field(OrganKind kind) {
  switch (kind) {
  case OrganKind::root:
    return &StructuralMass::root_dm_mg;
  case OrganKind::internode:
    return &StructuralMass::stem_dm_mg;
  case OrganKind::cotyledon:
  case OrganKind::leaf:
    return &StructuralMass::leaf_dm_mg;
  case OrganKind::truss_support:
    return &StructuralMass::truss_support_dm_mg;
  case OrganKind::fruit:
    return &StructuralMass::fruit_dm_mg;
  }
  throw std::invalid_argument("unknown organ kind");
}

double formation_cost(OrganKind kind) {
  if (kind == OrganKind::internode || kind == OrganKind::truss_support) return 1.45;
  if (kind == OrganKind::fruit) return 1.37;
  return 1.39;
}

double maintenance_rate(OrganKind kind) {
  if (foliage(kind)) return 0.03;
  if (kind == OrganKind::internode || kind == OrganKind::truss_support) return 0.015;
  return 0.01;
}

struct MassSums {
  std::array<AmountSum, mass_fields.size()> sums{};
  void add(OrganKind kind, double mass) {
    const auto field = std::ranges::find(mass_fields, mass_field(kind));
    sums[static_cast<std::size_t>(field - mass_fields.begin())].add(mass);
  }
  StructuralMass total() const {
    StructuralMass result{};
    for (std::size_t i = 0; i < mass_fields.size(); ++i) result.*mass_fields[i] = sums[i].total();
    return result;
  }
};

StructuralMass standing_structure(const State& state) {
  MassSums totals;
  for (const auto& organ : state.organs)
    if (organ.attached) totals.add(organ.kind, organ.structural_dm_mg);
  return totals.total();
}

double all_structure(const StructuralMass& mass) {
  AmountSum total;
  for (const auto field : mass_fields) total.add(mass.*field);
  return total.total();
}

void add_structure(StructuralMass& cumulative, const StructuralMass& daily) {
  for (const auto field : mass_fields)
    cumulative.*field = increment(cumulative.*field, daily.*field, "cumulative structural mass");
}

void add_export(ExportMass& cumulative, const ExportMass& daily) {
  add_structure(cumulative.structure, daily.structure);
  cumulative.reserve_ch2o_mg =
      increment(cumulative.reserve_ch2o_mg, daily.reserve_ch2o_mg, "cumulative exported reserve");
}

void add_ledger(Ledger& cumulative, const Ledger& daily) {
  cumulative.gross_ch2o_mg = increment(cumulative.gross_ch2o_mg, daily.gross_ch2o_mg, "cumulative gross");
  cumulative.maintenance_paid_ch2o_mg = increment(
      cumulative.maintenance_paid_ch2o_mg, daily.maintenance_paid_ch2o_mg, "cumulative paid maintenance");
  cumulative.maintenance_unpaid_ch2o_mg =
      increment(cumulative.maintenance_unpaid_ch2o_mg, daily.maintenance_unpaid_ch2o_mg,
                "cumulative unpaid maintenance");
  cumulative.allocation_ch2o_mg =
      increment(cumulative.allocation_ch2o_mg, daily.allocation_ch2o_mg, "cumulative substrate allocation");
  add_structure(cumulative.structural_gain, daily.structural_gain);
  add_export(cumulative.management, daily.management);
  add_export(cumulative.harvest, daily.harvest);
  add_export(cumulative.shedding, daily.shedding);
}

void check_ledger(const StructuralMass& opening_mass, double opening_reserve, const State& closing,
                  const Ledger& ledger) {
  balance({opening_reserve, ledger.gross_ch2o_mg},
          {closing.reserve_ch2o_mg, ledger.maintenance_paid_ch2o_mg, ledger.allocation_ch2o_mg,
           ledger.management.reserve_ch2o_mg, ledger.harvest.reserve_ch2o_mg,
           ledger.shedding.reserve_ch2o_mg},
          "substrate ledger");
  const auto standing = standing_structure(closing);
  for (const auto field : mass_fields)
    balance({opening_mass.*field, ledger.structural_gain.*field},
            {standing.*field, ledger.management.structure.*field, ledger.harvest.structure.*field,
             ledger.shedding.structure.*field},
            "structural stock ledger");
}

template <class Function> decltype(auto) at_day(unsigned day, Function&& function) {
  try {
    return function();
  } catch (const std::invalid_argument& error) {
    throw std::invalid_argument("day " + std::to_string(day) + ": " + error.what());
  } catch (const std::overflow_error& error) {
    throw std::overflow_error("day " + std::to_string(day) + ": " + error.what());
  }
}

OrganRecord& organ_at(State& state, std::uint32_t id) {
  if (id == 0 || id > state.organs.size())
    throw std::invalid_argument("unknown organ ID " + std::to_string(id));
  return state.organs[id - 1];
}

std::uint32_t append_organ(State& state, std::uint32_t parent_id, std::uint32_t axis_id, std::uint32_t rank,
                           std::uint32_t slot, OrganKind kind, std::optional<GrowthCurve> curve,
                           double structure = 0.0, double age = 0.0) {
  if (state.organs.size() == std::numeric_limits<std::uint32_t>::max() || parent_id > state.organs.size())
    throw std::overflow_error("invalid organ identity or parent for append");
  const auto id = static_cast<std::uint32_t>(state.organs.size() + 1);
  state.organs.push_back({id, parent_id, axis_id, rank, slot, kind, state.day, age, structure, curve, true,
                          false, std::nullopt, 0.0});
  return id;
}

void validate_config(const ProfileConfig& config) {
  if (config.light_mode != LightMode::geometry_resolved_direct &&
      config.light_mode != LightMode::prescribed_absorbed)
    throw std::invalid_argument("unsupported plant light mode");
  if (config.subdivision_depth > optics::max_subdivision_depth || !std::isfinite(config.par_absorptance) ||
      config.par_absorptance < 0.0 || config.par_absorptance > 1.0)
    throw std::invalid_argument("invalid plant subdivision depth or absorptance");
}

unsigned foliage_slots(const OrganRecord& stem) {
  return stem.axis_id == 0 && stem.rank <= 1 ? 2u : 1u;
}

bool has_truss_slot(const OrganRecord& stem) {
  return stem.axis_id == 0 ? stem.rank >= 6 : stem.rank == 4;
}

struct Topology {
  struct Children {
    unsigned foliage = 0;
    unsigned supports = 0;
  };

  std::array<std::array<std::uint32_t, 11>, axis_ids.size()> stems{};
  std::array<std::uint32_t, axis_ids.size()> largest_rank{};
  std::vector<Children> children;

  explicit Topology(std::size_t count) : children(count) {}

  void record_stem(const OrganRecord& stem, std::size_t axis) {
    const bool main = axis == 0;
    if (!stem.attached || stem.slot != 0 || stem.rank > (main ? 10u : 4u) || (!main && stem.rank == 0))
      throw std::invalid_argument("invalid internode attachment, rank or slot");
    const bool basal = main && stem.rank == 0;
    std::uint32_t predecessor = 0;
    if (!basal) predecessor = !main && stem.rank == 1 ? stems[0][axis_ids[axis]] : stems[axis][stem.rank - 1];
    auto& issued = stems[axis][stem.rank];
    if (issued != 0 || (!basal && predecessor == 0) || stem.parent_id != predecessor)
      throw std::invalid_argument("internode must follow its preceding rank or branch insertion");
    issued = stem.id;
    largest_rank[axis] = std::max(largest_rank[axis], stem.rank);
  }

  void record_child(const OrganRecord& child, const OrganRecord& parent) {
    if (child.axis_id != parent.axis_id || child.rank != parent.rank || child.birth_day < parent.birth_day)
      throw std::invalid_argument("organ does not inherit the axis, rank and chronology of its attachment");
    if (child.kind == OrganKind::fruit) {
      if (parent.kind != OrganKind::truss_support)
        throw std::invalid_argument("fruit must attach to a truss support");
      return;
    }
    if (parent.kind != OrganKind::internode)
      throw std::invalid_argument("foliage and truss supports need an internode attachment");
    auto& slots = children[parent.id - 1];
    if (child.kind == OrganKind::truss_support) {
      if (!child.attached || child.slot != 0 || !has_truss_slot(parent))
        throw std::invalid_argument("invalid truss support attachment or slot");
      ++slots.supports;
      return;
    }
    const auto required_kind = parent.rank == 0 ? OrganKind::cotyledon : OrganKind::leaf;
    if (child.kind != required_kind || child.slot == 0 || child.slot > foliage_slots(parent))
      throw std::invalid_argument("invalid foliage type or sibling slot");
    ++slots.foliage;
  }

  void verify(const State& state) const {
    for (std::size_t i = 0; i < state.axes.size(); ++i) {
      const auto& cursor = state.axes[i];
      const auto attachment = i == 0 ? 0u : stems[0][axis_ids[i]];
      if (cursor.axis_id != axis_ids[i] || cursor.attachment_id != attachment ||
          cursor.largest_rank != largest_rank[i])
        throw std::invalid_argument("axis cursor does not match contiguous internodes and branch insertion");
    }
    for (const auto& organ : state.organs)
      if (organ.kind == OrganKind::internode) {
        const auto slots = children[organ.id - 1];
        if (slots.foliage != foliage_slots(organ) ||
            slots.supports != static_cast<unsigned>(has_truss_slot(organ)))
          throw std::invalid_argument("internode is missing an issued foliage or truss slot");
      }
  }
};

void validate_ledger(const Ledger& ledger) {
  nonnegative(ledger.gross_ch2o_mg, "cumulative gross");
  nonnegative(ledger.maintenance_paid_ch2o_mg, "cumulative paid maintenance");
  nonnegative(ledger.maintenance_unpaid_ch2o_mg, "cumulative unpaid maintenance");
  nonnegative(ledger.allocation_ch2o_mg, "cumulative allocation");
  for (const auto field : mass_fields)
    nonnegative(ledger.structural_gain.*field, "cumulative structural gain");
  for (const auto* exported : {&ledger.harvest, &ledger.management, &ledger.shedding}) {
    nonnegative(exported->reserve_ch2o_mg, "cumulative reserve export");
    for (const auto field : mass_fields)
      nonnegative(exported->structure.*field, "cumulative structural export");
  }
}

void validate_state(const State& state) {
  nonnegative(state.plant_age_degree_days, "plant thermal age");
  nonnegative(state.reserve_ch2o_mg, "accessible reserve");
  for (const double rate : state.relative_growth_rates_per_day) nonnegative(rate, "relative growth rate");
  validate_ledger(state.cumulative);
  if (state.organs.empty() || state.organs.front().kind != OrganKind::root ||
      !state.organs.front().attached || state.axes.size() != axis_ids.size())
    throw std::invalid_argument(
        "plant opening graph requires one attached root and four ordered axis cursors");
  std::map<std::uint32_t, std::uint32_t> fruit_positions;
  std::set<std::tuple<std::uint32_t, std::uint32_t, OrganKind, std::uint32_t>> sibling_slots;
  Topology topology(state.organs.size());
  for (std::size_t i = 0; i < state.organs.size(); ++i) {
    const auto& organ = state.organs[i];
    const auto axis = std::ranges::find(axis_ids, organ.axis_id);
    if (organ.id != i + 1 || organ.parent_id >= organ.id || organ.birth_day > state.day ||
        axis == axis_ids.end() ||
        !sibling_slots.emplace(organ.parent_id, organ.axis_id, organ.kind, organ.slot).second)
      throw std::invalid_argument("invalid organ identity, parent, birth, axis or sibling slot");
    nonnegative(organ.age_degree_days, "organ thermal age");
    nonnegative(organ.structural_dm_mg, "organ structural mass");
    nonnegative(organ.exported_structural_dm_mg, "organ exported structural mass");
    if (organ.attached ? organ.removal_day.has_value() || organ.exported_structural_dm_mg != 0.0
                       : !organ.removal_day || *organ.removal_day <= organ.birth_day ||
                             *organ.removal_day > state.day || organ.structural_dm_mg != 0.0)
      throw std::invalid_argument("inconsistent organ attachment and removal history");
    if (organ.kind == OrganKind::root) {
      if (i != 0 || organ.curve || organ.parent_id != 0 || organ.axis_id != 0 || organ.rank != 0 ||
          organ.slot != 0)
        throw std::invalid_argument("exactly one virtual whole-root compartment is permitted");
    } else {
      if (!organ.curve || (organ.parent_id == 0 && (organ.kind != OrganKind::internode || organ.rank != 0)))
        throw std::invalid_argument("an aboveground organ requires a curve and a valid attachment");
      const auto& curve = *organ.curve;
      nonnegative(curve.maximum_structural_dm_mg, "growth maximum");
      nonnegative(curve.peak_age_degree_days, "growth peak age");
      nonnegative(curve.end_age_degree_days, "growth end age");
      if (curve.maximum_structural_dm_mg == 0.0 || curve.peak_age_degree_days >= curve.end_age_degree_days ||
          organ.structural_dm_mg > curve.maximum_structural_dm_mg)
        throw std::invalid_argument("invalid structural mass or beta curve");
      if (organ.parent_id > 0 && !state.organs[organ.parent_id - 1].attached)
        throw std::invalid_argument("organ references a removed attachment");
      if (organ.kind == OrganKind::internode) {
        topology.record_stem(organ, static_cast<std::size_t>(axis - axis_ids.begin()));
        if (organ.parent_id > 0 && organ.birth_day < state.organs[organ.parent_id - 1].birth_day)
          throw std::invalid_argument("internode predates its parent");
      } else {
        topology.record_child(organ, state.organs[organ.parent_id - 1]);
      }
    }
    if (organ.kind == OrganKind::truss_support) fruit_positions.emplace(organ.id, 0);
    if (organ.kind == OrganKind::fruit) {
      auto parent = fruit_positions.find(organ.parent_id);
      if (parent == fruit_positions.end() || organ.slot != ++parent->second || organ.slot > 8)
        throw std::invalid_argument("fruit ID does not match an issued truss position");
      if (organ.ripe != (organ.age_degree_days >= 607.0))
        throw std::invalid_argument("fruit maturity and thermal age disagree");
    } else if (organ.ripe) {
      throw std::invalid_argument("only fruit can be ripe");
    }
    mass_field(organ.kind);
  }
  topology.verify(state);
  if (state.trusses.size() != fruit_positions.size())
    throw std::invalid_argument("incomplete truss slot registry");
  auto issued = fruit_positions.begin();
  for (const auto& truss : state.trusses) {
    if (truss.truss_id != issued->first || truss.issued_fruit_slots != issued->second)
      throw std::invalid_argument("truss slots do not match attached and removed fruits");
    ++issued;
  }
}

void validate_forcing(const ProfileConfig& config, const DayInput& forcing, unsigned expected_day) {
  if (forcing.day != expected_day || forcing.day == 0)
    throw std::invalid_argument("plant forcing days must be consecutive and positive");
  if (!std::isfinite(forcing.mean_temperature_c))
    throw std::invalid_argument("plant temperature must be finite");
  for (const auto& event : forcing.events)
    if (event.organ_id == 0 || (event.kind != EventKind::prune_leaf && event.kind != EventKind::thin_fruit &&
                                event.kind != EventKind::harvest_ripe_fruit))
      throw std::invalid_argument("invalid opening management event");
  double last_end = 0.0;
  for (const auto& interval : forcing.intervals) {
    if (!std::isfinite(interval.start_hour) || !std::isfinite(interval.end_hour) ||
        interval.start_hour < last_end || interval.end_hour <= interval.start_hour ||
        interval.end_hour > 24.0)
      throw std::invalid_argument("invalid plant interval bounds or order");
    last_end = interval.end_hour;
    if (config.light_mode == LightMode::geometry_resolved_direct && !interval.patches.empty())
      throw std::invalid_argument("geometry mode requires beams rather than prescribed patch rows");
    if (config.light_mode == LightMode::prescribed_absorbed && !interval.beams.empty())
      throw std::invalid_argument("prescribed mode requires patch rows rather than beams");
  }
}

double feedback(double reserve, double capacity) {
  if (reserve == 0.0) return 1.0;
  int reserve_exp, capacity_exp;
  const double b = std::frexp(reserve, &reserve_exp), c = std::frexp(capacity, &capacity_exp);
  const int shift = reserve_exp - capacity_exp;
  if (shift <= -2) return 1.0;
  if (shift >= 2) return 0.0;
  const double scaled_b = std::scalbn(b, shift);
  const double weighted = 10.0 * scaled_b;
  const double error = std::fma(10.0, scaled_b, -weighted);
  const double before_ceiling = std::fma(13.0, c, -weighted) - error;
  if (before_ceiling <= 0.0) return 0.0;
  const double beyond_floor = std::fma(-7.0, c, weighted) + error;
  if (beyond_floor <= 0.0) return 1.0;
  const double span = 6.0 * c;
  return before_ceiling <= beyond_floor ? before_ceiling / span : 1.0 - beyond_floor / span;
}

double attributed_reserve(double reserve, double removed_mass, double total_mass) {
  if (reserve == 0.0 || removed_mass == 0.0 || total_mass == 0.0) return 0.0;
  int b_exp, removed_exp, total_exp;
  const double b = std::frexp(reserve, &b_exp);
  const double removed = std::frexp(removed_mass, &removed_exp);
  const double total = std::frexp(total_mass, &total_exp);
  const double amount = finite_amount(std::scalbn(b * removed / total, b_exp + removed_exp - total_exp),
                                      "attributed reserve export");
  if (amount == 0.0) throw std::overflow_error("positive reserve export is not representable");
  return amount;
}

ExportMass& export_category(Ledger& ledger, EventKind event) {
  if (event == EventKind::natural_shedding) return ledger.shedding;
  if (event == EventKind::harvest_ripe_fruit) return ledger.harvest;
  return ledger.management;
}

void apply_exports(State& state, std::span<const EventInput> events, DayDiagnostics& diagnostics) {
  if (events.empty()) return;
  const double total_mass = all_structure(standing_structure(state));
  const double reserve = state.reserve_ch2o_mg;
  std::set<std::uint32_t> targets;
  AmountSum removed_mass;
  for (const auto event : events) {
    const auto& organ = organ_at(state, event.organ_id);
    const bool target_valid =
        ((event.kind == EventKind::prune_leaf || event.kind == EventKind::natural_shedding) &&
         foliage(organ.kind)) ||
        (event.kind == EventKind::thin_fruit && organ.kind == OrganKind::fruit && !organ.ripe) ||
        (event.kind == EventKind::harvest_ripe_fruit && organ.kind == OrganKind::fruit && organ.ripe);
    if (!target_valid || !organ.attached || !targets.insert(organ.id).second)
      throw std::invalid_argument("invalid or duplicate removal target " + std::to_string(organ.id));
    removed_mass.add(organ.structural_dm_mg);
  }
  const double withdrawal = attributed_reserve(reserve, removed_mass.total(), total_mass);
  AmountSum distributed;
  for (const auto event : events) {
    auto& organ = organ_at(state, event.organ_id);
    const double structure = organ.structural_dm_mg;
    const double substrate = attributed_reserve(reserve, structure, total_mass);
    distributed.add(substrate);
    auto& destination = export_category(diagnostics.ledger, event.kind);
    const auto field = mass_field(organ.kind);
    destination.structure.*field = increment(destination.structure.*field, structure, "structural export");
    destination.reserve_ch2o_mg = increment(destination.reserve_ch2o_mg, substrate, "reserve export total");
    diagnostics.events.push_back({event, structure, substrate});
    organ.attached = false;
    organ.removal_day = state.day;
    organ.exported_structural_dm_mg = structure;
    organ.structural_dm_mg = 0.0;
  }
  balance({withdrawal}, {distributed.total()}, "reserve export attribution");
  state.reserve_ch2o_mg = debit(reserve, withdrawal, "reserve after exports");
}

std::uint32_t emit_node(State& state, AxisCursor& axis, std::uint32_t rank, std::uint32_t parent,
                        DayDiagnostics& diagnostics) {
  const auto emit = [&](std::uint32_t attach, OrganKind kind, std::uint32_t slot, GrowthCurve curve) {
    const auto id = append_organ(state, attach, axis.axis_id, rank, slot, kind, curve);
    diagnostics.events.push_back({{EventKind::birth, id}});
    return id;
  };
  if (parent == 0) throw std::invalid_argument("new node requires an existing axis attachment");
  const bool main = axis.axis_id == 0;
  const auto stem = emit(parent, OrganKind::internode, 0, main ? main_curve : branch_curve);
  emit(stem, OrganKind::leaf, 1, main ? main_leaf_curve : branch_leaf_curve);
  if ((main && rank >= 6) || (!main && rank == 4)) {
    const auto truss = emit(stem, OrganKind::truss_support, 0, truss_curve);
    state.trusses.push_back({truss, 0});
  }
  axis.largest_rank = rank;
  return stem;
}

std::uint32_t axis_stem(const State& state, std::uint32_t axis_id, std::uint32_t rank) {
  for (const auto& organ : state.organs)
    if (organ.kind == OrganKind::internode && organ.axis_id == axis_id && organ.rank == rank) return organ.id;
  return 0;
}

void develop(State& state, DayDiagnostics& diagnostics) {
  for (auto& organ : state.organs) {
    if (organ.attached && organ.kind == OrganKind::fruit && !organ.ripe && organ.age_degree_days >= 607.0) {
      organ.ripe = true;
      diagnostics.events.push_back({{EventKind::ripe, organ.id}});
    }
  }
  auto& main = state.axes.front();
  auto previous = axis_stem(state, 0, main.largest_rank);
  // A typed root-only control has no issued shoot axis to extend.
  if (previous == 0) return;
  const auto main_target = main_rank_target(state.plant_age_degree_days);
  for (auto rank = main.largest_rank + 1; rank <= main_target; ++rank)
    previous = emit_node(state, main, rank, previous, diagnostics);

  const auto branch_target = branch_rank_target(state.plant_age_degree_days);
  for (auto& axis : std::span(state.axes).subspan(1)) {
    axis.attachment_id = axis_stem(state, 0, axis.axis_id);
    if (axis.attachment_id == 0) continue;
    auto last =
        axis.largest_rank == 0 ? axis.attachment_id : axis_stem(state, axis.axis_id, axis.largest_rank);
    for (auto rank = axis.largest_rank + 1; rank <= branch_target; ++rank)
      last = emit_node(state, axis, rank, last, diagnostics);
  }
  for (auto& cursor : state.trusses) {
    const auto& truss = state.organs[cursor.truss_id - 1];
    const auto axis = truss.axis_id, rank = truss.rank;
    const double age = truss.age_degree_days;
    for (auto slot = cursor.issued_fruit_slots + 1; slot <= 8 && age >= 204.8177 + (slot - 1) * 42.4;
         ++slot) {
      const auto id = append_organ(state, cursor.truss_id, axis, rank, slot, OrganKind::fruit, fruit_curve);
      cursor.issued_fruit_slots = slot;
      diagnostics.events.push_back({{EventKind::birth, id}});
      diagnostics.events.push_back({{EventKind::fruit_set, id}});
    }
  }
}

void shed(State& state, DayDiagnostics& diagnostics) {
  if (diagnostics.intervals.empty()) return;
  AmountSum hours;
  std::map<std::uint32_t, AmountSum> area;
  std::map<std::uint32_t, AmountSum> relative_to_threshold;
  for (const auto& patch : diagnostics.opening_patches) area[patch.leaf_id].add(patch.active_area_m2);
  for (const auto& interval : diagnostics.intervals) hours.add(interval.duration_hours);
  const double total_hours = hours.total();
  for (const auto& interval : diagnostics.intervals)
    for (const auto& patch : interval.patches) {
      const double spatial_weight = patch.active_area_m2 / area.at(patch.leaf_id).total();
      relative_to_threshold[patch.leaf_id].add((patch.absorbed_par_umol_photons_m2_s - 2.0) * spatial_weight *
                                               (interval.duration_hours / total_hours));
    }
  std::vector<EventInput> events;
  for (const auto& organ : state.organs) {
    const auto observation = relative_to_threshold.find(organ.id);
    if (organ.attached && foliage(organ.kind) && organ.age_degree_days > 400.0 &&
        observation != relative_to_threshold.end() && observation->second.total() < 0.0)
      events.push_back({EventKind::natural_shedding, organ.id});
  }
  apply_exports(state, events, diagnostics);
}

void allocate(State& state, double thermal_increment, bool absolute_headroom, DayDiagnostics& diagnostics) {
  AmountSum vegetative_potential, total_demand;
  diagnostics.growth.reserve(state.organs.size());
  for (auto& organ : state.organs) {
    OrganGrowth row{organ.id};
    if (organ.attached) {
      const double opening_age = organ.age_degree_days;
      organ.age_degree_days = increment(opening_age, thermal_increment, "organ thermal age");
      if (organ.curve) {
        const auto& curve = *organ.curve;
        const double end = curve.end_age_degree_days, gap = end - curve.peak_age_degree_days;
        const double start = std::min(opening_age, end), stop = std::min(organ.age_degree_days, end);
        row.opening_potential_dm_mg =
            arithmetic::potential_mass(curve.maximum_structural_dm_mg, start, end, gap);
        row.closing_potential_dm_mg =
            arithmetic::potential_mass(curve.maximum_structural_dm_mg, stop, end, gap);
        if (absolute_headroom) {
          row.eligible_gain_dm_mg = std::max(0.0, row.closing_potential_dm_mg - organ.structural_dm_mg);
        } else {
          const double potential =
              finite_amount(arithmetic::potential_increment(start, stop, end, gap, row.closing_potential_dm_mg),
                            "structural potential increment");
          if (start < stop && potential == 0.0)
            throw std::overflow_error("positive structural potential rounds to zero");
          row.eligible_gain_dm_mg =
              std::min(potential, curve.maximum_structural_dm_mg - organ.structural_dm_mg);
        }
        if (shoot_vegetative(organ.kind)) vegetative_potential.add(row.eligible_gain_dm_mg);
      }
    }
    diagnostics.growth.push_back(row);
  }
  const double shoot = vegetative_potential.total();
  const double root = shoot / 9.0;
  if (shoot > 0.0 && root == 0.0) throw std::overflow_error("positive root demand is not representable");
  diagnostics.growth.front().eligible_gain_dm_mg = root;
  for (std::size_t i = 0; i < state.organs.size(); ++i) {
    auto& row = diagnostics.growth[i];
    row.demand_ch2o_mg = positive_product(formation_cost(state.organs[i].kind), row.eligible_gain_dm_mg,
                                          "organ substrate demand");
    total_demand.add(row.demand_ch2o_mg);
  }

  diagnostics.total_demand_ch2o_mg = total_demand.total();
  arithmetic::AllocationPool pool(state.reserve_ch2o_mg, diagnostics.net_input_ch2o_mg);
  MassSums gains;
  for (std::size_t i = 0; i < state.organs.size(); ++i) {
    auto& row = diagnostics.growth[i];
    auto& organ = state.organs[i];
    row.allocation_ch2o_mg = pool.take(row.demand_ch2o_mg, diagnostics.total_demand_ch2o_mg);
    const double cost = formation_cost(organ.kind);
    const double gain = finite_amount(row.allocation_ch2o_mg / cost, "structural gain");
    if ((row.allocation_ch2o_mg > 0.0 && gain == 0.0) ||
        gain - row.eligible_gain_dm_mg >
            4.0 * std::numeric_limits<double>::epsilon() * row.eligible_gain_dm_mg)
      throw std::overflow_error("cannot represent allocated structural gain");
    row.structural_gain_dm_mg = std::min(gain, row.eligible_gain_dm_mg);
    const double opening = organ.structural_dm_mg;
    const double closing =
        organ.curve && row.structural_gain_dm_mg == organ.curve->maximum_structural_dm_mg - opening
            ? organ.curve->maximum_structural_dm_mg
            : increment(opening, row.structural_gain_dm_mg, "organ structural stock");
    if (organ.curve && closing > organ.curve->maximum_structural_dm_mg)
      throw std::overflow_error("organ stock exceeds structural headroom");
    const double actual_cost = finite_amount(cost * (closing - opening), "booked organ substrate");
    const double reported_cost =
        positive_product(cost, row.structural_gain_dm_mg, "reported organ substrate");
    const double limit = tolerance + tolerance * row.allocation_ch2o_mg;
    if (std::abs(actual_cost - row.allocation_ch2o_mg) > limit ||
        std::abs(reported_cost - row.allocation_ch2o_mg) > limit)
      throw std::overflow_error("organ structural stock cannot account for substrate debit");
    balance({opening, row.structural_gain_dm_mg}, {closing}, "organ structural gain");
    organ.structural_dm_mg = closing;
    gains.add(organ.kind, row.structural_gain_dm_mg);
  }

  diagnostics.ledger.structural_gain = gains.total();
  diagnostics.total_allocation_ch2o_mg = pool.withdrawal.total();
  double reserve = pool.remaining();
  const double roundoff = 8.0 * std::numeric_limits<double>::epsilon();
  const bool strict_deficit = diagnostics.total_demand_ch2o_mg > pool.available;
  if (strict_deficit && pool.available > 0.0 && reserve > 0.0 && reserve / pool.available <= roundoff &&
      std::abs(diagnostics.total_allocation_ch2o_mg - pool.available) / pool.available <= roundoff) {
    diagnostics.reserve_exhaustion_roundoff_ch2o_mg = reserve;
    reserve = 0.0;
  }
  if (!(strict_deficit && reserve == 0.0) && reserve == state.reserve_ch2o_mg &&
      diagnostics.net_input_ch2o_mg != diagnostics.total_allocation_ch2o_mg)
    throw std::overflow_error("reserve cannot represent the net substrate change");
  state.reserve_ch2o_mg = reserve;
  diagnostics.pre_shedding_reserve_ch2o_mg = reserve;
}

DayResult evaluate_day(const ProfileConfig& config, const State& opening, const DayInput& forcing,
                       bool absolute_headroom, const detail::SelectGross& select_gross) {
  validate_config(config);
  validate_state(opening);
  if (opening.day == std::numeric_limits<unsigned>::max())
    throw std::overflow_error("plant day counter overflows");
  validate_forcing(config, forcing, opening.day + 1);
  DayResult result{opening, {}};
  auto& closing = result.closing_state;
  auto& diagnostics = result.diagnostics;
  closing.day = diagnostics.day = forcing.day;
  diagnostics.opening_reserve_ch2o_mg = opening.reserve_ch2o_mg;
  diagnostics.thermal_increment_degree_days = std::max(0.0, forcing.mean_temperature_c - base_temperature_c);
  apply_exports(closing, forcing.events, diagnostics);
  diagnostics.post_management_reserve_ch2o_mg = closing.reserve_ch2o_mg;
  const double live_structure = all_structure(standing_structure(closing));
  if (live_structure <= 0.0) throw std::invalid_argument("plant requires positive standing structural mass");
  diagnostics.capacity_ch2o_mg = positive_product(0.2, live_structure, "opening feedback capacity");
  diagnostics.remaining_photosynthesis_fraction =
      feedback(closing.reserve_ch2o_mg, diagnostics.capacity_ch2o_mg);

  detail::resolve_opening_light(config, closing, forcing, diagnostics);
  AmountSum gross;
  for (auto& interval : diagnostics.intervals)
    for (auto& patch : interval.patches) {
      patch.leaf = leaf_source::evaluate_day(
          {patch.absorbed_par_umol_photons_m2_s, patch.active_area_m2, interval.duration_hours,
           diagnostics.remaining_photosynthesis_fraction, 0.06, 0.7, 27.0});
      gross.add(patch.leaf.gross_ch2o_mg);
    }
  diagnostics.gross_ch2o_mg = gross.total();
  if (select_gross) diagnostics.gross_ch2o_mg = select_gross(closing, diagnostics);
  diagnostics.maintenance_requested_ch2o_mg =
      maintenance_request(closing.organs, forcing.mean_temperature_c, opening.relative_growth_rates_per_day);
  diagnostics.maintenance_paid_ch2o_mg =
      std::min(diagnostics.gross_ch2o_mg, diagnostics.maintenance_requested_ch2o_mg);
  diagnostics.maintenance_unpaid_ch2o_mg = debit(diagnostics.maintenance_requested_ch2o_mg,
                                                 diagnostics.maintenance_paid_ch2o_mg, "unpaid maintenance");
  diagnostics.net_input_ch2o_mg =
      debit(diagnostics.gross_ch2o_mg, diagnostics.maintenance_paid_ch2o_mg, "growth-available substrate");
  balance({diagnostics.gross_ch2o_mg}, {diagnostics.maintenance_paid_ch2o_mg, diagnostics.net_input_ch2o_mg},
          "gross source");
  balance({diagnostics.maintenance_requested_ch2o_mg},
          {diagnostics.maintenance_paid_ch2o_mg, diagnostics.maintenance_unpaid_ch2o_mg},
          "maintenance request");
  allocate(closing, diagnostics.thermal_increment_degree_days, absolute_headroom, diagnostics);
  diagnostics.ledger.gross_ch2o_mg = diagnostics.gross_ch2o_mg;
  diagnostics.ledger.maintenance_paid_ch2o_mg = diagnostics.maintenance_paid_ch2o_mg;
  diagnostics.ledger.maintenance_unpaid_ch2o_mg = diagnostics.maintenance_unpaid_ch2o_mg;
  diagnostics.ledger.allocation_ch2o_mg = diagnostics.total_allocation_ch2o_mg;
  const double structural_gain = all_structure(diagnostics.ledger.structural_gain);
  diagnostics.relative_growth_rate_per_day =
      finite_amount(structural_gain / live_structure, "relative growth rate");
  if (structural_gain > 0.0 && diagnostics.relative_growth_rate_per_day == 0.0)
    throw std::overflow_error("positive relative growth rate rounds to zero");
  std::rotate(closing.relative_growth_rates_per_day.begin(),
              closing.relative_growth_rates_per_day.begin() + 1, closing.relative_growth_rates_per_day.end());
  closing.relative_growth_rates_per_day.back() = diagnostics.relative_growth_rate_per_day;

  closing.plant_age_degree_days = increment(opening.plant_age_degree_days,
                                            diagnostics.thermal_increment_degree_days, "plant thermal age");
  develop(closing, diagnostics);
  shed(closing, diagnostics);
  diagnostics.closing_reserve_ch2o_mg = closing.reserve_ch2o_mg;
  add_ledger(closing.cumulative, diagnostics.ledger);
  check_ledger(standing_structure(opening), opening.reserve_ch2o_mg, closing, diagnostics.ledger);
  validate_state(closing);
  for (const auto& organ : closing.organs) intrinsic_lamina_area_m2(organ);
  return result;
}

} // namespace

unsigned main_rank_target(double age) {
  nonnegative(age, "plant thermal age");
  constexpr double a = 2.41e-5, b = 0.047, c = 12.53;
  const double u = std::min(age, b / (2 * a));
  return static_cast<unsigned>(std::clamp(std::floor((-a * u + b) * u - c), 0.0, 10.0));
}

unsigned branch_rank_target(double age) {
  nonnegative(age, "plant thermal age");
  return age < 603.0 ? 0u : static_cast<unsigned>(std::clamp(std::floor(0.0097 * age - 5.82), 0.0, 4.0));
}

double intrinsic_lamina_area_m2(const OrganRecord& organ) {
  if (!organ.attached || !foliage(organ.kind)) return 0.0;
  nonnegative(organ.structural_dm_mg, "leaf structural mass");
  return positive_product(organ.structural_dm_mg, 21.72114e-6, "intrinsic lamina area");
}

double maintenance_request(std::span<const OrganRecord> organs, double temperature,
                           const std::array<double, 5>& rates) {
  if (!std::isfinite(temperature)) throw std::invalid_argument("maintenance needs a finite temperature");
  for (const double rate : rates) nonnegative(rate, "relative growth rate");
  const double high = *std::ranges::max_element(rates);
  if (high == 0.0) return 0.0;
  AmountSum scaled_mean;
  for (const double rate : rates) scaled_mean.add(rate / high);
  const double mean = positive_product(high, scaled_mean.total() / 5.0, "mean relative growth rate");
  const double activity = -std::expm1(-33.0 * mean);
  AmountSum basis;
  for (const auto& organ : organs)
    if (organ.attached) {
      nonnegative(organ.structural_dm_mg, "organ mass for maintenance");
      basis.add(positive_product(organ.structural_dm_mg, maintenance_rate(organ.kind), "maintenance basis"));
    }
  const double total = basis.total();
  if (total == 0.0) return 0.0;
  const double thermal_factor =
      finite_amount(std::exp2((temperature - 25.0) / 10.0), "maintenance temperature factor");
  if (thermal_factor == 0.0)
    throw std::overflow_error("positive maintenance temperature factor rounds to zero");
  return positive_product(positive_product(total, activity, "active maintenance"), thermal_factor,
                          "maintenance request");
}

State initialize(const Scenario& scenario) {
  if (scenario.parameter_set != "twiggy35-inventory-v1")
    throw std::invalid_argument("unsupported plant parameter set");
  validate_config(scenario.config);
  nonnegative(scenario.initial.reserve_ch2o_mg, "initial reserve");
  for (const double value : scenario.initial.relative_growth_rates_per_day)
    nonnegative(value, "initial growth rate");
  if (scenario.days.size() > std::numeric_limits<unsigned>::max())
    throw std::invalid_argument("plant forcing horizon exceeds the day index");
  for (std::size_t i = 0; i < scenario.days.size(); ++i)
    at_day(static_cast<unsigned>(i + 1),
           [&] { validate_forcing(scenario.config, scenario.days[i], static_cast<unsigned>(i + 1)); });

  State state{};
  state.plant_age_degree_days = 390.0;
  state.reserve_ch2o_mg = scenario.initial.reserve_ch2o_mg;
  state.relative_growth_rates_per_day = scenario.initial.relative_growth_rates_per_day;
  append_organ(state, 0, 0, 0, 0, OrganKind::root, std::nullopt, 148.715 / 9.0, 390);
  append_organ(state, 0, 0, 0, 0, OrganKind::internode, GrowthCurve{100, 300, 513}, 40, 390);
  append_organ(state, 2, 0, 0, 1, OrganKind::cotyledon, GrowthCurve{6.6575, 150, 300}, 6.6575, 300);
  append_organ(state, 2, 0, 0, 2, OrganKind::cotyledon, GrowthCurve{6.6575, 150, 300}, 6.6575, 300);
  append_organ(state, 2, 0, 1, 0, OrganKind::internode, GrowthCurve{177, 228, 513}, 40, 75);
  append_organ(state, 5, 0, 1, 1, OrganKind::leaf, first_leaf_curve, 25.2);
  append_organ(state, 5, 0, 1, 2, OrganKind::leaf, first_leaf_curve, 25.2);
  append_organ(state, 5, 0, 2, 0, OrganKind::internode, GrowthCurve{177, 228, 513}, 2.5);
  append_organ(state, 8, 0, 2, 1, OrganKind::leaf, main_leaf_curve, 2.5);
  state.axes = {{0, 0, 2}, {1, 5, 0}, {2, 8, 0}, {7, 0, 0}};
  validate_state(state);
  return state;
}

DayResult advance_day(const ProfileConfig& config, const State& opening, const DayInput& forcing) {
  return detail::advance_with_operators(config, opening, forcing, false, {});
}

RunResult run_to(const Scenario& scenario, unsigned target_day) {
  return detail::run_prefix(scenario, target_day, advance_day);
}

namespace detail {

DayResult advance_with_operators(const ProfileConfig& config, const State& opening, const DayInput& forcing,
                                 bool absolute_headroom, const SelectGross& select_gross) {
  return at_day(forcing.day, [&] { return evaluate_day(config, opening, forcing, absolute_headroom, select_gross); });
}

RunResult run_prefix(const Scenario& scenario, unsigned target_day, const DayStep& step_day,
                     const PrefixObserver& observe) {
  if (target_day > scenario.days.size())
    throw std::invalid_argument("plant target day exceeds forcing horizon");
  RunResult result;
  result.snapshots.push_back(initialize(scenario));
  if (observe) observe(result.snapshots.front(), nullptr);
  const auto starting = standing_structure(result.snapshots.front());
  std::vector<AmountSum> organ_gains(result.snapshots.front().organs.size());
  for (unsigned index = 0; index < target_day; ++index) {
    auto step = step_day(scenario.config, result.snapshots.back(), scenario.days[index]);
    at_day(step.closing_state.day, [&] {
      check_ledger(starting, scenario.initial.reserve_ch2o_mg, step.closing_state,
                   step.closing_state.cumulative);
      organ_gains.resize(step.closing_state.organs.size());
      for (const auto& growth : step.diagnostics.growth)
        organ_gains[growth.organ_id - 1].add(growth.structural_gain_dm_mg);
      const auto& initial_organs = result.snapshots.front().organs;
      for (const auto& organ : step.closing_state.organs) {
        const auto i = organ.id - 1;
        const double initial = i < initial_organs.size() ? initial_organs[i].structural_dm_mg : 0.0;
        balance({initial, organ_gains[i].total()}, {organ.structural_dm_mg, organ.exported_structural_dm_mg},
                "per-organ structural prefix");
      }
    });
    if (observe) observe(step.closing_state, &step.diagnostics);
    result.days.push_back(std::move(step.diagnostics));
    result.snapshots.push_back(std::move(step.closing_state));
  }
  return result;
}

} // namespace detail
} // namespace cropsim::sim::w4_plant_v1
