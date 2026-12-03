#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <span>
#include <stdexcept>
#include <tuple>

#include <catch2/catch_test_macros.hpp>

#include "cropsim/research/a2_008_internode.hpp"

namespace {
using namespace cropsim::research::a2_008_internode_experiment_v1;

constexpr auto max_id = std::numeric_limits<uint32_t>::max();
constexpr auto max_double = std::numeric_limits<double>::max();
constexpr auto infinity = std::numeric_limits<double>::infinity();
constexpr auto quiet_nan = std::numeric_limits<double>::quiet_NaN();
constexpr OrganInput quadratic{0, 5, 0, 0, 8, 0, 2, 1};

void near(double actual, double expected) {
  CAPTURE(actual, expected);
  CHECK(std::abs(actual - expected) <= 1e-10 + 1e-10 * std::abs(expected));
}

auto fields(const OrganResult& organ) {
  return std::tie(organ.id, organ.rank, organ.age_degree_days, organ.opening_potential_dm_mg,
                  organ.closing_potential_dm_mg, organ.potential_increment_dm_mg, organ.eligible_growth_dm_mg,
                  organ.demand_ch2o_mg, organ.allocation_ch2o_mg, organ.structural_gain_dm_mg,
                  organ.structural_dm_mg, organ.length_m, organ.diameter_m);
}

void check_identical(const DayResult& left, const DayResult& right) {
  CHECK(left.total_demand_ch2o_mg == right.total_demand_ch2o_mg);
  CHECK(left.total_allocation_ch2o_mg == right.total_allocation_ch2o_mg);
  CHECK(left.closing_reserve_ch2o_mg == right.closing_reserve_ch2o_mg);
  REQUIRE(left.organs.size() == right.organs.size());
  for (size_t i = 0; i < left.organs.size(); ++i) {
    CAPTURE(i);
    CHECK(fields(left.organs.at(i)) == fields(right.organs.at(i)));
  }
}

void check_balances(std::span<const OrganInput> opening, double available, const DayResult& day) {
  REQUIRE(day.organs.size() == opening.size());
  double allocated = 0;
  double demand = 0;
  for (size_t i = 0; i < opening.size(); ++i) {
    CAPTURE(i);
    const auto& in = opening[i];
    const auto& out = day.organs.at(i);
    CHECK(out.id == in.id);
    CHECK(out.rank == in.rank);
    CHECK(out.age_degree_days >= in.age_degree_days);
    CHECK(out.structural_dm_mg >= in.structural_dm_mg);
    CHECK(out.structural_dm_mg <= in.maximum_structural_dm_mg);
    CHECK(out.structural_gain_dm_mg >= 0);
    CHECK(out.allocation_ch2o_mg >= 0);
    CHECK(out.allocation_ch2o_mg <= out.demand_ch2o_mg);
    near(out.structural_gain_dm_mg, out.structural_dm_mg - in.structural_dm_mg);
    near(out.allocation_ch2o_mg,
         in.cost_mg_ch2o_per_mg_structural_dm * (out.structural_dm_mg - in.structural_dm_mg));
    allocated += out.allocation_ch2o_mg;
    demand += out.demand_ch2o_mg;
  }
  CHECK(day.closing_reserve_ch2o_mg >= 0);
  near(day.total_demand_ch2o_mg, demand);
  near(day.total_allocation_ch2o_mg, allocated);
  near(day.closing_reserve_ch2o_mg + allocated, available);
}

void carry_structural_state(OrganInput& input, const OrganResult& closing) {
  input.age_degree_days = closing.age_degree_days;
  input.structural_dm_mg = closing.structural_dm_mg;
}
} // namespace

