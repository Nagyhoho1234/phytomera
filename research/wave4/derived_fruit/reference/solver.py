"""Analytic advancement of each certified wet forcing and donor mode."""

import math
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from .certified import (
    ONE, ZERO, Number, Unresolved, as_number, compare, decreasing_root, exp,
    hydrolysis_factors, ln, one_minus_exp,
)
from .request import CONTRACT, FORCING_FIELDS, STATE_FIELDS, Request

WATER_MASS = as_number(Fraction("0.000018015"))
DRY_MASSES = tuple(as_number(Fraction(value)) for value in ("0.000342297", "0.000180156", "0.000162141"))
TRANSACTION_FIELDS = (
    "hydrolysis_umol_per_min", "repeat_construction_umol_per_min",
    "maintenance_oxidation_umol_per_min", "growth_oxidation_umol_per_min",
    "oxygen_in_umol_per_min", "carbon_dioxide_out_umol_per_min",
    "unmet_maintenance_umol_per_min", "unmet_construction_umol_per_min",
    "unmet_growth_oxidation_umol_per_min",
)
CUMULATIVE_FIELDS = tuple(name.removesuffix("_per_min") for name in (*FORCING_FIELDS[:4], *TRANSACTION_FIELDS))
MARKER_ORDER = (
    "opening", "sample", "forcing_knot", "hexose_zero_contact", "hexose_release",
    "horizon", "water_depleted",
)


class NumericalFailure(ArithmeticError):
    """A rejected trial with its last accepted snapshot."""

    def __init__(self, channel, bracket, checkpoint, detail):
        super().__init__(detail)
        self.channel = channel
        self.bracket = bracket
        self.checkpoint = checkpoint

    def to_dict(self):
        return {
            "status": "numerical_failure", "channel": self.channel, "bracket_min": self.bracket,
            "checkpoint": self.checkpoint, "message": str(self),
        }


def _number(value, *, sign_required=False):
    result = float(value)
    if not math.isfinite(result):
        raise Unresolved("a reported value is outside finite binary64")
    if sign_required and result == 0 and (value.lo > 0 or value.hi < 0):
        raise Unresolved("binary64 output underflow would erase a certified nonzero value")
    return 0.0 if result == 0 else result


def _signed_number(value):
    return _number(value, sign_required=True)


@dataclass(frozen=True)
class Snapshot:
    amounts: tuple[Number, ...]
    cumulative: tuple[Number, ...]

    def record(self, time):
        sucrose, hexose, repeat, water = self.amounts
        dry = sum(mass * amount for mass, amount in zip(DRY_MASSES, self.amounts[:3], strict=True))
        amounts = dict(zip(STATE_FIELDS, map(_signed_number, self.amounts), strict=True))
        if any(value < 0 for value in amounts.values()):
            raise Unresolved("negative accepted constituent")
        cumulative = dict(zip(CUMULATIVE_FIELDS, map(_signed_number, self.cumulative), strict=True))
        if any(value < 0 for name, value in cumulative.items() if name != "xylem_solvent_g"):
            raise Unresolved("negative accepted directed transfer or extent")
        return {
            "time_min": _number(time), **amounts, "dry_mass_g": _number(dry),
            "fresh_mass_g": _number(dry + water),
            "carbon_umol": _number(12 * sucrose + 6 * hexose + 6 * repeat),
            "cumulative": cumulative,
        }


@dataclass(frozen=True)
class AffineRate:
    """Rate given as a constant plus a multiple of hydrolysis delivery q_h."""

    constant: Number = ZERO
    slope: Number = ZERO

    def at(self, q):
        return self.constant + self.slope * q

    def extent(self, duration, hydrolysis):
        return self.constant * duration + self.slope * hydrolysis


