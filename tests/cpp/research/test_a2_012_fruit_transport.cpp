#include <algorithm>
#include <array>
#include <cmath>
#include <initializer_list>
#include <limits>
#include <numbers>
#include <stdexcept>
#include <string>
#include <utility>

#include <catch2/catch_test_macros.hpp>

#include "cropsim/research/a2_012_fruit_transport.hpp"

namespace {
using namespace cropsim::research::a2_012_fruit_transport_v1;

constexpr double tau = .00000169;
constexpr double carbon_mass = 12e-6;
constexpr auto active_rate_21 = .01636433;
constexpr auto sucrose_carbon_per_gram = 12e6 / 342.3;
constexpr auto water = &Inventory::water_g;
constexpr auto carbon = &Inventory::retained_carbohydrate_origin_carbon_umol_c;

#define TRANSFER(member) std::pair{#member, &Transfers::member}
constexpr std::array transfer_fields{
    TRANSFER(xylem_water_g), TRANSFER(phloem_water_g), TRANSFER(evaporated_water_g),
    TRANSFER(respiratory_water_g), TRANSFER(uncorrected_advection_sucrose_g),
    TRANSFER(raw_advection_sucrose_g), TRANSFER(accepted_advection_sucrose_g),
    TRANSFER(rejected_advection_sucrose_g), TRANSFER(diffused_sucrose_g),
    TRANSFER(active_sucrose_equivalent_umol), TRANSFER(active_glucose_umol),
    TRANSFER(active_fructose_umol), TRANSFER(imported_carbon_umol_c),
    TRANSFER(maintenance_carbon_umol_c), TRANSFER(growth_carbon_umol_c),
};
#undef TRANSFER

const ExchangeInputs quiet{{21, .08, 0, .99, 1000}, {1, 1, 0, 0, 0, .08, 0, 0, 0}};

Series constant(std::string unit, double value, int start, int end) {
  return {std::move(unit), "[D] Independent controlled test", {{static_cast<double>(start), value},
                                                               {static_cast<double>(end), value}}};
}

Request control(int start, int end) {
  return {Forcing::synthetic_piecewise_constant,
          start,
          end,
          {.8, 100},
          "[D] Prescribed water and retained carbon in controlled test",
          {0},
          {},
          SyntheticClimateSeries{constant("degC", 21, 0, end), constant("g_sucrose/g_sap", .08, start, end),
                                 constant("MPa", 0, start, end), constant("1", .99, start, end),
                                 constant("Pa", 1000, start, end)},
          {constant("g_FW/fruit", 1, start, end), constant("cm2/fruit", 1, start, end),
           constant("MPa", 0, start, end), constant("MPa", 0, start, end),
           constant("MPa", 0, start, end), constant("g_sucrose/g_solution", .08, start, end),
           constant("umol_C/fruit/min", 0, start, end), constant("umol_C/fruit/min", 0, start, end),
           constant("g_water/fruit/min", 0, start, end)}};
}

void set(Series& series, double value) {
  for (auto& knot : series.knots) knot.value = value;
}

void knots(Series& series, std::initializer_list<Knot> values) { series.knots = values; }

void near(double actual, double expected, double absolute = 2e-13, double relative = 2e-11) {
  CAPTURE(actual, expected, absolute, relative);
  CHECK(std::isfinite(actual));
  CHECK(std::abs(actual - expected) <= absolute + relative * std::abs(expected));
}

double gaussian_minutes(double first_h, double last_h) {
  const double root_tau = std::sqrt(tau);
  return 30 * std::sqrt(std::numbers::pi / tau) *
         (std::erf(root_tau * last_h) - std::erf(root_tau * first_h));
}

void check_balance(const Inventory& initial, const Inventory& final, const Transfers& t, const Inventory& residual) {
  const double water_delta = t.xylem_water_g + t.phloem_water_g + t.respiratory_water_g - t.evaporated_water_g;
  const double carbon_delta = t.imported_carbon_umol_c - t.maintenance_carbon_umol_c - t.growth_carbon_umol_c;
  const double expected_w = initial.*water + water_delta;
  const double expected_c = initial.*carbon + carbon_delta;
  const double water_limit = 1e-10 * (1 + initial.*water + t.xylem_water_g + t.phloem_water_g +
                                      t.respiratory_water_g + t.evaporated_water_g);
  const double carbon_limit = 1e-10 * (1 + initial.*carbon + t.imported_carbon_umol_c +
                                       t.maintenance_carbon_umol_c + t.growth_carbon_umol_c);
  near(final.*water, expected_w, water_limit, 0);
  near(final.*carbon, expected_c, carbon_limit, 0);
  near(residual.*water, final.*water - expected_w, water_limit, 0);
  near(residual.*carbon, final.*carbon - expected_c, carbon_limit, 0);
  near(t.raw_advection_sucrose_g, t.accepted_advection_sucrose_g + t.rejected_advection_sucrose_g);
  near(t.active_glucose_umol, t.active_sucrose_equivalent_umol);
  near(t.active_fructose_umol, t.active_sucrose_equivalent_umol);
  near(t.imported_carbon_umol_c,
       sucrose_carbon_per_gram * (t.accepted_advection_sucrose_g + t.diffused_sucrose_g) +
           6 * (t.active_glucose_umol + t.active_fructose_umol));
}

void check_result(const Request& request, const Result& result) {
  REQUIRE(result.records.size() == static_cast<std::size_t>(request.end_minute - request.start_minute + 1));
  CHECK(result.records.front().inventory.*water == request.opening.*water);
  CHECK(result.records.front().inventory.*carbon == request.opening.*carbon);
  REQUIRE(result.whole_window.start_minute == request.start_minute);
  REQUIRE(result.whole_window.end_minute == request.end_minute);
  Transfers summed;
  int end = request.start_minute;
  for (const auto& day : result.daily_and_partial_balances) {
    CHECK(day.start_minute == end);
    CHECK(day.end_minute > day.start_minute);
    CHECK((day.end_minute % 1440 == 0 || day.end_minute == request.end_minute));
    end = day.end_minute;
    check_balance(day.opening, day.closing, day.transfers, day.residual);
    for (const auto& [name, field] : transfer_fields) {
      CAPTURE(name);
      summed.*field += day.transfers.*field;
    }
  }
  CHECK(end == request.end_minute);
  check_balance(result.whole_window.opening, result.whole_window.closing, result.whole_window.transfers,
                result.whole_window.residual);
  for (const auto& [name, field] : transfer_fields) {
    CAPTURE(name);
    near(summed.*field, result.whole_window.transfers.*field, 1e-10, 1e-10);
    near(result.records.back().cumulative.*field, result.whole_window.transfers.*field, 1e-10, 1e-10);
    CHECK(result.records.front().cumulative.*field == 0);
  }
  for (const auto& record : result.records) {
    CAPTURE(record.minute);
    CHECK(record.minute == request.start_minute + (&record - result.records.data()));
    CHECK(record.inventory.*water >= 0);
    CHECK(record.inventory.*carbon >= 0);
    CHECK(record.inventory.*water + carbon_mass * (record.inventory.*carbon) <=
          record.inputs.tissue.prescribed_fresh_mass_g);
    check_balance(request.opening, record.inventory, record.cumulative, record.residual);
  }
}
} // namespace