TEST_CASE("A2-008 quadratic controls allocate two days and retain the deficit after maturity",
          "[a2-008-internode]") {
  // For tm=0 the published curve simplifies to Wmax*(2u-u*u). At u=1/2 it is 3Wmax/4.
  // Reverse numeric ID order and repeat the rank to verify that neither imposes a sort or uniqueness rule.
  std::array opening{quadratic, OrganInput{0, 5, 0, 0, 4, 0, 2, 2}};
  opening[0].id = max_id;
  const auto day1 = advance_day(6.7, 3, 3, opening);
  check_balances(opening, 6, day1);
  check_identical(day1, advance_day(6.7, 3, 3, opening));
  CHECK(opening[0].age_degree_days == 0);
  CHECK(opening[0].structural_dm_mg == 0);
  CHECK(opening[1].age_degree_days == 0);
  CHECK(opening[1].structural_dm_mg == 0);
  const std::array day1_potential{6.0, 3.0};
  const std::array day1_structure{3.0, 1.5};
  for (size_t i = 0; i < opening.size(); ++i) {
    CAPTURE(i);
    const auto& out = day1.organs.at(i);
    near(out.age_degree_days, 1);
    CHECK(out.opening_potential_dm_mg == 0);
    near(out.closing_potential_dm_mg, day1_potential.at(i));
    near(out.potential_increment_dm_mg, day1_potential.at(i));
    near(out.eligible_growth_dm_mg, day1_potential.at(i));
    near(out.demand_ch2o_mg, 6);
    near(out.allocation_ch2o_mg, 3);
    near(out.structural_dm_mg, day1_structure.at(i));
    carry_structural_state(opening.at(i), out);
  }
  near(day1.total_demand_ch2o_mg, 12);
  near(day1.total_allocation_ch2o_mg, 6);
  near(day1.closing_reserve_ch2o_mg, 0);

  const auto day2 = advance_day(8.7, day1.closing_reserve_ch2o_mg, 9, opening);
  check_balances(opening, 9, day2);
  const std::array day2_increment{2.0, 1.0};
  const std::array day2_structure{5.0, 2.5};
  for (size_t i = 0; i < opening.size(); ++i) {
    CAPTURE(i);
    const auto& out = day2.organs.at(i);
    near(out.age_degree_days, 4);
    near(out.opening_potential_dm_mg, day1_potential.at(i));
    CHECK(out.closing_potential_dm_mg == opening.at(i).maximum_structural_dm_mg);
    near(out.potential_increment_dm_mg, day2_increment.at(i));
    near(out.eligible_growth_dm_mg, day2_increment.at(i));
    near(out.demand_ch2o_mg, 2);
    near(out.allocation_ch2o_mg, 2);
    near(out.structural_dm_mg, day2_structure.at(i));
    carry_structural_state(opening.at(i), out);
  }
  near(day2.total_demand_ch2o_mg, 4);
  near(day2.total_allocation_ch2o_mg, 4);
  near(day2.closing_reserve_ch2o_mg, 5);

  const auto day3 = advance_day(6.7, day2.closing_reserve_ch2o_mg, 0, opening);
  check_balances(opening, 5, day3);
  CHECK(day3.total_demand_ch2o_mg == 0);
  CHECK(day3.total_allocation_ch2o_mg == 0);
  near(day3.closing_reserve_ch2o_mg, 5);
  for (size_t i = 0; i < opening.size(); ++i) {
    const auto& out = day3.organs.at(i);
    near(out.age_degree_days, 5);
    CHECK(out.opening_potential_dm_mg == opening.at(i).maximum_structural_dm_mg);
    CHECK(out.potential_increment_dm_mg == 0);
    CHECK(out.structural_dm_mg == opening.at(i).structural_dm_mg);
  }
}

