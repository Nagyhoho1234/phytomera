#include "cropsim/research/derived_fruit.hpp"

#include "derived_fruit_certified.hpp"

#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>

namespace cropsim::research::derived_fruit {
namespace {

using certified::Number;
using certified::ONE;
using certified::Unresolved;
using certified::ZERO;
using certified::compare;

const Number two = Number::rational(2);
const Number six = Number::rational(6);
const Number twelve = Number::rational(12);
const Number water_mass = Number::decimal("0.000018015");
const Number sucrose_mass = Number::decimal("0.000342297");
const Number hexose_mass = Number::decimal("0.000180156");
const Number repeat_mass = Number::decimal("0.000162141");

// Every localized instant is owned once. Its identity carries equal-event
// provenance even when the remaining enclosure is not a single rational.
using Time = std::shared_ptr<const Number>;
Time instant(Number value) { return std::make_shared<const Number>(std::move(value)); }
int order(const Time& left, const Time& right) {
  return left == right ? 0 : compare(*left, *right);
}

enum class Pool : std::size_t { sucrose, hexose, repeat, water };
constexpr auto index(Pool pool) { return static_cast<std::size_t>(pool); }

enum class Transaction : std::size_t {
  sucrose,
  phloem,
  xylem,
  evaporation,
  hydrolysis,
  repeat,
  maintenance,
  growth,
  oxygen,
  carbon_dioxide,
  unmet_maintenance,
  unmet_construction,
  unmet_growth,
  count,
};
constexpr auto index(Transaction tx) { return static_cast<std::size_t>(tx); }
using Ledger = std::array<Number, index(Transaction::count)>;

double output(const Number& value, bool preserve_sign = false) {
  const double result = value.binary64();
  if (!std::isfinite(result)) throw Unresolved("a reported value is outside finite binary64");
  if (preserve_sign && result == 0 && value.certainly_nonzero()) {
    throw Unresolved("binary64 output underflow would erase a certified nonzero value");
  }
  return result == 0 ? 0 : result;
}

double positive_output(const Number& value) {
  const double result = output(value, true);
  if (result < 0) throw Unresolved("negative accepted constituent, extent or reaction rate");
  return result;
}

struct Snapshot {
  std::array<Number, 4> pools{};
  Ledger ledger{};

  const Number& at(Pool pool) const { return pools[index(pool)]; }
  Number& at(Pool pool) { return pools[index(pool)]; }

  Checkpoint record(const Time& time) const {
    const auto& [sucrose, hexose, repeat, water] = pools;
    const Number dry = sucrose_mass * sucrose + hexose_mass * hexose + repeat_mass * repeat;
    const auto transfer = [this](Transaction tx) {
      const auto& value = ledger[index(tx)];
      return tx == Transaction::xylem ? output(value, true) : positive_output(value);
    };
    return {
        output(*time),
        {positive_output(sucrose), positive_output(hexose), positive_output(repeat), positive_output(water)},
        output(dry),
        output(dry + water),
        output(twelve * sucrose + six * hexose + six * repeat),
        {transfer(Transaction::sucrose), transfer(Transaction::phloem), transfer(Transaction::xylem),
         transfer(Transaction::evaporation), transfer(Transaction::hydrolysis), transfer(Transaction::repeat),
         transfer(Transaction::maintenance), transfer(Transaction::growth), transfer(Transaction::oxygen),
         transfer(Transaction::carbon_dioxide), transfer(Transaction::unmet_maintenance),
         transfer(Transaction::unmet_construction), transfer(Transaction::unmet_growth)}};
  }
};

struct AffineRate {
  Number constant{};
  Number slope{};

  Number at(const Number& hydrolysis_rate) const { return constant + slope * hydrolysis_rate; }
  Number extent(const Number& duration, const Number& hydrolysis_extent) const {
    return constant * duration + slope * hydrolysis_extent;
  }
};

enum class Threshold { maintenance, withdrawal, water_stationary };

struct KnownDelivery {
  Time time;
  Number rate;
  Threshold threshold;
};

struct Supply {
  Time start;
  Time end;
  std::array<Number, 4> exchange;
  ForcingValues public_forcing;
  Number k;
  Number maintenance;
  Number construction;
  Number gamma;
  Number q0;
  Number withdrawal;
  bool constant_delivery{};
  std::vector<KnownDelivery> known;