TEST_CASE("A2-012 fruit exchange distinguishes directional water, capped sucrose and active species", "[a2-012-fruit]") {
  const auto zero = evaluateFruitExchange(quiet, 0, {0});
  for (const auto& [name, field] : transfer_fields) {
    CAPTURE(name);
    CHECK(zero.per_minute.*field == 0);
  }
  CHECK_FALSE(zero.xylem_open);
  CHECK_FALSE(zero.phloem_open);
  CHECK_FALSE(zero.diffusion_open);
  CHECK_FALSE(zero.active_enabled);
  CHECK(zero.reflection == 0);
  CHECK(zero.reflection_complement == 1);

  auto probe = quiet;
  probe.climate.xylem_potential_mpa = 2;
  const auto capped = evaluateFruitExchange(probe, 0, {0});
  const auto t = capped.per_minute;
  CHECK(capped.xylem_open);
  CHECK(capped.phloem_open);
  CHECK(capped.advection_capped);
  near(capped.phloem_hydrostatic_mpa, 2);
  near(t.xylem_water_g, .00005045502);
  near(t.phloem_water_g, .000229341);
  near(t.uncorrected_advection_sucrose_g, .00001834728);
  near(t.raw_advection_sucrose_g, .000019942695652173913);
  near(t.accepted_advection_sucrose_g, .0000085575);
  near(t.rejected_advection_sucrose_g, .000011385195652173913);
  near(t.imported_carbon_umol_c, .3);

  probe.climate.xylem_potential_mpa = -.2;
  CHECK_FALSE(evaluateFruitExchange(probe, 0, {0}).xylem_open);
  CHECK_FALSE(evaluateFruitExchange(probe, 0, {0}).phloem_open);
  probe.tissue.fruit_osmotic_mpa = .4;
  const auto xylem_only = evaluateFruitExchange(probe, 0, {0});
  CHECK(xylem_only.xylem_open);
  CHECK_FALSE(xylem_only.phloem_open);
  CHECK(xylem_only.per_minute.phloem_water_g == 0);
  near(xylem_only.per_minute.xylem_water_g, .000005045502);
  probe.tissue.fruit_osmotic_mpa = 0;
  probe.tissue.phloem_osmotic_mpa = .4;
  const auto phloem_only = evaluateFruitExchange(probe, 0, {0});
  CHECK(phloem_only.phloem_open);
  CHECK_FALSE(phloem_only.xylem_open);
  CHECK(phloem_only.per_minute.xylem_water_g == 0);
  near(phloem_only.per_minute.phloem_water_g, .0000229341);

  probe = quiet;
  probe.tissue.receiving_sucrose_mass_fraction = 0;
  const auto passive = evaluateFruitExchange(probe, 0, {0});
  CHECK(passive.diffusion_open);
  near(passive.per_minute.diffused_sucrose_g, 7.824e-10, 0);
  near(passive.per_minute.imported_carbon_umol_c, .0000274285714285714, 0);
  probe.tissue.receiving_sucrose_mass_fraction = .16;
  CHECK_FALSE(evaluateFruitExchange(probe, 0, {0}).diffusion_open);
  CHECK(evaluateFruitExchange(probe, 0, {0}).per_minute.imported_carbon_umol_c == 0);

  const auto active = evaluateFruitExchange(quiet, 1);
  CHECK(active.active_enabled);
  near(active.reflection, .0000016899985719508044, 0);
  near(active.reflection_complement, .9999983100014280);
  near(active.per_minute.active_sucrose_equivalent_umol, active_rate_21 * std::exp(-tau));
  near(active.per_minute.active_glucose_umol, active.per_minute.active_sucrose_equivalent_umol);
  near(active.per_minute.active_fructose_umol, active.per_minute.active_sucrose_equivalent_umol);
  near(active.per_minute.imported_carbon_umol_c, 12 * active.per_minute.active_sucrose_equivalent_umol);
  near(evaluateFruitExchange(quiet, 1e-8).reflection, 1.69e-22, 0);
}