@dataclass
class Supply:
    start: Number
    end: Number
    initial_sucrose: Number
    forcing: tuple[Number, ...]
    k: Number
    maintenance: Number
    construction: Number
    gamma: Number
    _known_delivery: dict[int, tuple[Number, Number, str | None]] = field(default_factory=dict)

    @classmethod
    def build(cls, start, end, sucrose, forcing, parameters):
        temperature = forcing[-1]
        exponent = (temperature.exact - 20) / 10
        if exponent.denominator == 1:
            factor = as_number(Fraction(2) ** exponent.numerator)
        else:
            factor = exp(as_number(exponent) * ln(as_number(2)))
        return cls(start, end, sucrose, forcing, *(factor * parameter for parameter in parameters[:3]), parameters[3])

    @property
    def influx(self):
        return self.forcing[0]

    @property
    def delivery_start(self):
        return self.k * self.initial_sucrose

    @property
    def constant(self):
        # k=0 implies no hydrolysis even when incoming feed increases S.
        return self.k.exact == 0 or (
            self.delivery_start.exact is not None and self.delivery_start.exact == self.influx.exact
        )

    @property
    def withdrawal(self):
        return self.maintenance + self.construction * (ONE + self.gamma)

    def q(self, time):
        if self.constant or time is self.start:
            return self.delivery_start
        known = self._known_delivery.get(id(time))
        if known is not None:
            return known[1]
        z = self.k * (time - self.start)
        return self.delivery_start * exp(-z) + self.influx * one_minus_exp(z)

    def cut(self, level, left, right, tag=None):
        """Find the calibrated delivery level in the open interval."""
        if self.constant:
            return None
        start_rate, end_rate = self.q(left), self.q(right)
        if (
            start_rate.exact == level.exact and level.exact is not None
            or end_rate.exact == level.exact and level.exact is not None
        ):
            return None
        side_start = compare(start_rate, level)
        side_end = compare(end_rate, level)
        if side_start == side_end or side_start == 0 or side_end == 0:
            return None
        ratio = (level - self.influx) / (self.delivery_start - self.influx)
        cut = self.start - ln(ratio) / self.k
        if compare(left, cut) >= 0 or compare(cut, right) >= 0:
            raise Unresolved("analytic rate threshold is not certified interior")
        self._known_delivery[id(cut)] = (cut, level, tag)
        return cut

    def partition(self):
        maintenance = self.maintenance / 2
        withdrawal = self.withdrawal / 2
        a = self.cut(maintenance, self.start, self.end, "maintenance")
        b = self.cut(withdrawal, self.start, self.end, "withdrawal")
        if a is None:
            cuts = [b] if b is not None else []
        elif b is None:
            cuts = [a]
        elif self.construction.exact == 0:
            cuts = [a]
        else:
            cuts = [a, b] if compare(a, b) < 0 else [b, a]
        return (self.start, *cuts, self.end)


@dataclass(frozen=True)
class Branch:
    supply: Supply
    start: Number
    opening: Snapshot
    mode: str
    hexose_empty: bool

    def reaction_rates(self):
        supply = self.supply
        maintenance, construction = supply.maintenance, supply.construction
        if self.mode == "full":
            return AffineRate(maintenance), AffineRate(construction)
        if self.mode == "maintenance_limited":
            return AffineRate(ZERO, as_number(2)), AffineRate()
        share = ONE + supply.gamma
        return AffineRate(maintenance), AffineRate(-maintenance / share, 2 / share)

    def water_rate(self):
        maintenance, construction = self.reaction_rates()
        _, phloem, xylem, evaporation, _ = self.supply.forcing
        growth_water = ONE + 6 * self.supply.gamma
        return AffineRate(
            phloem + xylem - evaporation + WATER_MASS * (6 * maintenance.constant + growth_water * construction.constant),
            WATER_MASS * (-ONE + 6 * maintenance.slope + growth_water * construction.slope),
        )

    def hexose_rate(self):
        return AffineRate(-self.supply.withdrawal, as_number(2))

    def hydrolysis(self, time):
        duration = time - self.start
        if self.supply.constant:
            return self.supply.delivery_start * duration
        initial_rate, influx = self.supply.q(self.start), self.supply.influx
        _, phi, complement = hydrolysis_factors(self.supply.k * duration)
        return duration * (initial_rate * phi + influx * complement)

    def point(self, time):
        duration = time - self.start
        hydrolysis = self.hydrolysis(time)
        influx, phloem, xylem, evaporation, _ = self.supply.forcing
        maintenance_rate, construction_rate = self.reaction_rates()
        maintenance = maintenance_rate.extent(duration, hydrolysis)
        construction = construction_rate.extent(duration, hydrolysis)
        oxidation = self.supply.gamma * construction
        gas = 6 * (maintenance + oxidation)
        unmet_maintenance = (
            self.supply.maintenance * duration - maintenance if self.mode == "maintenance_limited" else ZERO
        )
        unmet_construction = (
            self.supply.construction * duration - construction if self.mode != "full" else ZERO
        )
        changes = (
            influx * duration, phloem * duration, xylem * duration, evaporation * duration,
            hydrolysis, construction, maintenance, oxidation, gas, gas,
            unmet_maintenance, unmet_construction, self.supply.gamma * unmet_construction,
        )
        sucrose, hexose, repeat, water = self.opening.amounts
        if self.supply.k.exact == 0:
            sucrose += changes[0]
        elif not self.supply.constant:
            exponential, phi, _ = hydrolysis_factors(self.supply.k * duration)
            sucrose = sucrose * exponential + changes[0] * phi
        hexose = ZERO if self.hexose_empty else hexose + 2 * hydrolysis - construction - maintenance - oxidation
        water += changes[1] + changes[2] - changes[3] + WATER_MASS * (-hydrolysis + construction + gas)
        return Snapshot(
            (sucrose, hexose, repeat + construction, water),
            tuple(value + change for value, change in zip(self.opening.cumulative, changes, strict=True)),
        )

    def rates(self, time):
        q = self.supply.q(time)
        maintenance_rate, construction_rate = self.reaction_rates()
        maintenance = maintenance_rate.at(q)
        construction = construction_rate.at(q)
        known = self.supply._known_delivery.get(id(time))
        at_maintenance = known is not None and known[2] == "maintenance"
        at_withdrawal = known is not None and known[2] == "withdrawal"
        if at_maintenance and self.mode != "full":
            maintenance, construction = self.supply.maintenance, ZERO
        if at_withdrawal:
            maintenance, construction = self.supply.maintenance, self.supply.construction
        oxidation = self.supply.gamma * construction
        gas = 6 * (maintenance + oxidation)
        unmet_maintenance = self.supply.maintenance - maintenance if self.mode == "maintenance_limited" else ZERO
        unmet_construction = self.supply.construction - construction if self.mode != "full" else ZERO
        realized = (
            q, construction, maintenance, oxidation, gas, gas,
            unmet_maintenance, unmet_construction, self.supply.gamma * unmet_construction,
        )
        values = tuple(map(_signed_number, realized))
        if any(value < 0 for value in values):
            raise Unresolved("negative realized or unserved reaction rate")
        return dict(zip(
            (*FORCING_FIELDS, *TRANSACTION_FIELDS), (*map(_number, self.supply.forcing), *values), strict=True,
        ))


