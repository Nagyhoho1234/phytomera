#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <limits>
#include <stdexcept>
#include <utility>
#include <vector>

#include <catch2/catch_test_macros.hpp>

#include "cropsim/sim/w4_profile.hpp"

namespace {
using cropsim::sim::Json;
using namespace cropsim::sim::w4_profile_v1;

constexpr double max_double = std::numeric_limits<double>::max();
constexpr double smallest = std::numeric_limits<double>::denorm_min();
constexpr double epsilon = std::numeric_limits<double>::epsilon();
constexpr double one_patch_gross = 1.08053352;

Json fixture(const char* name = "coupled-two-day.json") {
  const auto root = std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path() / "data/single_plant/w4_profile";
  std::ifstream input(root / name);
  REQUIRE(input.is_open());
  return Json::parse(input);
}

void near(double actual, double expected) {
  CAPTURE(actual, expected);
  CHECK(std::isfinite(actual));
  CHECK(std::abs(actual - expected) <= 1e-10 + 1e-10 * std::abs(expected));
}

Json one_day_dark(double reserve) {
  auto doc = fixture();
  doc.at("initial").at("source_leaves") = Json::array();
  doc.at("initial").at("reserve_ch2o_mg") = reserve;
  auto& days = doc.at("days");
  days.erase(1);
  days.at(0).at("intervals") = Json::array();
  days.at(0).at("maintenance_requested_ch2o_mg") = 0;
  return doc;
}

DayResult step_once(const Json& doc) {
  const auto scenario = parse_scenario(doc);
  return advance_day(scenario.config, initialize(scenario), scenario.days.at(0));
}

void check_day_balance(const State& opening, const DayResult& day) {
  const auto& d = day.diagnostics;
  const auto& closing = day.closing_state;
  near(d.opening_reserve_ch2o_mg, opening.reserve_ch2o_mg);
  CHECK(d.closing_reserve_ch2o_mg == closing.reserve_ch2o_mg);
  near(d.gross_ch2o_mg, d.maintenance_paid_ch2o_mg + d.net_input_ch2o_mg);
  near(d.maintenance_requested_ch2o_mg, d.maintenance_paid_ch2o_mg + d.maintenance_unpaid_ch2o_mg);
  near(opening.reserve_ch2o_mg + d.gross_ch2o_mg,
       closing.reserve_ch2o_mg + d.maintenance_paid_ch2o_mg + d.total_allocation_ch2o_mg);
  double gross = 0;
  for (const auto& interval : d.intervals) {
    CHECK(interval.duration_hours == interval.end_hour - interval.start_hour);
    for (const auto& patch : interval.patches) gross += patch.leaf.gross_ch2o_mg;
  }
  near(gross, d.gross_ch2o_mg);
  double allocated = 0;
  REQUIRE(opening.internodes.size() == d.organs.size());
  REQUIRE(opening.internodes.size() == closing.internodes.size());
  for (std::size_t i = 0; i < d.organs.size(); ++i) {
    const auto& in = opening.internodes.at(i);
    const auto& out = closing.internodes.at(i);
    const auto& organ = d.organs.at(i);
    CAPTURE(in.id);
    CHECK(out.id == in.id);
    CHECK(organ.id == in.id);
    CHECK(out.rank == in.rank);
    CHECK(organ.rank == in.rank);
    CHECK(out.maximum_structural_dm_mg == in.maximum_structural_dm_mg);
    CHECK(out.peak_age_degree_days == in.peak_age_degree_days);
    CHECK(out.end_age_degree_days == in.end_age_degree_days);
    CHECK(out.cost_mg_ch2o_per_mg_structural_dm == in.cost_mg_ch2o_per_mg_structural_dm);
    CHECK(out.age_degree_days == organ.age_degree_days);
    CHECK(out.structural_dm_mg == organ.structural_dm_mg);
    near(out.structural_dm_mg, in.structural_dm_mg + organ.structural_gain_dm_mg);
    near(organ.allocation_ch2o_mg, in.cost_mg_ch2o_per_mg_structural_dm * organ.structural_gain_dm_mg);
    allocated += organ.allocation_ch2o_mg;
  }
  near(allocated, d.total_allocation_ch2o_mg);
}
} // namespace