TEST_CASE("A2-012 fruit integrates distinct evaporation, respiratory losses and returned water", "[a2-012-fruit]") {
  auto request = control(0, 60);
  const auto fixed = integrateConditionalFruit(request);
  check_result(request, fixed);
  for (const auto& record : fixed.records) {
    CHECK(record.inventory.*water == .8);
    CHECK(record.inventory.*carbon == 100);
    near(record.activity_hours, record.minute / 60.0);
    near(record.degree_days, record.minute / 80.0);
  }
  set(request.synthetic_climate->ambient_relative_humidity, .75);
  const auto evaporation = integrateConditionalFruit(request);
  check_result(request, evaporation);
  near(evaporation.records.back().inventory.*water, .7998848);
  near(evaporation.whole_window.transfers.evaporated_water_g, .0001152);
  CHECK(evaporation.records.back().inventory.*carbon == 100);

  set(request.tissue.maintenance_umol_c_per_min, 1);
  set(request.tissue.growth_umol_c_per_min, .5);
  set(request.tissue.respiratory_water_g_per_min, .000003);
  const auto mixed = integrateConditionalFruit(request);
  check_result(request, mixed);
  near(mixed.whole_window.transfers.maintenance_carbon_umol_c, 60);
  near(mixed.whole_window.transfers.growth_carbon_umol_c, 30);
  near(mixed.whole_window.transfers.respiratory_water_g, .00018);
  near(mixed.records.back().inventory.*carbon, 10);
  near(mixed.records.back().inventory.*water, .8000648);
}