  const Number& influx() const { return exchange.front(); }

  const KnownDelivery* known_at(const Time& time) const {
    for (const auto& entry : known) {
      if (entry.time == time) return &entry;
    }
    return nullptr;
  }

  Number q(const Time& time) const {
    if (constant_delivery || time == start) return q0;
    if (const auto* entry = known_at(time)) return entry->rate;
    const Number z = k * (*time - *start);
    return q0 * certified::exp(-z) + influx() * certified::one_minus_exp(z);
  }

  Time cut(const Number& level, const Time& left, const Time& right, Threshold threshold) {
    if (constant_delivery) return {};
    const Number left_rate = q(left);
    const Number right_rate = q(right);
    // At an exact endpoint the open interval has no crossing of this monotone rate.
    if ((left_rate.is_exact() && level.is_exact() && compare(left_rate, level) == 0) ||
        (right_rate.is_exact() && level.is_exact() && compare(right_rate, level) == 0)) {
      return {};
    }
    if (compare(left_rate, level) == compare(right_rate, level)) return {};
    const Number ratio = (level - influx()) / (q0 - influx());
    auto time = instant(*start - certified::ln(ratio) / k);
    if (order(left, time) >= 0 || order(time, right) >= 0) {
      throw Unresolved("analytic rate threshold is not certified interior");
    }
    known.push_back({time, level, threshold});
    return time;
  }

  std::vector<Time> partition() {
    auto a = cut(maintenance / two, start, end, Threshold::maintenance);
    auto b = cut(withdrawal / two, start, end, Threshold::withdrawal);
    if (a && b && construction.exact_zero()) b.reset();
    if (a && b && order(a, b) > 0) std::swap(a, b);
    std::vector<Time> bounds;
    if (a) bounds.push_back(std::move(a));
    if (b) bounds.push_back(std::move(b));
    bounds.push_back(end);
    return bounds;
  }
};

ForcingValues normalized(ForcingValues forcing) {
  const auto clean = [](double value) { return value == 0 ? 0 : value; };
  return {clean(forcing.accepted_sucrose_umol_per_min), clean(forcing.phloem_solvent_g_per_min),
          clean(forcing.xylem_solvent_g_per_min), clean(forcing.evaporation_g_per_min),
          clean(forcing.temperature_c)};
}

Supply supply_for(const ForcingSegment& segment, const Parameters& parameters, const Time& start,
                  const Time& end, const Snapshot& opening) {
  const ForcingValues forcing = normalized(segment.forcing);
  const Number exponent = (Number::rational(forcing.temperature_c) - Number::rational(20)) /
                          Number::rational(10);
  const auto integer_exponent = exponent.exact_integer();
  const Number factor = integer_exponent
                            ? Number::power_of_two(static_cast<int>(*integer_exponent))
                            : certified::exp(exponent * certified::ln(two));
  const Number k = factor * Number::rational(parameters.hydrolysis_per_min);
  const Number maintenance = factor * Number::rational(parameters.maintenance_umol_per_min);
  const Number construction = factor * Number::rational(parameters.construction_umol_per_min);
  const Number gamma = Number::rational(parameters.growth_oxidation_per_repeat);
  const Number q0 = k * opening.at(Pool::sucrose);
  const Number influx = Number::rational(forcing.accepted_sucrose_umol_per_min);
  return {
      start, end,
      {influx, Number::rational(forcing.phloem_solvent_g_per_min),
       Number::rational(forcing.xylem_solvent_g_per_min), Number::rational(forcing.evaporation_g_per_min)},
      forcing, k, maintenance, construction, gamma, q0, maintenance + construction * (ONE + gamma),
      k.exact_zero() || (q0.is_exact() && compare(q0, influx) == 0), {}};
}

enum class Mode { full, maintenance_limited, construction_limited };

struct Branch {
  std::shared_ptr<Supply> supply;
  Time start;
  Snapshot opening;
  Mode mode;
  bool empty;

