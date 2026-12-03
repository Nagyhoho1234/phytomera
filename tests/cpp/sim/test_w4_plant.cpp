#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <numbers>
#include <ranges>
#include <stdexcept>
#include <string>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "cropsim/sim/w4_plant.hpp"

namespace {
using cropsim::sim::Json;
using namespace cropsim::sim::w4_plant_v1;

constexpr double plant_mass = 148.715 + 148.715 / 9;
constexpr double sla = 21.72114e-6;
constexpr double max_double = std::numeric_limits<double>::max();

constexpr std::array classes{&StructuralMass::root_dm_mg, &StructuralMass::stem_dm_mg,
                             &StructuralMass::leaf_dm_mg, &StructuralMass::truss_support_dm_mg,
                             &StructuralMass::fruit_dm_mg};

void close(double actual, double expected) {
  CAPTURE(actual, expected);
  CHECK(std::isfinite(actual));
  CHECK(std::abs(actual - expected) <= 1e-10 + 1e-10 * std::abs(expected));
}

Json fixture(const char* name) {
  const auto root = std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path() / "data/single_plant/w4_plant";
  std::ifstream input(root / name);
  REQUIRE(input.is_open());
  return Json::parse(input);
}

Scenario dark_calendar(unsigned horizon) {
  auto scenario = parse_scenario(fixture("reference-80.json"));
  scenario.days.resize(horizon);
  for (auto& day : scenario.days) day.intervals.clear();
  return scenario;
}

double StructuralMass::* category(OrganKind kind) {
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
  throw std::logic_error("unexpected organ kind");
}

double formation_cost(OrganKind kind) {
  const auto field = category(kind);
  if (field == &StructuralMass::stem_dm_mg || field == &StructuralMass::truss_support_dm_mg) return 1.45;
  return field == &StructuralMass::fruit_dm_mg ? 1.37 : 1.39;
}

StructuralMass measure(const State& state) {
  StructuralMass result;
  for (const auto& organ : state.organs) {
    if (organ.attached) result.*category(organ.kind) += organ.structural_dm_mg;
  }
  return result;
}

double total(const StructuralMass& mass) {
  double sum = 0;
  for (const auto field : classes) sum += mass.*field;
  return sum;
}

const OrganGrowth& growth_for(const DayDiagnostics& day, std::uint32_t id) {
  const auto it = std::ranges::find(day.growth, id, &OrganGrowth::organ_id);
  REQUIRE(it != day.growth.end());
  return *it;
}

void verify_budget(const State& opening, const State& closing, const DayDiagnostics& diagnostics) {
  const auto& d = diagnostics;
  const auto& l = d.ledger;
  const auto old = measure(opening);
  const auto now = measure(closing);
  const double export_reserve =
      l.harvest.reserve_ch2o_mg + l.management.reserve_ch2o_mg + l.shedding.reserve_ch2o_mg;
  close(opening.reserve_ch2o_mg + d.gross_ch2o_mg,
        closing.reserve_ch2o_mg + d.maintenance_paid_ch2o_mg + d.total_allocation_ch2o_mg + export_reserve);
  close(d.maintenance_requested_ch2o_mg, d.maintenance_paid_ch2o_mg + d.maintenance_unpaid_ch2o_mg);
  close(d.gross_ch2o_mg, d.maintenance_paid_ch2o_mg + d.net_input_ch2o_mg);
  close(d.capacity_ch2o_mg, .2 * (total(old) - total(l.harvest.structure) - total(l.management.structure)));
  close(d.post_management_reserve_ch2o_mg,
        opening.reserve_ch2o_mg - l.harvest.reserve_ch2o_mg - l.management.reserve_ch2o_mg);
  close(d.relative_growth_rate_per_day,
        total(l.structural_gain) / (total(old) - total(l.harvest.structure) - total(l.management.structure)));
  for (std::size_t i = 0; i + 1 < opening.relative_growth_rates_per_day.size(); ++i) {
    CHECK(closing.relative_growth_rates_per_day.at(i) == opening.relative_growth_rates_per_day.at(i + 1));
  }
  CHECK(closing.relative_growth_rates_per_day.back() == d.relative_growth_rate_per_day);
  for (const auto field : classes) {
    close(old.*field + l.structural_gain.*field, now.*field + l.harvest.structure.*field +
                                                     l.management.structure.*field +
                                                     l.shedding.structure.*field);
  }
  double demand = 0;
  double allocated = 0;
  StructuralMass gains;
  for (const auto& g : d.growth) {
    const auto& organ = opening.organs.at(g.organ_id - 1);
    const auto k = formation_cost(organ.kind);
    CAPTURE(d.day, organ.id);
    close(g.demand_ch2o_mg, k * g.eligible_gain_dm_mg);
    close(g.allocation_ch2o_mg, k * g.structural_gain_dm_mg);
    CHECK(g.allocation_ch2o_mg >= 0);
    CHECK(g.structural_gain_dm_mg >= 0);
    gains.*category(organ.kind) += g.structural_gain_dm_mg;
    demand += g.demand_ch2o_mg;
    allocated += g.allocation_ch2o_mg;
  }
  close(demand, d.total_demand_ch2o_mg);
  close(allocated, d.total_allocation_ch2o_mg);
  for (const auto field : classes) close(gains.*field, l.structural_gain.*field);
  close(gains.stem_dm_mg + gains.leaf_dm_mg, gains.root_dm_mg * 9);
  double gross = 0;
  for (const auto& interval : d.intervals) {
    for (const auto& patch : interval.patches) gross += patch.leaf.gross_ch2o_mg;
  }
  close(gross, d.gross_ch2o_mg);
}

State removal_control(const Scenario& scenario, double b) {
  auto state = initialize(scenario);
  for (auto& organ : state.organs) organ.structural_dm_mg = 0;
  state.organs.at(0).structural_dm_mg = 80;
  state.organs.at(5).structural_dm_mg = 7;
  state.organs.at(6).structural_dm_mg = 13;
  state.reserve_ch2o_mg = b;
  return state;
}

IntervalInput controlled_interval(const State& opening, double hours, double irradiance, double from = 0) {
  IntervalInput input{from, from + hours, {}, {}};
  for (const auto& organ : opening.organs) {
    if (organ.attached && (organ.kind == OrganKind::leaf || organ.kind == OrganKind::cotyledon) &&
        organ.structural_dm_mg > 0) {
      for (std::uint32_t facet : {1U, 2U}) {
        input.patches.push_back({organ.id, facet, facet, 0, organ.structural_dm_mg * sla / 2, irradiance});
      }
    }
  }
  return input;
}
} // namespace