TEST_CASE("A2-012 fruit integrates the analytic active equivalent and nonlinear cap switch", "[a2-012-fruit]") {
  auto request = control(0, 60);
  request.parameters.active_b = .9799;
  const auto active = integrateConditionalFruit(request);
  check_result(request, active);
  for (const auto& record : active.records) {
    const auto exact = active_rate_21 * gaussian_minutes(0, record.minute / 60.0);
    near(record.cumulative.active_sucrose_equivalent_umol, exact);
    near(record.inventory.*carbon, 100 + 12 * exact);
  }
  near(active.whole_window.transfers.active_sucrose_equivalent_umol, .9818592468859263);

  request = control(17940, 18060);
  const double cap = .0000085575;
  const double switch_minute = 18000.375;
  const double switch_hour = switch_minute / 60;
  const double uncapped_at_age_zero = cap * std::exp(tau * switch_hour * switch_hour);
  const double pressure = 2 * uncapped_at_age_zero / .000019942695652173913;
  set(request.synthetic_climate->xylem_potential_mpa, pressure);
  auto probe = quiet;
  probe.climate.xylem_potential_mpa = pressure;
  near(evaluateFruitExchange(probe, switch_hour, {0}).per_minute.raw_advection_sucrose_g, cap);
  const auto switched = integrateConditionalFruit(request);
  check_result(request, switched);
  CHECK(switched.records.at(60).exchange.advection_capped);
  CHECK_FALSE(switched.records.at(61).exchange.advection_capped);
  for (const auto& sample : switched.records) {
    const auto raw = uncapped_at_age_zero * gaussian_minutes(299, sample.minute / 60.0);
    const auto accepted = sample.minute <= switch_minute
                            ? cap * (sample.minute - 17940)
                            : cap * (switch_minute - 17940) +
                                  uncapped_at_age_zero * gaussian_minutes(switch_hour, sample.minute / 60.0);
    near(sample.cumulative.raw_advection_sucrose_g, raw, 3e-11);
    near(sample.cumulative.accepted_advection_sucrose_g, accepted, 3e-11);
    near(sample.cumulative.rejected_advection_sucrose_g, raw - accepted, 3e-11);
    near(sample.cumulative.imported_carbon_umol_c, accepted * sucrose_carbon_per_gram, 1e-7);
  }
}

