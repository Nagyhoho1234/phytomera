#pragma once

#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#include "cropsim/research/a2_012_fruit_transport.hpp"

namespace cropsim::research::a2_012_fruit_transport_v1::detail {

inline constexpr double area_ratio = .0163;
inline constexpr double phloem_conductivity_multiplier = 2.814;
inline constexpr double phloem_conductivity_base = .15;
inline constexpr double xylem_conductivity_ratio = .22;
inline constexpr double lp_hour = phloem_conductivity_base * phloem_conductivity_multiplier;
inline constexpr double lx_hour = xylem_conductivity_ratio * lp_hour;
inline constexpr double permeability_hour = .000036;
inline constexpr double reflection_tau = .00000169;
inline constexpr double q10 = 1.4;
inline constexpr double advection_cap = .025;
inline constexpr double sucrose_g_per_umol = 342.3 / 1e6;
inline constexpr double active_coefficient = .0167;
inline constexpr double active_b_printed = .9799;
inline constexpr double inner_humidity = .99;
inline constexpr double evaporation_coefficient = .008;
inline constexpr double carbon_atoms_per_sucrose = 12;
inline constexpr double carbon_g_per_umol = 12e-6;
inline constexpr double minutes_per_day = 1440;
inline constexpr double minutes_per_hour = 60;
inline constexpr double kelvin_offset = 273.15;
inline constexpr double activity_reference_c = 21;
inline constexpr double activity_q10_delta_c = 10;
inline constexpr double degree_day_base_c = 3;

inline double activity_rate(double temperature_c) {
  return std::exp(std::log(q10) * ((temperature_c - activity_reference_c) / activity_q10_delta_c));
}

inline double reflection_exponent(double hours) {
  return -(reflection_tau * hours) * hours;
}

inline double saturation_pressure(double t) {
  const double k = t + kelvin_offset;
  return std::exp(-5800.2206 / k + 1.3914993 - .048640239 * k + .000041764768 * k * k -
                  .000000014452093 * k * k * k + 6.5459673 * std::log(k));
}

enum class Domain { positive, nonnegative, temperature, mass_fraction, humidity, signed_number };

template <typename Values, typename SeriesSet> struct DriverField {
  const char* name;
  const char* unit;
  Domain domain;
  double Values::* value;
  Series SeriesSet::* series;
};

inline constexpr std::array climate_fields{
    DriverField<Climate, SyntheticClimateSeries>{"temperature_c", "degC", Domain::temperature,
                                                 &Climate::temperature_c,
                                                 &SyntheticClimateSeries::temperature_c},
    DriverField<Climate, SyntheticClimateSeries>{"sap_sucrose_mass_fraction", "g_sucrose/g_sap",
                                                 Domain::mass_fraction, &Climate::sap_sucrose_mass_fraction,
                                                 &SyntheticClimateSeries::sap_sucrose_mass_fraction},
    DriverField<Climate, SyntheticClimateSeries>{"xylem_potential_mpa", "MPa", Domain::signed_number,
                                                 &Climate::xylem_potential_mpa,
                                                 &SyntheticClimateSeries::xylem_potential_mpa},
    DriverField<Climate, SyntheticClimateSeries>{"ambient_relative_humidity", "1", Domain::humidity,
                                                 &Climate::ambient_relative_humidity,
                                                 &SyntheticClimateSeries::ambient_relative_humidity},
    DriverField<Climate, SyntheticClimateSeries>{"saturation_vapour_pressure_pa", "Pa", Domain::positive,
                                                 &Climate::saturation_vapour_pressure_pa,
                                                 &SyntheticClimateSeries::saturation_vapour_pressure_pa},
};

inline constexpr std::array tissue_fields{
    DriverField<Tissue, TissueSeries>{"prescribed_fresh_mass_g", "g_FW/fruit", Domain::positive,
                                      &Tissue::prescribed_fresh_mass_g,
                                      &TissueSeries::prescribed_fresh_mass_g},
    DriverField<Tissue, TissueSeries>{"skin_area_cm2", "cm2/fruit", Domain::positive, &Tissue::skin_area_cm2,
                                      &TissueSeries::skin_area_cm2},
    DriverField<Tissue, TissueSeries>{"fruit_turgor_mpa", "MPa", Domain::nonnegative,
                                      &Tissue::fruit_turgor_mpa, &TissueSeries::fruit_turgor_mpa},
    DriverField<Tissue, TissueSeries>{"fruit_osmotic_mpa", "MPa", Domain::nonnegative,
                                      &Tissue::fruit_osmotic_mpa, &TissueSeries::fruit_osmotic_mpa},
    DriverField<Tissue, TissueSeries>{"phloem_osmotic_mpa", "MPa", Domain::nonnegative,
                                      &Tissue::phloem_osmotic_mpa, &TissueSeries::phloem_osmotic_mpa},
    DriverField<Tissue, TissueSeries>{"receiving_sucrose_mass_fraction", "g_sucrose/g_solution",
                                      Domain::mass_fraction, &Tissue::receiving_sucrose_mass_fraction,
                                      &TissueSeries::receiving_sucrose_mass_fraction},
    DriverField<Tissue, TissueSeries>{"maintenance_umol_c_per_min", "umol_C/fruit/min", Domain::nonnegative,
                                      &Tissue::maintenance_umol_c_per_min,
                                      &TissueSeries::maintenance_umol_c_per_min},
    DriverField<Tissue, TissueSeries>{"growth_umol_c_per_min", "umol_C/fruit/min", Domain::nonnegative,
                                      &Tissue::growth_umol_c_per_min, &TissueSeries::growth_umol_c_per_min},
    DriverField<Tissue, TissueSeries>{"respiratory_water_g_per_min", "g_water/fruit/min", Domain::nonnegative,
                                      &Tissue::respiratory_water_g_per_min,
                                      &TissueSeries::respiratory_water_g_per_min},
};

struct TransferField {
  const char* name;
  const char* unit;
  double Transfers::* value;
};
inline constexpr std::array transfer_fields{
    TransferField{"xylem_water_g", "g_water/fruit", &Transfers::xylem_water_g},
    TransferField{"phloem_water_g", "g_water/fruit", &Transfers::phloem_water_g},
    TransferField{"evaporated_water_g", "g_water/fruit", &Transfers::evaporated_water_g},
    TransferField{"respiratory_water_g", "g_water/fruit", &Transfers::respiratory_water_g},
    TransferField{"uncorrected_advection_sucrose_g", "g_sucrose/fruit",
                  &Transfers::uncorrected_advection_sucrose_g},
    TransferField{"raw_advection_sucrose_g", "g_sucrose/fruit", &Transfers::raw_advection_sucrose_g},
    TransferField{"accepted_advection_sucrose_g", "g_sucrose/fruit",
                  &Transfers::accepted_advection_sucrose_g},
    TransferField{"rejected_advection_sucrose_g", "g_sucrose/fruit",
                  &Transfers::rejected_advection_sucrose_g},
    TransferField{"diffused_sucrose_g", "g_sucrose/fruit", &Transfers::diffused_sucrose_g},
    TransferField{"active_sucrose_equivalent_umol", "umol_sucrose_equivalent/fruit",
                  &Transfers::active_sucrose_equivalent_umol},
    TransferField{"active_glucose_umol", "umol_glucose/fruit", &Transfers::active_glucose_umol},
    TransferField{"active_fructose_umol", "umol_fructose/fruit", &Transfers::active_fructose_umol},
    TransferField{"imported_carbon_umol_c", "umol_C/fruit", &Transfers::imported_carbon_umol_c},
    TransferField{"maintenance_carbon_umol_c", "umol_C/fruit", &Transfers::maintenance_carbon_umol_c},
    TransferField{"growth_carbon_umol_c", "umol_C/fruit", &Transfers::growth_carbon_umol_c},
};

// A nonoverlapping expansion of dyadic terms. Keep the exponent out of each
// fraction so an exact low term can survive below the binary64 subnormal range.
class Sum {
 public:
  void add(double amount) {
    if (!std::isfinite(amount)) throw std::invalid_argument("nonfinite accumulated fruit transport");
    grow(term(amount));
  }