TEST_CASE("W4 profile two-day coupling conserves substrate and deactivates the leaf", "[w4-profile]") {
  const auto scenario = parse_scenario(fixture());
  const auto initial = initialize(scenario);
  REQUIRE(initial.source_leaves.size() == 1);
  CHECK(initial.day == 0);
  CHECK(initial.cumulative_gross_ch2o_mg == 0);
  CHECK(initial.cumulative_maintenance_paid_ch2o_mg == 0);
  CHECK(initial.cumulative_maintenance_unpaid_ch2o_mg == 0);
  CHECK(initial.cumulative_allocation_ch2o_mg == 0);
  CHECK(initial.source_leaves.at(0).active);

  const auto first = advance_day(scenario.config, initial, scenario.days.at(0));
  const auto second = advance_day(scenario.config, first.closing_state, scenario.days.at(1));
  check_day_balance(initial, first);
  check_day_balance(first.closing_state, second);
  const auto expected = fixture("coupled-two-day-expected.json");
  const auto run = run_to(scenario, 2);
  const auto bundle = make_bundle(scenario, run);
  REQUIRE(bundle.at("snapshots").size() == 3);
  REQUIRE(bundle.at("days").size() == 2);
  CHECK(bundle.at("closing_state") == bundle.at("snapshots").at(2));
  for (std::size_t i = 0; i < 2; ++i) {
    for (const auto& [key, value] : expected.at("days").at(i).items()) {
      CAPTURE(i, key);
      near(bundle.at("days").at(i).at(key), value);
    }
  }
  const auto& lit = first.diagnostics.intervals.at(0).patches.at(0);
  CHECK(lit.leaf_id == 19);
  CHECK(lit.patch_id == 1);
  CHECK(lit.active_area_m2 == .01);
  near(lit.leaf.potential_umol_co2_m2_s, 1);
  near(lit.leaf.adjusted_umol_co2_m2_s, 1);
  near(lit.leaf.assimilated_co2_umol, 36);
  near(lit.leaf.assimilated_co2_mg, 1.58436);
  near(lit.leaf.gross_ch2o_mg, one_patch_gross);
  CHECK(first.closing_state.reserve_ch2o_mg == 0);
  CHECK(first.diagnostics.reserve_exhaustion_roundoff_ch2o_mg == 0x1p-52);
  CHECK(second.diagnostics.reserve_exhaustion_roundoff_ch2o_mg == 0);
  CHECK(second.diagnostics.intervals.empty());
  CHECK(second.diagnostics.deactivate_leaf_ids == std::vector<std::uint32_t>{19});
  CHECK(second.diagnostics.gross_ch2o_mg == 0);
  CHECK(second.diagnostics.total_allocation_ch2o_mg == 0);
  CHECK(second.closing_state.reserve_ch2o_mg == 0);
  const auto& leaf = second.closing_state.source_leaves.at(0);
  CHECK_FALSE(leaf.active);
  CHECK(leaf.id == 19);
  CHECK(leaf.patches.at(0).patch_id == 1);
  CHECK(leaf.patches.at(0).active_area_m2 == .01);
  const auto& final = second.closing_state;
  near(final.internodes.at(0).age_degree_days, 4);
  near(final.internodes.at(0).structural_dm_mg, 3);
  near(final.cumulative_gross_ch2o_mg, one_patch_gross);
  near(final.cumulative_maintenance_paid_ch2o_mg, .08053352);
  near(final.cumulative_maintenance_unpaid_ch2o_mg, 1);
  near(final.cumulative_allocation_ch2o_mg, 3);
  near(initial.reserve_ch2o_mg + final.cumulative_gross_ch2o_mg,
       final.reserve_ch2o_mg + final.cumulative_maintenance_paid_ch2o_mg +
           final.cumulative_allocation_ch2o_mg);
  near(final.internodes.at(0).structural_dm_mg - initial.internodes.at(0).structural_dm_mg,
       first.diagnostics.organs.at(0).structural_gain_dm_mg +
           second.diagnostics.organs.at(0).structural_gain_dm_mg);
}