TEST_CASE("W4 plant initializes its independent transplant inventory and deterministic thermal targets",
          "[w4-plant]") {
  const auto scenario = parse_scenario(fixture("reference-80.json"));
  const auto opening = initialize(scenario);
  const auto expected = fixture("calendar-80-expected.json");
  REQUIRE(opening.organs.size() == 9);
  REQUIRE(opening.axes.size() == 4);
  REQUIRE(opening.trusses.empty());
  CHECK(opening.day == 0);
  CHECK(opening.plant_age_degree_days == 390);
  CHECK(opening.reserve_ch2o_mg == 0);
  CHECK((opening.relative_growth_rates_per_day == std::array<double, 5>{}));
  const std::array masses{148.715 / 9, 40.0, 6.6575, 6.6575, 40.0, 25.2, 25.2, 2.5, 2.5};
  const std::array thermal{390.0, 390.0, 300.0, 300.0, 75.0, 0.0, 0.0, 0.0, 0.0};
  double foliage = 0;
  for (std::size_t i = 0; i < masses.size(); ++i) {
    CAPTURE(i);
    const auto& organ = opening.organs.at(i);
    const auto& oracle = expected.at("organs").at(i);
    CHECK(organ.id == oracle.at("id"));
    CHECK(organ.parent_id == oracle.at("parent_id"));
    CHECK(organ.birth_day == 0);
    CHECK(organ.attached);
    CHECK(organ.age_degree_days == thermal.at(i));
    close(organ.structural_dm_mg, masses.at(i));
    foliage += intrinsic_lamina_area_m2(organ);
  }
  close(total(measure(opening)), plant_mass);
  close(measure(opening).leaf_dm_mg, 66.215);
  close(foliage, .0014382652851);
  CHECK(main_rank_target(390) == 2);
  CHECK(main_rank_target(603) == 7);
  CHECK(main_rank_target(704) == 8);
  CHECK(main_rank_target(900) == 10);
  CHECK(main_rank_target(max_double) == 10);
  CHECK(branch_rank_target(603) == 0);
  CHECK(branch_rank_target(704) == 1);
  CHECK(branch_rank_target(900) == 2);
  CHECK(branch_rank_target(max_double) == 4);

  const auto cold = advance_day(scenario.config, opening, {1, -3, {}, {}});
  CHECK(cold.diagnostics.thermal_increment_degree_days == 0);
  CHECK(cold.diagnostics.total_demand_ch2o_mg == 0);
  CHECK(cold.diagnostics.gross_ch2o_mg == 0);
  CHECK(cold.closing_state.organs.size() == 9);
  CHECK(cold.closing_state.plant_age_degree_days == 390);
  const auto several = advance_day(scenario.config, opening, {1, 500, {}, {}});
  CHECK(several.closing_state.axes.at(0).largest_rank == 10);
  for (std::size_t i = 1; i < 4; ++i) CHECK(several.closing_state.axes.at(i).largest_rank == 2);
  for (std::size_t i = 9; i < several.closing_state.organs.size(); ++i) {
    const auto& new_organ = several.closing_state.organs.at(i);
    CHECK(new_organ.id == i + 1);
    CHECK(new_organ.parent_id < new_organ.id);
    CHECK(new_organ.birth_day == 1);
    CHECK(new_organ.age_degree_days == 0);
    CHECK(new_organ.structural_dm_mg == 0);
  }
  verify_budget(opening, several.closing_state, several.diagnostics);
}