  void add_scaled(const Sum& other, double factor) {
    if (!std::isfinite(factor)) throw std::invalid_argument("nonfinite fruit transport scale");
    add_scaled(other, term(factor));
  }

  void add_scaled(const Sum& other, const Sum& factor) {
    for (const auto& tail : factor.tails_) add_scaled(other, tail);
    add_scaled(other, factor.leading_);
  }

  double value() const {
    const auto [low, high] = bracket();
    if (low == high) return low;
    const bool finite_low = std::isfinite(low);
    const double anchor = finite_low ? low : high;
    constexpr double top_ulp = 0x1p971;
    const double gap = std::isfinite(low) && std::isfinite(high) ? high - low : top_ulp;
    auto delta = difference_from(anchor);
    delta.add_product(term(gap), term(finite_low ? -.5 : .5));
    const bool midpoint_odd = delta.sign() == 0 && (std::bit_cast<std::uint64_t>(low) & 1);
    return delta.sign() > 0 || midpoint_odd ? high : low;
  }

  double bound(bool upper) const { return bracket()[upper ? 1 : 0]; }

  bool operator==(const Sum&) const = default;

 private:
  struct Term {
    double fraction = 0;
    int exponent = 0;
    bool operator==(const Term&) const = default;
  };

  static Term term(double fraction, int exponent = 0) {
    if (fraction == 0) return {};
    int shift = 0;
    const double mantissa = std::frexp(fraction, &shift);
    return {mantissa, exponent + shift};
  }