TEST_CASE("W4 profile evaluates heterogeneous patches and intervals before summing source", "[w4-profile]") {
  const auto doc = fixture("heterogeneous-patches.json");
  const auto scenario = parse_scenario(doc);
  const auto initial = initialize(scenario);
  const auto day = advance_day(scenario.config, initial, scenario.days.at(0));
  check_day_balance(initial, day);
  const auto& d = day.diagnostics;
  near(d.remaining_photosynthesis_fraction, .5);
  REQUIRE(d.intervals.size() == 2);
  CHECK(d.intervals.at(0).start_hour == 2);
  CHECK(d.intervals.at(0).end_hour == 3);
  CHECK(d.intervals.at(1).start_hour == 5);
  CHECK(d.intervals.at(1).end_hour == 7);
  CHECK(initial.source_leaves.at(0).id == 10);
  CHECK(initial.source_leaves.at(1).id == 20);
  CHECK(initial.source_leaves.at(0).patches.at(0).patch_id == 1);
  CHECK(initial.source_leaves.at(0).patches.at(1).patch_id == 9);
  for (const auto& interval : d.intervals) {
    REQUIRE(interval.patches.size() == 3);
    CHECK(interval.patches.at(0).leaf_id == 10);
    CHECK(interval.patches.at(0).patch_id == 1);
    CHECK(interval.patches.at(1).leaf_id == 10);
    CHECK(interval.patches.at(1).patch_id == 9);
    CHECK(interval.patches.at(2).leaf_id == 20);
    CHECK(interval.patches.at(2).patch_id == 4);
  }
  // At unit convexity and saturation, each lit patch saturates to 1 before the opening q halves its rate.
  // One 0.01 m² patch-hour plus two hours over 0.03 m² gives 0.07 cumulative m² h.
  near(d.gross_ch2o_mg, 3.78186732);
  near(d.net_input_ch2o_mg, .5);
  near(d.total_demand_ch2o_mg, 12);
  REQUIRE(d.organs.size() == 2);
  CHECK(d.organs.at(0).id == 5);
  CHECK(d.organs.at(1).id == 91);
  for (const auto& organ : d.organs) {
    near(organ.demand_ch2o_mg, 6);
    near(organ.allocation_ch2o_mg, 5.25);
  }
  near(d.organs.at(0).structural_gain_dm_mg, 5.25);
  near(d.organs.at(1).structural_gain_dm_mg, 2.625);

  auto split = doc;
  auto& intervals = split.at("days").at(0).at("intervals");
  auto last = intervals.at(1);
  intervals.at(1).at("end_hour") = 6;
  last.at("start_hour") = 6;
  intervals.push_back(last);
  near(step_once(split).diagnostics.gross_ch2o_mg, d.gross_ch2o_mg);

  auto deactivated = doc;
  deactivated.at("days").at(0).at("deactivate_leaf_ids") = {20, 10};
  deactivated.at("days").at(0).at("intervals") = Json::array();
  const auto removed = step_once(deactivated);
  CHECK(removed.diagnostics.deactivate_leaf_ids == (std::vector<std::uint32_t>{10, 20}));
  near(removed.diagnostics.deactivated_area_m2, .04);
  CHECK_FALSE(removed.closing_state.source_leaves.at(0).active);
  CHECK_FALSE(removed.closing_state.source_leaves.at(1).active);
}