def find_contact(branch, right, channel):
    """Return the first certified zero of a positive opening stock."""
    origin = branch.start
    index = 1 if channel == "hexose" else 3
    initial = branch.opening.amounts[index]
    rate = branch.hexose_rate() if channel == "hexose" else branch.water_rate()
    supply = branch.supply
    if supply.constant or rate.slope.exact == 0:
        # A constant branch can certify exact contact times and exact ties.
        derivative = rate.at(supply.q(origin))
        if compare(derivative) >= 0:
            return None
        contact = origin - initial / derivative
        return contact if compare(contact, right) <= 0 else None
    stationary = supply.cut(-rate.constant / rate.slope, origin, right) if channel == "water" else None

    def stock(time):
        return initial + rate.extent(time - origin, branch.hydrolysis(time))

    left = origin
    for bound in (stationary, right) if stationary is not None else (right,):
        sign = compare(stock(bound))
        if sign == 0:
            return bound
        if sign < 0:
            return decreasing_root(stock, left, bound)
        left = bound
    return None


@dataclass(frozen=True)
class DenseInterval:
    _start: Number
    _end: Number
    _branch: Branch
    _final: Snapshot

    @property
    def start_min(self) -> Decimal:
        return self._start.center

    @property
    def end_min(self) -> Decimal:
        return self._end.center

    @property
    def mode(self) -> str:
        return self._branch.mode

    @property
    def hydrolysis_per_min(self) -> float:
        return float(self._branch.supply.k)

    def rates(self, time_min):
        if time_min == self.start_min:
            time = self._start
        elif time_min == self.end_min:
            time = self._end
        else:
            time = as_number(time_min)
            if compare(time, self._start) < 0 or compare(time, self._end) > 0:
                raise ValueError("dense rate query is outside its accepted interval")
        return self._branch.rates(time)


def _bracket(time):
    return [str(time.lo), str(time.hi)]


def _evidence(time, markers):
    result = {"time_min": _number(time), "markers": sorted(markers, key=MARKER_ORDER.index), "bracket_min": _bracket(time)}
    if time.exact is not None:
        result["exact_time_min"] = str(time.exact)
    return result


@dataclass
class _Point:
    time: Number
    state: Snapshot
    markers: set[str]
    left: Branch | None
    right: Branch | None = None

    def record(self):
        return {
            **self.state.record(self.time), "markers": sorted(self.markers, key=MARKER_ORDER.index),
            "rates_left": None if self.left is None else self.left.rates(self.time),
            "rates_right": None if self.right is None else self.right.rates(self.time),
        }