TEST_CASE("A2-008 reference day matches the independent Decimal curve fixture", "[a2-008-internode]") {
  const std::array opening{OrganInput{8, 6, 228, 60, 203, 228, 513, 1.45}};
  const auto day = advance_day(17.7, 0, 20, opening);
  check_balances(opening, 20, day);
  const auto& internode = day.organs.at(0);
  near(internode.age_degree_days, 240);
  // From research/wave4/potential_reference.json, independently evaluated at 60 decimal digits.
  near(internode.opening_potential_dm_mg, 94.31863370765777);
  near(internode.closing_potential_dm_mg, 101.2638312770710);
  near(internode.potential_increment_dm_mg, 6.945197569413265);
  near(internode.eligible_growth_dm_mg, 6.945197569413265);
  near(internode.demand_ch2o_mg, 10.070536475649234);
  near(internode.allocation_ch2o_mg, 10.070536475649234);
  near(internode.structural_dm_mg, 66.945197569413265);
  near(day.closing_reserve_ch2o_mg, 9.929463524350766);
}

TEST_CASE("A2-008 handles cold, zero supply, reserve-only growth and seedling headroom",
          "[a2-008-internode]") {
  std::array opening{quadratic};
  opening[0].age_degree_days = 0.5;
  opening[0].structural_dm_mg = 2;
  for (double temperature : {-18.0, 5.7}) {
    CAPTURE(temperature);
    const auto cold = advance_day(temperature, 2, 3, opening);
    check_balances(opening, 5, cold);
    CHECK(cold.organs.at(0).age_degree_days == 0.5);
    CHECK(cold.organs.at(0).structural_dm_mg == 2);
    CHECK(cold.organs.at(0).potential_increment_dm_mg == 0);
    CHECK(cold.total_demand_ch2o_mg == 0);
    CHECK(cold.total_allocation_ch2o_mg == 0);
    near(cold.closing_reserve_ch2o_mg, 5);
  }

  opening[0] = quadratic;
  const auto starved = advance_day(6.7, 0, 0, opening);
  check_balances(opening, 0, starved);
  near(starved.total_demand_ch2o_mg, 6);
  CHECK(starved.total_allocation_ch2o_mg == 0);
  CHECK(starved.organs.at(0).structural_dm_mg == 0);

  const auto reserve_only = advance_day(6.7, 2, 0, opening);
  check_balances(opening, 2, reserve_only);
  near(reserve_only.organs.at(0).structural_dm_mg, 2);
  near(reserve_only.closing_reserve_ch2o_mg, 0);

  opening[0].structural_dm_mg = 7;
  const auto capped = advance_day(6.7, 0, 3, opening);
  check_balances(opening, 3, capped);
  near(capped.organs.at(0).potential_increment_dm_mg, 6);
  near(capped.organs.at(0).eligible_growth_dm_mg, 1);
  near(capped.organs.at(0).structural_dm_mg, 8);
  near(capped.closing_reserve_ch2o_mg, 2);

  const auto empty = advance_day(20, 2, 3, {});
  check_balances({}, 5, empty);
  CHECK(empty.organs.empty());
  CHECK(empty.total_demand_ch2o_mg == 0);
  CHECK(empty.total_allocation_ch2o_mg == 0);
  near(empty.closing_reserve_ch2o_mg, 5);
}

TEST_CASE("A2-008 potential increments telescope while realized growth depends on supply timing",
          "[a2-008-internode]") {
  const std::array fresh{quadratic};
  auto two_steps = [&fresh](double first_supply) {
    auto state = fresh;
    const auto first = advance_day(6.7, 0, first_supply, state);
    check_balances(state, first_supply, first);
    carry_structural_state(state[0], first.organs.at(0));
    const auto second = advance_day(6.7, first.closing_reserve_ch2o_mg, 6 - first_supply, state);
    check_balances(state, first.closing_reserve_ch2o_mg + (6 - first_supply), second);
    return std::tuple{first.organs.at(0).potential_increment_dm_mg +
                          second.organs.at(0).potential_increment_dm_mg,
                      second.organs.at(0).structural_dm_mg, second.closing_reserve_ch2o_mg};
  };
  const auto whole = advance_day(7.7, 0, 6, fresh);
  const auto [early_potential, early_structure, early_reserve] = two_steps(6);
  const auto [late_potential, late_structure, late_reserve] = two_steps(0);
  near(whole.organs.at(0).potential_increment_dm_mg, 8);
  near(early_potential, whole.organs.at(0).potential_increment_dm_mg);
  near(late_potential, whole.organs.at(0).potential_increment_dm_mg);
  near(early_structure, 6);
  near(late_structure, 2);
  near(early_reserve, 0);
  near(late_reserve, 4);
}

