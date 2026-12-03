#include "cropsim/research/derived_fruit.hpp"

#include <catch2/catch_approx.hpp>
#include <catch2/catch_test_macros.hpp>

#include <cmath>
#include <limits>
#include <numbers>
#include <string>
#include <vector>

namespace {

namespace fruit = cropsim::research::derived_fruit;
using Catch::Approx;

fruit::Request test_request(double horizon = 2) {
  fruit::Request request;
  request.opening.water_g = 1.0 / 256;
  request.forcing = {{horizon, {.temperature_c = 20}}};
  return request;
}

} // namespace

TEST_CASE("derived fruit sealed hydrolysis conserves the declared carbon and total mass", "[derived-fruit]") {
  auto request = test_request(1);
  request.opening.sucrose_umol = 8;
  request.parameters.hydrolysis_per_min = std::numbers::ln2;
  request.sample_minutes = {0, 0.5, 1};
  const auto trace = fruit::simulate(request);
  REQUIRE(trace.status == fruit::Status::completed);
  REQUIRE(trace.rows.size() == 3);
  const auto& opening = trace.rows.front().checkpoint;
  const auto& final = trace.rows.back().checkpoint;
  REQUIRE(final.inventory.sucrose_umol == Approx(4));
  REQUIRE(final.inventory.hexose_umol == Approx(8));
  REQUIRE(final.inventory.water_g - opening.inventory.water_g == Approx(-0.00007206));
  REQUIRE(final.dry_mass_g - opening.dry_mass_g == Approx(0.00007206));
  REQUIRE(final.fresh_mass_g == Approx(opening.fresh_mass_g));
  REQUIRE(final.carbon_umol == Approx(opening.carbon_umol));
  REQUIRE(final.cumulative.hydrolysis_umol == Approx(4));
  REQUIRE_FALSE(trace.rows.front().rates_left.has_value());
  REQUIRE_FALSE(trace.rows.back().rates_right.has_value());
  request.sample_minutes.clear();
  const auto sparse = fruit::simulate(request);
  REQUIRE(sparse.rows.size() == 2);
  REQUIRE(sparse.rows.back().checkpoint.inventory.hexose_umol == final.inventory.hexose_umol);
  REQUIRE(sparse.rows.back().checkpoint.cumulative.hydrolysis_umol == final.cumulative.hydrolysis_umol);
}

TEST_CASE("derived fruit uses one donor for maintenance and paired construction", "[derived-fruit]") {
  auto request = test_request();
  request.opening.hexose_umol = 3;
  request.parameters.maintenance_umol_per_min = 1;
  request.parameters.construction_umol_per_min = 1;
  request.parameters.growth_oxidation_per_repeat = 0.5;
  const auto trace = fruit::simulate(request);
  REQUIRE(trace.rows.size() == 3);
  const auto& contact = trace.rows[1];
  REQUIRE(contact.checkpoint.time_min == Approx(1.2));
  REQUIRE(contact.checkpoint.inventory.hexose_umol == 0);
  REQUIRE(contact.markers == std::vector{fruit::Marker::hexose_zero_contact});
  REQUIRE(contact.rates_left->growth_oxidation_umol_per_min == 0.5);
  REQUIRE(contact.rates_right->growth_oxidation_umol_per_min == 0);
  const auto& closing = trace.rows.back().checkpoint;
  REQUIRE(closing.inventory.repeat_umol == Approx(1.2));
  REQUIRE(closing.cumulative.maintenance_oxidation_umol == Approx(1.2));
  REQUIRE(closing.cumulative.growth_oxidation_umol == Approx(0.6));
  REQUIRE(closing.cumulative.unmet_maintenance_umol == Approx(0.8));
  REQUIRE(closing.cumulative.unmet_construction_umol == Approx(0.8));
  REQUIRE(closing.cumulative.oxygen_in_umol == Approx(10.8));
  REQUIRE(closing.cumulative.carbon_dioxide_out_umol == Approx(10.8));
  REQUIRE(closing.carbon_umol == Approx(7.2));
}