TEST_CASE("W4 plant rejects malformed typed axis topology before committing", "[w4-plant]") {
  const auto scenario = dark_calendar(1);
  auto opening = initialize(scenario);
  const DayInput forcing{1, 5.7, {{EventKind::prune_leaf, 6}}, {}};
  REQUIRE(opening.axes.at(0).largest_rank == 2);
  REQUIRE(opening.axes.at(1).attachment_id == 5);
  REQUIRE(opening.organs.at(7).parent_id == 5);
  REQUIRE(opening.organs.at(7).rank == 2);
  const auto valid = advance_day(scenario.config, opening, forcing);
  REQUIRE_FALSE(valid.closing_state.organs.at(5).attached);

  SECTION("cursor cannot claim unissued ranks") {
    opening.axes.at(0).largest_rank = 10;
    CHECK_THROWS_AS(advance_day(scenario.config, opening, forcing), std::invalid_argument);
    CHECK(opening.axes.at(0).largest_rank == 10);
  }
  SECTION("attachment must identify the branch insertion rank") {
    opening.axes.at(1).attachment_id = 8;
    CHECK_THROWS_AS(advance_day(scenario.config, opening, forcing), std::invalid_argument);
    CHECK(opening.axes.at(1).attachment_id == 8);
  }
  SECTION("rank-two stem must point to its predecessor") {
    opening.organs.at(7).parent_id = 1;
    CHECK_THROWS_AS(advance_day(scenario.config, opening, forcing), std::invalid_argument);
    CHECK(opening.organs.at(7).parent_id == 1);
  }
  SECTION("issued ranks must be contiguous and consistent with the cursor") {
    opening.organs.at(7).rank = 3;
    CHECK_THROWS_AS(advance_day(scenario.config, opening, forcing), std::invalid_argument);
    CHECK(opening.organs.at(7).rank == 3);
  }
  SECTION("an issued leaf position remains registered even when pruned or empty") {
    opening.organs.pop_back(); // Remove ID 9 without leaving a gap in the ID sequence.
    CHECK_THROWS_AS(advance_day(scenario.config, opening, forcing), std::invalid_argument);
    CHECK(opening.organs.size() == 8);
  }
  SECTION("the rank-one leaf pair has distinct sibling positions") {
    opening.organs.at(6).slot = opening.organs.at(5).slot;
    CHECK_THROWS_AS(advance_day(scenario.config, opening, forcing), std::invalid_argument);
    CHECK(opening.organs.at(6).slot == opening.organs.at(5).slot);
  }
  CHECK(opening.day == 0);
  CHECK(opening.organs.at(5).attached);
  CHECK(opening.organs.at(5).structural_dm_mg == 25.2);
  CHECK_FALSE(opening.organs.at(5).removal_day.has_value());
  CHECK(opening.cumulative.management.structure.leaf_dm_mg == 0);
}

