#include "cropsim/research/a2_012_fruit_transport.hpp"

#include <algorithm>
#include <cmath>
#include <numbers>
#include <stdexcept>

#include "a2_012_fruit_transport_detail.hpp"

namespace cropsim::research::a2_012_fruit_transport_v1 {
namespace detail {

void validate_value(double value, Domain domain, const char* name) {
  bool valid = std::isfinite(value);
  switch (domain) {
  case Domain::positive:
    valid = valid && value > 0;
    break;
  case Domain::nonnegative:
    valid = valid && value >= 0;
    break;
  case Domain::temperature:
    valid = valid && value > -kelvin_offset && std::isfinite(activity_rate(value));
    break;
  case Domain::mass_fraction:
    valid = valid && value >= 0 && value < 1;
    break;
  case Domain::humidity:
    valid = valid && value >= 0 && value <= inner_humidity;
    break;
  case Domain::signed_number:
    break;
  }
  if (!valid)
    throw std::invalid_argument(std::string(name) + " is outside the finite fruit transport domain");
}

void validate_parameters(const Parameters& p) {
  if (p.active_b != 0 && p.active_b != active_b_printed)
    throw std::invalid_argument("active_b must be 0 (synthetic inactive) or 0.9799 (printed plateau)");
}

Exchange evaluate_exchange(const ExchangeInputs& inputs, double hours, const Parameters& parameters) {
  const auto& c = inputs.climate;
  const auto& t = inputs.tissue;
  const double exponent = reflection_exponent(hours);
  Exchange e{};
  e.reflection_complement = std::exp(exponent);
  e.reflection = -std::expm1(exponent);
  e.phloem_hydrostatic_mpa = c.xylem_potential_mpa + t.phloem_osmotic_mpa;
  const double xylem_gradient = (c.xylem_potential_mpa - t.fruit_turgor_mpa) + t.fruit_osmotic_mpa;
  const double phloem_gradient = (e.phloem_hydrostatic_mpa - t.fruit_turgor_mpa) -
                                 e.reflection * (t.phloem_osmotic_mpa - t.fruit_osmotic_mpa);
  if (!std::isfinite(xylem_gradient) || !std::isfinite(phloem_gradient) ||
      !std::isfinite(e.phloem_hydrostatic_mpa))
    throw std::invalid_argument("hydraulic gradients exceed the finite fruit transport domain");

  const double area = area_ratio * t.skin_area_cm2;
  const double cp = c.sap_sucrose_mass_fraction;
  auto& r = e.per_minute;
  e.xylem_open = xylem_gradient > 0;
  e.phloem_open = phloem_gradient > 0;
  r.xylem_water_g = (area * (lx_hour / minutes_per_hour)) * std::max(0.0, xylem_gradient);
  r.phloem_water_g = (area * (lp_hour / minutes_per_hour)) * std::max(0.0, phloem_gradient);
  r.evaporated_water_g = (t.skin_area_cm2 * evaporation_coefficient) *
                         (c.saturation_vapour_pressure_pa / 1e6) *
                         (inner_humidity - c.ambient_relative_humidity);
  const double substrate_water = e.reflection_complement * r.phloem_water_g;
  r.uncorrected_advection_sucrose_g = substrate_water * cp;
  r.raw_advection_sucrose_g = substrate_water * (cp / (1 - cp));
  const double cap = (advection_cap * sucrose_g_per_umol) * t.prescribed_fresh_mass_g;
  e.advection_capped = r.raw_advection_sucrose_g > cap;
  r.accepted_advection_sucrose_g = std::min(r.raw_advection_sucrose_g, cap);
  r.rejected_advection_sucrose_g = r.raw_advection_sucrose_g - r.accepted_advection_sucrose_g;
  const double diffusive_gradient = cp - t.receiving_sucrose_mass_fraction;
  e.diffusion_open = diffusive_gradient > 0;
  r.diffused_sucrose_g = (area * (permeability_hour / minutes_per_hour)) * std::max(0.0, diffusive_gradient);
  e.active_enabled = parameters.active_b > 0;
  r.active_sucrose_equivalent_umol =
      (t.prescribed_fresh_mass_g * (active_coefficient * parameters.active_b)) *
      (activity_rate(c.temperature_c) * e.reflection_complement);
  r.active_glucose_umol = r.active_sucrose_equivalent_umol;
  r.active_fructose_umol = r.active_sucrose_equivalent_umol;
  r.imported_carbon_umol_c = carbon_atoms_per_sucrose *
                             ((r.accepted_advection_sucrose_g + r.diffused_sucrose_g) / sucrose_g_per_umol +
                              r.active_sucrose_equivalent_umol);
  r.respiratory_water_g = t.respiratory_water_g_per_min;
  r.maintenance_carbon_umol_c = t.maintenance_umol_c_per_min;
  r.growth_carbon_umol_c = t.growth_umol_c_per_min;
  for (const auto& field : transfer_fields)
    if (!std::isfinite(r.*field.value))
      throw std::invalid_argument(std::string(field.name) + " rate is not finite");
  if (!std::isfinite(net_water(r).value()) || !std::isfinite(net_carbon(r).value()))
    throw std::invalid_argument("net exchange rates are not finite");
  return e;
}

} // namespace detail

Exchange evaluateFruitExchange(const ExchangeInputs& inputs, double activity_hours,
                               const Parameters& parameters) {
  using namespace detail;
  validate_parameters(parameters);
  validate_value(activity_hours, Domain::nonnegative, "activity_hours");
  for (const auto& f : climate_fields) validate_value(inputs.climate.*f.value, f.domain, f.name);
  for (const auto& f : tissue_fields) validate_value(inputs.tissue.*f.value, f.domain, f.name);
  if (parameters.active_b > 0 && inputs.climate.sap_sucrose_mass_fraction == 0)
    throw std::invalid_argument("sap_sucrose_mass_fraction must be positive with active uptake");
  return evaluate_exchange(inputs, activity_hours, parameters);
}

Climate evaluateNamedClimate(Forcing forcing, double minute) {
  double nominal;
  double end;
  switch (forcing) {
  case Forcing::s2_sine21:
    nominal = 21;
    end = 55 * detail::minutes_per_day;
    break;
  case Forcing::s2_sine25:
    nominal = 25;
    end = 46 * detail::minutes_per_day;
    break;
  default:
    throw std::invalid_argument("a named sine forcing is required");
  }
  if (!std::isfinite(minute) || minute < 0 || minute > end)
    throw std::invalid_argument("named sine minute lies outside its anthesis history and horizon");
  const double phase = std::fmod(minute, detail::minutes_per_day);
  // An equivalent periodic form of sin(2*pi*(minute+720)/1440) avoids large phase arguments.
  const double sine = phase == 0 || phase == 720 ? 0 : -std::sin((2 * std::numbers::pi / 1440) * phase);
  const double t = nominal + sine;
  return {t, .08 + .038 * sine, -.3 - .3 * sine, .75, detail::saturation_pressure(t)};
}

} // namespace cropsim::research::a2_012_fruit_transport_v1