TEST_CASE("A2-012 fruit retains the anthesis clock and exact named sine phase", "[a2-012-fruit]") {
  for (const auto mode : {Forcing::s2_sine21, Forcing::s2_sine25}) {
    const double nominal = mode == Forcing::s2_sine21 ? 21 : 25;
    const std::array phase{0., -1., 0., 1.};
    for (unsigned i = 0; i < phase.size(); ++i) {
      const auto climate = evaluateNamedClimate(mode, 360 * i);
      near(climate.temperature_c, nominal + phase.at(i));
      near(climate.sap_sucrose_mass_fraction, .08 + .038 * phase.at(i));
      near(climate.xylem_potential_mpa, -.3 - .3 * phase.at(i));
      CHECK(climate.ambient_relative_humidity == .75);
    }
    auto passage = control(5760, 7200);
    passage.forcing = mode;
    passage.synthetic_climate.reset();
    passage.parameters.active_b = .9799;
    const auto history = integrateConditionalFruit(passage);
    check_result(passage, history);
    const double one_day = nominal == 21 ? 24.00679329462531 : 27.46536452043560;
    near(history.records.front().activity_hours, 4 * one_day, 1e-9);
    near(history.records.back().activity_hours, 5 * one_day, 1e-9);
    near(history.records.front().degree_days, 4 * (nominal - 3));
    near(history.records.back().degree_days, 5 * (nominal - 3));
    near(history.records.at(360).inputs.climate.temperature_c, nominal - 1);
    near(history.whole_window.transfers.active_sucrose_equivalent_umol,
         active_rate_21 * gaussian_minutes(4 * one_day, 5 * one_day), 1e-8);

    auto off_phase = control(5935, 5936);
    off_phase.forcing = mode;
    off_phase.synthetic_climate.reset();
    const auto late = integrateConditionalFruit(off_phase);
    near(late.records.front().inputs.climate.temperature_c,
         nominal - std::sin(175 * std::numbers::pi / 720));
  }
  near(evaluateNamedClimate(Forcing::s2_sine25, 360).saturation_vapour_pressure_pa, 2985.12706793757);

  for (const auto& [first, second] : {std::pair{21., 31.}, std::pair{31., 21.}}) {
    auto passage = control(2878, 2881);
    knots(passage.synthetic_climate->temperature_c, {{0, first}, {1440, second}, {2880, 21}, {2881, 21}});
    const auto history = integrateConditionalFruit(passage);
    check_result(passage, history);
    REQUIRE(history.daily_and_partial_balances.size() == 2);
    near(history.records.at(2).activity_hours, 57.6);
    near(history.records.at(2).degree_days, 46);
    CHECK(history.records.at(2).inputs.climate.temperature_c == 21);
  }
}

TEST_CASE("A2-012 fruit accepts isolated zero but rejects depletion before the next sample", "[a2-012-fruit]") {
  auto request = control(0, 50);
  set(request.tissue.maintenance_umol_c_per_min, 2);
  const auto terminal = integrateConditionalFruit(request);
  check_result(request, terminal);
  CHECK(terminal.records.back().inventory.*carbon == 0);
  request = control(0, 51);
  set(request.tissue.maintenance_umol_c_per_min, 2);
  CHECK_THROWS(integrateConditionalFruit(request));

  request = control(0, 1);
  request.opening.*carbon = 1;
  set(request.tissue.maintenance_umol_c_per_min, 1);
  CHECK(integrateConditionalFruit(request).records.back().inventory.*carbon == 0);
  request.opening.*carbon = std::nextafter(1.0, 0.0);
  CHECK_THROWS(integrateConditionalFruit(request));
  request.opening.*carbon = 1;
  set(request.tissue.growth_umol_c_per_min, std::ldexp(1.0, -54));
  CHECK_THROWS(integrateConditionalFruit(request));

  request = control(0, 1);
  request.opening.*carbon = 0;
  set(request.tissue.receiving_sucrose_mass_fraction, 0);
  auto probe = quiet;
  probe.tissue.receiving_sucrose_mass_fraction = 0;
  // Match the rounded rate exactly, after the independent passive-transport check.
  const auto passive_carbon = evaluateFruitExchange(probe, 0, {0}).per_minute.imported_carbon_umol_c;
  near(passive_carbon, .0000274285714285714, 0);
  set(request.tissue.growth_umol_c_per_min, passive_carbon);
  const auto neutral = integrateConditionalFruit(request);
  CHECK(neutral.whole_window.closing.*carbon == 0);
  set(request.tissue.maintenance_umol_c_per_min, std::ldexp(1.0, -74));
  CHECK_THROWS(integrateConditionalFruit(request));

  request = control(0, 1);
  request.parameters.active_b = .9799;
  request.opening.*carbon = .02;
  knots(request.tissue.maintenance_umol_c_per_min, {{0, .4}, {.25, 0}, {1, 0}});
  CHECK(.02 + 12 * active_rate_21 * gaussian_minutes(0, 1.0 / 60) - .1 > 0);
  CHECK_THROWS(integrateConditionalFruit(request));

  request = control(0, 1);
  request.opening.*water = .125;
  set(request.tissue.skin_area_cm2, 125);
  set(request.synthetic_climate->saturation_vapour_pressure_pa, 1e6);
  knots(request.synthetic_climate->ambient_relative_humidity, {{0, .49}, {.25, .99}, {1, .99}});
  knots(request.tissue.respiratory_water_g_per_min, {{0, 0}, {.25, .5}, {1, 0}});
  const auto recovered = integrateConditionalFruit(request);
  check_result(request, recovered);
  near(recovered.records.back().inventory.*water, .375);
  near(recovered.whole_window.transfers.evaporated_water_g, .125);
  near(recovered.whole_window.transfers.respiratory_water_g, .375);
  CHECK(recovered.records.back().exchange.per_minute.respiratory_water_g == 0);
}