TEST_CASE("W4 plant pools root, reproductive and vegetative demand with one debit", "[w4-plant]") {
  const auto scenario = dark_calendar(25);
  auto existing = run_to(scenario, 25).snapshots.back();
  for (auto& organ : existing.organs) {
    if (organ.curve) {
      organ.curve->peak_age_degree_days = 0;
      organ.curve->end_age_degree_days = .25;
      organ.age_degree_days = std::max(organ.age_degree_days, .25);
    }
  }
  constexpr std::array kinds{OrganKind::leaf, OrganKind::internode, OrganKind::truss_support,
                             OrganKind::fruit};
  const std::array potential{4.5, 4.5, 2.0, 3.0};
  std::array<std::uint32_t, 4> selected{};
  for (std::size_t i = 0; i < kinds.size(); ++i) {
    auto found = std::ranges::find(existing.organs, kinds.at(i), &OrganRecord::kind);
    REQUIRE(found != existing.organs.end());
    selected.at(i) = found->id;
    found->structural_dm_mg = .25;
    // tm=0, te=2 and age=0 give 3/4 of Wmax over a day with a 1-degree-day increment.
    found->curve = GrowthCurve{4 * potential.at(i) / 3, 0, 2};
    found->age_degree_days = 0;
  }
  existing.reserve_ch2o_mg = 10.59;
  const auto result = advance_day(scenario.config, existing, {26, 6.7, {}, {}});
  verify_budget(existing, result.closing_state, result.diagnostics);
  close(result.diagnostics.total_demand_ch2o_mg, 21.18);
  close(result.diagnostics.total_allocation_ch2o_mg, 10.59);
  close(result.closing_state.reserve_ch2o_mg, 0);
  for (std::size_t i = 0; i < selected.size(); ++i) {
    const auto& g = growth_for(result.diagnostics, selected.at(i));
    close(g.eligible_gain_dm_mg, potential.at(i));
    close(g.structural_gain_dm_mg, .5 * potential.at(i));
  }
  const auto& root = growth_for(result.diagnostics, 1);
  close(root.eligible_gain_dm_mg, 1);
  close(root.allocation_ch2o_mg, .695);
  close(root.structural_gain_dm_mg, .5);

  auto prescribed = scenario.config;
  prescribed.light_mode = LightMode::prescribed_absorbed;
  prescribed.subdivision_depth = 0;
  auto geometry = prescribed;
  geometry.light_mode = LightMode::geometry_resolved_direct;
  auto limited = existing;
  limited.reserve_ch2o_mg = 0;
  for (const unsigned day : {26U, 27U}) {
    // Prescribed replay requires the exact opening registry's binary64 areas.
    // Use a discarded cold geometry probe for those inputs and check the areas analytically.
    const auto probe = advance_day(geometry, limited, {day, 5.7, {}, {}});
    IntervalInput lit{0, 1, {}, {}};
    REQUIRE_FALSE(probe.diagnostics.opening_patches.empty());
    for (const auto& patch : probe.diagnostics.opening_patches) {
      const auto ideal_half_area = limited.organs.at(patch.leaf_id - 1).structural_dm_mg * sla / 2;
      CHECK(std::abs(patch.active_area_m2 - ideal_half_area) <= 2e-12 * ideal_half_area);
      lit.patches.push_back({patch.leaf_id, patch.patch_id, patch.facet_id, patch.child_path,
                            patch.active_area_m2, 1});
    }
    const auto next = advance_day(prescribed, limited, {day, 6.7, {}, {lit}});
    verify_budget(limited, next.closing_state, next.diagnostics);
    const auto& d = next.diagnostics;
    CHECK(d.total_allocation_ch2o_mg > 0);
    CHECK(d.total_demand_ch2o_mg > d.total_allocation_ch2o_mg);
    CHECK(d.gross_ch2o_mg > d.maintenance_paid_ch2o_mg);
    close(next.closing_state.reserve_ch2o_mg, 0);
    limited = next.closing_state;
  }

  const auto first_horizon = dark_calendar(80);
  const auto after_shoot_growth = run_to(first_horizon, 80).snapshots.back();
  const auto fruit_only = advance_day(first_horizon.config, after_shoot_growth, {81, 21, {}, {}});
  CHECK(fruit_only.diagnostics.total_demand_ch2o_mg > 0);
  CHECK(fruit_only.diagnostics.total_allocation_ch2o_mg == 0);
  for (const auto& g : fruit_only.diagnostics.growth) {
    if (after_shoot_growth.organs.at(g.organ_id - 1).kind != OrganKind::fruit) CHECK(g.demand_ch2o_mg == 0);
  }
}