TEST_CASE("W4 profile feedback uses opening reserve even across extreme capacities", "[w4-profile]") {
  auto dark = one_day_dark(0);
  dark.at("initial").at("internodes") = Json::array();
  for (const auto& [reserve, fraction] :
       std::array{std::pair{0.0, 1.0}, std::pair{7.0, 1.0}, std::pair{10.0, .5}, std::pair{13.0, 0.0},
                  std::pair{20.0, 0.0}}) {
    CAPTURE(reserve);
    dark.at("initial").at("reserve_ch2o_mg") = reserve;
    const auto result = step_once(dark);
    near(result.diagnostics.remaining_photosynthesis_fraction, fraction);
    CHECK(result.closing_state.reserve_ch2o_mg == reserve);
    CHECK(result.diagnostics.reserve_exhaustion_roundoff_ch2o_mg == 0);
  }
  for (double capacity : {smallest, max_double}) {
    dark.at("config").at("capacity_ch2o_mg") = capacity;
    dark.at("initial").at("reserve_ch2o_mg") = capacity;
    const auto result = step_once(dark);
    CHECK(std::abs(result.diagnostics.remaining_photosynthesis_fraction - .5) <= 1e-14);
    CHECK(result.closing_state.reserve_ch2o_mg == capacity);
  }
  dark.at("config").at("capacity_ch2o_mg") = smallest;
  dark.at("initial").at("reserve_ch2o_mg") = max_double;
  CHECK(step_once(dark).diagnostics.remaining_photosynthesis_fraction == 0);

  // The actual binary64 value stored by 3.9 is below the exact 13/10 threshold for C=3.
  // The resulting positive q is small, but a large prescribed patch makes the gross amount normal.
  auto upper = fixture();
  upper.at("initial").at("internodes") = Json::array();
  upper.at("config").at("capacity_ch2o_mg") = 3;
  upper.at("config").at("saturation_umol_co2_m2_s") = 1;
  upper.at("initial").at("reserve_ch2o_mg") = 3.9;
  upper.at("initial").at("source_leaves").at(0).at("patches").at(0).at("active_area_m2") = 1e16;
  upper.at("days").at(0).at("maintenance_requested_ch2o_mg") = 0;
  constexpr double positive_q = 1.0 / 20266198323167232.0;
  const auto endpoint = step_once(upper);
  near(endpoint.diagnostics.remaining_photosynthesis_fraction / positive_q, 1);
  near(endpoint.diagnostics.gross_ch2o_mg, 108.053352 * 1e16 * positive_q);

  // Stored 2.1 plus one ulp is above 7/10 C. One ulp below stored 2.1 is below that threshold.
  auto lower = one_day_dark(std::nextafter(2.1, max_double));
  lower.at("config").at("capacity_ch2o_mg") = 3;
  lower.at("initial").at("internodes") = Json::array();
  CHECK(step_once(lower).diagnostics.remaining_photosynthesis_fraction == 0x1.ffffffffffffdp-1);
  lower.at("initial").at("reserve_ch2o_mg") = std::nextafter(2.1, 0.0);
  CHECK(step_once(lower).diagnostics.remaining_photosynthesis_fraction == 1);

  auto sunny = fixture();
  sunny.at("config").at("capacity_ch2o_mg") = .5;
  sunny.at("initial").at("reserve_ch2o_mg") = 0;
  sunny.at("initial").at("internodes") = Json::array();
  sunny.at("days").at(0).at("maintenance_requested_ch2o_mg") = 0;
  sunny.at("days").at(1) = sunny.at("days").at(0);
  sunny.at("days").at(1).at("day") = 2;
  const auto run = run_to(parse_scenario(sunny), 2);
  CHECK(run.days.at(0).remaining_photosynthesis_fraction == 1);
  near(run.snapshots.at(1).reserve_ch2o_mg, one_patch_gross);
  CHECK(run.days.at(1).remaining_photosynthesis_fraction == 0);
  CHECK(run.days.at(1).gross_ch2o_mg == 0);
  CHECK(run.snapshots.at(2).reserve_ch2o_mg == run.snapshots.at(1).reserve_ch2o_mg);
}

