#include <algorithm>
#include <array>
#include <cmath>
#include <limits>
#include <numbers>
#include <numeric>
#include <set>
#include <stdexcept>
#include <vector>

#include <fmt/format.h>

#include "cropsim/research/a2_012_fruit_transport.hpp"

#include "a2_012_fruit_transport_detail.hpp"

namespace cropsim::research::a2_012_fruit_transport_v1 {
namespace {
using namespace detail;

const Knot& at_minute(const Series& s, double minute) {
  return *std::prev(std::upper_bound(s.knots.begin(), s.knots.end(), minute,
                                     [](double m, const Knot& k) { return m < k.minute; }));
}

void validate_series(const Series& s, const char* name, const char* unit, Domain domain, double start,
                     int end, std::set<double>& cuts, int inventory_start,
                     bool active_requires_positive = false) {
  if (s.unit != unit) throw std::invalid_argument(std::string(name) + " must have unit " + unit);
  if (s.provenance.find_first_not_of(" \t\r\n") == std::string::npos)
    throw std::invalid_argument(std::string(name) + " requires provenance");
  if (s.knots.empty() || !(s.knots.front().minute <= start) || s.knots.back().minute != end)
    throw std::invalid_argument(std::string(name) +
                                " requires complete coverage and an explicit final endpoint");
  double previous = -1;
  for (const Knot& k : s.knots) {
    if (!std::isfinite(k.minute) || k.minute < 0 || k.minute <= previous)
      throw std::invalid_argument(std::string(name) +
                                  " knots must be finite, nonnegative and strictly ordered");
    validate_value(k.value, domain, name);
    if (active_requires_positive && k.value == 0)
      throw std::invalid_argument("sap_sucrose_mass_fraction must be positive with active uptake");
    if (k.minute > inventory_start && k.minute < end) cuts.insert(k.minute);
    previous = k.minute;
  }
}

struct ClockValue {
  double hours;
  double degree_days;
};

class Clock {
 public:
  explicit Clock(const Request& r)
      : temperature_(r.synthetic_climate ? &r.synthetic_climate->temperature_c : nullptr),
        forcing_(r.forcing) {
    if (temperature_) {
      Sum h;
      Sum d;
      const auto& knots = temperature_->knots;
      clocks_.push_back({0, 0});
      for (std::size_t i = 1; i < knots.size(); ++i) {
        const auto increment = constant_clock(knots[i - 1].value, knots[i].minute - knots[i - 1].minute);
        h.add(increment.hours);
        d.add(increment.degree_days);
        clocks_.push_back({h.value(), d.value()});
      }
    } else {
      constexpr double omega = 2 * std::numbers::pi / minutes_per_day;
      const double k = std::log(q10) / activity_q10_delta_c;
      mean_activity_ = activity_rate(forcing_ == Forcing::s2_sine21 ? 21 : 25);
      mean_age_term_ = std::cyl_bessel_i(0, k);
      for (std::size_t i = 0; i < harmonics_.size(); ++i) {
        const auto n = static_cast<double>(i + 1);
        harmonics_[i] = 2 * std::cyl_bessel_i(n, k) / (n * omega);
      }
    }
  }

  ClockValue at(double minute) const {
    if (temperature_) {
      const auto& anchor = at_minute(*temperature_, minute);
      const auto i = static_cast<std::size_t>(&anchor - temperature_->knots.data());
      const auto increment = constant_clock(anchor.value, minute - anchor.minute);
      return {clocks_[i].hours + increment.hours, clocks_[i].degree_days + increment.degree_days};
    }
    const double phase = (2 * std::numbers::pi / minutes_per_day) * std::fmod(minute, minutes_per_day);
    double activity_minutes = mean_age_term_ * minute;
    // exp(-k sin(phase)) has Fourier coefficients I_n(k) with phase offset pi/2.
    // k < .034. Beyond n=8 the first omitted integral coefficient is below 1e-19 min.
    for (std::size_t i = 0; i < harmonics_.size(); ++i) {
      const auto n = static_cast<double>(i + 1);
      const double half_angle = n * phase / 2;
      activity_minutes +=
          harmonics_[i] * 2 * std::sin(half_angle) * std::cos(half_angle + n * (std::numbers::pi / 2));
    }
    const double nominal = forcing_ == Forcing::s2_sine21 ? 21 : 25;
    const double half_sine = std::sin(phase / 2);
    const double sine_integral = -2 * half_sine * half_sine / (2 * std::numbers::pi / minutes_per_day);
    return {mean_activity_ * activity_minutes / minutes_per_hour,
            ((nominal - degree_day_base_c) * minute + sine_integral) / minutes_per_day};
  }