TEST_CASE("W4 plant matches independent named beta endpoints, headroom and organ formation costs",
          "[w4-plant]") {
  const auto scenario = dark_calendar(26);
  const auto result = run_to(scenario, 26);
  const auto oracle = fixture("beta-expected.json");
  for (const auto& row : oracle.at("controls")) {
    const auto day = row.at("day").get<unsigned>();
    const auto id = row.at("id").get<std::uint32_t>();
    CAPTURE(day, id);
    const auto& g = growth_for(result.days.at(day - 1), id);
    const auto expected = [&](const char* field) { return std::stod(row.at(field).get<std::string>()); };
    close(g.opening_potential_dm_mg, expected("opening_potential_dm_mg"));
    close(g.closing_potential_dm_mg, expected("closing_potential_dm_mg"));
    close(g.eligible_gain_dm_mg, expected("eligible_gain_dm_mg"));
    close(g.demand_ch2o_mg, expected("demand_ch2o_mg"));
    CHECK(g.allocation_ch2o_mg == 0);
  }
  auto limited = initialize(scenario);
  for (auto& organ : limited.organs) {
    if (organ.curve) organ.age_degree_days = organ.curve->end_age_degree_days;
  }
  auto& leaf = limited.organs.at(5);
  leaf.structural_dm_mg = .25;
  leaf.age_degree_days = 1.5;
  leaf.curve = GrowthCurve{6, 0, 2};
  limited.reserve_ch2o_mg = 10;
  const auto endpoint = advance_day(scenario.config, limited, {1, 6.7, {}, {}});
  close(growth_for(endpoint.diagnostics, 6).structural_gain_dm_mg, .375);
  close(endpoint.closing_state.organs.at(5).structural_dm_mg, .625);
  const auto later = advance_day(scenario.config, endpoint.closing_state, {2, 6.7, {}, {}});
  CHECK(growth_for(later.diagnostics, 6).demand_ch2o_mg == 0);
  CHECK(later.closing_state.organs.at(5).structural_dm_mg ==
        endpoint.closing_state.organs.at(5).structural_dm_mg);
}

TEST_CASE("W4 plant restores five maintenance rates and pays only from gross leaf source", "[w4-plant]") {
  const std::array kinds{OrganKind::leaf, OrganKind::internode, OrganKind::fruit, OrganKind::root};
  std::array<OrganRecord, 4> organs;
  for (std::size_t i = 0; i < kinds.size(); ++i) {
    organs.at(i).kind = kinds.at(i);
    organs.at(i).structural_dm_mg = 100;
  }
  constexpr std::array rates{.001, .002, .004, .013, .030};
  close(maintenance_request(organs, 25, rates), 1.82699573269248);
  close(maintenance_request(organs, 15, rates), 1.82699573269248 / 2);
  CHECK(maintenance_request(organs, 25, {}) == 0);
  CHECK(maintenance_request(organs, max_double, {}) == 0);
  constexpr std::array tiny{1e-300, 1e-300, 1e-300, 1e-300, 1e-300};
  close(maintenance_request(organs, 25, tiny) / (6.5 * 33 * 1e-300), 1);
  CHECK_THROWS_AS(maintenance_request(organs, max_double, rates), std::overflow_error);
  auto history = rates;
  history.at(4) = std::numeric_limits<double>::quiet_NaN();
  CHECK_THROWS_AS(maintenance_request(organs, 25, history), std::invalid_argument);

  const auto scenario = dark_calendar(1);
  auto opening = initialize(scenario);
  opening.relative_growth_rates_per_day = rates;
  opening.reserve_ch2o_mg = 10;
  const auto result = advance_day(scenario.config, opening, {1, 21, {}, {}});
  verify_budget(opening, result.closing_state, result.diagnostics);
  CHECK(result.diagnostics.gross_ch2o_mg == 0);
  CHECK(result.diagnostics.maintenance_requested_ch2o_mg > 0);
  CHECK(result.diagnostics.maintenance_paid_ch2o_mg == 0);
  CHECK(result.diagnostics.maintenance_unpaid_ch2o_mg == result.diagnostics.maintenance_requested_ch2o_mg);
  CHECK(result.diagnostics.total_allocation_ch2o_mg > 0);
  close(result.closing_state.reserve_ch2o_mg + result.diagnostics.total_allocation_ch2o_mg, 10);
}

TEST_CASE("W4 plant uses opening structural capacity and intrinsic one-sided lamina area", "[w4-plant]") {
  const auto scenario = dark_calendar(1);
  for (const auto& pair : std::array{std::pair{0.0, 1.0}, std::pair{14.0, 1.0}, std::pair{20.0, .5},
                                     std::pair{26.0, 0.0}, std::pair{30.0, 0.0}}) {
    const auto opening = removal_control(scenario, pair.first);
    const auto result = advance_day(scenario.config, opening, {1, 5.7, {}, {}});
    close(result.diagnostics.capacity_ch2o_mg, 20);
    close(result.diagnostics.remaining_photosynthesis_fraction, pair.second);
    CHECK(result.closing_state.reserve_ch2o_mg == pair.first);
  }
  const double just_below = std::nextafter(26.0, 0.0);
  const auto near_cutoff =
      advance_day(scenario.config, removal_control(scenario, just_below), {1, 5.7, {}, {}});
  close(near_cutoff.diagnostics.remaining_photosynthesis_fraction / ((26 - just_below) / 12), 1);

  const auto lit = IntervalInput{0, 1, {{{0, 0, 1}, 230}}, {}};
  for (const std::uint32_t leaf_id : {6U, 9U}) {
    CAPTURE(leaf_id);
    auto opening = removal_control(scenario, 0);
    opening.organs.at(5).structural_dm_mg = 0;
    opening.organs.at(6).structural_dm_mg = 0;
    opening.organs.at(leaf_id - 1).structural_dm_mg = 50;
    const auto result = advance_day(scenario.config, opening, {1, 5.7, {}, {lit}});
    close(result.diagnostics.opening_lamina_area_m2 / (50 * sla), 1);
    REQUIRE(result.diagnostics.intervals.size() == 1);
    const auto& patches = result.diagnostics.intervals.at(0).patches;
    REQUIRE(patches.size() == 8);
    const double incidence = leaf_id == 6 ? 1 : std::sin(70 * std::numbers::pi / 180);
    for (const auto& patch : patches) {
      CHECK(patch.leaf_id == leaf_id);
      close(patch.active_area_m2 / (50 * sla / 8), 1);
      close(patch.absorbed_par_umol_photons_m2_s, 230 * incidence);
    }
  }
}