TEST_CASE("A2-008 geometry follows realized structure and the rank-five split", "[a2-008-internode]") {
  const std::array opening{
      OrganInput{1, 5, 0, 100, 203, 228, 513, 1.45}, OrganInput{2, 6, 0, 100, 203, 228, 513, 1.45},
      OrganInput{3, 5, 0, 1, 203, 228, 513, 1.45}, OrganInput{4, 6, 0, 1, 203, 228, 513, 1.45}, quadratic};
  const auto still = advance_day(5.7, 0, 0, opening);
  REQUIRE(still.organs.size() == opening.size());
  near(still.organs.at(0).length_m, 0.015311155222438222);
  near(still.organs.at(1).length_m, 0.033798943695855656);
  near(still.organs.at(0).diameter_m, 0.008048996501072169);
  near(still.organs.at(1).diameter_m, 0.008048996501072169);
  near(still.organs.at(2).length_m, 0.00507);
  near(still.organs.at(3).length_m, 0.01285);
  near(still.organs.at(2).diameter_m, 0.00485);
  near(still.organs.at(3).diameter_m, 0.00485);
  CHECK(still.organs.at(4).length_m == 0);
  CHECK(still.organs.at(4).diameter_m == 0);

  const std::array fresh{quadratic};
  const auto limited = advance_day(6.7, 0, 1, fresh).organs.at(0);
  const auto abundant = advance_day(6.7, 0, 9, fresh).organs.at(0);
  CHECK(limited.age_degree_days == abundant.age_degree_days);
  CHECK(limited.closing_potential_dm_mg == abundant.closing_potential_dm_mg);
  near(limited.structural_dm_mg, 1);
  near(limited.length_m, 0.00507);
  near(limited.diameter_m, 0.00485);
  near(abundant.structural_dm_mg, 6);
  CHECK(abundant.length_m > limited.length_m);
  CHECK(abundant.diameter_m > limited.diameter_m);
}

TEST_CASE("A2-008 preserves per-organ cost and both balances over repeated days", "[a2-008-internode]") {
  std::array state{OrganInput{4, 3, 0, 0, 40, 0, 10, 1}, OrganInput{9, 8, 0, 0, 20, 0, 10, 3}};
  double reserve = 0;
  const std::array supply{9.5, 0.0, 2.25, 30.0, 0.0, 8.0, 0.0, 28.0};
  const std::array temperature{10.7, 5.7, 6.7, 6.7, 5.0, 6.7, 6.7, 9.7};
  for (size_t i = 0; i < supply.size(); ++i) {
    CAPTURE(i);
    const auto day = advance_day(temperature.at(i), reserve, supply.at(i), state);
    check_balances(state, reserve + supply.at(i), day);
    check_identical(day, advance_day(temperature.at(i), reserve, supply.at(i), state));
    if (i == 0) {
      // Initial demands are 30 and 45 mg. The 2:3 split of 9.5 mg is 3.8 and 5.7 mg.
      near(day.organs.at(0).demand_ch2o_mg, 30);
      near(day.organs.at(1).demand_ch2o_mg, 45);
      near(day.organs.at(0).allocation_ch2o_mg, 3.8);
      near(day.organs.at(1).allocation_ch2o_mg, 5.7);
      near(day.organs.at(0).structural_dm_mg, 3.8);
      near(day.organs.at(1).structural_dm_mg, 1.9);
    }
    for (size_t organ = 0; organ < state.size(); ++organ) {
      carry_structural_state(state.at(organ), day.organs.at(organ));
    }
    reserve = day.closing_reserve_ch2o_mg;
  }
}

