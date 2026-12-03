#include "cropsim/sim/w4_profile.hpp"

#include <algorithm>
#include <cmath>
#include <initializer_list>
#include <limits>
#include <map>
#include <set>
#include <stdexcept>
#include <utility>

namespace cropsim::sim::w4_profile_v1 {
namespace detail {
void validate_provenance(const Scenario& scenario);
}
namespace {

constexpr double ledger_tolerance = 1e-10;

void nonnegative(double value, const char* field) {
  if (!std::isfinite(value) || value < 0.0)
    throw std::invalid_argument(std::string(field) + " must be finite and nonnegative");
}

void positive(double value, const char* field) {
  if (!std::isfinite(value) || value <= 0.0)
    throw std::invalid_argument(std::string(field) + " must be finite and positive");
}

double finite_amount(double value, const char* field) {
  if (!std::isfinite(value) || value < 0.0)
    throw std::overflow_error(std::string(field) + " is not a representable nonnegative amount");
  return value == 0.0 ? 0.0 : value;
}

double add_counter(double opening, double amount, const char* field) {
  const double closing = finite_amount(opening + amount, field);
  if (amount > 0.0 && closing == opening)
    throw std::overflow_error(std::string(field) + " cannot represent the daily increment");
  return closing;
}

struct AmountSum {
  double sum{};
  double adjustment{};

  void add(double amount, const char* field) {
    const double next = finite_amount(sum + amount, field);
    adjustment += sum >= amount ? (sum - next) + amount : (amount - next) + sum;
    sum = next;
  }