TEST_CASE("W4 plant batches opening removal without exporting reserve twice", "[w4-plant]") {
  const auto scenario = dark_calendar(1);
  const auto opening = removal_control(scenario, 10);
  const DayInput first{1, 5.7, {{EventKind::prune_leaf, 7}, {EventKind::prune_leaf, 6}}, {}};
  const auto result = advance_day(scenario.config, opening, first);
  verify_budget(opening, result.closing_state, result.diagnostics);
  REQUIRE(result.diagnostics.events.size() == 2);
  CHECK(result.diagnostics.events.at(0).organ_id == 7);
  CHECK(result.diagnostics.events.at(1).organ_id == 6);
  close(result.diagnostics.events.at(0).exported_reserve_ch2o_mg, 1.3);
  close(result.diagnostics.events.at(1).exported_reserve_ch2o_mg, .7);
  close(result.diagnostics.ledger.management.structure.leaf_dm_mg, 20);
  close(result.diagnostics.ledger.management.reserve_ch2o_mg, 2);
  close(result.closing_state.reserve_ch2o_mg, 8);
  close(result.diagnostics.capacity_ch2o_mg, 16);
  close(total(measure(result.closing_state)), 80);
  for (std::uint32_t id : {6U, 7U}) {
    const auto& removed = result.closing_state.organs.at(id - 1);
    CHECK(removed.id == id);
    CHECK_FALSE(removed.attached);
    CHECK(removed.removal_day == 1);
    CHECK(removed.structural_dm_mg == 0);
    CHECK(intrinsic_lamina_area_m2(removed) == 0);
    CHECK(opening.organs.at(id - 1).attached);
  }
  const auto reverse = advance_day(scenario.config, opening,
                                   {1, 5.7, {{EventKind::prune_leaf, 6}, {EventKind::prune_leaf, 7}}, {}});
  CHECK(reverse.closing_state.reserve_ch2o_mg == result.closing_state.reserve_ch2o_mg);
  CHECK_THROWS_AS(advance_day(scenario.config, opening,
                              {1, 5.7, {{EventKind::prune_leaf, 6}, {EventKind::prune_leaf, 6}}, {}}),
                  std::invalid_argument);
  CHECK(opening.reserve_ch2o_mg == 10);
  CHECK(opening.organs.at(5).structural_dm_mg == 7);
  CHECK(opening.organs.at(5).attached);
}

TEST_CASE("W4 plant sheds aged foliage only on a qualifying light observation", "[w4-plant]") {
  auto scenario = dark_calendar(1);
  scenario.config.light_mode = LightMode::prescribed_absorbed;
  scenario.config.subdivision_depth = 0;
  auto opening = removal_control(scenario, 100);
  for (const auto age : {400.0, 401.0}) {
    for (const auto irradiance : {1.99, 2.0}) {
      CAPTURE(age, irradiance);
      opening.organs.at(5).age_degree_days = age;
      opening.organs.at(6).age_degree_days = age;
      const auto lit = controlled_interval(opening, 1, irradiance);
      const auto result = advance_day(scenario.config, opening, {1, 5.7, {}, {lit}});
      verify_budget(opening, result.closing_state, result.diagnostics);
      const bool sheds = age > 400 && irradiance < 2;
      CHECK(result.closing_state.organs.at(5).attached != sheds);
      CHECK(result.closing_state.organs.at(6).attached != sheds);
      close(result.diagnostics.ledger.shedding.structure.leaf_dm_mg, sheds ? 20 : 0);
      close(result.diagnostics.ledger.shedding.reserve_ch2o_mg, sheds ? 20 : 0);
      close(result.closing_state.reserve_ch2o_mg, sheds ? 80 : 100);
      CHECK(result.diagnostics.remaining_photosynthesis_fraction == 0);
      CHECK(result.diagnostics.gross_ch2o_mg == 0);
    }
  }
  const auto no_observation = advance_day(scenario.config, opening, {1, 5.7, {}, {}});
  CHECK(no_observation.closing_state.organs.at(5).attached);
  CHECK(no_observation.closing_state.organs.at(6).attached);
  const auto low = controlled_interval(opening, 3, 0);
  const auto high = controlled_interval(opening, 1, 7, 3);
  const auto weighted = advance_day(scenario.config, opening, {1, 5.7, {}, {low, high}});
  CHECK_FALSE(weighted.closing_state.organs.at(5).attached);
  CHECK_FALSE(weighted.closing_state.organs.at(6).attached);
  close(weighted.diagnostics.ledger.shedding.reserve_ch2o_mg, 20);
  const auto next = advance_day(scenario.config, weighted.closing_state, {2, 5.7, {}, {}});
  CHECK(next.diagnostics.ledger.shedding.reserve_ch2o_mg == 0);
  CHECK(next.diagnostics.ledger.shedding.structure.leaf_dm_mg == 0);
}