TEST_CASE("A2-012 fruit rejects a smooth interior carbon minimum despite feasible samples", "[a2-012-fruit]") {
  auto request = control(1440, 1441);
  knots(request.synthetic_climate->temperature_c, {{0, 21}, {1440, 226.2994133586901}, {1441, 226.2994133586901}});
  set(request.synthetic_climate->xylem_potential_mpa, -.001);
  set(request.tissue.fruit_osmotic_mpa, 1);
  set(request.tissue.maintenance_umol_c_per_min, .00012);
  // Integrate the independently simplified raw advection c*(.999-c), where c=exp(-tau*H*H).
  // The inward phloem starts at H=sqrt(-ln(.999)/tau); both terms then have Gaussian antiderivatives.
  const double h_open = std::sqrt(-std::log(.999) / tau);
  const double h_per_minute = 1000.0 / 60;
  const double factor = (.0001146705 * .08 / .92) * sucrose_carbon_per_gram;
  const auto net = [&](double minute) {
    const double h_end = 24 + h_per_minute * minute;
    const auto integrate = [&](double coefficient) {
      const double scale = std::sqrt(coefficient * tau);
      return std::sqrt(std::numbers::pi) / (2 * scale * h_per_minute) *
             (std::erf(scale * h_end) - std::erf(scale * h_open));
    };
    return factor * (.999 * integrate(1) - integrate(2)) - .00012 * minute;
  };
  request.opening.*carbon = .00001;
  CHECK(request.opening.*carbon + net(.25) < 0);
  CHECK(request.opening.*carbon + net(1) > 0);
  CHECK_THROWS(integrateConditionalFruit(request));

  request.opening.*carbon = .00003;
  const auto valid = integrateConditionalFruit(request);
  check_result(request, valid);
  near(valid.records.back().inventory.*carbon, request.opening.*carbon + net(1), 1e-9);
  CHECK_FALSE(valid.records.front().exchange.phloem_open);
  CHECK(valid.records.back().exchange.phloem_open);
}