  // Return maintenance and construction as affine functions of q_h.
  std::pair<AffineRate, AffineRate> reactions() const {
    if (mode == Mode::full) return {{supply->maintenance, ZERO}, {supply->construction, ZERO}};
    if (mode == Mode::maintenance_limited) return {{ZERO, two}, {}};
    const Number share = ONE + supply->gamma;
    return {{supply->maintenance, ZERO}, {-supply->maintenance / share, two / share}};
  }

  AffineRate water_rate() const {
    const auto [maintenance, construction] = reactions();
    const auto& [influx, phloem, xylem, evaporation] = supply->exchange;
    const Number growth_water = ONE + six * supply->gamma;
    return {
        phloem + xylem - evaporation +
            water_mass * (six * maintenance.constant + growth_water * construction.constant),
        water_mass * (-ONE + six * maintenance.slope + growth_water * construction.slope)};
  }

  Number hydrolysis(const Time& time) const {
    const Number duration = time == start ? ZERO : *time - *start;
    if (supply->constant_delivery) return supply->q0 * duration;
    const auto [exponential, phi, complement] = certified::hydrolysis_factors(supply->k * duration);
    return duration * (supply->q(start) * phi + supply->influx() * complement);
  }

  Snapshot point(const Time& time) const {
    const Number duration = time == start ? ZERO : *time - *start;
    const Number hydrolyzed = hydrolysis(time);
    const auto& [influx, phloem, xylem, evaporation] = supply->exchange;
    const auto [maintenance_rate, construction_rate] = reactions();
    const Number maintenance = maintenance_rate.extent(duration, hydrolyzed);
    const Number construction = construction_rate.extent(duration, hydrolyzed);
    const Number growth = supply->gamma * construction;
    const Number gas = six * (maintenance + growth);
    const Number unmet_maintenance = mode == Mode::maintenance_limited
                                         ? supply->maintenance * duration - maintenance
                                         : ZERO;
    const Number unmet_construction =
        mode != Mode::full ? supply->construction * duration - construction : ZERO;
    const Ledger changes{influx * duration, phloem * duration, xylem * duration, evaporation * duration,
                         hydrolyzed, construction, maintenance, growth, gas, gas,
                         unmet_maintenance, unmet_construction, supply->gamma * unmet_construction};

    Snapshot closing = opening;
    const Number& incoming = changes[index(Transaction::sucrose)];
    if (supply->k.exact_zero()) {
      closing.at(Pool::sucrose) = closing.at(Pool::sucrose) + incoming;
    } else if (!supply->constant_delivery) {
      const auto [exponential, phi, complement] = certified::hydrolysis_factors(supply->k * duration);
      closing.at(Pool::sucrose) = closing.at(Pool::sucrose) * exponential + incoming * phi;
    }
    closing.at(Pool::hexose) =
        empty ? ZERO : closing.at(Pool::hexose) + two * hydrolyzed - construction - maintenance - growth;
    closing.at(Pool::repeat) = closing.at(Pool::repeat) + construction;
    closing.at(Pool::water) =
        closing.at(Pool::water) + changes[index(Transaction::phloem)] +
        changes[index(Transaction::xylem)] - changes[index(Transaction::evaporation)] +
        water_mass * (-hydrolyzed + construction + gas);
    for (std::size_t channel = 0; channel < changes.size(); ++channel) {
      closing.ledger[channel] = closing.ledger[channel] + changes[channel];
    }
    return closing;
  }

