#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>

#include <catch2/catch_test_macros.hpp>
#include <nlohmann/json.hpp>

#include "cropsim/research/a2_008_internode.hpp"
#include "cropsim/research/a2_008_leaf_source.hpp"

namespace {
using namespace cropsim::research::a2_008_leaf_source_v1;
namespace internode = cropsim::research::a2_008_internode_experiment_v1;
using nlohmann::json;

constexpr auto max_double = std::numeric_limits<double>::max();
constexpr auto smallest = std::numeric_limits<double>::denorm_min();
constexpr auto infinity = std::numeric_limits<double>::infinity();
constexpr auto quiet_nan = std::numeric_limits<double>::quiet_NaN();
constexpr LeafInput source_control{200, 0.01, 16, 1, 0.06, 0.7, 27};
constexpr LeafInput exact_conversion{1, 0.01, 1, 1, 1, 1, 2};

constexpr std::array input_fields{
    std::pair{"absorbed_par_umol_photons_m2_s", &LeafInput::absorbed_par_umol_photons_m2_s},
    std::pair{"active_area_m2", &LeafInput::active_area_m2},
    std::pair{"photoperiod_hours", &LeafInput::photoperiod_hours},
    std::pair{"remaining_photosynthesis_fraction", &LeafInput::remaining_photosynthesis_fraction},
    std::pair{"quantum_efficiency_umol_co2_per_umol_photons",
              &LeafInput::quantum_efficiency_umol_co2_per_umol_photons},
    std::pair{"convexity", &LeafInput::convexity},
    std::pair{"saturation_umol_co2_m2_s", &LeafInput::saturation_umol_co2_m2_s},
};
constexpr std::array result_fields{
    std::pair{"potential_umol_co2_m2_s", &LeafResult::potential_umol_co2_m2_s},
    std::pair{"adjusted_umol_co2_m2_s", &LeafResult::adjusted_umol_co2_m2_s},
    std::pair{"assimilated_co2_umol", &LeafResult::assimilated_co2_umol},
    std::pair{"assimilated_co2_mg", &LeafResult::assimilated_co2_mg},
    std::pair{"gross_ch2o_mg", &LeafResult::gross_ch2o_mg},
};

json read_reference() {
  const auto root = std::filesystem::path(CROPSIM_GOLDEN_DIR).parent_path().parent_path();
  std::ifstream file(root / "research/wave4/leaf_source_reference.json");
  REQUIRE(file.is_open());
  return json::parse(file);
}

void near(double actual, double expected) {
  CAPTURE(actual, expected);
  if (expected == 0) {
    CHECK(actual == 0);
  } else {
    CHECK(std::abs(actual / expected - 1) <= 2e-13);
  }
}
} // namespace

TEST_CASE("A2-008 leaf source matches all five Decimal results in 19 reference cases",
          "[a2-008-leaf-source]") {
  const auto reference = read_reference();
  REQUIRE(reference.at("id") == "a2_008_leaf_source_v1");
  const auto& cases = reference.at("leaf_cases");
  REQUIRE(cases.size() == 19);
  for (const auto& fixture : cases) {
    CAPTURE(fixture.at("id"));
    LeafInput input{};
    for (const auto& [key, member] : input_fields) {
      input.*member = std::stod(fixture.at("input").at(key).get<std::string>());
    }
    const auto actual = evaluate_day(input);
    const auto repeated = evaluate_day(input);
    for (const auto& [key, member] : result_fields) {
      CAPTURE(key);
      near(actual.*member, std::stod(fixture.at("expected").at(key).get<std::string>()));
      CHECK(actual.*member == repeated.*member);
    }
  }
}