TEST_CASE("W4 profile dark maintenance leaves reserve available to bounded stem growth", "[w4-profile]") {
  auto dark = one_day_dark(3);
  dark.at("days").at(0).at("maintenance_requested_ch2o_mg") = 5;
  const auto with_stem = step_once(dark);
  CHECK(with_stem.diagnostics.gross_ch2o_mg == 0);
  CHECK(with_stem.diagnostics.maintenance_paid_ch2o_mg == 0);
  CHECK(with_stem.diagnostics.maintenance_unpaid_ch2o_mg == 5);
  near(with_stem.diagnostics.total_demand_ch2o_mg, 6);
  near(with_stem.diagnostics.organs.at(0).structural_dm_mg, 3);
  CHECK(with_stem.closing_state.reserve_ch2o_mg == 0);

  dark.at("initial").at("internodes").at(0).at("structural_dm_mg") = 7;
  const auto seedling = step_once(dark);
  near(seedling.diagnostics.organs.at(0).potential_increment_dm_mg, 6);
  near(seedling.diagnostics.organs.at(0).eligible_growth_dm_mg, 1);
  near(seedling.diagnostics.organs.at(0).structural_dm_mg, 8);
  near(seedling.closing_state.reserve_ch2o_mg, 2);

  dark.at("initial").at("internodes") = Json::array();
  const auto no_stem = step_once(dark);
  CHECK(no_stem.diagnostics.total_demand_ch2o_mg == 0);
  CHECK(no_stem.closing_state.reserve_ch2o_mg == 3);
  dark.at("initial").at("reserve_ch2o_mg") = 0;
  dark.at("days").at(0).at("maintenance_requested_ch2o_mg") = 0;
  const auto zero = step_once(dark);
  CHECK(zero.closing_state.reserve_ch2o_mg == 0);
  CHECK(zero.closing_state.cumulative_gross_ch2o_mg == 0);
  CHECK(zero.closing_state.cumulative_allocation_ch2o_mg == 0);

  // Compare identical forcing with the requested maintenance set to that day's gross result.
  auto sunny = fixture();
  sunny.at("initial").at("internodes") = Json::array();
  const double gross = step_once(sunny).diagnostics.gross_ch2o_mg;
  sunny.at("days").at(0).at("maintenance_requested_ch2o_mg") = gross;
  const auto matched = step_once(sunny);
  CHECK(matched.diagnostics.maintenance_paid_ch2o_mg == gross);
  CHECK(matched.diagnostics.maintenance_unpaid_ch2o_mg == 0);
  CHECK(matched.diagnostics.net_input_ch2o_mg == 0);
  CHECK(matched.closing_state.reserve_ch2o_mg == 2);
}

TEST_CASE("W4 profile preserves real reserve and reconciles only scale-sized deficit roundoff",
          "[w4-profile]") {
  auto equal = fixture();
  equal.at("initial").at("internodes").at(0).at("maximum_structural_dm_mg") = 4;
  const auto tie = step_once(equal);
  CHECK(tie.diagnostics.total_demand_ch2o_mg == 3);
  CHECK(tie.diagnostics.total_allocation_ch2o_mg == 3);
  CHECK(tie.closing_state.reserve_ch2o_mg == 0x1p-52);
  CHECK(tie.diagnostics.reserve_exhaustion_roundoff_ch2o_mg == 0);

  auto dark = one_day_dark(std::nextafter(3.0, max_double));
  dark.at("initial").at("internodes").at(0).at("maximum_structural_dm_mg") = 4;
  const auto surplus = step_once(dark);
  CHECK(surplus.closing_state.reserve_ch2o_mg == 0x1p-51);
  CHECK(surplus.diagnostics.reserve_exhaustion_roundoff_ch2o_mg == 0);

  dark = one_day_dark(5 * smallest);
  auto extra = dark.at("initial").at("internodes").at(0);
  extra.at("id") = 13;
  extra.at("rank") = 2;
  dark.at("initial").at("internodes").push_back(extra);
  const auto subnormal = step_once(dark);
  // Each ideal allocation is 2.5 minimum units and rounds to 2. The remainder is a fifth of V.
  CHECK(subnormal.diagnostics.total_allocation_ch2o_mg == 4 * smallest);
  CHECK(subnormal.closing_state.reserve_ch2o_mg == smallest);
  CHECK(subnormal.diagnostics.reserve_exhaustion_roundoff_ch2o_mg == 0);
  dark.at("initial").at("reserve_ch2o_mg") = smallest;
  CHECK_THROWS_AS(step_once(dark), std::overflow_error);
  dark.at("initial").at("reserve_ch2o_mg") = 0;
  const auto empty_stock = step_once(dark);
  near(empty_stock.diagnostics.total_demand_ch2o_mg, 12);
  CHECK(empty_stock.diagnostics.total_allocation_ch2o_mg == 0);
  CHECK(empty_stock.diagnostics.reserve_exhaustion_roundoff_ch2o_mg == 0);
  CHECK(empty_stock.closing_state.reserve_ch2o_mg == 0);

  const auto scenario = parse_scenario(fixture());
  auto opening = run_to(scenario, 1).snapshots.at(1);
  opening.reserve_ch2o_mg = epsilon;
  CHECK_THROWS_AS(advance_day(scenario.config, opening, scenario.days.at(1)), std::overflow_error);
}

