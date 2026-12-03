#include "cropsim/research/a2_008_internode.hpp"

#include <algorithm>
#include <cmath>
#include <limits>
#include <stdexcept>
#include <unordered_set>

#include "a2_008_growth_detail.hpp"

namespace cropsim::research::a2_008_internode_experiment_v1 {
namespace {

constexpr double growth_base_c = 5.7;

double finite_result(double value, const char* message) {
  if (!std::isfinite(value)) throw std::overflow_error(message);
  return value;
}

void validate_organ(const OrganInput& organ) {
  if (organ.rank == 0) throw std::invalid_argument("internode rank must be positive");
  if (!std::isfinite(organ.age_degree_days) || organ.age_degree_days < 0.0)
    throw std::invalid_argument("internode age must be finite and nonnegative");
  if (!std::isfinite(organ.maximum_structural_dm_mg) || organ.maximum_structural_dm_mg <= 0.0 ||
      !std::isfinite(organ.structural_dm_mg) || organ.structural_dm_mg < 0.0 ||
      organ.structural_dm_mg > organ.maximum_structural_dm_mg)
    throw std::invalid_argument(
        "internode structure must be finite and within [0, maximum], with positive maximum");
  if (!std::isfinite(organ.peak_age_degree_days) || organ.peak_age_degree_days < 0.0 ||
      !std::isfinite(organ.end_age_degree_days) || organ.peak_age_degree_days >= organ.end_age_degree_days)
    throw std::invalid_argument("internode thermal ages must be finite and satisfy 0 <= peak < end");
  if (!std::isfinite(organ.cost_mg_ch2o_per_mg_structural_dm) ||
      organ.cost_mg_ch2o_per_mg_structural_dm <= 0.0)
    throw std::invalid_argument("internode formation cost must be finite and positive");
}

} // namespace

namespace growth_detail {
namespace {

// Evaluate log(1 + x) - x without losing its quadratic term near zero.
double log1p_minus_x(double x) {
  if (std::abs(x) > 0.01) return std::log1p(x) - x;
  return x * x * (-0.5 + x * (1.0 / 3.0 + x * (-0.25 + x * (0.2 + x * (-1.0 / 6.0 + x / 7.0)))));
}

double log_age_ratio(double age, double reference_age) {
  const double ratio = age / reference_age;
  if (ratio >= std::numeric_limits<double>::min()) return std::log(ratio);
  return std::log(age) - std::log(reference_age);
}

double log_potential_fraction(double age, double end, double gap) {
  const double remaining = end - age;
  const double x = remaining / gap;
  const double exponent = end / gap;
  if (age <= end * 0.5) return std::log1p(x) + exponent * log_age_ratio(age, end);

  // log(1 + a*h) + a*log(1 - h). Cancel the linear terms algebraically.
  const double h = remaining / end;
  return log1p_minus_x(x) + exponent * log1p_minus_x(-h);
}

} // namespace

double potential_mass(double maximum, double age, double end, double gap) {
  if (age == 0.0) return 0.0;
  const double log_fraction = log_potential_fraction(age, end, gap);
  double mass;
  if (log_fraction >= -512.0) {
    mass = maximum * std::exp(log_fraction);
  } else {
    // Split a very small factor so it can still produce a representable mass with a large maximum.
    const double factor = std::exp(0.5 * log_fraction);
    mass = (maximum * factor) * factor;
  }
  if (mass == 0.0) throw std::overflow_error("positive internode potential mass underflows");
  return mass;
}

double potential_increment(double start, double stop, double end, double gap, double closing_potential) {
  if (start == stop) return 0.0;
  if (start == 0.0) return closing_potential;

  const double elapsed = stop - start;
  const double relative_advance = elapsed / stop;
  const double remaining = end - stop;
  const double closing_x = remaining / gap;
  const double relative_prefactor_gain = (elapsed / gap) / (1.0 + closing_x);
  const double exponent = end / gap;
  double log_opening_over_closing;
  if (relative_advance > 0.5) {
    log_opening_over_closing = exponent * log_age_ratio(start, stop) + std::log1p(relative_prefactor_gain);
  } else {
    // Rewrite the difference of the two linear terms to preserve increments near the endpoint.
    const double curvature = remaining / end + (stop / end) * (closing_x / (1.0 + closing_x));
    log_opening_over_closing = exponent * log1p_minus_x(-relative_advance) +
                               log1p_minus_x(relative_prefactor_gain) -
                               (exponent * relative_advance) * curvature;
  }
  return closing_potential * (-std::expm1(log_opening_over_closing));
}

// Neumaier summation keeps small organ amounts when a large organ dominates the pool.
void AmountSum::add(double amount) {
  const double next = finite_result(sum + amount, "internode carbohydrate total overflows");
  correction += sum >= amount ? (sum - next) + amount : (amount - next) + sum;
  sum = next;
}

double AmountSum::total() const {
  return finite_result(sum + correction, "internode carbohydrate total overflows");
}

namespace {

double proportional_allocation(double demand, double available, double total_demand) {
  if (demand == 0.0 || available == 0.0) return 0.0;
  if (available >= total_demand) return demand;

  // Combining exponents avoids both overflow in demand*available and underflow in available/total.
  int demand_exponent, available_exponent, total_exponent;
  const double demand_fraction = std::frexp(demand, &demand_exponent);
  const double available_fraction = std::frexp(available, &available_exponent);
  const double total_fraction = std::frexp(total_demand, &total_exponent);
  const double allocation = std::scalbn(demand_fraction * available_fraction / total_fraction,
                                        demand_exponent + available_exponent - total_exponent);
  if (allocation <= 0.0 || !std::isfinite(allocation))
    throw std::overflow_error("internode allocation is not representable");
  return allocation;
}

} // namespace

AllocationPool::AllocationPool(double opening_reserve, double net_input) {
  supply.add(opening_reserve);
  supply.add(net_input);
  available = supply.total();
}

double AllocationPool::take(double demand, double total_demand) {
  const double allocation = proportional_allocation(demand, available, total_demand);
  withdrawal.add(allocation);
  return allocation;
}

double AllocationPool::remaining() const {
  const double remaining = (supply.sum - withdrawal.sum) + (supply.correction - withdrawal.correction);
  const double roundoff = 8.0 * std::numeric_limits<double>::epsilon() * available;
  if (remaining < -roundoff) throw std::overflow_error("internode withdrawals exceed available carbohydrate");
  return std::max(remaining, 0.0);
}

} // namespace growth_detail

namespace {

void realize_growth(const OrganInput& input, OrganResult& organ) {
  const double cost = input.cost_mg_ch2o_per_mg_structural_dm;
  const double gain = finite_result(organ.allocation_ch2o_mg / cost, "internode growth overflows");
  const double headroom = input.maximum_structural_dm_mg - input.structural_dm_mg;
  const double roundoff = 4.0 * std::numeric_limits<double>::epsilon();
  if ((organ.allocation_ch2o_mg > 0.0 && gain == 0.0) ||
      gain - organ.eligible_growth_dm_mg > roundoff * organ.eligible_growth_dm_mg)
    throw std::overflow_error("internode structural gain is not representable within growth bounds");

  organ.structural_gain_dm_mg = std::min(gain, organ.eligible_growth_dm_mg);
  organ.structural_dm_mg = organ.structural_gain_dm_mg == headroom
                               ? input.maximum_structural_dm_mg
                               : input.structural_dm_mg + organ.structural_gain_dm_mg;
  if (!std::isfinite(organ.structural_dm_mg) || organ.structural_dm_mg > input.maximum_structural_dm_mg)
    throw std::overflow_error("closing internode structure is not representable within growth bounds");
  if (organ.structural_gain_dm_mg > 0.0 && organ.structural_dm_mg == input.structural_dm_mg)
    throw std::overflow_error("closing internode structure cannot represent positive growth");

  const double booked = cost * (organ.structural_dm_mg - input.structural_dm_mg);
  const double tolerance = 1e-10 + 1e-10 * organ.allocation_ch2o_mg;
  if (!std::isfinite(booked) || std::abs(booked - organ.allocation_ch2o_mg) > tolerance)
    throw std::overflow_error("closing internode structure cannot represent the allocated carbohydrate");

  if (organ.structural_dm_mg == 0.0) return;
  const double length_scale = organ.rank <= 5 ? 5.07 : 12.85;
  const double length_exponent = organ.rank <= 5 ? 0.24 : 0.21;
  organ.length_m = (0.001 * length_scale) * std::pow(organ.structural_dm_mg, length_exponent);
  organ.diameter_m = (0.001 * 4.85) * std::pow(organ.structural_dm_mg, 0.11);
}

} // namespace

DayResult advance_day(double mean_temperature_c, double opening_reserve_ch2o_mg, double net_input_ch2o_mg,
                      std::span<const OrganInput> organs) {
  if (!std::isfinite(mean_temperature_c)) throw std::invalid_argument("mean temperature must be finite");
  if (!std::isfinite(opening_reserve_ch2o_mg) || opening_reserve_ch2o_mg < 0.0 ||
      !std::isfinite(net_input_ch2o_mg) || net_input_ch2o_mg < 0.0)
    throw std::invalid_argument("opening reserve and net input must be finite and nonnegative");
  std::unordered_set<std::uint32_t> ids;
  ids.reserve(organs.size());
  for (const auto& organ : organs) {
    validate_organ(organ);
    if (!ids.insert(organ.id).second) throw std::invalid_argument("internode IDs must be unique");
  }

  const double thermal_increment = std::max(mean_temperature_c - growth_base_c, 0.0);
  growth_detail::AllocationPool pool(opening_reserve_ch2o_mg, net_input_ch2o_mg);
  DayResult day{};
  day.organs.reserve(organs.size());
  growth_detail::AmountSum demand;
  for (const auto& input : organs) {
    OrganResult organ{};
    organ.id = input.id;
    organ.rank = input.rank;
    organ.age_degree_days =
        finite_result(input.age_degree_days + thermal_increment, "internode age overflows");
    if (thermal_increment > 0.0 && organ.age_degree_days == input.age_degree_days)
      throw std::overflow_error("closing internode age cannot represent the thermal advance");

    const double end = input.end_age_degree_days;
    const double gap = end - input.peak_age_degree_days;
    const double start = std::min(input.age_degree_days, end);
    const double stop = std::min(organ.age_degree_days, end);
    organ.opening_potential_dm_mg =
        growth_detail::potential_mass(input.maximum_structural_dm_mg, start, end, gap);
    organ.closing_potential_dm_mg =
        growth_detail::potential_mass(input.maximum_structural_dm_mg, stop, end, gap);
    organ.potential_increment_dm_mg = finite_result(
        growth_detail::potential_increment(start, stop, end, gap, organ.closing_potential_dm_mg),
        "internode potential overflows");
    if (organ.potential_increment_dm_mg < 0.0)
      throw std::overflow_error("internode potential decreases on a nonnegative thermal advance");
    if (start < stop && organ.potential_increment_dm_mg == 0.0)
      throw std::overflow_error("positive internode potential increment underflows");
    organ.eligible_growth_dm_mg =
        std::min(organ.potential_increment_dm_mg, input.maximum_structural_dm_mg - input.structural_dm_mg);
    organ.demand_ch2o_mg = finite_result(
        input.cost_mg_ch2o_per_mg_structural_dm * organ.eligible_growth_dm_mg, "internode demand overflows");
    if (organ.eligible_growth_dm_mg > 0.0 && organ.demand_ch2o_mg == 0.0)
      throw std::overflow_error("internode demand is not representable");
    demand.add(organ.demand_ch2o_mg);
    day.organs.push_back(organ);
  }
  day.total_demand_ch2o_mg = demand.total();

  for (std::size_t i = 0; i < organs.size(); ++i) {
    auto& organ = day.organs[i];
    organ.allocation_ch2o_mg = pool.take(organ.demand_ch2o_mg, day.total_demand_ch2o_mg);
    realize_growth(organs[i], organ);
  }
  day.total_allocation_ch2o_mg = pool.withdrawal.total();
  day.closing_reserve_ch2o_mg = pool.remaining();
  return day;
}

} // namespace cropsim::research::a2_008_internode_experiment_v1