TEST_CASE("A2-008 leaf response follows its initial slope, monotonic limit and feedback",
          "[a2-008-leaf-source]") {
  auto input = source_control;
  input.absorbed_par_umol_photons_m2_s = 1e-12;
  near(evaluate_day(input).potential_umol_co2_m2_s / 1e-12, 0.06);

  double previous = 0;
  for (double light : {1e-12, 1.0, 25.0, 200.0, 2000.0, 1e12}) {
    CAPTURE(light);
    input.absorbed_par_umol_photons_m2_s = light;
    const auto response = evaluate_day(input);
    CHECK(response.potential_umol_co2_m2_s > previous);
    CHECK(response.potential_umol_co2_m2_s < 27);
    CHECK(response.potential_umol_co2_m2_s <= 0.06 * light);
    previous = response.potential_umol_co2_m2_s;
  }
  input.absorbed_par_umol_photons_m2_s = 1e300;
  near(evaluate_day(input).potential_umol_co2_m2_s, 27);

  input = source_control;
  input.remaining_photosynthesis_fraction = 0.25;
  const auto unimpeded = evaluate_day(source_control);
  const auto reduced = evaluate_day(input);
  CHECK(reduced.potential_umol_co2_m2_s == unimpeded.potential_umol_co2_m2_s);
  near(reduced.adjusted_umol_co2_m2_s, unimpeded.adjusted_umol_co2_m2_s / 4);
  near(reduced.gross_ch2o_mg, unimpeded.gross_ch2o_mg / 4);
}

TEST_CASE("A2-008 leaf source preserves interval units and patch accounting", "[a2-008-leaf-source]") {
  const auto measured = evaluate_day(exact_conversion);
  near(measured.assimilated_co2_umol, 36);
  near(measured.assimilated_co2_mg, 1.58436);
  near(measured.gross_ch2o_mg, 1.08053352);
  // Convert the amounts back to moles of CO2 via two independent unit routes.
  near(measured.assimilated_co2_mg / 44010, measured.assimilated_co2_umol / 1e6);
  near(measured.gross_ch2o_mg / (0.682 * 44010), measured.assimilated_co2_umol / 1e6);

  auto first = source_control;
  first.active_area_m2 = 0.003;
  auto second = source_control;
  second.active_area_m2 = 0.007;
  auto shorter = source_control;
  shorter.photoperiod_hours = 4;
  const auto whole = evaluate_day(source_control);
  const auto a = evaluate_day(first);
  const auto b = evaluate_day(second);
  const auto short_day = evaluate_day(shorter);
  CHECK(a.adjusted_umol_co2_m2_s == whole.adjusted_umol_co2_m2_s);
  CHECK(b.adjusted_umol_co2_m2_s == whole.adjusted_umol_co2_m2_s);
  CHECK(short_day.adjusted_umol_co2_m2_s == whole.adjusted_umol_co2_m2_s);
  for (auto member :
       {&LeafResult::assimilated_co2_umol, &LeafResult::assimilated_co2_mg, &LeafResult::gross_ch2o_mg}) {
    near(a.*member + b.*member, whole.*member);
    near(short_day.*member * 4, whole.*member);
  }

  // The two patches have equal area. The nonlinearity makes averaging their light before evaluation biased.
  first = source_control;
  first.absorbed_par_umol_photons_m2_s = 0;
  second = source_control;
  second.absorbed_par_umol_photons_m2_s = 400;
  auto uniform = source_control;
  uniform.active_area_m2 = 0.02;
  const double patch_total = evaluate_day(first).gross_ch2o_mg + evaluate_day(second).gross_ch2o_mg;
  CHECK(evaluate_day(uniform).gross_ch2o_mg > patch_total);
}