 private:
  static ClockValue constant_clock(double temperature, double width) {
    return {activity_rate(temperature) * (width / minutes_per_hour),
            std::max(0.0, temperature - degree_day_base_c) * (width / minutes_per_day)};
  }

  const Series* temperature_;
  Forcing forcing_;
  std::vector<ClockValue> clocks_;
  std::array<double, 8> harmonics_{};
  double mean_activity_ = 0;
  double mean_age_term_ = 0;
};

ExchangeInputs prescribed_at(const Request& r, double minute) {
  ExchangeInputs inputs{};
  if (r.synthetic_climate) {
    for (const auto& f : climate_fields)
      inputs.climate.*f.value = at_minute(r.synthetic_climate.value().*f.series, minute).value;
  } else {
    inputs.climate = evaluateNamedClimate(r.forcing, minute);
  }
  for (const auto& f : tissue_fields) inputs.tissue.*f.value = at_minute(r.tissue.*f.series, minute).value;
  return inputs;
}

struct Interval {
  double low;
  double high;
};
Interval endpoints(double x, double y) {
  return {std::min(x, y), std::max(x, y)};
}
bool varies(Interval x) {
  return x.low != x.high;
}
bool zero(Interval x) {
  return x.low == 0 && x.high == 0;
}
Interval enclose(Interval x, bool varying) {
  if (!varying) return x;
  constexpr auto infinity = std::numeric_limits<double>::infinity();
  return {std::nextafter(x.low, -infinity), std::nextafter(x.high, infinity)};
}
Interval add(Interval x, Interval y) {
  if (zero(x)) return y;
  if (zero(y)) return x;
  return enclose({x.low + y.low, x.high + y.high}, varies(x) || varies(y));
}
Interval subtract(Interval x, Interval y) {
  if (zero(x)) return {-y.high, -y.low};
  if (zero(y)) return x;
  return enclose({x.low - y.high, x.high - y.low}, varies(x) || varies(y));
}
Interval scalar(Interval x, double y) {
  if (y == 0) return {0, 0};
  if (y == 1) return x;
  if (y == -1) return {-x.high, -x.low};
  return enclose(endpoints(x.low * y, x.high * y), varies(x));
}
Interval divide_positive(Interval x, double y) {
  return enclose({x.low / y, x.high / y}, varies(x));
}
Interval multiply_positive(Interval x, Interval y) {
  if (zero(x) || zero(y)) return {0, 0};
  const auto estimate =
      enclose({std::max(0.0, x.low) * std::max(0.0, y.low), x.high * y.high}, varies(x) || varies(y));
  return {std::max(0.0, estimate.low), estimate.high};
}
Interval positive(Interval x) {
  return {std::max(0.0, x.low), std::max(0.0, x.high)};
}
bool can_switch(Interval x) {
  return x.low < 0 && x.high > 0;
}

Sum mass_headroom(double mass, const Sum& water, const Sum& carbon) {
  Sum remaining;
  remaining.add(mass);
  remaining.add_scaled(water, -1);
  remaining.add_scaled(carbon, -carbon_g_per_umol);
  return remaining;
}

struct RateBounds {
  std::array<Interval, 3> margins;
  bool branch_switch_possible;
};

struct Segment {
  const Request& request;
  const Clock& clock;
  ExchangeInputs held;
  bool is_sine;