@dataclass(frozen=True)
class Trace:
    status: str
    intervals: tuple[DenseInterval, ...]
    _points: tuple[_Point, ...]
    _default_samples: tuple[Fraction, ...]
    _horizon: Fraction

    def to_dict(self, sample_minutes=None):
        samples = self._default_samples if sample_minutes is None else tuple(
            Fraction(float(value)) for value in sample_minutes
        )
        if any(not 0 <= value <= self._horizon for value in samples) or any(a >= b for a, b in zip(samples, samples[1:])):
            raise ValueError("dense samples must be strictly increasing within the requested horizon")
        rows = []
        evidence = []
        sample_index = 0
        for index, point in enumerate(self._points):
            markers = set(point.markers)
            bracket = _bracket(point.time)
            try:
                while sample_index < len(samples):
                    stamp = as_number(samples[sample_index])
                    side = compare(stamp, point.time)
                    if side > 0:
                        break
                    sample_index += 1
                    if side == 0:
                        markers.add("sample")
                        break
                    branch = self.intervals[index - 1]._branch
                    rows.append(_Point(stamp, branch.point(stamp), {"sample"}, branch, branch).record())
                if markers:
                    rows.append(_Point(point.time, point.state, markers, point.left, point.right).record())
                    if point.markers & {"hexose_zero_contact", "hexose_release", "water_depleted"}:
                        evidence.append(_evidence(point.time, point.markers))
            except Unresolved as error:
                raise NumericalFailure("trace", bracket, self._points[-1].state.record(self._points[-1].time), str(error)) from error
        return {"contract": CONTRACT, "status": self.status, "rows": rows, "event_evidence": evidence}


def simulate(request: Request) -> Trace:
    """Advance accepted branches independently of requested report times."""
    opening = Snapshot(tuple(map(as_number, request.opening)), (ZERO,) * len(CUMULATIVE_FIELDS))
    points = [_Point(ZERO, opening, {"opening"}, None)]
    intervals = []
    if opening.amounts[-1].exact == 0:
        points[0].markers.add("water_depleted")
        return Trace("water_depleted", (), tuple(points), request.sample_minutes, request.forcing[-1].end_min)
    parameters = tuple(map(as_number, request.parameters))
    preceding_empty = False
    for index, segment in enumerate(request.forcing):
        entry = points[-1]
        final = as_number(segment.end_min)
        channel = "donor_threshold"
        boundary = final
        try:
            supply = Supply.build(entry.time, final, entry.state.amounts[0], tuple(map(as_number, segment.forcing)), parameters)
            partition = supply.partition()
            for bound in partition[1:]:
                while points[-1].time is not bound:
                    current = points[-1]
                    boundary = bound
                    channel = "hexose"
                    midpoint = (current.time + bound) / 2
                    demand = supply.withdrawal
                    incoming = compare(2 * supply.q(midpoint), demand)
                    open_hexose = compare(current.state.amounts[1]) > 0
                    if open_hexose or incoming >= 0:
                        mode = "full"
                    else:
                        mode = "maintenance_limited" if compare(2 * supply.q(midpoint), supply.maintenance) <= 0 else "construction_limited"
                    empty = not open_hexose and incoming <= 0
                    branch = Branch(supply, current.time, current.state, mode, empty)
                    hexose_contact = find_contact(branch, bound, "hexose") if open_hexose and incoming < 0 else None
                    if hexose_contact is not None:
                        boundary = bound if compare(hexose_contact, bound) == 0 else hexose_contact
                    channel = "water"
                    water_contact = find_contact(branch, boundary, "water")
                    if water_contact is not None:
                        boundary = boundary if compare(water_contact, boundary) == 0 else water_contact
                    channel = "accepted_state"
                    if compare(current.time, boundary) >= 0:
                        raise Unresolved("accepted interval has no certified positive duration")
                    closing = branch.point(boundary)
                    sucrose, hexose, repeat, water = closing.amounts
                    markers = set()
                    if hexose_contact is not None and compare(hexose_contact, boundary) == 0:
                        hexose = ZERO
                        markers.add("hexose_zero_contact")
                    if water_contact is not None:
                        water = ZERO
                        markers.add("water_depleted")
                    if boundary is final:
                        markers.add("horizon" if index == len(request.forcing) - 1 else "forcing_knot")
                    closing = Snapshot((sucrose, hexose, repeat, water), closing.cumulative)
                    closing.record(boundary)
                    branch.rates(current.time)
                    branch.rates(boundary)
                    if preceding_empty and not empty:
                        current.markers.add("hexose_release")
                    current.right = branch
                    intervals.append(DenseInterval(current.time, boundary, branch, closing))
                    points.append(_Point(boundary, closing, markers, branch))
                    if water_contact is not None:
                        return Trace("water_depleted", tuple(intervals), tuple(points), request.sample_minutes, request.forcing[-1].end_min)
                    preceding_empty = empty
        except Unresolved as error:
            accepted = points[-1]
            raise NumericalFailure(
                channel, [str(accepted.time.lo), str(boundary.hi)],
                accepted.state.record(accepted.time), str(error),
            ) from error
    return Trace("completed", tuple(intervals), tuple(points), request.sample_minutes, request.forcing[-1].end_min)
