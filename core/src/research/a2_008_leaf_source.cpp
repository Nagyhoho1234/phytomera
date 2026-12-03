#include "cropsim/research/a2_008_leaf_source.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>

namespace cropsim::research::a2_008_leaf_source_v1 {
namespace {

constexpr double seconds_per_hour = 3600.0;
constexpr double co2_mg_per_umol = 0.044010;
constexpr double ch2o_mg_per_co2_mg = 0.682;

bool in_range(double value, double maximum) {
  return value >= 0.0 && value <= maximum;
}

void validate(const LeafInput& input) {
  if (!std::isfinite(input.absorbed_par_umol_photons_m2_s) || input.absorbed_par_umol_photons_m2_s < 0.0)
    throw std::invalid_argument("absorbed PAR must be finite and nonnegative");
  if (!std::isfinite(input.active_area_m2) || input.active_area_m2 < 0.0)
    throw std::invalid_argument("active area must be finite and nonnegative");
  if (!in_range(input.photoperiod_hours, 24.0))
    throw std::invalid_argument("photoperiod must be in [0, 24] hours");
  if (!in_range(input.remaining_photosynthesis_fraction, 1.0))
    throw std::invalid_argument("remaining photosynthesis fraction must be in [0, 1]");
  if (!in_range(input.quantum_efficiency_umol_co2_per_umol_photons, 1.0))
    throw std::invalid_argument("quantum efficiency must be in [0, 1]");
  if (!in_range(input.convexity, 1.0)) throw std::invalid_argument("convexity must be in [0, 1]");
  if (!std::isfinite(input.saturation_umol_co2_m2_s) || input.saturation_umol_co2_m2_s <= 0.0)
    throw std::invalid_argument("saturation rate must be finite and positive");
}

double representable_positive(double value, const char* message) {
  if (value == 0.0 || !std::isfinite(value)) throw std::overflow_error(message);
  return value;
}

// Keep positive values normalized until each output is rounded. A subnormal
// rate can have low precision in the result while still driving a normal amount.
struct ScaledPositive {
  int exponent = 0;
  double mantissa;
  double residual = 0.0;

  explicit ScaledPositive(double factor) : mantissa(std::frexp(factor, &exponent)) {}

  bool operator<(const ScaledPositive& other) const {
    if (exponent != other.exponent) return exponent < other.exponent;
    if (mantissa != other.mantissa) return mantissa < other.mantissa;
    return residual < other.residual;
  }

  double ratio_to(const ScaledPositive& other) const {
    return std::scalbn(mantissa / other.mantissa, exponent - other.exponent);
  }

  void multiply(double factor) {
    int factor_exponent;
    const double factor_mantissa = std::frexp(factor, &factor_exponent);
    exponent += factor_exponent;
    const double product = mantissa * factor_mantissa;
    normalize(product, std::fma(mantissa, factor_mantissa, -product) + residual * factor_mantissa);
  }

  void divide(double divisor) {
    const double quotient = mantissa / divisor;
    normalize(quotient, (std::fma(-quotient, divisor, mantissa) + residual) / divisor);
  }

  double value(const char* message) const {
    constexpr int min_normal_exponent = std::numeric_limits<double>::min_exponent;
    if (exponent >= min_normal_exponent)
      return representable_positive(std::scalbn(mantissa, exponent), message);

    // At a subnormal midpoint, the residual determines which adjacent
    // representable result to use. Rounding the mantissa alone can lose it.
    constexpr int subnormal_unit_exponent = min_normal_exponent - std::numeric_limits<double>::digits;
    const double units = std::scalbn(mantissa, exponent - subnormal_unit_exponent);
    double rounded = std::nearbyint(units);
    if (std::abs(units - rounded) == 0.5 && residual != 0.0)
      rounded = residual > 0.0 ? std::ceil(units) : std::floor(units);
    return representable_positive(std::scalbn(rounded, subnormal_unit_exponent), message);
  }

 private:
  void normalize(double fraction, double error) {
    const double rounded = fraction + error;
    int adjustment;
    mantissa = std::frexp(rounded, &adjustment);
    residual = std::scalbn((fraction - rounded) + error, -adjustment);
    exponent += adjustment;
  }
};

ScaledPositive potential_rate(const ScaledPositive& photon_limited_rate, double saturation_rate,
                              double convexity) {
  const ScaledPositive saturation(saturation_rate);
  auto lo = std::min(photon_limited_rate, saturation);
  if (convexity == 1.0) return lo;

  const auto& hi = std::max(photon_limited_rate, saturation);
  const double ratio = lo.ratio_to(hi);
  double denominator = 1.0 + ratio;
  if (convexity != 0.0) {
    const double root = std::hypot(1.0 - ratio, 2.0 * std::sqrt((1.0 - convexity) * ratio));
    denominator = (denominator + root) * 0.5;
  }
  lo.divide(std::max(1.0, denominator));
  return lo;
}

} // namespace

LeafResult evaluate_day(const LeafInput& input) {
  validate(input);
  LeafResult result{};

  const double light = input.absorbed_par_umol_photons_m2_s;
  const double efficiency = input.quantum_efficiency_umol_co2_per_umol_photons;
  if (light == 0.0 || efficiency == 0.0) return result;

  ScaledPositive photon_limited_rate(light);
  photon_limited_rate.multiply(efficiency);
  photon_limited_rate.value("positive photon-limited rate is not representable");

  auto conversion = potential_rate(photon_limited_rate, input.saturation_umol_co2_m2_s, input.convexity);
  result.potential_umol_co2_m2_s = conversion.value("positive potential leaf rate is not representable");
  if (input.remaining_photosynthesis_fraction == 0.0) return result;

  conversion.multiply(input.remaining_photosynthesis_fraction);
  result.adjusted_umol_co2_m2_s = conversion.value("positive adjusted leaf rate is not representable");
  if (input.active_area_m2 == 0.0 || input.photoperiod_hours == 0.0) return result;

  conversion.multiply(input.active_area_m2);
  conversion.multiply(input.photoperiod_hours);
  conversion.multiply(seconds_per_hour);
  result.assimilated_co2_umol = conversion.value("assimilated CO2 in umol is not representable");

  conversion.multiply(co2_mg_per_umol);
  result.assimilated_co2_mg = conversion.value("assimilated CO2 in mg is not representable");

  conversion.multiply(ch2o_mg_per_co2_mg);
  result.gross_ch2o_mg = conversion.value("gross CH2O in mg is not representable");
  return result;
}

} // namespace cropsim::research::a2_008_leaf_source_v1