TEST_CASE("W4 plant fruit thinning and ripe harvest preserve issued slots and separate exports",
          "[w4-plant]") {
  const auto scenario = dark_calendar(66);
  const auto run = run_to(scenario, 66);
  auto green = run.snapshots.at(25);
  const auto first = std::ranges::find(green.organs, OrganKind::fruit, &OrganRecord::kind);
  REQUIRE(first != green.organs.end());
  const auto id = first->id;
  const auto parent = first->parent_id;
  CHECK(first->slot == 1);
  CHECK_FALSE(first->ripe);
  first->structural_dm_mg = 13;
  green.reserve_ch2o_mg = 10;
  const auto thin = advance_day(scenario.config, green, {26, 5.7, {{EventKind::thin_fruit, id}}, {}});
  verify_budget(green, thin.closing_state, thin.diagnostics);
  CHECK_FALSE(thin.closing_state.organs.at(id - 1).attached);
  CHECK(thin.closing_state.organs.at(id - 1).slot == 1);
  close(thin.diagnostics.ledger.management.structure.fruit_dm_mg, 13);
  close(thin.diagnostics.ledger.management.reserve_ch2o_mg, 10 * 13 / total(measure(green)));
  for (const auto& growth : thin.diagnostics.growth) {
    if (growth.organ_id != id) continue;
    CHECK(growth.demand_ch2o_mg == 0);
    CHECK(growth.structural_gain_dm_mg == 0);
  }
  auto advanced = thin.closing_state;
  for (unsigned day = 27; day <= 66; ++day) {
    advanced = advance_day(scenario.config, advanced, {day, 21, {}, {}}).closing_state;
  }
  CHECK(std::ranges::count_if(advanced.organs, [parent](const auto& o) {
          return o.kind == OrganKind::fruit && o.parent_id == parent && o.slot == 1;
        }) == 1);
  CHECK_FALSE(advanced.organs.at(id - 1).attached);

  CHECK_FALSE(run.snapshots.at(64).organs.at(id - 1).ripe);
  CHECK(run.snapshots.at(65).organs.at(id - 1).ripe);
  CHECK_THROWS_AS(
      advance_day(scenario.config, run.snapshots.at(64), {65, 21, {{EventKind::harvest_ripe_fruit, id}}, {}}),
      std::invalid_argument);
  auto ripe = run.snapshots.at(65);
  ripe.organs.at(id - 1).structural_dm_mg = 7;
  ripe.reserve_ch2o_mg = 10;
  const auto harvest =
      advance_day(scenario.config, ripe, {66, 5.7, {{EventKind::harvest_ripe_fruit, id}}, {}});
  verify_budget(ripe, harvest.closing_state, harvest.diagnostics);
  CHECK_FALSE(harvest.closing_state.organs.at(id - 1).attached);
  CHECK(harvest.closing_state.organs.at(id - 1).removal_day == 66);
  close(harvest.diagnostics.ledger.harvest.structure.fruit_dm_mg, 7);
  close(harvest.diagnostics.ledger.harvest.reserve_ch2o_mg, 10 * 7 / total(measure(ripe)));
  CHECK(harvest.diagnostics.ledger.management.structure.fruit_dm_mg == 0);
  CHECK_THROWS_AS(advance_day(scenario.config, ripe, {66, 5.7, {{EventKind::thin_fruit, id}}, {}}),
                  std::invalid_argument);

  auto boundary = run.snapshots.at(64);
  boundary.organs.at(id - 1).age_degree_days = 606;
  const auto threshold = advance_day(scenario.config, boundary, {65, 6.7, {}, {}});
  CHECK(threshold.closing_state.organs.at(id - 1).age_degree_days == 607);
  CHECK(threshold.closing_state.organs.at(id - 1).ripe);
}

