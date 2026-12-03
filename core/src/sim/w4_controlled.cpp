#include "cropsim/sim/w4_controlled.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <initializer_list>
#include <stdexcept>
#include <utility>

#include "research/a2_008_growth_detail.hpp"
#include "w4_controlled_detail.hpp"

namespace cropsim::sim::w4_controlled_v1 {
namespace {

using research::a2_008_internode_experiment_v1::growth_detail::AmountSum;

constexpr double footprint_m2 = 1.0 / 35.0;
constexpr double extinction = 0.65;
constexpr std::array<double, 3> wavelength_nm{450, 550, 660};
constexpr std::array<double, 3> photon_fraction{0.12, 0.09, 0.79};
constexpr double avogadro_per_mol = 6.02214076e23;
constexpr double planck_j_s = 6.62607015e-34;
constexpr double light_speed_m_s = 299792458;
constexpr double quantum_slope = 0.06;
constexpr double co2_mg_per_umol = 0.044010;
constexpr double ch2o_mg_per_co2_mg = 0.682;

constexpr double photon_energy_mj_per_mol() {
  double reciprocal_wavelength_m = 0.0;
  for (std::size_t i = 0; i < wavelength_nm.size(); ++i)
    reciprocal_wavelength_m += photon_fraction[i] / (wavelength_nm[i] * 1e-9);
  return avogadro_per_mol * planck_j_s * light_speed_m_s * reciprocal_wavelength_m * 1e-6;
}

constexpr double mj_per_mol = photon_energy_mj_per_mol();
constexpr double beer_eta = (1e6 / mj_per_mol) * quantum_slope * co2_mg_per_umol * ch2o_mg_per_co2_mg;

void nonnegative(double value, const char* field) {
  if (!std::isfinite(value) || value < 0.0)
    throw std::invalid_argument(std::string(field) + " must be finite and nonnegative");
}

double checked_positive(double value, const char* field) {
  if (!std::isfinite(value) || value <= 0.0)
    throw std::overflow_error(std::string(field) + " is not a representable positive amount");
  return value;
}

// Scale the operands together to avoid losing tiny factors before the full product is known.
double product(std::initializer_list<double> factors, const char* field) {
  double mantissa = 1.0;
  int exponent = 0;
  for (const double factor : factors) {
    if (factor == 0.0) return 0.0;
    int scale;
    mantissa *= std::frexp(factor, &scale);
    exponent += scale;
  }
  return checked_positive(std::scalbn(mantissa, exponent), field);
}

double horizontal_projection(const plant::optics::Beam& beam) {
  // The shared optical provider has already validated each direction and PPFD.
  const auto& d = beam.toward_light;
  if (d.z <= 0.0) return 0.0;
  const double scale = std::max({std::abs(d.x), std::abs(d.y), d.z});
  const double z = d.z / scale;
  return checked_positive(z / std::hypot(d.x / scale, d.y / scale, z), "horizontal beam projection");
}

double incident_dose(const plant::ProfileConfig& config, const plant::DayInput& forcing,
                     std::span<const double> prescribed) {
  AmountSum dose;
  if (config.light_mode == plant::LightMode::prescribed_absorbed) {
    if (prescribed.size() != forcing.intervals.size())
      throw std::invalid_argument("prescribed light requires an independent incident dose for each interval");
    for (const double value : prescribed) {
      nonnegative(value, "prescribed incident dose");
      dose.add(value);
    }
  } else {
    if (!prescribed.empty()) throw std::invalid_argument("geometry mode derives incident dose from beams");
    for (const auto& interval : forcing.intervals)
      for (const auto& beam : interval.beams)
        dose.add(product({beam.normal_par_umol_photons_m2_s, horizontal_projection(beam),
                          interval.end_hour - interval.start_hour, 0.0036}, "incident dose"));
  }
  return dose.total();
}

void require_load_preflight(const plant::State& prior) {
  if (prior.day == 27 && prior.organs.size() >= 34) {
    const auto& fruit = prior.organs[33];
    const auto& support = prior.organs[17];
    const auto& stem = prior.organs[15];
    if (fruit.id == 34 && fruit.kind == plant::OrganKind::fruit && fruit.birth_day == 25 &&
        fruit.attached && !fruit.ripe && fruit.structural_dm_mg > 0.0 && fruit.slot == 1 &&
        fruit.parent_id == 18 && fruit.axis_id == 0 && fruit.rank == 6 &&
        support.id == 18 && support.kind == plant::OrganKind::truss_support && support.attached &&
        support.parent_id == 16 && support.axis_id == 0 && support.rank == 6 &&
        stem.id == 16 && stem.kind == plant::OrganKind::internode && stem.attached &&
        stem.axis_id == 0 && stem.rank == 6)
      return;
  }
  throw std::invalid_argument("day 28: load reduction requires positive attached green fruit 34 set on day 25"
                              " under main-axis support 18 at close of day 27");
}

} // namespace

BeerDiagnostics evaluate_beer_source(double incident_par_mol_m2, double opening_lamina_area_m2) {
  nonnegative(incident_par_mol_m2, "incident dose");
  nonnegative(opening_lamina_area_m2, "opening lamina area");
  const double incident = product({incident_par_mol_m2, mj_per_mol}, "incident PAR energy");
  // For optical depth >= 40 the intercept is already indistinguishable from one at double precision.
  constexpr double optical_depth_per_m2 = extinction / footprint_m2;
  const double fraction = opening_lamina_area_m2 >= 40.0 / optical_depth_per_m2
                              ? 1.0 : -std::expm1(-opening_lamina_area_m2 * optical_depth_per_m2);
  const double intercepted = product({incident, footprint_m2, fraction}, "Beer-intercepted PAR energy");
  return {incident, intercepted, product({intercepted, beer_eta}, "Beer gross substrate")};
}

DayResult advance_day(const plant::ProfileConfig& config, const plant::State& opening,
                      const plant::DayInput& forcing, Operators operators,
                      std::span<const double> prescribed_incident_par_mol_m2) {
  detail::demand_rule_name(operators.demand);
  detail::source_rule_name(operators.source);
  SourceDiagnostics source;
  const auto select_gross = [&](const plant::State& post_management, const plant::DayDiagnostics& diagnostics) {
    AmountSum area;
    for (const auto& organ : post_management.organs) area.add(plant::intrinsic_lamina_area_m2(organ));
    source.beer_opening_lamina_area_m2 = area.total();
    const double dose = incident_dose(config, forcing, prescribed_incident_par_mol_m2);
    static_cast<BeerDiagnostics&>(source) = evaluate_beer_source(dose, source.beer_opening_lamina_area_m2);
    source.leaf_model_gross_ch2o_mg = diagnostics.gross_ch2o_mg;
    return operators.source == SourceRule::linear_beer_quantum_slope
               ? source.beer_model_gross_ch2o_mg : source.leaf_model_gross_ch2o_mg;
  };
  auto result = plant::detail::advance_with_operators(config, opening, forcing,
                                                      operators.demand == DemandRule::absolute_headroom,
                                                      select_gross);
  return {std::move(result), source};
}

RunResult run_to(const Scenario& scenario, unsigned target_day) {
  return detail::run_checked(scenario, target_day, {});
}

namespace detail {

RunResult run_checked(const Scenario& scenario, unsigned target_day, const ReplayCheck& check) {
  const auto& base = scenario.plant_scenario();
  RunResult result;
  result.source_days.reserve(std::min<std::size_t>(target_day, base.days.size()));
  plant::detail::PrefixObserver observe;
  if (check)
    observe = [&](const plant::State& state, const plant::DayDiagnostics* diagnostics) {
      check(state, diagnostics, diagnostics ? &result.source_days.back() : nullptr);
    };
  result.plant = plant::detail::run_prefix(
      base, target_day,
      [&](const plant::ProfileConfig& config, const plant::State& opening, const plant::DayInput& forcing) {
        if (!forcing.events.empty()) require_load_preflight(opening);
        auto day = advance_day(config, opening, forcing, scenario.operators());
        result.source_days.push_back(day.source);
        return std::move(day.plant);
      }, observe);
  return result;
}

const char* demand_rule_name(DemandRule rule) {
  switch (rule) {
  case DemandRule::absolute_headroom: return "absolute-headroom";
  case DemandRule::daily_increment: return "daily-increment";
  }
  throw std::invalid_argument("unknown controlled demand rule");
}

const char* source_rule_name(SourceRule rule) {
  switch (rule) {
  case SourceRule::linear_beer_quantum_slope: return "linear-beer-quantum-slope";
  case SourceRule::patch_leaf_response: return "patch-leaf-response";
  }
  throw std::invalid_argument("unknown controlled source rule");
}

Json resolved_source_parameters() {
  return {
      {"spectrum",
       {{"wavelength_nm", wavelength_nm},
        {"photon_fraction", photon_fraction},
        {"origin", "Butturini B p. 5"},
        {"confidence", "M fractions; D representative wavelengths"}}},
      {"energy_conversion",
       {{"avogadro_per_mol", avogadro_per_mol},
        {"planck_j_s", planck_j_s},
        {"light_speed_m_s", light_speed_m_s},
        {"mj_per_mol_photons", mj_per_mol},
        {"origin", "Exact SI constants; W4_CONTROLLED_COMPARISON_CONTRACT.md v1 fixed spectrum"}}},
      {"linear_beer_quantum_slope",
       {{"plant_footprint_m2", footprint_m2},
        {"extinction_coefficient", extinction},
        {"stress_fraction", 1.0},
        {"quantum_slope_umol_co2_per_umol_photons", quantum_slope},
        {"co2_mg_per_umol", co2_mg_per_umol},
        {"ch2o_mg_per_co2_mg", ch2o_mg_per_co2_mg},
        {"eta_mg_ch2o_per_mj_intercepted_par", beer_eta},
        {"reserve_multiplier", false},
        {"origin", "A2-008 p. 5 and supplement pp. 7–8; W4_CONTROLLED_COMPARISON_CONTRACT.md v1"},
        {"confidence", "M slope and conversion; D footprint, interception and linear response"}}},
      {"patch_leaf_response",
       {{"parameters", "implementation.resolved_parameters.leaf_response"},
        {"reserve_multiplier", true},
        {"origin", "W4_FULL_PLANT_CONTRACT.md"}}},
      {"design_provenance", "W4_CONTROLLED_COMPARISON_CONTRACT.md v1"}};
}

} // namespace detail
} // namespace cropsim::sim::w4_controlled_v1