  double total(const char* field) const { return finite_amount(sum + adjustment, field); }
};

void verify_balance(std::initializer_list<double> left, std::initializer_list<double> right,
                    const char* identity) {
  double scale = 1.0;
  for (const double value : left) scale = std::max(scale, value);
  for (const double value : right) scale = std::max(scale, value);
  const auto scaled_total = [scale](std::initializer_list<double> side) {
    double sum = 0.0;
    for (const double value : side) sum += value / scale;
    return sum;
  };
  const double lhs = scaled_total(left);
  const double rhs = scaled_total(right);
  if (std::abs(lhs - rhs) > ledger_tolerance / scale + ledger_tolerance * std::max(lhs, rhs))
    throw std::overflow_error(std::string("cannot close ") + identity);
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

void validate_config(const ProfileConfig& config) {
  positive(config.capacity_ch2o_mg, "capacity_ch2o_mg");
  if (config.light_mode == "geometry-resolved-direct") {
    if (!config.direct_light_scene) throw std::invalid_argument("geometry mode needs a bound light scene");
  } else if (config.light_mode != "prescribed-absorbed" || config.direct_light_scene) {
    throw std::invalid_argument("unsupported light_mode or scene");
  }
  if (config.maintenance_mode != "prescribed-daily")
    throw std::invalid_argument("unsupported maintenance_mode");
  leaf_source::evaluate_day({0, 0, 0, 1, config.quantum_efficiency_umol_co2_per_umol_photons,
                             config.convexity, config.saturation_umol_co2_m2_s});
}

void canonicalize(State& state) {
  nonnegative(state.reserve_ch2o_mg, "reserve_ch2o_mg");
  nonnegative(state.cumulative_gross_ch2o_mg, "cumulative_gross_ch2o_mg");
  nonnegative(state.cumulative_maintenance_paid_ch2o_mg, "cumulative_maintenance_paid_ch2o_mg");
  nonnegative(state.cumulative_maintenance_unpaid_ch2o_mg, "cumulative_maintenance_unpaid_ch2o_mg");
  nonnegative(state.cumulative_allocation_ch2o_mg, "cumulative_allocation_ch2o_mg");

  std::set<std::uint32_t> ids, ranks;
  const auto require_id = [&ids](std::uint32_t id) {
    if (id == 0 || !ids.insert(id).second)
      throw std::invalid_argument("biological IDs must be positive and unique across leaves and internodes");
  };
  for (auto& leaf : state.source_leaves) {
    require_id(leaf.id);
    if (leaf.patches.empty()) throw std::invalid_argument("source leaf requires at least one patch");
    std::ranges::sort(leaf.patches, {}, &PatchDescriptor::patch_id);
    AmountSum area;
    for (std::size_t i = 0; i < leaf.patches.size(); ++i) {
      const auto& patch = leaf.patches[i];
      if (i > 0 && patch.patch_id == leaf.patches[i - 1].patch_id)
        throw std::invalid_argument("duplicate patch_id within source leaf");
      positive(patch.active_area_m2, "active_area_m2");
      area.add(patch.active_area_m2, "total leaf area");
    }
    area.total("total leaf area");
  }
  for (const auto& organ : state.internodes) {
    require_id(organ.id);
    if (organ.rank == 0 || !ranks.insert(organ.rank).second)
      throw std::invalid_argument("internode ranks must be positive and unique");
    nonnegative(organ.age_degree_days, "age_degree_days");
    nonnegative(organ.structural_dm_mg, "structural_dm_mg");
    positive(organ.maximum_structural_dm_mg, "maximum_structural_dm_mg");
    nonnegative(organ.peak_age_degree_days, "peak_age_degree_days");
    positive(organ.end_age_degree_days, "end_age_degree_days");
    positive(organ.cost_mg_ch2o_per_mg_structural_dm, "cost_mg_ch2o_per_mg_structural_dm");
    if (organ.peak_age_degree_days >= organ.end_age_degree_days)
      throw std::invalid_argument("internode thermal ages must satisfy 0 <= peak < end");
    if (organ.structural_dm_mg > organ.maximum_structural_dm_mg)
      throw std::invalid_argument("opening internode mass exceeds maximum");
  }
  std::ranges::sort(state.source_leaves, {}, &LeafDescriptor::id);
  std::ranges::sort(state.internodes, {}, &internode::OrganInput::id);
}

using PatchKey = std::pair<std::uint32_t, std::uint32_t>;
using ActivePatches = std::map<PatchKey, double>;

PatchKey patch_key(const PatchInput& patch) {
  return {patch.leaf_id, patch.patch_id};
}

struct PreparedDay {
  DayInput forcing;
  ActivePatches active;
  double deactivated_area_m2{};
};

void validate_geometry_registry(const State& state, const optics::Scene& scene) {
  const auto patches = scene.patches();
  auto optical = patches.begin();
  for (const auto& leaf : state.source_leaves)
    for (const auto& patch : leaf.patches) {
      if (optical == patches.end() || optical->leaf_id != leaf.id || optical->patch_id != patch.patch_id ||
          optical->active_area_m2 != patch.active_area_m2)
        throw std::invalid_argument("opening source registry differs from the light scene");
      ++optical;
    }
  if (optical != patches.end()) throw std::invalid_argument("opening source registry omits light patches");
}

void validate_beams(const std::vector<optics::Beam>& beams) {
  for (const auto& beam : beams) {
    const auto& d = beam.toward_light;
    if (!std::isfinite(d.x) || !std::isfinite(d.y) || !std::isfinite(d.z) ||
        (d.x == 0.0 && d.y == 0.0 && d.z == 0.0))
      throw std::invalid_argument("beam direction must be finite and nonzero");
    nonnegative(beam.normal_par_umol_photons_m2_s, "normal_par_umol_photons_m2_s");
  }
}

PreparedDay prepare_day(const ProfileConfig& config, State& draft, const DayInput& forcing, bool resolve) {
  if (draft.day == std::numeric_limits<unsigned>::max() || forcing.day != draft.day + 1)
    throw std::invalid_argument("forcing day must immediately follow the committed day");
  if (!std::isfinite(forcing.mean_temperature_c))
    throw std::invalid_argument("mean_temperature_c must be finite");
  nonnegative(forcing.maintenance_requested_ch2o_mg, "maintenance_requested_ch2o_mg");

  PreparedDay day{forcing, {}, 0.0};
  auto& deactivation_ids = day.forcing.deactivate_leaf_ids;
  std::ranges::sort(deactivation_ids);
  AmountSum deactivated_area;
  for (const auto id : deactivation_ids) {
    auto leaf = std::ranges::lower_bound(draft.source_leaves, id, {}, &LeafDescriptor::id);
    if (leaf == draft.source_leaves.end() || leaf->id != id)
      throw std::invalid_argument("unknown leaf ID in deactivation " + std::to_string(id));
    if (!leaf->active)
      throw std::invalid_argument("duplicate deactivation or already inactive leaf " + std::to_string(id));
    leaf->active = false;
    for (const auto& patch : leaf->patches) deactivated_area.add(patch.active_area_m2, "deactivated area");
  }
  day.deactivated_area_m2 = deactivated_area.total("deactivated area");

  std::vector<std::uint32_t> active_ids;
  for (const auto& leaf : draft.source_leaves)
    if (leaf.active) {
      active_ids.push_back(leaf.id);
      for (const auto& patch : leaf.patches)
        day.active.emplace(PatchKey{leaf.id, patch.patch_id}, patch.active_area_m2);
    }

  double previous_end = 0.0;
  std::vector<std::vector<optics::Beam>> interval_beams;
  for (const auto& interval : day.forcing.intervals) {
    if (!std::isfinite(interval.start_hour) || !std::isfinite(interval.end_hour) ||
        interval.start_hour < previous_end || interval.end_hour <= interval.start_hour ||
        interval.end_hour > 24.0)
      throw std::invalid_argument("intervals must be nonoverlapping and ordered within [0, 24] hours");
    previous_end = interval.end_hour;
    if (config.direct_light_scene) {
      if (!interval.beams || !interval.patches.empty())
        throw std::invalid_argument("geometry intervals require beams in place of supplied patch rows");
      validate_beams(*interval.beams);
      if (resolve) interval_beams.push_back(*interval.beams);
    } else if (interval.beams) {
      throw std::invalid_argument("prescribed intervals require supplied patch rows in place of beams");
    }
  }
  if (config.direct_light_scene && resolve) {
    const auto resolved = optics::resolve_day(*config.direct_light_scene, active_ids, interval_beams);
    for (std::size_t i = 0; i < resolved.size(); ++i)
      for (const auto& row : resolved[i])
        day.forcing.intervals[i].patches.push_back(
            {row.leaf_id, row.patch_id, row.absorbed_par_umol_photons_m2_s});
  }
  if (config.direct_light_scene && !resolve) {
    draft.day = forcing.day;
    return day;
  }
  for (auto& interval : day.forcing.intervals) {
    std::ranges::sort(interval.patches, {}, patch_key);
    if (interval.patches.size() != day.active.size())
      throw std::invalid_argument("each interval must supply one row per active patch");
    auto expected = day.active.begin();
    for (const auto& row : interval.patches) {
      if (patch_key(row) != expected->first)
        throw std::invalid_argument("duplicate, unknown or inactive patch row in interval");
      nonnegative(row.absorbed_par_umol_photons_m2_s, "absorbed_par_umol_photons_m2_s");
      ++expected;
    }
  }
  draft.day = forcing.day;
  return day;
}

double feedback(double reserve, double capacity) {
  if (reserve == 0.0) return 1.0;
  int reserve_exponent, capacity_exponent;
  const double reserve_mantissa = std::frexp(reserve, &reserve_exponent);
  const double capacity_mantissa = std::frexp(capacity, &capacity_exponent);
  const int shift = reserve_exponent - capacity_exponent;
  if (shift <= -2) return 1.0;
  if (shift >= 2) return 0.0;

  // Use exact integer weights on a common binary scale. Dividing first can
  // round a nearby reserve onto a threshold and lose a positive response.
  const double scaled_reserve = std::scalbn(reserve_mantissa, shift);
  const double weighted_reserve = 10.0 * scaled_reserve;
  const double reserve_error = std::fma(10.0, scaled_reserve, -weighted_reserve);
  const double until_upper = std::fma(13.0, capacity_mantissa, -weighted_reserve) - reserve_error;
  if (until_upper <= 0.0) return 0.0;
  const double past_lower = std::fma(-7.0, capacity_mantissa, weighted_reserve) + reserve_error;
  if (past_lower <= 0.0) return 1.0;

  const double span = 6.0 * capacity_mantissa;
  return until_upper <= past_lower ? until_upper / span : 1.0 - past_lower / span;
}

DayResult evaluate_day(const ProfileConfig& config, const State& opening, const DayInput& forcing) {
  validate_config(config);
  DayResult result{opening, {}};
  auto& closing = result.closing_state;
  auto& daily = result.diagnostics;
  canonicalize(closing);
  if (config.direct_light_scene) validate_geometry_registry(closing, *config.direct_light_scene);
  const auto prepared = prepare_day(config, closing, forcing, true);
  daily.day = forcing.day;
  daily.deactivate_leaf_ids = prepared.forcing.deactivate_leaf_ids;
  daily.deactivated_area_m2 = prepared.deactivated_area_m2;
  daily.opening_reserve_ch2o_mg = opening.reserve_ch2o_mg;
  daily.capacity_ch2o_mg = config.capacity_ch2o_mg;
  daily.remaining_photosynthesis_fraction = feedback(opening.reserve_ch2o_mg, config.capacity_ch2o_mg);

  AmountSum gross;
  for (const auto& input : prepared.forcing.intervals) {
    IntervalResult interval{input.start_hour, input.end_hour, input.end_hour - input.start_hour, {}};
    auto area = prepared.active.begin();
    for (const auto& row : input.patches) {
      const double patch_area = area++->second;
      const auto leaf = leaf_source::evaluate_day(
          {row.absorbed_par_umol_photons_m2_s, patch_area, interval.duration_hours,
           daily.remaining_photosynthesis_fraction, config.quantum_efficiency_umol_co2_per_umol_photons,
           config.convexity, config.saturation_umol_co2_m2_s});
      interval.patches.push_back({row, patch_area, leaf});
      gross.add(leaf.gross_ch2o_mg, "gross_ch2o_mg");
    }
    daily.intervals.push_back(std::move(interval));
  }
  daily.gross_ch2o_mg = gross.total("gross_ch2o_mg");
  const double requested = forcing.maintenance_requested_ch2o_mg;
  const double paid = std::min(requested, daily.gross_ch2o_mg);
  daily.maintenance_requested_ch2o_mg = requested;
  daily.maintenance_paid_ch2o_mg = paid;
  daily.maintenance_unpaid_ch2o_mg = requested - paid;
  daily.net_input_ch2o_mg = daily.gross_ch2o_mg - paid;
  if (paid > 0.0 &&
      (daily.net_input_ch2o_mg == daily.gross_ch2o_mg || daily.maintenance_unpaid_ch2o_mg == requested))
    throw std::overflow_error("maintenance debit is below the resolution of the reported amount");

  auto growth = internode::advance_day(forcing.mean_temperature_c, opening.reserve_ch2o_mg,
                                       daily.net_input_ch2o_mg, closing.internodes);
  AmountSum organ_allocations;
  for (std::size_t i = 0; i < closing.internodes.size(); ++i) {
    auto& stock = closing.internodes[i];
    const auto& organ = growth.organs[i];
    const double booked = finite_amount(stock.cost_mg_ch2o_per_mg_structural_dm * organ.structural_gain_dm_mg,
                                        "internode substrate conversion");
    if (std::abs(booked - organ.allocation_ch2o_mg) >
        ledger_tolerance + ledger_tolerance * organ.allocation_ch2o_mg)
      throw std::overflow_error("cannot close internode substrate conversion");
    verify_balance({stock.structural_dm_mg, organ.structural_gain_dm_mg}, {organ.structural_dm_mg},
                   "internode structural mass");
    organ_allocations.add(organ.allocation_ch2o_mg, "organ allocations");
    stock.age_degree_days = organ.age_degree_days;
    stock.structural_dm_mg = organ.structural_dm_mg;
  }

  closing.reserve_ch2o_mg = growth.closing_reserve_ch2o_mg;
  const double available = opening.reserve_ch2o_mg + daily.net_input_ch2o_mg;
  const bool strict_deficit = growth.total_demand_ch2o_mg > available;
  const double roundoff = 8.0 * std::numeric_limits<double>::epsilon();
  // Under strictly proportional scarcity the available pool is exhausted.
  // Keep the kernel's positive residual observable when it fits roundoff on that pool.
  if (strict_deficit && available > 0.0 && closing.reserve_ch2o_mg > 0.0 &&
      closing.reserve_ch2o_mg / available <= roundoff &&
      std::abs(growth.total_allocation_ch2o_mg - available) / available <= roundoff) {
    daily.reserve_exhaustion_roundoff_ch2o_mg = closing.reserve_ch2o_mg;
    closing.reserve_ch2o_mg = 0.0;
  }
  daily.closing_reserve_ch2o_mg = closing.reserve_ch2o_mg;
  daily.total_demand_ch2o_mg = growth.total_demand_ch2o_mg;
  daily.total_allocation_ch2o_mg = growth.total_allocation_ch2o_mg;
  daily.organs = std::move(growth.organs);
  if (!(strict_deficit && closing.reserve_ch2o_mg == 0.0) &&
      closing.reserve_ch2o_mg == opening.reserve_ch2o_mg &&
      daily.net_input_ch2o_mg != daily.total_allocation_ch2o_mg)
    throw std::overflow_error("closing reserve cannot represent the net substrate change");

  verify_balance({daily.gross_ch2o_mg}, {paid, daily.net_input_ch2o_mg}, "gross carbohydrate");
  verify_balance({requested}, {paid, daily.maintenance_unpaid_ch2o_mg}, "maintenance");
  const double allocated = organ_allocations.total("organ allocations");
  verify_balance({daily.total_allocation_ch2o_mg}, {allocated}, "organ allocation total");
  verify_balance({opening.reserve_ch2o_mg, daily.gross_ch2o_mg}, {closing.reserve_ch2o_mg, paid, allocated},
                 "daily substrate budget");

  closing.cumulative_gross_ch2o_mg =
      add_counter(opening.cumulative_gross_ch2o_mg, daily.gross_ch2o_mg, "cumulative_gross_ch2o_mg");
  closing.cumulative_maintenance_paid_ch2o_mg =
      add_counter(opening.cumulative_maintenance_paid_ch2o_mg, paid, "cumulative_maintenance_paid_ch2o_mg");
  closing.cumulative_maintenance_unpaid_ch2o_mg =
      add_counter(opening.cumulative_maintenance_unpaid_ch2o_mg, daily.maintenance_unpaid_ch2o_mg,
                  "cumulative_maintenance_unpaid_ch2o_mg");
  closing.cumulative_allocation_ch2o_mg = add_counter(
      opening.cumulative_allocation_ch2o_mg, daily.total_allocation_ch2o_mg, "cumulative_allocation_ch2o_mg");
  return result;
}

ProfileConfig bind_scene(const Scenario& scenario) {
  auto config = scenario.config;
  if (config.direct_light_scene)
    throw std::invalid_argument(
        "scenario config requires the original light scene, without a runtime binding");
  if (scenario.light_scene) {
    if (config.light_mode != "geometry-resolved-direct" || !scenario.initial.source_leaves.empty())
      throw std::invalid_argument("geometry scenarios derive their source registry from light_scene");
    const auto& geometry = *scenario.light_scene;
    config.direct_light_scene =
        optics::build_scene(geometry.laminae, geometry.blockers, geometry.subdivision_depth);
  }
  validate_config(config);
  return config;
}

State initialize_with_config(const Scenario& scenario, const ProfileConfig& config) {
  if (scenario.parameter_context != "twiggy-red-reference" &&
      scenario.parameter_context != "synthetic-control")
    throw std::invalid_argument("unknown parameter_context");
  if (scenario.initial.day != 0) throw std::invalid_argument("initial state must be day zero");
  if (scenario.days.size() > std::numeric_limits<unsigned>::max())
    throw std::invalid_argument("forcing horizon exceeds supported day index");
  detail::validate_provenance(scenario);

  State state{};
  state.reserve_ch2o_mg = scenario.initial.reserve_ch2o_mg;
  for (const auto& leaf : scenario.initial.source_leaves) state.source_leaves.push_back({leaf, true});
  if (config.direct_light_scene) {
    const auto patches = config.direct_light_scene->patches();
    for (const auto& patch : patches) {
      if (state.source_leaves.empty() || state.source_leaves.back().id != patch.leaf_id)
        state.source_leaves.push_back({{patch.leaf_id, {}}, true});
      state.source_leaves.back().patches.push_back({patch.patch_id, patch.active_area_m2});
    }
    // Conservative run-wide bound at opening registry size, including dark beam arrays.
    const auto census = std::max<std::size_t>(1, patches.size());
    std::size_t work = 0;
    for (const auto& day : scenario.days)
      for (const auto& interval : day.intervals) {
        const auto beams = interval.beams ? std::max<std::size_t>(1, interval.beams->size()) : 1;
        if (beams > (optics::max_rays - work) / census)
          throw std::invalid_argument("light forcing horizon exceeds the optical work bound");
        work += beams * census;
      }
  }
  state.internodes = scenario.initial.internodes;
  canonicalize(state);
  State draft = state;
  for (const auto& forcing : scenario.days)
    at_day(forcing.day, [&] { prepare_day(config, draft, forcing, false); });
  return state;
}

} // namespace

State initialize(const Scenario& scenario) {
  return initialize_with_config(scenario, bind_scene(scenario));
}

DayResult advance_day(const ProfileConfig& config, const State& opening, const DayInput& forcing) {
  return at_day(forcing.day, [&] { return evaluate_day(config, opening, forcing); });
}

RunResult run_to(const Scenario& scenario, unsigned target_day) {
  if (target_day > scenario.days.size()) throw std::invalid_argument("target day exceeds forcing horizon");
  RunResult result;
  const auto config = bind_scene(scenario);
  result.light_scene = config.direct_light_scene;
  result.snapshots.push_back(initialize_with_config(scenario, config));
  std::vector<AmountSum> organ_gains(result.snapshots.front().internodes.size());
  AmountSum prefix_gross, prefix_paid, prefix_unpaid, prefix_allocation;
  for (unsigned index = 0; index < target_day; ++index) {
    auto step = advance_day(config, result.snapshots.back(), scenario.days[index]);
    at_day(step.closing_state.day, [&] {
      const auto& state = step.closing_state;
      const auto& diagnostics = step.diagnostics;
      AmountSum daily_gross;
      for (const auto& interval : diagnostics.intervals)
        for (const auto& patch : interval.patches) {
          daily_gross.add(patch.leaf.gross_ch2o_mg, "daily patch gross");
          prefix_gross.add(patch.leaf.gross_ch2o_mg, "prefix patch gross");
        }
      verify_balance({daily_gross.total("daily patch gross")}, {diagnostics.gross_ch2o_mg},
                     "gross patch total");
      prefix_paid.add(diagnostics.maintenance_paid_ch2o_mg, "prefix paid maintenance");
      prefix_unpaid.add(diagnostics.maintenance_unpaid_ch2o_mg, "prefix unpaid maintenance");
      for (std::size_t i = 0; i < organ_gains.size(); ++i) {
        const auto& organ = diagnostics.organs[i];
        prefix_allocation.add(organ.allocation_ch2o_mg, "prefix organ allocation");
        organ_gains[i].add(organ.structural_gain_dm_mg, "cumulative organ gain");
        verify_balance({result.snapshots.front().internodes[i].structural_dm_mg,
                        organ_gains[i].total("cumulative organ gain")},
                       {state.internodes[i].structural_dm_mg}, "cumulative internode structural mass");
      }
      const double gross = prefix_gross.total("prefix patch gross");
      const double paid = prefix_paid.total("prefix paid maintenance");
      const double allocated = prefix_allocation.total("prefix organ allocation");
      verify_balance({gross}, {state.cumulative_gross_ch2o_mg}, "cumulative gross counter");
      verify_balance({paid}, {state.cumulative_maintenance_paid_ch2o_mg}, "cumulative paid counter");
      verify_balance({prefix_unpaid.total("prefix unpaid maintenance")},
                     {state.cumulative_maintenance_unpaid_ch2o_mg}, "cumulative unpaid counter");
      verify_balance({allocated}, {state.cumulative_allocation_ch2o_mg}, "cumulative allocation counter");
      verify_balance({scenario.initial.reserve_ch2o_mg, gross}, {state.reserve_ch2o_mg, paid, allocated},
                     "cumulative substrate budget");
    });
    result.days.push_back(std::move(step.diagnostics));
    result.snapshots.push_back(std::move(step.closing_state));
  }
  return result;
}

} // namespace cropsim::sim::w4_profile_v1