TEST_CASE("W4 plant 80-day geometry run matches the rational organ calendar and plant ledgers",
          "[w4-plant]") {
  const auto source = parse_scenario(fixture("reference-80.json"));
  const auto oracle = fixture("calendar-80-expected.json");
  const auto run = run_to(source, 80);
  REQUIRE(run.snapshots.size() == 81);
  REQUIRE(run.days.size() == 80);
  REQUIRE(run.snapshots.back().organs.size() == 121);
  for (std::size_t day = 0; day < run.snapshots.size(); ++day) {
    CAPTURE(day);
    const auto& state = run.snapshots.at(day);
    const auto& calendar = oracle.at("days").at(day);
    REQUIRE(state.axes.size() == 4);
    CHECK(state.day == day);
    close(state.plant_age_degree_days, calendar.at("plant_age_tenths_degree_days").get<double>() / 10);
    CHECK(state.axes.at(0).largest_rank == calendar.at("main_rank"));
    for (std::size_t axis = 1; axis < 4; ++axis) {
      CHECK(state.axes.at(axis).largest_rank == calendar.at("branch_ranks").at(axis - 1));
    }
    std::vector<std::uint32_t> births;
    unsigned fruit = 0;
    unsigned ripe = 0;
    for (const auto& organ : state.organs) {
      const auto& expected = oracle.at("organs").at(organ.id - 1);
      CAPTURE(organ.id);
      CHECK(organ.birth_day == expected.at("birth_day"));
      CHECK(organ.parent_id == expected.at("parent_id"));
      CHECK(organ.axis_id == expected.at("axis_id"));
      CHECK(organ.parent_id < organ.id);
      CHECK(organ.structural_dm_mg >= 0);
      if (organ.birth_day == day) births.push_back(organ.id);
      if (organ.kind == OrganKind::fruit) {
        CHECK(expected.at("kind") == "fruit");
        CHECK(organ.slot == expected.at("slot"));
        CHECK(organ.ripe == (expected.at("ripe_day").get<unsigned>() <= day));
        ++fruit;
        ripe += organ.ripe ? 1U : 0U;
      } else {
        CHECK(organ.rank == expected.at("rank"));
      }
      if (organ.birth_day == day && day > 0) {
        CHECK(organ.age_degree_days == 0);
        CHECK(organ.structural_dm_mg == 0);
      }
    }
    CHECK(births == calendar.at("birth_ids").get<std::vector<std::uint32_t>>());
    CHECK(fruit == calendar.at("issued_fruit"));
    CHECK(ripe == calendar.at("ripe_fruit"));
    if (day > 0) {
      const auto& diagnostics = run.days.at(day - 1);
      verify_budget(run.snapshots.at(day - 1), state, diagnostics);
      std::vector<std::uint32_t> set_ids, ripe_ids;
      for (const auto& event : diagnostics.events) {
        if (event.kind == EventKind::fruit_set) set_ids.push_back(event.organ_id);
        if (event.kind == EventKind::ripe) ripe_ids.push_back(event.organ_id);
      }
      CHECK(set_ids == calendar.at("fruit_set_ids").get<std::vector<std::uint32_t>>());
      CHECK(ripe_ids == calendar.at("ripe_ids").get<std::vector<std::uint32_t>>());
    }
  }
  const auto& final = run.snapshots.back();
  REQUIRE(final.trusses.size() == 8);
  for (const auto& truss : final.trusses) CHECK(truss.issued_fruit_slots == 8);
  const auto& l = final.cumulative;
  const auto initial_stock = measure(run.snapshots.front());
  const auto final_stock = measure(final);
  for (const auto field : classes) {
    close(initial_stock.*field + l.structural_gain.*field, final_stock.*field + l.harvest.structure.*field +
                                                               l.management.structure.*field +
                                                               l.shedding.structure.*field);
  }
  close(plant_mass + total(l.structural_gain), total(measure(final)) + total(l.harvest.structure) +
                                                   total(l.management.structure) +
                                                   total(l.shedding.structure));
  close(l.gross_ch2o_mg, final.reserve_ch2o_mg + l.maintenance_paid_ch2o_mg + l.allocation_ch2o_mg +
                             l.harvest.reserve_ch2o_mg + l.management.reserve_ch2o_mg +
                             l.shedding.reserve_ch2o_mg);
}