  Exchange exchange_at(double minute) const {
    auto inputs = held;
    if (is_sine) inputs.climate = evaluateNamedClimate(request.forcing, minute);
    return evaluate_exchange(inputs, clock.at(minute).hours, request.parameters);
  }

  RateBounds bounds(double a, double b) const {
    const auto& climate = held.climate;
    const auto& tissue = held.tissue;
    Interval temperature{climate.temperature_c, climate.temperature_c};
    Interval px{climate.xylem_potential_mpa, climate.xylem_potential_mpa};
    Interval cp{climate.sap_sucrose_mass_fraction, climate.sap_sucrose_mass_fraction};
    Interval pstar{climate.saturation_vapour_pressure_pa, climate.saturation_vapour_pressure_pa};
    if (is_sine) {
      const auto first = evaluateNamedClimate(request.forcing, a);
      const auto last = evaluateNamedClimate(request.forcing, b);
      temperature = endpoints(first.temperature_c, last.temperature_c);
      px = endpoints(first.xylem_potential_mpa, last.xylem_potential_mpa);
      cp = endpoints(first.sap_sucrose_mass_fraction, last.sap_sucrose_mass_fraction);
      // A substep spans at most one minute. Detect either daily extremum in its closed interval.
      const double day = std::floor(a / minutes_per_day) * minutes_per_day;
      for (const double quarter : {360.0, 1080.0}) {
        if (a <= day + quarter && day + quarter <= b) {
          const auto extreme = evaluateNamedClimate(request.forcing, day + quarter);
          temperature = {std::min(temperature.low, extreme.temperature_c),
                         std::max(temperature.high, extreme.temperature_c)};
          px = {std::min(px.low, extreme.xylem_potential_mpa),
                std::max(px.high, extreme.xylem_potential_mpa)};
          cp = {std::min(cp.low, extreme.sap_sucrose_mass_fraction),
                std::max(cp.high, extreme.sap_sucrose_mass_fraction)};
        }
      }
      // The supplied water-vapour formula is increasing throughout the named 20 to 26 C range.
      pstar = {saturation_pressure(temperature.low), saturation_pressure(temperature.high)};
    }
    const double left_exponent = reflection_exponent(clock.at(a).hours);
    const double right_exponent = reflection_exponent(clock.at(b).hours);
    const Interval complement{std::exp(right_exponent), std::exp(left_exponent)};
    const Interval reflection{-std::expm1(left_exponent), -std::expm1(right_exponent)};
    const auto gradient_x = add(subtract(px, {tissue.fruit_turgor_mpa, tissue.fruit_turgor_mpa}),
                                {tissue.fruit_osmotic_mpa, tissue.fruit_osmotic_mpa});
    const auto gradient_p =
        subtract(subtract(add(px, {tissue.phloem_osmotic_mpa, tissue.phloem_osmotic_mpa}),
                          {tissue.fruit_turgor_mpa, tissue.fruit_turgor_mpa}),
                 scalar(reflection, tissue.phloem_osmotic_mpa - tissue.fruit_osmotic_mpa));
    const auto xylem =
        scalar(positive(gradient_x), (area_ratio * tissue.skin_area_cm2) * (lx_hour / minutes_per_hour));
    const auto phloem =
        scalar(positive(gradient_p), (area_ratio * tissue.skin_area_cm2) * (lp_hour / minutes_per_hour));
    const auto evap =
        scalar(scalar(divide_positive(pstar, 1e6), tissue.skin_area_cm2 * evaporation_coefficient),
               inner_humidity - climate.ambient_relative_humidity);
    const auto raw = multiply_positive(multiply_positive(complement, phloem),
                                       {cp.low / (1 - cp.low), cp.high / (1 - cp.high)});
    const double cap = (advection_cap * sucrose_g_per_umol) * tissue.prescribed_fresh_mass_g;
    const Interval capped{std::min(raw.low, cap), std::min(raw.high, cap)};
    const auto gradient_d =
        subtract(cp, {tissue.receiving_sucrose_mass_fraction, tissue.receiving_sucrose_mass_fraction});
    const auto diffusion = scalar(positive(gradient_d), (area_ratio * tissue.skin_area_cm2) *
                                                            (permeability_hour / minutes_per_hour));
    const auto active = scalar(
        multiply_positive({activity_rate(temperature.low), activity_rate(temperature.high)}, complement),
        tissue.prescribed_fresh_mass_g * (active_coefficient * request.parameters.active_b));
    const auto carbon = scalar(add(divide_positive(add(capped, diffusion), sucrose_g_per_umol), active),
                               carbon_atoms_per_sucrose);
    const auto xylem_water = positive(xylem);
    const auto phloem_water = positive(phloem);
    const auto evaporation = positive(evap);
    const auto imported_carbon = positive(carbon);
    const auto w_low =
        signed_water(xylem_water.low, phloem_water.low, tissue.respiratory_water_g_per_min, evaporation.high);
    const auto w_high = signed_water(xylem_water.high, phloem_water.high, tissue.respiratory_water_g_per_min,
                                     evaporation.low);
    const auto c_low =
        signed_carbon(imported_carbon.low, tissue.maintenance_umol_c_per_min, tissue.growth_umol_c_per_min);
    const auto c_high =
        signed_carbon(imported_carbon.high, tissue.maintenance_umol_c_per_min, tissue.growth_umol_c_per_min);
    const Interval w{w_low.bound(false), w_high.bound(true)};
    const Interval c{c_low.bound(false), c_high.bound(true)};
    const Interval mass_rate{mass_headroom(0, w_high, c_high).bound(false),
                             mass_headroom(0, w_low, c_low).bound(true)};
    return {{w, c, mass_rate},
            can_switch(gradient_x) || can_switch(gradient_p) || can_switch(gradient_d) ||
                can_switch(subtract(raw, {cap, cap}))};
  }
};

constexpr std::size_t transfer_count = transfer_fields.size();
enum NetChannel : std::size_t { water_net, carbon_net, net_count };

struct Channels {
  std::array<double, transfer_count> transfers{};
  std::array<Sum, net_count> stocks{};
};

Channels channels_at(const Segment& segment, double minute) {
  const auto t = segment.exchange_at(minute).per_minute;
  Channels channels{};
  for (std::size_t i = 0; i < transfer_count; ++i) channels.transfers[i] = t.*transfer_fields[i].value;
  channels.stocks = {net_water(t), net_carbon(t)};
  return channels;
}

Sum duration_between(double start, double stop) {
  Sum duration;
  duration.add(stop);
  duration.add(-start);
  return duration;
}

Channels simpson(double start, double stop, const Channels& a, const Channels& m, const Channels& b) {
  const double width = stop - start;
  const auto duration = duration_between(start, stop);
  Channels integrals{};
  for (std::size_t i = 0; i < transfer_count; ++i) {
    const double first = a.transfers[i];
    const double middle = m.transfers[i];
    const double last = b.transfers[i];
    const double mean = first == middle && first == last ? first : first / 6 + middle * (2.0 / 3) + last / 6;
    integrals.transfers[i] = width * mean;
  }
  for (std::size_t i = 0; i < net_count; ++i) {
    auto& integral = integrals.stocks[i];
    integral.add_scaled(m.stocks[i], duration);
    if (a.stocks[i] == m.stocks[i] && a.stocks[i] == b.stocks[i]) continue;
    // Simpson's mean is the midpoint plus one sixth of the two deviations.
    // Keeping the midpoint coefficient implicit preserves a constant rate exactly.
    auto deviation = a.stocks[i];
    deviation.add_scaled(b.stocks[i], 1);
    deviation.add_scaled(m.stocks[i], -2);
    Sum weighted;
    weighted.add_scaled(deviation, 1.0 / 6);
    integral.add_scaled(weighted, duration);
  }
  return integrals;
}

struct Step {
  Channels increment;
  std::array<double, net_count> stock_discrepancy{};
  bool accuracy_met = true;
};

Step step_estimate(double start, double middle, double stop, const Channels& a, const Channels& q1,
                   const Channels& m, const Channels& q3, const Channels& b, const Request& r) {
  const auto coarse = simpson(start, stop, a, m, b);
  const auto left = simpson(start, middle, a, q1, m);
  const auto right = simpson(middle, stop, m, q3, b);
  const double absolute_budget =
      r.controls.absolute_tolerance * ((stop - start) / (r.end_minute - r.start_minute));
  const auto within_budget = [&](double fine, double discrepancy) {
    return std::isfinite(fine) &&
           discrepancy <= absolute_budget + r.controls.relative_tolerance * std::abs(fine);
  };
  Step step;
  for (std::size_t i = 0; i < transfer_count; ++i) {
    const double first = a.transfers[i];
    const bool constant = first == q1.transfers[i] && first == m.transfers[i] && first == q3.transfers[i] &&
                          first == b.transfers[i];
    const double fine = constant ? coarse.transfers[i] : left.transfers[i] + right.transfers[i];
    step.increment.transfers[i] = fine;
    if (!within_budget(fine, std::abs(fine - coarse.transfers[i]))) step.accuracy_met = false;
  }
  for (std::size_t i = 0; i < net_count; ++i) {
    auto& fine = step.increment.stocks[i];
    const auto& first = a.stocks[i];
    if (first == q1.stocks[i] && first == m.stocks[i] && first == q3.stocks[i] && first == b.stocks[i]) {
      fine = coarse.stocks[i];
    } else {
      fine = left.stocks[i];
      fine.add_scaled(right.stocks[i], 1);
    }
    auto difference = fine;
    difference.add_scaled(coarse.stocks[i], -1);
    step.stock_discrepancy[i] = std::max(-difference.bound(false), difference.bound(true));
    if (!within_budget(fine.value(), step.stock_discrepancy[i])) step.accuracy_met = false;
  }
  return step;
}

constexpr std::array margin_names{"water_g", "retained_carbohydrate_origin_carbon_umol_c",
                                  "fresh_mass_margin_g"};

struct Running {
  std::array<Sum, transfer_count> transfers{};
  std::array<Sum, transfer_count> daily{};
  Sum water;
  Sum carbon;
  Sum water_uncertainty;
  Sum carbon_uncertainty;