TEST_CASE("W4 profile holds cold clocks, reports realized dimensions and continues past growth end",
          "[w4-profile]") {
  auto doc = one_day_dark(1);
  auto& stem = doc.at("initial").at("internodes").at(0);
  stem.at("age_degree_days") = 1.5;
  doc.at("days").at(0).at("mean_temperature_c") = 8.7;
  const auto crossing = step_once(doc);
  near(crossing.diagnostics.organs.at(0).age_degree_days, 4.5);
  near(crossing.diagnostics.total_demand_ch2o_mg, .5);
  near(crossing.diagnostics.organs.at(0).structural_dm_mg, .5);
  near(crossing.closing_state.reserve_ch2o_mg, .5);
  CHECK(crossing.diagnostics.reserve_exhaustion_roundoff_ch2o_mg == 0);

  doc = one_day_dark(1);
  auto& organs = doc.at("initial").at("internodes");
  organs.at(0).at("rank") = 5;
  organs.at(0).at("age_degree_days") = .5;
  organs.at(0).at("structural_dm_mg") = 100;
  organs.at(0).at("maximum_structural_dm_mg") = 120;
  auto other = organs.at(0);
  other.at("rank") = 6;
  other.at("id") = 13;
  organs.push_back(other);
  doc.at("days").at(0).at("mean_temperature_c") = 5.7;
  const auto cold = step_once(doc);
  CHECK(cold.diagnostics.total_demand_ch2o_mg == 0);
  CHECK(cold.closing_state.reserve_ch2o_mg == 1);
  for (const auto& result : cold.diagnostics.organs) {
    CHECK(result.age_degree_days == .5);
    CHECK(result.structural_dm_mg == 100);
    near(result.diameter_m, .008048996501072169);
  }
  near(cold.diagnostics.organs.at(0).length_m, .015311155222438222);
  near(cold.diagnostics.organs.at(1).length_m, .033798943695855656);
}

TEST_CASE("W4 profile rejects malformed scenario records and unsupported operations", "[w4-profile]") {
  const auto base = fixture();
  const auto reject = [&base](const char* path, const Json& value) {
    CAPTURE(path, value);
    auto modified = base;
    modified[Json::json_pointer(path)] = value;
    CHECK_THROWS_AS(([&] { (void)run_to(parse_scenario(modified), 2); }()), std::invalid_argument);
  };
  reject("/model_profile/version", 2);
  reject("/config/capacity_ch2o_mg", 0);
  reject("/config/capacity_ch2o_mg", -1);
  reject("/config/saturation_umol_co2_m2_s", std::numeric_limits<double>::infinity());
  reject("/initial/source_leaves/0/id", 0);
  reject("/initial/source_leaves/0/id", 19.0);
  reject("/initial/source_leaves/0/id", std::uint64_t{4294967296});
  reject("/initial/internodes/0/id", 19);
  reject("/initial/internodes/0/rank", 0);
  reject("/initial/internodes/0/rank", 1.25);
  reject("/initial/source_leaves/0/patches/0/active_area_m2", 0);
  reject("/initial/source_leaves/0/patches/0/patch_id", -1);
  reject("/initial/source_leaves/0/patches/0/patch_id", 1.5);
  reject("/days/0/intervals/0/patches/0/leaf_id", 404);
  reject("/days/0/intervals/0/patches/0/patch_id", 88);
  reject("/days/0/intervals/0/patches", Json::array());
  reject("/days/0/intervals/0/end_hour", 0);
  reject("/days/0/intervals/0/end_hour", 24.01);
  reject("/days/0/intervals/1", base.at("days").at(0).at("intervals").at(0));
  reject("/days/0/intervals/0/patches/1", base.at("days").at(0).at("intervals").at(0).at("patches").at(0));
  reject("/initial/source_leaves/0/patches/1",
         base.at("initial").at("source_leaves").at(0).at("patches").at(0));
  auto other = base.at("initial").at("internodes").at(0);
  other.at("id") = 13;
  reject("/initial/internodes/1", other);
  reject("/days/1/day", 4);
  reject("/days/1/deactivate_leaf_ids", Json::array({19, 19}));
  reject("/days/1/intervals", base.at("days").at(0).at("intervals"));
  reject("/days/1/harvest", true);
  reject("/initial/source_leaves/0/active", false);
  reject("/provenance", Json::object());
  reject("/provenance/~1invalid-pointer", base.at("provenance").at("/config"));
  reject("/provenance/~1config/confidence", "?");
}