TEST_CASE("A2-012 fruit enforces the joint physical mass bound throughout forcing changes", "[a2-012-fruit]") {
  auto request = control(0, 1);
  request.opening.*water = .999;
  CHECK_THROWS(integrateConditionalFruit(request));

  request.opening = {1, 0};
  const auto full = integrateConditionalFruit(request);
  check_result(request, full);
  CHECK(full.whole_window.closing.*water == 1);
  CHECK(full.whole_window.transfers.respiratory_water_g == 0);
  request.opening.*carbon = 1e-12;
  CHECK_THROWS(integrateConditionalFruit(request));

  request.opening.*carbon = 0;
  const auto tiny_return = std::ldexp(1.0, -54);
  set(request.tissue.respiratory_water_g_per_min, tiny_return);
  CHECK_THROWS(integrateConditionalFruit(request));
  set(request.tissue.prescribed_fresh_mass_g, std::nextafter(1.0, 2.0));
  const auto headroom = integrateConditionalFruit(request);
  check_result(request, headroom);
  CHECK(headroom.whole_window.transfers.respiratory_water_g == tiny_return);

  set(request.tissue.prescribed_fresh_mass_g, 1);
  knots(request.tissue.respiratory_water_g_per_min,
        {{0, std::numeric_limits<double>::denorm_min()}, {.25, 0}, {1, 0}});
  CHECK_THROWS(integrateConditionalFruit(request));

  request = control(0, 1);
  set(request.tissue.prescribed_fresh_mass_g, carbon_mass);
  request.opening = {0, 1};
  CHECK_NOTHROW(integrateConditionalFruit(request));
  request.opening.*water = std::ldexp(1.0, -71);
  CHECK_THROWS(integrateConditionalFruit(request));

  request = control(0, 3);
  request.opening = {.5, 0};
  const auto last_rate = .5 - tiny_return;
  knots(request.tissue.respiratory_water_g_per_min, {{0, tiny_return}, {1, 0}, {2, last_rate}, {3, 0}});
  const auto exact_touch = integrateConditionalFruit(request);
  check_result(request, exact_touch);
  CHECK(exact_touch.whole_window.closing.*water == 1);
  CHECK(exact_touch.whole_window.transfers.respiratory_water_g == .5);
  request.tissue.respiratory_water_g_per_min.knots.at(1).value = std::ldexp(1.0, -110);
  CHECK_THROWS(integrateConditionalFruit(request));
  set(request.tissue.prescribed_fresh_mass_g, std::nextafter(1.0, 2.0));
  CHECK_NOTHROW(integrateConditionalFruit(request));

  request = control(0, 1);
  knots(request.tissue.prescribed_fresh_mass_g, {{0, 1}, {.25, .75}, {.75, 1}, {1, 1}});
  CHECK_THROWS(integrateConditionalFruit(request));

  request = control(0, 1);
  knots(request.tissue.prescribed_fresh_mass_g, {{0, 1}, {1, .75}});
  CHECK_THROWS(integrateConditionalFruit(request));

  request = control(0, 1);
  request.opening.*water = .75;
  knots(request.tissue.prescribed_fresh_mass_g, {{0, .8}, {.25, 1}, {1, 1}});
  knots(request.tissue.respiratory_water_g_per_min, {{0, .5}, {.25, 0}, {1, 0}});
  CHECK_THROWS(integrateConditionalFruit(request));

  request = control(0, 1);
  knots(request.tissue.prescribed_fresh_mass_g, {{0, 1}, {.25, 1.5}, {1, 1.3}});
  knots(request.tissue.skin_area_cm2, {{0, 1}, {.25, 5}, {1, 4}});
  const auto resized = integrateConditionalFruit(request);
  check_result(request, resized);
  CHECK(resized.records.back().inventory.*water == .8);
  CHECK(resized.records.back().inventory.*carbon == 100);
  CHECK(resized.records.back().inputs.tissue.prescribed_fresh_mass_g == 1.3);
  CHECK(resized.records.back().inputs.tissue.skin_area_cm2 == 4);

  request = control(1440, 1441);
  request.parameters.active_b = .9799;
  request.opening.*water = .9987;
  constexpr double high_temperature = 294.7325511449202; // Q10 activity factor 10000.
  constexpr double respiration = 1925.8566442865522;
  knots(request.synthetic_climate->temperature_c, {{0, 21}, {1440, high_temperature}, {1441, high_temperature}});
  set(request.tissue.maintenance_umol_c_per_min, respiration);
  const auto stock_at = [&](double elapsed) {
    return 100 + 12 * active_rate_21 * gaussian_minutes(24, 24 + 10000 * elapsed / 60) - respiration * elapsed;
  };
  // The maximum C occurs at half a minute, where the shrinking active flux equals respiration.
  CHECK(request.opening.*water + carbon_mass * stock_at(0) < 1);
  CHECK(request.opening.*water + carbon_mass * stock_at(.5) > 1);
  CHECK(request.opening.*water + carbon_mass * stock_at(1) < 1);
  CHECK_THROWS(integrateConditionalFruit(request));

  request.opening.*water = .9986;
  const auto valid_peak = integrateConditionalFruit(request);
  check_result(request, valid_peak);
  near(valid_peak.records.back().inventory.*carbon, stock_at(1), 1e-7);
}