  Inventory inventory() const { return {water.value(), carbon.value()}; }

  void add(const Step& step) {
    for (std::size_t i = 0; i < transfer_count; ++i) {
      transfers[i].add(step.increment.transfers[i]);
      daily[i].add(step.increment.transfers[i]);
    }
    water.add_scaled(step.increment.stocks[water_net], 1);
    carbon.add_scaled(step.increment.stocks[carbon_net], 1);
    water_uncertainty.add(step.stock_discrepancy[water_net]);
    carbon_uncertainty.add(step.stock_discrepancy[carbon_net]);
  }
};

[[noreturn]] void physical_error(const char* pool, double a, double b, const char* reason) {
  throw std::domain_error(
      fmt::format("fruit physical domain for {} in [{:.17g}, {:.17g}] min: {}", pool, a, b, reason));
}

std::array<double, 3> lower_margins(const Sum& water, const Sum& carbon, double mass) {
  return {water.bound(false), carbon.bound(false), mass_headroom(mass, water, carbon).bound(false)};
}

std::array<double, 3> uncertainty_bounds(const Sum& water, const Sum& carbon) {
  return {water.bound(true), carbon.bound(true), -mass_headroom(0, water, carbon).bound(false)};
}

// An inward enclosure line from an endpoint needs an outward arithmetic bound.
double lower_line(double stock, double uncertainty, double slope = 0, const Sum& duration = {}) {
  Sum line;
  line.add(stock);
  line.add(-uncertainty);
  line.add_scaled(duration, slope);
  return line.bound(false);
}

void check_point(const Running& sum, double mass, double minute) {
  const auto point = lower_margins(sum.water, sum.carbon, mass);
  const auto error = uncertainty_bounds(sum.water_uncertainty, sum.carbon_uncertainty);
  for (std::size_t i = 0; i < point.size(); ++i) {
    if (!std::isfinite(point[i]) || point[i] < 0 || (i == 2 && std::signbit(point[i])))
      physical_error(margin_names[i], minute, minute, "infeasible inventory or prescribed fresh mass");
    if (point[i] < error[i])
      physical_error(margin_names[i], minute, minute, "unresolved endpoint near the physical boundary");
  }
}

void advance(const Segment& segment, Running& sum, double a, double b, const Channels& left,
             const Channels& middle, const Channels& right, int depth) {
  const double m = std::midpoint(a, b);
  const double q1 = std::midpoint(a, m);
  const double q3 = std::midpoint(m, b);
  const auto first_quarter = channels_at(segment, q1);
  const auto last_quarter = channels_at(segment, q3);
  const auto step = step_estimate(a, m, b, left, first_quarter, middle, last_quarter, right, segment.request);
  const auto rate = segment.bounds(a, b);
  const auto duration = duration_between(a, b);
  Sum trial_water = sum.water;
  Sum trial_carbon = sum.carbon;
  if (step.accuracy_met) {
    trial_water.add_scaled(step.increment.stocks[water_net], 1);
    trial_carbon.add_scaled(step.increment.stocks[carbon_net], 1);
  }
  const auto mass = segment.held.tissue.prescribed_fresh_mass_g;
  const auto opening = lower_margins(sum.water, sum.carbon, mass);
  const auto closing = lower_margins(trial_water, trial_carbon, mass);
  const auto initial_error = uncertainty_bounds(sum.water_uncertainty, sum.carbon_uncertainty);
  auto trial_water_error = sum.water_uncertainty;
  auto trial_carbon_error = sum.carbon_uncertainty;
  if (step.accuracy_met) {
    trial_water_error.add(step.stock_discrepancy[water_net]);
    trial_carbon_error.add(step.stock_discrepancy[carbon_net]);
  }
  const auto closing_error = uncertainty_bounds(trial_water_error, trial_carbon_error);
  const char* uncertain = nullptr;
  for (std::size_t i = 0; i < opening.size() && step.accuracy_met; ++i) {
    const auto bound = rate.margins[i];
    const double from_left = lower_line(opening[i], initial_error[i]);
    const double from_right = lower_line(closing[i], closing_error[i]);
    if (closing[i] < -closing_error[i] || (i == 2 && closing[i] == 0 && std::signbit(closing[i])))
      physical_error(margin_names[i], a, b, "crossing outside the feasible set");
    // Monotone intervals reach their minimum at an endpoint. With both rate signs, the two
    // inward endpoint bounds limit how far the stock can fall before recovering.
    double lower = from_left;
    if (bound.high <= 0)
      lower = from_right;
    else if (bound.low < 0) {
      lower = std::max(lower_line(opening[i], initial_error[i], bound.low, duration),
                       lower_line(closing[i], closing_error[i], -bound.high, duration));
    }
    if (!std::isfinite(lower) || lower < 0) uncertain = margin_names[i];
  }

  // At a possible directional or cap switch, narrow the branch ambiguity before accepting
  // a quadrature pair. The per-channel accuracy and stock enclosures also apply there.
  const bool split_branches = rate.branch_switch_possible && (b - a > 1.0 / 65536);
  if (step.accuracy_met && !uncertain && !split_branches) {
    sum.add(step);
    return;
  }
  if (depth >= 44 || !(a < q1 && q1 < m && m < q3 && q3 < b)) {
    if (uncertain) physical_error(uncertain, a, b, "could not certify the interior inventory bound");
    throw std::runtime_error(
        fmt::format("fruit quadrature did not converge in [{:.17g}, {:.17g}] min", a, b));
  }

  advance(segment, sum, a, m, left, first_quarter, middle, depth + 1);
  advance(segment, sum, m, b, middle, last_quarter, right, depth + 1);
}

Transfers totals(const std::array<Sum, transfer_count>& sums) {
  Transfers transfers;
  for (std::size_t i = 0; i < transfer_count; ++i) transfers.*transfer_fields[i].value = sums[i].value();
  return transfers;
}

Inventory closure(Inventory opening, Inventory closing, const Transfers& t) {
  // Reconstruct from the separately accumulated boundary components, independent of the net-rate integrals.
  Sum water;
  for (double v : {closing.water_g, -opening.water_g, -t.xylem_water_g, -t.phloem_water_g,
                   -t.respiratory_water_g, t.evaporated_water_g})
    water.add(v);
  Sum carbon;
  const auto opening_carbon = opening.retained_carbohydrate_origin_carbon_umol_c;
  const auto closing_carbon = closing.retained_carbohydrate_origin_carbon_umol_c;
  const double carbon_from_sucrose =
      carbon_atoms_per_sucrose *
      ((t.accepted_advection_sucrose_g + t.diffused_sucrose_g) / sucrose_g_per_umol);
  const double carbon_from_active = carbon_atoms_per_sucrose * t.active_sucrose_equivalent_umol;
  for (double v : {closing_carbon, -opening_carbon, -carbon_from_sucrose, -carbon_from_active,
                   t.maintenance_carbon_umol_c, t.growth_carbon_umol_c})
    carbon.add(v);
  const Inventory residual{water.value(), carbon.value()};
  const double water_limit = 1e-10 + 1e-10 * opening.water_g + 1e-10 * t.xylem_water_g +
                             1e-10 * t.phloem_water_g + 1e-10 * t.respiratory_water_g +
                             1e-10 * t.evaporated_water_g;
  const double carbon_limit = 1e-10 + 1e-10 * opening_carbon + 1e-10 * t.imported_carbon_umol_c +
                              1e-10 * t.maintenance_carbon_umol_c + 1e-10 * t.growth_carbon_umol_c;
  if (std::abs(residual.water_g) > water_limit ||
      std::abs(residual.retained_carbohydrate_origin_carbon_umol_c) > carbon_limit)
    throw std::runtime_error("fruit transfer ledger did not close");
  return residual;
}

Balance balance(int a, int b, Inventory opening, Inventory closing, const Transfers& t) {
  return {a, b, opening, closing, t, closure(opening, closing, t)};
}

} // namespace

Result integrateConditionalFruit(const Request& r) {
  validate_parameters(r.parameters);
  const bool synthetic = r.forcing == Forcing::synthetic_piecewise_constant;
  if (!synthetic && r.forcing != Forcing::s2_sine21 && r.forcing != Forcing::s2_sine25)
    throw std::invalid_argument("unknown fruit transport forcing");
  if (r.start_minute < 0 || r.end_minute < r.start_minute)
    throw std::invalid_argument("fruit window requires nonnegative, ordered integer endpoints");
  if (!synthetic) {
    const int end_days = r.forcing == Forcing::s2_sine21 ? 55 : 46;
    if (r.start_minute < 4 * minutes_per_day || r.end_minute > end_days * minutes_per_day)
      throw std::invalid_argument(
          "named sine inventory window lies outside the 4 to 55/46 DAA study horizon");
  }
  if (synthetic != r.synthetic_climate.has_value())
    throw std::invalid_argument("only synthetic forcing accepts and requires external climate series");
  const auto controls = r.controls;
  if (!(controls.max_step_min > 0 && controls.max_step_min <= 1) ||
      !(controls.absolute_tolerance > 0 && controls.absolute_tolerance <= 1e-10) ||
      !(controls.relative_tolerance > 0 && controls.relative_tolerance <= 1e-8))
    throw std::invalid_argument("controls must be positive and may only tighten the v1 default budgets");
  if (r.opening_provenance.find_first_not_of(" \t\r\n") == std::string::npos)
    throw std::invalid_argument("opening inventory requires provenance");
  validate_value(r.opening.water_g, Domain::nonnegative, "opening water_g");
  validate_value(r.opening.retained_carbohydrate_origin_carbon_umol_c, Domain::nonnegative,
                 "opening retained_carbohydrate_origin_carbon_umol_c");

  std::set<double> cuts;
  if (synthetic) {
    for (const auto& f : climate_fields)
      validate_series(r.synthetic_climate.value().*f.series, f.name, f.unit, f.domain,
                      f.value == &Climate::temperature_c ? 0 : r.start_minute, r.end_minute, cuts,
                      r.start_minute,
                      f.value == &Climate::sap_sucrose_mass_fraction && r.parameters.active_b > 0);
  }
  for (const auto& f : tissue_fields)
    validate_series(r.tissue.*f.series, f.name, f.unit, f.domain, r.start_minute, r.end_minute, cuts,
                    r.start_minute);

  const Clock clock(r);
  Running sum;
  sum.water.add(r.opening.water_g);
  sum.carbon.add(r.opening.retained_carbohydrate_origin_carbon_umol_c);
  Result result{};
  int day_start = r.start_minute;
  auto day_opening = r.opening;
  auto cut = cuts.begin();
  for (int minute = r.start_minute;; ++minute) {
    const auto inputs = prescribed_at(r, minute);
    check_point(sum, inputs.tissue.prescribed_fresh_mass_g, minute);
    const auto age = clock.at(minute);
    const auto exchange = evaluateFruitExchange(inputs, age.hours, r.parameters);
    if (!std::isfinite(age.degree_days)) throw std::invalid_argument("degree-day history exceeds binary64");
    const auto inventory = sum.inventory();
    const auto cumulative = totals(sum.transfers);
    result.records.push_back({minute, inputs, exchange, age.hours, age.degree_days, inventory, cumulative,
                              closure(r.opening, inventory, cumulative)});

    if (minute > day_start && (minute == r.end_minute || minute % static_cast<int>(minutes_per_day) == 0)) {
      result.daily_and_partial_balances.push_back(
          balance(day_start, minute, day_opening, inventory, totals(sum.daily)));
      sum.daily = {};
      day_opening = inventory;
      day_start = minute;
    }
    if (minute == r.end_minute) {
      result.whole_window = balance(r.start_minute, minute, r.opening, inventory, cumulative);
      break;
    }

    auto held = inputs;
    const double next_minute = static_cast<double>(minute) + 1;
    double a = minute;
    while (a < next_minute) {
      const double b = cut == cuts.end() ? next_minute : std::min(next_minute, *cut);
      check_point(sum, held.tissue.prescribed_fresh_mass_g, a);
      const Segment segment{r, clock, held, !synthetic};
      while (a < b) {
        const double stop = std::min(b, a + controls.max_step_min);
        if (!(stop > a)) throw std::invalid_argument("max_step_min cannot advance a binary64 minute");
        const auto first = channels_at(segment, a);
        const auto midpoint = channels_at(segment, std::midpoint(a, stop));
        const auto last = channels_at(segment, stop);
        advance(segment, sum, a, stop, first, midpoint, last, 0);
        a = stop;
      }
      check_point(sum, held.tissue.prescribed_fresh_mass_g, b);
      if (cut != cuts.end() && b == *cut) {
        ++cut;
        held = prescribed_at(r, b);
        check_point(sum, held.tissue.prescribed_fresh_mass_g, b);
      }
    }
  }
  return result;
}

} // namespace cropsim::research::a2_012_fruit_transport_v1