TEST_CASE("W4 profile failed advance preserves the committed state and detects lost material",
          "[w4-profile]") {
  auto scenario = parse_scenario(fixture());
  auto prefix = run_to(scenario, 2);
  auto& opening = prefix.snapshots.back();
  const auto before = make_bundle(scenario, prefix).dump();
  auto duplicate = scenario.days.at(1);
  duplicate.day = 3;
  CHECK_THROWS_AS(advance_day(scenario.config, opening, duplicate), std::invalid_argument);
  CHECK(make_bundle(scenario, prefix).dump() == before);

  auto dark = one_day_dark(0);
  dark.at("initial").at("internodes") = Json::array();
  auto second = dark.at("days").at(0);
  second.at("day") = 2;
  dark.at("days").at(0).at("maintenance_requested_ch2o_mg") = max_double * .75;
  dark.at("days").push_back(second);
  scenario = parse_scenario(dark);
  prefix = run_to(scenario, 1);
  const auto committed = make_bundle(scenario, prefix).dump();
  auto forcing = scenario.days.at(1);
  forcing.maintenance_requested_ch2o_mg = max_double * .75;
  CHECK_THROWS_AS(advance_day(scenario.config, prefix.snapshots.back(), forcing), std::overflow_error);
  forcing.maintenance_requested_ch2o_mg = 1;
  CHECK_THROWS_AS(advance_day(scenario.config, prefix.snapshots.back(), forcing), std::overflow_error);
  CHECK(make_bundle(scenario, prefix).dump() == committed);

  auto huge = fixture();
  huge.at("config").at("capacity_ch2o_mg") = 1e300;
  huge.at("initial").at("reserve_ch2o_mg") = 1e300;
  huge.at("initial").at("internodes") = Json::array();
  huge.at("days").at(0).at("maintenance_requested_ch2o_mg") = 0;
  CHECK_THROWS_AS(step_once(huge), std::overflow_error);
}

TEST_CASE("W4 profile replays verified prefixes and rejects tampered state or diagnostics", "[w4-profile]") {
  const auto scenario = parse_scenario(fixture());
  const auto full = make_bundle(scenario, run_to(scenario, 2));
  CHECK(full.at("format") == "cropsim-w4-run-1");
  CHECK(full.at("committed_day") == 2);
  CHECK(full.at("scenario").at("provenance") == fixture().at("provenance"));
  CHECK(full.contains("implementation"));
  CHECK(make_bundle(scenario, run_to(scenario, 2)).dump() == full.dump());
  for (unsigned split : {0U, 1U, 2U}) {
    CAPTURE(split);
    const auto prefix = make_bundle(scenario, run_to(scenario, split));
    REQUIRE(prefix.at("snapshots").size() == split + 1U);
    REQUIRE(prefix.at("days").size() == split);
    const auto resumed = resume_to(Json::parse(prefix.dump()), 2);
    CHECK(make_bundle(scenario, resumed).dump() == full.dump());
  }
  CHECK_THROWS_AS(run_to(scenario, 3), std::invalid_argument);
  CHECK_THROWS_AS(resume_to(full, 1), std::invalid_argument);
  CHECK_THROWS_AS(resume_to(full, 3), std::invalid_argument);
  auto without_build_identity = full;
  without_build_identity.at("implementation").at("build") = Json::object();
  CHECK_THROWS_AS(resume_to(without_build_identity, 2), std::invalid_argument);
  for (const auto& [path, value] : std::array{
           std::pair{"/closing_state/reserve_ch2o_mg", Json(1)},
           std::pair{"/snapshots/2/source_leaves/0/active", Json(true)},
           std::pair{"/snapshots/1/internodes/0/age_degree_days", Json(3)},
           std::pair{"/snapshots/0/internodes/0/id", Json(13)},
           std::pair{"/days/0/maintenance_paid_ch2o_mg", Json(0)},
           std::pair{"/days/0/reserve_exhaustion_roundoff_ch2o_mg", Json(0)},
           std::pair{"/closing_state/cumulative_allocation_ch2o_mg", Json(7)},
       }) {
    CAPTURE(path);
    auto tampered = full;
    tampered[Json::json_pointer(path)] = value;
    CHECK_THROWS_AS(resume_to(tampered, 2), std::invalid_argument);
  }
}