TEST_CASE("derived fruit certifies exact triple contact at a forcing knot", "[derived-fruit]") {
  auto request = test_request();
  request.opening.hexose_umol = 390625;
  request.opening.water_g = 8.587890625;
  request.parameters.construction_umol_per_min = 6250;
  request.forcing = {{62.5, {.evaporation_g_per_min = 0.25, .temperature_c = 20}},
                     {63, {.phloem_solvent_g_per_min = 1, .temperature_c = 20}}};
  request.sample_minutes = {62.5, 63};
  const auto trace = fruit::simulate(request);
  REQUIRE(trace.status == fruit::Status::water_depleted);
  REQUIRE(trace.rows.size() == 2);
  const auto& event = trace.rows.back();
  const std::vector expected{fruit::Marker::sample, fruit::Marker::forcing_knot,
                             fruit::Marker::hexose_zero_contact, fruit::Marker::water_depleted};
  REQUIRE(event.markers == expected);
  REQUIRE(event.checkpoint.time_min == 62.5);
  REQUIRE(event.checkpoint.inventory.hexose_umol == 0);
  REQUIRE(event.checkpoint.inventory.water_g == 0);
  REQUIRE(event.checkpoint.inventory.repeat_umol == 390625);
  REQUIRE(event.rates_left->repeat_construction_umol_per_min == 6250);
  REQUIRE_FALSE(event.rates_right);
  REQUIRE(trace.event_evidence.size() == 1);
  REQUIRE(trace.event_evidence.front().exact_time_min == std::string("125/2"));
}

TEST_CASE("derived fruit retains distinct event sides at the same reported minute", "[derived-fruit]") {
  auto request = test_request();
  request.opening.hexose_umol = 1;
  request.parameters.maintenance_umol_per_min = 1;
  request.parameters.construction_umol_per_min = std::ldexp(1.0, -55);
  request.forcing = {{1, {.temperature_c = 20}},
                     {2, {.phloem_solvent_g_per_min = 1, .temperature_c = 20}}};
  request.sample_minutes = {1};
  const auto trace = fruit::simulate(request);
  REQUIRE(trace.rows.size() == 4);
  const auto& hexose = trace.rows[1];
  const auto& knot = trace.rows[2];
  REQUIRE(hexose.checkpoint.time_min == 1);
  REQUIRE(knot.checkpoint.time_min == 1);
  REQUIRE(hexose.markers == std::vector{fruit::Marker::hexose_zero_contact});
  const std::vector expected{fruit::Marker::sample, fruit::Marker::forcing_knot};
  REQUIRE(knot.markers == expected);
  REQUIRE(hexose.rates_left->repeat_construction_umol_per_min == std::ldexp(1.0, -55));
  REQUIRE(hexose.rates_right->repeat_construction_umol_per_min == 0);
  REQUIRE(knot.rates_left->forcing.phloem_solvent_g_per_min == 0);
  REQUIRE(knot.rates_right->forcing.phloem_solvent_g_per_min == 1);
  REQUIRE(hexose.checkpoint.cumulative.repeat_construction_umol > 0);
  REQUIRE(trace.event_evidence.front().exact_time_min == std::string("36028797018963968/36028797018963969"));
}

TEST_CASE("derived fruit rejects a late unrepresentable state with the prior checkpoint", "[derived-fruit]") {
  auto request = test_request();
  const double unit = std::numeric_limits<double>::denorm_min();
  request.opening.water_g = unit;
  request.forcing = {{1, {.temperature_c = 20}},
                     {1.75, {.evaporation_g_per_min = unit, .temperature_c = 20}}};
  try {
    static_cast<void>(fruit::simulate(request));
    FAIL("the positive trial water would round to zero");
  } catch (const fruit::NumericalFailure& error) {
    REQUIRE(error.channel == "accepted_state");
    REQUIRE(error.checkpoint.time_min == 1);
    REQUIRE(error.checkpoint.inventory.water_g == unit);
    REQUIRE(error.checkpoint.cumulative.evaporation_g == 0);
  }
}

TEST_CASE("derived fruit validates all typed inputs before a dry opening can terminate", "[derived-fruit]") {
  auto request = test_request();
  request.opening.water_g = 0;
  request.forcing.push_back({3, {.phloem_solvent_g_per_min = -1, .temperature_c = 20}});
  REQUIRE_THROWS_AS(fruit::simulate(request), fruit::InvalidRequest);
  request = test_request(1e-6);
  REQUIRE_THROWS_AS(fruit::simulate(request), fruit::InvalidRequest);
  request.forcing.front().end_min = std::nextafter(1e-6, 1.0);
  REQUIRE_NOTHROW(fruit::simulate(request));
  request.sample_minutes = {0.0, -0.0};
  REQUIRE_THROWS_AS(fruit::simulate(request), fruit::InvalidRequest);
}