  // Error-free addition aligned at a normal exponent. Beyond 54 places the
  // smaller term is strictly inside the rounding cell of the larger one.
  static std::array<Term, 2> add_terms(Term a, Term b) {
    if (a.fraction == 0) return {b, {}};
    if (b.fraction == 0) return {a, {}};
    if (a.exponent < b.exponent) std::swap(a, b);
    const int shift = a.exponent - b.exponent;
    if (shift > std::numeric_limits<double>::digits + 1) return {a, b};
    const double aligned = std::scalbn(b.fraction, -shift);
    const double high = a.fraction + aligned;
    const double low = std::abs(a.fraction) >= std::abs(aligned) ? (a.fraction - high) + aligned
                                                                 : (aligned - high) + a.fraction;
    return {term(high, a.exponent), term(low, a.exponent)};
  }

  void grow(Term amount) {
    if (amount.fraction == 0) return;
    std::size_t written = 0;
    for (const auto tail : tails_) {
      const auto [high, low] = add_terms(amount, tail);
      amount = high;
      if (low.fraction != 0) tails_[written++] = low;
    }
    const auto [high, low] = add_terms(amount, leading_);
    tails_.resize(written);
    if (low.fraction != 0) tails_.push_back(low);
    leading_ = high;
    if (leading_.fraction == 0 && !tails_.empty()) {
      leading_ = tails_.back();
      tails_.pop_back();
    }
  }

  void add_scaled(const Sum& other, Term factor) {
    for (const auto& tail : other.tails_) add_product(tail, factor);
    add_product(other.leading_, factor);
  }

  void add_product(Term a, Term b) {
    if (a.fraction == 0 || b.fraction == 0) return;
    if (b.fraction == .5 && b.exponent == 1) {
      grow(a);
    } else if (b.fraction == -.5 && b.exponent == 1) {
      grow({-a.fraction, a.exponent});
    } else {
      const double high = a.fraction * b.fraction;
      const double low = std::fma(a.fraction, b.fraction, -high);
      const int exponent = a.exponent + b.exponent;
      grow(term(low, exponent));
      grow(term(high, exponent));
    }
  }

  int sign() const { return (leading_.fraction > 0) - (leading_.fraction < 0); }

  std::array<double, 2> bracket() const {
    // When cancellation leaves sparse adjacent bits, the leading term alone can
    // be many ulps away. Fold the low terms into the estimate before comparing it.
    Term estimate;
    for (const auto& tail : tails_) estimate = add_terms(estimate, tail)[0];
    estimate = add_terms(estimate, leading_)[0];
    double endpoint = std::scalbn(estimate.fraction, estimate.exponent);
    if (tails_.empty() && (leading_.fraction == 0 || std::isnormal(endpoint))) return {endpoint, endpoint};
    if (!std::isfinite(endpoint)) {
      endpoint = adjacent(endpoint, endpoint > 0 ? -1 : 1);
    }
    const int direction = difference_from(endpoint).sign();
    if (direction == 0) return {endpoint, endpoint};
    for (;;) {
      const auto neighbor = adjacent(endpoint, direction);
      if (!std::isfinite(neighbor))
        return direction > 0 ? std::array{endpoint, neighbor} : std::array{neighbor, endpoint};
      const int neighbor_direction = difference_from(neighbor).sign();
      if (neighbor_direction == 0) return {neighbor, neighbor};
      if (neighbor_direction != direction)
        return direction > 0 ? std::array{endpoint, neighbor} : std::array{neighbor, endpoint};
      endpoint = neighbor;
    }
  }

  Sum difference_from(double endpoint) const {
    auto difference = *this;
    difference.add(-endpoint);
    return difference;
  }

  static double adjacent(double endpoint, int direction) {
    constexpr auto inf = std::numeric_limits<double>::infinity();
    return std::nextafter(endpoint, direction > 0 ? inf : -inf);
  }

  Term leading_;
  // Most operations have a single term. Keep that leading term inline.
  std::vector<Term> tails_;
};

inline Sum signed_water(double xylem, double phloem, double respiratory, double evaporation) {
  Sum result;
  for (const double rate : {xylem, phloem, respiratory, -evaporation}) result.add(rate);
  return result;
}

inline Sum signed_carbon(double imported, double maintenance, double growth) {
  Sum result;
  for (const double rate : {imported, -maintenance, -growth}) result.add(rate);
  return result;
}

inline Sum net_water(const Transfers& t) {
  return signed_water(t.xylem_water_g, t.phloem_water_g, t.respiratory_water_g, t.evaporated_water_g);
}
inline Sum net_carbon(const Transfers& t) {
  return signed_carbon(t.imported_carbon_umol_c, t.maintenance_carbon_umol_c, t.growth_carbon_umol_c);
}

void validate_value(double value, Domain domain, const char* name);
void validate_parameters(const Parameters& parameters);
// Used after pre-validating prescribed inputs and supported parameter choices.
Exchange evaluate_exchange(const ExchangeInputs& inputs, double activity_hours, const Parameters& parameters);

} // namespace cropsim::research::a2_012_fruit_transport_v1::detail