TEST_CASE("A2-008 rejects invalid native inputs including all nonfinite fields", "[a2-008-internode]") {
  std::array opening{quadratic};
  for (double value : {infinity, -infinity, quiet_nan}) {
    CHECK_THROWS_AS(advance_day(value, 0, 0, opening), std::invalid_argument);
    CHECK_THROWS_AS(advance_day(6.7, value, 0, opening), std::invalid_argument);
    CHECK_THROWS_AS(advance_day(6.7, 0, value, opening), std::invalid_argument);
    const std::array members{
        &OrganInput::age_degree_days,          &OrganInput::structural_dm_mg,
        &OrganInput::maximum_structural_dm_mg, &OrganInput::peak_age_degree_days,
        &OrganInput::end_age_degree_days,      &OrganInput::cost_mg_ch2o_per_mg_structural_dm};
    for (auto member : members) {
      opening[0] = quadratic;
      opening[0].*member = value;
      CHECK_THROWS_AS(advance_day(6.7, 0, 1, opening), std::invalid_argument);
    }
    opening[0] = quadratic;
  }
  CHECK_THROWS_AS(advance_day(6.7, -1, 1, opening), std::invalid_argument);
  CHECK_THROWS_AS(advance_day(6.7, 1, -1, opening), std::invalid_argument);
  const std::array duplicates{quadratic, OrganInput{0, 7, 0, 0, 4, 0, 2, 2}};
  CHECK_THROWS_AS(advance_day(6.7, 0, 1, duplicates), std::invalid_argument);

  const auto invalid = [](auto member, auto value) {
    std::array invalid_input{quadratic};
    invalid_input[0].*member = value;
    CHECK_THROWS_AS(advance_day(6.7, 0, 1, invalid_input), std::invalid_argument);
  };
  invalid(&OrganInput::rank, uint32_t{0});
  invalid(&OrganInput::age_degree_days, -0.5);
  invalid(&OrganInput::structural_dm_mg, -1.0);
  invalid(&OrganInput::structural_dm_mg, 8.5);
  invalid(&OrganInput::maximum_structural_dm_mg, 0.0);
  invalid(&OrganInput::maximum_structural_dm_mg, -1.0);
  invalid(&OrganInput::peak_age_degree_days, -1.0);
  invalid(&OrganInput::peak_age_degree_days, 2.0);
  invalid(&OrganInput::peak_age_degree_days, 3.0);
  invalid(&OrganInput::end_age_degree_days, 0.0);
  invalid(&OrganInput::cost_mg_ch2o_per_mg_structural_dm, 0.0);
  invalid(&OrganInput::cost_mg_ch2o_per_mg_structural_dm, -1.0);
}