TEST_CASE("A2-012 fruit refines each emitted transfer and each inventory", "[a2-012-fruit]") {
  auto request = control(17940, 18060);
  request.parameters.active_b = .9799;
  const double uncapped_at_zero = .0000085575 * std::exp(.1521);
  set(request.synthetic_climate->xylem_potential_mpa, 2 * uncapped_at_zero / .000019942695652173913);
  set(request.synthetic_climate->ambient_relative_humidity, .75);
  set(request.tissue.receiving_sucrose_mass_fraction, .04);
  set(request.tissue.maintenance_umol_c_per_min, .14);
  set(request.tissue.growth_umol_c_per_min, .1);
  set(request.tissue.respiratory_water_g_per_min, .000005);
  knots(request.synthetic_climate->temperature_c, {{0, 21}, {17970.125, 31}, {18060, 31}});
  knots(request.tissue.skin_area_cm2, {{17940, 1}, {18020.625, .75}, {18060, .75}});
  const std::array controls{Controls{1, 1e-10, 1e-8}, Controls{.5, 1e-11, 1e-9}, Controls{.25, 1e-12, 1e-10}};
  std::array<Result, 3> runs;
  for (std::size_t i = 0; i < controls.size(); ++i) {
    request.controls = controls.at(i);
    runs.at(i) = integrateConditionalFruit(request);
    check_result(request, runs.at(i));
  }
  const auto& fine = runs.back();
  for (const auto& [name, field] : transfer_fields) {
    CAPTURE(name);
    CHECK(fine.records.back().cumulative.*field > 0);
  }
  for (std::size_t i = 0; i < 2; ++i) {
    for (std::size_t j = 0; j < fine.records.size(); ++j) {
      const auto& a = runs.at(i).records.at(j);
      const auto& b = fine.records.at(j);
      CAPTURE(i, a.minute);
      CHECK(a.minute == b.minute);
      for (const auto field : {water, carbon}) near(a.inventory.*field, b.inventory.*field, 1e-8, 1e-6);
      for (const auto& [name, field] : transfer_fields) {
        CAPTURE(name);
        near(a.cumulative.*field, b.cumulative.*field, 1e-8, 1e-6);
      }
    }
  }
}

TEST_CASE("A2-012 fruit validates thermal, physical and forcing domains before stepping", "[a2-012-fruit]") {
  auto probe = quiet;
  probe.climate.temperature_c = -273.15;
  CHECK_THROWS(evaluateFruitExchange(probe, 0, {0}));
  probe = quiet;
  probe.climate.sap_sucrose_mass_fraction = 0;
  CHECK_THROWS(evaluateFruitExchange(probe, 0));
  CHECK_NOTHROW(evaluateFruitExchange(probe, 0, {0}));
  probe.climate.sap_sucrose_mass_fraction = 1;
  CHECK_THROWS(evaluateFruitExchange(probe, 0, {0}));
  probe = quiet;
  probe.climate.ambient_relative_humidity = .991;
  CHECK_THROWS(evaluateFruitExchange(probe, 0));
  probe = quiet;
  probe.tissue.maintenance_umol_c_per_min = -1;
  CHECK_THROWS(evaluateFruitExchange(probe, 0));
  probe = quiet;
  probe.tissue.phloem_osmotic_mpa = std::numeric_limits<double>::quiet_NaN();
  CHECK_THROWS(evaluateFruitExchange(probe, 0));
  CHECK_THROWS(evaluateFruitExchange(quiet, -1));
  CHECK_THROWS(evaluateFruitExchange(quiet, 0, {.5}));
  CHECK_THROWS(evaluateNamedClimate(Forcing::synthetic_piecewise_constant, 0));
  CHECK_THROWS(evaluateNamedClimate(Forcing::s2_sine25, 46 * 1440 + 1));

  auto request = control(60, 61);
  request.synthetic_climate->temperature_c.knots.front().minute = 1;
  CHECK_THROWS(integrateConditionalFruit(request));
  request = control(0, 1);
  request.tissue.skin_area_cm2.unit = "m2";
  CHECK_THROWS(integrateConditionalFruit(request));
  request = control(0, 1);
  knots(request.tissue.skin_area_cm2, {{0, 1}, {.5, 1}, {.5, 1}, {1, 1}});
  CHECK_THROWS(integrateConditionalFruit(request));
  request = control(0, 1);
  request.controls.max_step_min = 0;
  CHECK_THROWS(integrateConditionalFruit(request));
}