TEST_CASE("A2-008 leaf source keeps representable extreme rates and rounds each amount in its own units",
          "[a2-008-leaf-source]") {
  // At x=s with theta=3/4, the smaller root is 2s/3 even though x+s and x*s overflow.
  const auto extreme = evaluate_day(LeafInput{max_double, 0, 24, 0.5, 1, 0.75, max_double});
  near(extreme.potential_umol_co2_m2_s / max_double, 2.0 / 3);
  near(extreme.adjusted_umol_co2_m2_s / max_double, 1.0 / 3);
  CHECK(extreme.assimilated_co2_umol == 0);
  CHECK(extreme.assimilated_co2_mg == 0);
  CHECK(extreme.gross_ch2o_mg == 0);

  const auto resumed = evaluate_day(LeafInput{max_double, max_double, 0x1p-1023, 1, 1, 1, 1});
  // S*h is just below 2. Multiplying S by the seconds-per-hour factor first would overflow.
  near(resumed.assimilated_co2_umol, 7200);
  near(resumed.assimilated_co2_mg, 316.872);
  near(resumed.gross_ch2o_mg, 216.106704);

  const auto low_rate = evaluate_day(LeafInput{smallest, 0, 16, 1, 1, 1, 2});
  CHECK(low_rate.potential_umol_co2_m2_s == smallest);
  CHECK(low_rate.adjusted_umol_co2_m2_s == smallest);
  CHECK(low_rate.assimilated_co2_umol == 0);

  // The exact adjusted rate is 0.75 * 2^-1074, whether scaled by alpha or by feedback.
  // Reporting the rate rounds it up, but a large area amplifies that rounding if it feeds the amount.
  for (const auto& input : std::array{LeafInput{smallest, 0x1p1000, 1, 1, 0.75, 1, 1},
                                      LeafInput{smallest, 0x1p1000, 1, 0.75, 1, 1, 1}}) {
    const auto amplified = evaluate_day(input);
    CHECK(amplified.potential_umol_co2_m2_s == smallest);
    CHECK(amplified.adjusted_umol_co2_m2_s == smallest);
    constexpr double exact_umol = 2700 * 0x1p-74;
    near(amplified.assimilated_co2_umol, exact_umol);
    near(amplified.assimilated_co2_mg, exact_umol * 44010 / 1e6);
    near(amplified.gross_ch2o_mg, exact_umol * 44010 / 1e6 * 0.682);
  }

  // Binary64 1/6 lies below the real midpoint, and its successor lies above it.
  // At I=3*2^-1074 the two exact products straddle the midpoint between zero and the minimum result.
  auto midpoint = LeafInput{3 * smallest, 0x1p1000, 1, 1, 0x1.5555555555555p-3, 1, 1};
  CHECK_THROWS_AS(evaluate_day(midpoint), std::overflow_error);
  midpoint.quantum_efficiency_umol_co2_per_umol_photons =
      std::nextafter(midpoint.quantum_efficiency_umol_co2_per_umol_photons, 1.0);
  const auto above_midpoint = evaluate_day(midpoint);
  CHECK(above_midpoint.potential_umol_co2_m2_s == smallest);
  near(above_midpoint.assimilated_co2_umol, 1800 * 0x1p-74);

  // When x=s=2^-1074, positive theta puts the potential strictly above half the minimum double.
  for (double theta : {0x1p-54, smallest}) {
    CAPTURE(theta);
    const auto convex = evaluate_day(LeafInput{smallest, 0x1p1000, 1, 1, 1, theta, smallest});
    CHECK(convex.potential_umol_co2_m2_s == smallest);
    near(convex.assimilated_co2_umol, 1800 * 0x1p-74);
  }
  CHECK_THROWS_AS(evaluate_day(LeafInput{smallest, 0x1p1000, 1, 1, 1, 0, smallest}), std::overflow_error);
  const auto above_even = evaluate_day(LeafInput{5 * smallest, 0x1p1000, 1, 1, 1, 0x1p-54, 5 * smallest});
  CHECK(above_even.potential_umol_co2_m2_s == 3 * smallest);
  near(above_even.assimilated_co2_umol, 9000 * 0x1p-74);

  // For theta=0 and x>s, the harmonic response is above s/2 even when x and s round together.
  const auto harmonic =
      evaluate_day(LeafInput{3 * smallest, 0x1p1000, 1, 1, 0x1.5555555555556p-2, 0, smallest});
  CHECK(harmonic.potential_umol_co2_m2_s == smallest);
  near(harmonic.assimilated_co2_umol, 1800 * 0x1p-74);

  // Each number is derived directly at P=1/4 and S=2^-1074. In units of S, U=15975/128,
  // C=5.4926... and G=3.7460.... Converting the rounded U or rounded C gives different answers.
  const auto tiny = evaluate_day(LeafInput{0.25, smallest, 142.0 / 1024, 1, 1, 1, 2});
  CHECK(tiny.potential_umol_co2_m2_s == 0.25);
  CHECK(tiny.adjusted_umol_co2_m2_s == 0.25);
  CHECK(tiny.assimilated_co2_umol == 125 * smallest);
  CHECK(tiny.assimilated_co2_mg == 5 * smallest);
  CHECK(tiny.gross_ch2o_mg == 4 * smallest);
}