  RateRecord rates(const Time& time) const {
    const Number q = supply->q(time);
    const auto [maintenance_rate, construction_rate] = reactions();
    Number maintenance = maintenance_rate.at(q);
    Number construction = construction_rate.at(q);
    if (const auto* known = supply->known_at(time)) {
      if (known->threshold == Threshold::maintenance && mode != Mode::full) {
        maintenance = supply->maintenance;
        construction = ZERO;
      } else if (known->threshold == Threshold::withdrawal) {
        maintenance = supply->maintenance;
        construction = supply->construction;
      }
    }
    const Number growth = supply->gamma * construction;
    const Number gas = six * (maintenance + growth);
    const Number unmet_maintenance =
        mode == Mode::maintenance_limited ? supply->maintenance - maintenance : ZERO;
    const Number unmet_construction = mode != Mode::full ? supply->construction - construction : ZERO;
    return {supply->public_forcing,
            positive_output(q), positive_output(construction), positive_output(maintenance),
            positive_output(growth), positive_output(gas), positive_output(gas),
            positive_output(unmet_maintenance), positive_output(unmet_construction),
            positive_output(supply->gamma * unmet_construction)};
  }
};

Time find_contact(const Branch& branch, const Time& right, Pool pool) {
  const Number& opening = branch.opening.at(pool);
  const Time& origin = branch.start;
  const auto& supply = branch.supply;
  const AffineRate rate = pool == Pool::hexose ? AffineRate{-supply->withdrawal, two}
                                               : branch.water_rate();
  if (supply->constant_delivery || rate.slope.exact_zero()) {
    const Number derivative = rate.at(supply->q(origin));
    if (compare(derivative) >= 0) return {};
    auto contact = instant(*origin - opening / derivative);
    return order(contact, right) <= 0 ? contact : Time{};
  }
  const auto stationary = pool == Pool::water
                              ? supply->cut(-rate.constant / rate.slope, origin, right, Threshold::water_stationary)
                              : Time{};
  const auto stock = [&](const Time& time) {
    return opening + rate.extent(*time - *origin, branch.hydrolysis(time));
  };
  Time left = origin;
  for (const auto& bound : {stationary, right}) {
    if (!bound) continue;
    const int sign = compare(stock(bound));
    if (sign == 0) return bound;
    if (sign < 0) {
      return instant(certified::decreasing_root(
          [&](const Number& time) { return stock(instant(time)); }, *left, *bound));
    }
    left = bound;
  }
  return {};
}

constexpr std::array marker_order{
    Marker::opening, Marker::sample, Marker::forcing_knot, Marker::hexose_zero_contact,
    Marker::hexose_release, Marker::horizon, Marker::water_depleted};
using Markers = std::uint32_t;
constexpr Markers flag(Marker marker) { return Markers{1} << static_cast<unsigned>(marker); }
constexpr Markers physical_events =
    flag(Marker::hexose_zero_contact) | flag(Marker::hexose_release) | flag(Marker::water_depleted);

std::vector<Marker> ordered_markers(Markers mask) {
  std::vector<Marker> markers;
  for (const auto marker : marker_order) {
    if ((mask & flag(marker)) != 0) markers.push_back(marker);
  }
  return markers;
}

using BranchPtr = std::shared_ptr<const Branch>;

struct Point {
  Time time;
  Snapshot state;
  Markers markers{};
  BranchPtr left;
  BranchPtr right;
};

Row row_at(const Point& point, Markers markers) {
  return {point.state.record(point.time), ordered_markers(markers),
          point.left ? std::optional{point.left->rates(point.time)} : std::nullopt,
          point.right ? std::optional{point.right->rates(point.time)} : std::nullopt};
}

struct Advancement {
  Status status{};
  std::vector<Point> points;
};

NumericalFailure failure(const Unresolved& error, std::string channel,
                         const Time& boundary, const Point& accepted) {
  return NumericalFailure(error.what(), std::move(channel),
                          {accepted.time->enclosure()[0], boundary->enclosure()[1]},
                          accepted.state.record(accepted.time));
}

Advancement advance(const Request& request) {
  const auto& inventory = request.opening;
  Snapshot opening{
      {Number::rational(inventory.sucrose_umol), Number::rational(inventory.hexose_umol),
       Number::rational(inventory.repeat_umol), Number::rational(inventory.water_g)}, {}};
  std::vector<Point> points{{instant(ZERO), std::move(opening), flag(Marker::opening), {}, {}}};
  if (points.front().state.at(Pool::water).exact_zero()) {
    points.front().markers |= flag(Marker::water_depleted);
    return {Status::water_depleted, std::move(points)};
  }

  bool preceding_empty = false;
  for (std::size_t segment_index = 0; segment_index < request.forcing.size(); ++segment_index) {
    const auto& segment = request.forcing[segment_index];
    const auto final = instant(Number::rational(segment.end_min));
    auto boundary = final;
    std::string_view channel = "donor_threshold";
    try {
      const auto& entry = points.back();
      auto supply = std::make_shared<Supply>(
          supply_for(segment, request.parameters, entry.time, final, entry.state));
      for (const auto& bound : supply->partition()) {
        while (points.back().time != bound) {
          auto& current = points.back();
          boundary = bound;
          channel = "hexose";
          const auto midpoint = instant((*current.time + *bound) / two);
          const Number delivery = two * supply->q(midpoint);
          const int incoming = compare(delivery, supply->withdrawal);
          const bool open_hexose = compare(current.state.at(Pool::hexose)) > 0;
          Mode mode = Mode::full;
          if (!open_hexose && incoming < 0) {
            mode = compare(delivery, supply->maintenance) <= 0 ? Mode::maintenance_limited
                                                               : Mode::construction_limited;
          }
          const bool empty = !open_hexose && incoming <= 0;
          const auto branch = std::make_shared<const Branch>(supply, current.time, current.state, mode, empty);
          const auto hexose_contact =
              open_hexose && incoming < 0 ? find_contact(*branch, bound, Pool::hexose) : Time{};
          if (hexose_contact && order(hexose_contact, bound) != 0) boundary = hexose_contact;

          channel = "water";
          const auto water_contact = find_contact(*branch, boundary, Pool::water);
          if (water_contact && order(water_contact, boundary) != 0) boundary = water_contact;

          channel = "accepted_state";
          if (order(current.time, boundary) >= 0) {
            throw Unresolved("accepted interval has no certified positive duration");
          }
          Snapshot closing = branch->point(boundary);
          Markers markers{};
          if (hexose_contact && order(hexose_contact, boundary) == 0) {
            closing.at(Pool::hexose) = ZERO;
            markers |= flag(Marker::hexose_zero_contact);
          }
          if (water_contact) {
            closing.at(Pool::water) = ZERO;
            markers |= flag(Marker::water_depleted);
          }
          if (boundary == final) {
            const auto marker = segment_index + 1 == request.forcing.size() ? Marker::horizon
                                                                           : Marker::forcing_knot;
            markers |= flag(marker);
          }
          // A proposed interval is committed only after checking its state and sided rates.
          static_cast<void>(closing.record(boundary));
          static_cast<void>(branch->rates(current.time));
          static_cast<void>(branch->rates(boundary));
          if (preceding_empty && !empty) current.markers |= flag(Marker::hexose_release);
          current.right = branch;
          points.push_back({boundary, std::move(closing), markers, branch, {}});
          if (water_contact) return {Status::water_depleted, std::move(points)};
          preceding_empty = empty;
        }
      }
    } catch (const Unresolved& error) {
      throw failure(error, std::string(channel), boundary, points.back());
    }
  }
  return {Status::completed, std::move(points)};
}

Result render(const Advancement& advancement, const std::vector<double>& samples) {
  Result result{advancement.status, {}, {}};
  result.rows.reserve(advancement.points.size() + samples.size());
  std::size_t sample_index = 0;
  for (const auto& point : advancement.points) {
    Markers markers = point.markers;
    try {
      while (sample_index < samples.size()) {
        auto stamp = instant(Number::rational(samples[sample_index]));
        const int side = order(stamp, point.time);
        if (side > 0) break;
        ++sample_index;
        if (side == 0) {
          markers |= flag(Marker::sample);
          break;
        }
        const auto& branch = point.left;
        if (!branch) throw Unresolved("sample precedes first accepted state");
        const Point sampled{stamp, branch->point(stamp), flag(Marker::sample), branch, branch};
        result.rows.push_back(row_at(sampled, sampled.markers));
      }
      if (markers != 0) {
        result.rows.push_back(row_at(point, markers));
        if ((point.markers & physical_events) != 0) {
          result.event_evidence.push_back({output(*point.time), ordered_markers(point.markers),
                                           point.time->enclosure(), point.time->exact_fraction()});
        }
      }
    } catch (const Unresolved& error) {
      const auto& accepted = advancement.points.back();
      throw NumericalFailure(error.what(), "trace", point.time->enclosure(), accepted.state.record(accepted.time));
    }
  }
  return result;
}

void bounded(double value, double minimum, double maximum, std::string_view field) {
  if (!std::isfinite(value) || value < minimum || value > maximum) {
    throw InvalidRequest(std::string(field) + " is outside its finite admitted domain");
  }
}

} // namespace

NumericalFailure::NumericalFailure(std::string message, std::string failed_channel,
                                   std::array<std::string, 2> bracket, Checkpoint accepted)
    : std::runtime_error(std::move(message)), channel(std::move(failed_channel)),
      bracket_min(std::move(bracket)), checkpoint(accepted) {}

void validate_request(const Request& request) {
  const auto& opening = request.opening;
  bounded(opening.sucrose_umol, 0, 1000000, "opening.sucrose_umol");
  bounded(opening.hexose_umol, 0, 1000000, "opening.hexose_umol");
  bounded(opening.repeat_umol, 0, 1000000, "opening.repeat_umol");
  bounded(opening.water_g, 0, 1000, "opening.water_g");
  const auto& parameters = request.parameters;
  bounded(parameters.hydrolysis_per_min, 0, 1, "parameters.hydrolysis_per_min");
  bounded(parameters.maintenance_umol_per_min, 0, 10000, "parameters.maintenance_umol_per_min");
  bounded(parameters.construction_umol_per_min, 0, 10000, "parameters.construction_umol_per_min");
  bounded(parameters.growth_oxidation_per_repeat, 0, 10, "parameters.growth_oxidation_per_repeat");
  if (request.forcing.empty() || request.forcing.size() > 1024) {
    throw InvalidRequest("forcing must contain 1 to 1024 segments");
  }
  const Number minimum_duration = Number::decimal("0.000001");
  Number start = ZERO;
  for (const auto& segment : request.forcing) {
    const auto& forcing = segment.forcing;
    bounded(segment.end_min, 0, 10000, "forcing.end_min");
    const Number end = Number::rational(segment.end_min);
    if (compare(end - start, minimum_duration) < 0) {
      throw InvalidRequest("forcing segment duration must be at least 0.000001 min");
    }
    start = end;
    bounded(forcing.accepted_sucrose_umol_per_min, 0, 10000, "forcing.accepted_sucrose_umol_per_min");
    bounded(forcing.phloem_solvent_g_per_min, 0, 16, "forcing.phloem_solvent_g_per_min");
    bounded(forcing.xylem_solvent_g_per_min, -16, 16, "forcing.xylem_solvent_g_per_min");
    bounded(forcing.evaporation_g_per_min, 0, 16, "forcing.evaporation_g_per_min");
    bounded(forcing.temperature_c, 0, 40, "forcing.temperature_c");
  }
  if (request.sample_minutes.size() > 16384) {
    throw InvalidRequest("sample_minutes must contain at most 16384 times");
  }
  double previous = -1;
  for (const double stamp : request.sample_minutes) {
    bounded(stamp, 0, request.forcing.back().end_min, "sample_minutes");
    if (stamp <= previous) throw InvalidRequest("sample_minutes must be strictly increasing");
    previous = stamp;
  }
}

Result simulate(const Request& request) {
  validate_request(request);
  const auto advancement = advance(request);
  return render(advancement, request.sample_minutes);
}

} // namespace cropsim::research::derived_fruit