TEST_CASE("A2-008 distinguishes true overflow from large finite potential and allocation",
          "[a2-008-internode]") {
  CHECK_THROWS_AS(advance_day(6.7, max_double, max_double, {}), std::overflow_error);
  auto organ = quadratic;
  organ.age_degree_days = max_double;
  CHECK_THROWS_AS(advance_day(max_double, 0, 0, std::array{organ}), std::overflow_error);

  // At age 2^54 a true 1 degree-day advance rounds away. The exact quadratic increment would be ~1 mg.
  organ = OrganInput{0, 5, 0x1p54, 0, 0x1p55, 0, 0x1p55, 1};
  CHECK_THROWS_AS(advance_day(6.7, 0, 5, std::array{organ}), std::overflow_error);

  // At u=491/1024 the opening-to-closing potential is approximately 7.044e-325 mg, below double range.
  // The large cost makes the corresponding substrate demand representable, so zero demand would be
  // misleading.
  organ = OrganInput{0, 5, 0, 0, 1, 1023, 1024, 1e308};
  CHECK_THROWS_AS(advance_day(496.7, 0, 1, std::array{organ}), std::overflow_error);

  // Both endpoint masses round to the smallest positive double, and a quarter of that mass rounds to zero.
  organ = OrganInput{0, 5, 1, 0, std::numeric_limits<double>::denorm_min(), 0, 2, 1};
  CHECK_THROWS_AS(advance_day(6.7, 0, 1, std::array{organ}), std::overflow_error);

  // An allocation to an existing 2^54 mg structure cannot be booked when the added mass rounds away.
  organ = OrganInput{0, 5, 0, 0x1p54, 0x1p55, 0, 2, 1};
  CHECK_THROWS_AS(advance_day(6.7, 0, 1, std::array{organ}), std::overflow_error);
  CHECK_THROWS_AS(advance_day(6.7, 0, 1e-14, std::array{organ}), std::overflow_error);

  // The unrounded quadratic deficit at the last double before te is 2^106 * (2^-53)^2 = 1 mg.
  // The reported endpoint masses round together, while the separate interval increment remains representable.
  organ = OrganInput{0, 5, std::nextafter(2.0, 0.0), 0, 0x1p106, 0, 2, 1};
  const auto endpoint = advance_day(6.7, 0, 2, std::array{organ});
  const auto& maturing = endpoint.organs.at(0);
  CHECK(maturing.opening_potential_dm_mg == maturing.closing_potential_dm_mg);
  near(maturing.potential_increment_dm_mg, 1);
  near(maturing.structural_dm_mg, 1);
  near(endpoint.closing_reserve_ch2o_mg, 1);

  organ = quadratic;
  organ.maximum_structural_dm_mg = max_double;
  organ.cost_mg_ch2o_per_mg_structural_dm = 2;
  CHECK_THROWS_AS(advance_day(6.7, 0, 1, std::array{organ}), std::overflow_error);
  organ.cost_mg_ch2o_per_mg_structural_dm = 1;
  auto another = organ;
  another.id = 1;
  CHECK_THROWS_AS(advance_day(6.7, 0, 1, std::array{organ, another}), std::overflow_error);

  // Potential is finite at Wmax=DBL_MAX even though Wmax*1.5 would overflow before rounding the curve.
  const auto large_potential = advance_day(6.7, 0, 1, std::array{organ});
  near(large_potential.organs.at(0).closing_potential_dm_mg / max_double, 0.75);
  near(large_potential.total_allocation_ch2o_mg, 1);

  // Each demand and stock is finite, but multiplying demand by stock before dividing would overflow.
  organ.maximum_structural_dm_mg = max_double / 2;
  another.maximum_structural_dm_mg = max_double / 4;
  const std::array opening{organ, another};
  const auto day = advance_day(6.7, max_double / 16, max_double / 16, opening);
  check_balances(opening, max_double / 8, day);
  near(day.total_demand_ch2o_mg / max_double, 9.0 / 16);
  near(day.total_allocation_ch2o_mg / max_double, 1.0 / 8);
  near(day.organs.at(0).allocation_ch2o_mg / max_double, 1.0 / 12);
  near(day.organs.at(1).allocation_ch2o_mg / max_double, 1.0 / 24);
  near(day.closing_reserve_ch2o_mg / max_double, 0);

  // D/V is extreme in either direction, while the actual small allocations remain normal doubles.
  organ.maximum_structural_dm_mg = max_double;
  constexpr double small_stock = 1e-100;
  const auto small_supply = advance_day(6.7, 0, small_stock, std::array{organ});
  near(small_supply.organs.at(0).allocation_ch2o_mg / small_stock, 1);
  near(small_supply.organs.at(0).structural_dm_mg / small_stock, 1);
  another.maximum_structural_dm_mg = 4e-100;
  const auto small_demand = advance_day(6.7, 0, max_double * 0.375, std::array{organ, another});
  near(small_demand.organs.at(1).allocation_ch2o_mg / small_stock, 1.5);
}