TEST_CASE("A2-008 leaf source rejects nonrepresentable rates and amounts", "[a2-008-leaf-source]") {
  const std::array lost_rates{
      LeafInput{smallest, 0, 0, 0, 0.25, 1, 2}, // Positive alpha times light rounds away.
      LeafInput{smallest, 0, 0, 0, 1, 0,
                smallest}, // Equal rates make the theta=0 response half a minimum double.
      LeafInput{smallest, 0, 0, 0.25, 1, 1, 2}, // The adjusted rate rounds away.
  };
  for (const auto& input : lost_rates) {
    CHECK_THROWS_AS(evaluate_day(input), std::overflow_error);
  }
  CHECK_THROWS_AS(evaluate_day(LeafInput{1, max_double, 1, 1, 1, 1, 2}), std::overflow_error);
  // Use P=1/4 and one minimum double of area. Vary h so the first underflow is in U, C or G respectively.
  for (double hours : {1.0 / 2048, 1.0 / 128, 1.0 / 64}) {
    CAPTURE(hours);
    CHECK_THROWS_AS(evaluate_day(LeafInput{0.25, smallest, hours, 1, 1, 1, 2}), std::overflow_error);
  }
}

TEST_CASE("A2-008 leaf validates every input before returning zeros", "[a2-008-leaf-source]") {
  constexpr LeafInput dark_and_closed{0, 0, 0, 0, 0, 0, 1};
  for (const auto& [key, member] : input_fields) {
    CAPTURE(key);
    for (double value : {-infinity, infinity, quiet_nan, -1.0}) {
      auto invalid = dark_and_closed;
      invalid.*member = value;
      CHECK_THROWS_AS(evaluate_day(invalid), std::invalid_argument);
    }
  }
  for (const auto& [member, value] : std::array{
           std::pair{&LeafInput::photoperiod_hours, 24.01},
           std::pair{&LeafInput::remaining_photosynthesis_fraction, 1.01},
           std::pair{&LeafInput::quantum_efficiency_umol_co2_per_umol_photons, 1.01},
           std::pair{&LeafInput::convexity, 1.01},
           std::pair{&LeafInput::saturation_umol_co2_m2_s, 0.0},
       }) {
    auto invalid = dark_and_closed;
    invalid.*member = value;
    CHECK_THROWS_AS(evaluate_day(invalid), std::invalid_argument);
  }
  const auto dark = evaluate_day(dark_and_closed);
  for (const auto& [key, member] : result_fields) {
    CAPTURE(key);
    CHECK(dark.*member == 0);
  }
}

TEST_CASE("A2-008 test adapter hands gross leaf source to internode growth with one maintenance debit",
          "[a2-008-leaf-source]") {
  // This adapter exists only in the test. The leaf owns gross production, while the internode owns reserve.
  const auto leaf = evaluate_day(exact_conversion);
  constexpr double maintenance = 0.08053352;
  constexpr double opening_reserve = 2;
  const double net = leaf.gross_ch2o_mg - maintenance;
  near(leaf.gross_ch2o_mg, 1.08053352);
  near(net, 1);
  const std::array stem{internode::OrganInput{0, 1, 0, 0, 8, 0, 2, 1}};
  const auto day = internode::advance_day(6.7, opening_reserve, net, stem);
  near(day.total_demand_ch2o_mg, 6);
  near(day.total_allocation_ch2o_mg, 3);
  near(day.organs.at(0).structural_gain_dm_mg, 3);
  CHECK(std::abs(day.closing_reserve_ch2o_mg) <= 2e-13);
  near(opening_reserve + leaf.gross_ch2o_mg,
       maintenance + day.total_allocation_ch2o_mg + day.closing_reserve_ch2o_mg);

  const auto reference = read_reference();
  const auto& controls = reference.at("plant_floor_controls");
  REQUIRE(controls.size() == 5);
  for (const auto& fixture : controls) {
    CAPTURE(fixture.at("id"));
    const double gross = fixture.at("gross_ch2o_mg");
    const double requested = fixture.at("requested_maintenance_ch2o_mg");
    const double reserve = fixture.at("opening_reserve_ch2o_mg");
    const double paid = std::min(requested, gross);
    const double after_maintenance = gross - paid;
    CHECK(paid == fixture.at("paid_maintenance_ch2o_mg").get<double>());
    CHECK(requested - paid == fixture.at("unpaid_maintenance_ch2o_mg").get<double>());
    CHECK(after_maintenance == fixture.at("net_input_ch2o_mg").get<double>());
    const auto next = internode::advance_day(6.7, reserve, after_maintenance, stem);
    CHECK(next.closing_reserve_ch2o_mg + next.total_allocation_ch2o_mg ==
          fixture.at("available_before_growth_ch2o_mg").get<double>());
  }
}
