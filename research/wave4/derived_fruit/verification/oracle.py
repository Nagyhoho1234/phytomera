"""Independent reflected-stock witness and closed-form trajectory for synthetic cases."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal as D, localcontext
from fractions import Fraction

STATE = ("sucrose_umol", "hexose_umol", "repeat_umol", "water_g")
FORCING = (
    "accepted_sucrose_umol", "phloem_solvent_g", "xylem_solvent_g", "evaporation_g",
)
REACTIONS = (
    "hydrolysis_umol", "repeat_construction_umol", "maintenance_oxidation_umol",
    "growth_oxidation_umol",
)
GASES = ("oxygen_in_umol", "carbon_dioxide_out_umol")
SHORTFALLS = ("unmet_maintenance_umol", "unmet_construction_umol", "unmet_growth_oxidation_umol")
CHANNELS = FORCING + REACTIONS + GASES + SHORTFALLS
SU, PH, XY, EV = FORCING
HY, RE, MA, GR = REACTIONS
OI, CO = GASES
UM, UR, UG = SHORTFALLS
ATOMS = {"C": D("12.011"), "H": D("1.008"), "O": D("15.999")}
FORMULAS = ((12, 22, 11), (6, 12, 6), (6, 10, 5), (0, 2, 1), (0, 0, 2), (1, 0, 2))
MASS = tuple(sum(count * mass for count, mass in zip(formula, ATOMS.values())) / 10**6
             for formula in FORMULAS)


def binary64(value):
    """Use the declared value after JSON's binary64 conversion."""
    return D.from_float(float(value))


def rational_ratio(numerator, denominator):
    ratio = Fraction(numerator) / Fraction(denominator)
    return D(ratio.numerator) / D(ratio.denominator)


def mean_exponential(z):
    """Return mean(exp(-x)) and its complement on 0 <= x <= z."""
    if not z:
        return D(1), D(0)
    if abs(z) >= D("0.125"):
        mean = (1 - (-z).exp()) / z
        return mean, 1 - mean
    term = z / 2
    deficit = term
    for denominator in range(3, 193):
        term *= -z / denominator
        new = deficit + term
        if new == deficit:
            return 1 - deficit, deficit
        deficit = new
    raise ArithmeticError("exponential mean exhausted its series budget")


def crossing(left, right, fn):
    """Return the bracket containing first contact on a decreasing function."""
    if fn(right) == 0:
        return right, right
    if not fn(left) > 0 > fn(right):
        raise ArithmeticError("contact bracket has incompatible signs")
    for _ in range(192):
        middle = (left + right) / 2
        if middle in (left, right):
            break
        if fn(middle) > 0:
            left = middle
        else:
            right = middle
    return left, right


@dataclass
class Units:
    """Internal quantity per g, per µmol and per minute; output remains canonical."""

    mass: D = D(1)
    amount: D = D(1)
    time: D = D(1)

    def factor(self, key):
        if key == "temperature_c":
            return D(1)
        basis = self.mass if key.removesuffix("_per_min").endswith("_g") else self.amount
        return basis / self.time if key.endswith("_per_min") else basis


@dataclass
class Segment:
    start: D
    end: D
    opening: tuple[D, ...]
    water_factor: D
    k: D
    maintenance: D
    construction: D
    gamma: D
    forcing: dict[str, D]
    temperature: D

    @property
    def demand(self):
        return self.maintenance + (1 + self.gamma) * self.construction

    @property
    def length(self):
        return self.end - self.start

    @property
    def water_flow(self):
        return self.forcing[PH] + self.forcing[XY] - self.forcing[EV]

    @property
    def feed(self):
        return self.forcing[SU]

    @property
    def supply_shape(self):
        if not self.k:
            return D(0), D(0)
        return 2 * self.feed, 2 * (self.k * self.opening[0] - self.feed)

    def supply(self, local):
        return 2 * self.k * self.sucrose(local)

    def sucrose(self, local):
        mean, _ = mean_exponential(self.k * local)
        return self.opening[0] * (-self.k * local).exp() + self.feed * local * mean

    def hydrolyzed(self, local):
        mean, deficit = mean_exponential(self.k * local)
        return local * (self.k * self.opening[0] * mean + self.feed * deficit)

    def free_hexose(self, local):
        return self.opening[1] + 2 * self.hydrolyzed(local) - self.demand * local

    def exponential_root(self, base, excess):
        """Interior root of base + excess·exp(-k*t), when one exists."""
        if not self.k or not excess:
            return None
        ratio = -base / excess
        if not 0 < ratio < 1:
            return None
        pivot = -ratio.ln() / self.k
        return pivot if pivot < self.length else None

    def supply_crossing(self, level):
        base, excess = self.supply_shape
        return self.exponential_root(base - level, excess)

    def hexose(self, local):
        free = self.free_hexose(local)
        stationary = self.supply_crossing(self.demand)
        minimal = min(D(0), free)
        if stationary is not None and stationary < local:
            minimal = min(minimal, self.free_hexose(stationary))
        return free - minimal

    def divisions(self):
        """Derive reflection roots without stepping or committing a donor mode."""
        candidates = [D(0), self.length]
        pivot = self.supply_crossing(self.demand)
        if pivot is not None:
            candidates.insert(1, pivot)
        contact = {}
        for left, right in zip(candidates, candidates[1:]):
            if self.free_hexose(left) > 0 >= self.free_hexose(right):
                if self.supply_shape[1] == 0:
                    root = rational_ratio(self.opening[1], self.demand - self.supply(D(0)))
                    bounds = (root, root)
                else:
                    bounds = crossing(left, right, self.free_hexose)
                contact[bounds[1]] = bounds
        cuts = set(candidates + list(contact))
        threshold = self.supply_crossing(self.maintenance)
        if threshold is not None:
            cuts.add(threshold)
        return sorted(cuts), contact


@dataclass
class Piece:
    segment: Segment
    left: D
    right: D
    before: dict[str, D]
    empty: bool
    maintenance_priority: bool

    def uptake_shapes(self):
        """Return intercept/coefficient on hydrolytic supply for each allocation."""
        seg = self.segment
        available = seg.supply((self.left + self.right) / 2)
        if not self.empty or available >= seg.demand:
            return (seg.maintenance, D(0)), (seg.construction, D(0))
        if self.maintenance_priority:
            return (D(0), D(1)), (D(0), D(0))
        q = 1 / (1 + seg.gamma)
        return (seg.maintenance, D(0)), (-seg.maintenance * q, q)

    def transfers(self, clock, instantaneous=False):
        seg = self.segment
        if instantaneous:
            duration, delivered = D(1), seg.supply(clock)
        else:
            duration = clock - self.left
            delivered = 2 * (seg.hydrolyzed(clock) - seg.hydrolyzed(self.left))
        (m0, m1), (r0, r1) = self.uptake_shapes()
        m = m0 * duration + m1 * delivered
        r = r0 * duration + r1 * delivered
        g = seg.gamma * r
        oxygen = 6 * (m + g)
        gap = seg.construction * duration - r
        result = {key: value * duration for key, value in seg.forcing.items()}
        result.update(zip(REACTIONS + GASES + SHORTFALLS, (
            delivered / 2, r, m, g, oxygen, oxygen,
            seg.maintenance * duration - m, gap, seg.gamma * gap,
        )))
        return result

    def cumulative(self, clock):
        changes = self.transfers(clock)
        return {key: self.before[key] + changes[key] for key in CHANNELS}

    def water(self, clock):
        t = self.cumulative(clock)
        return self.segment.opening[3] + t[PH] + t[XY] - t[EV] + self.segment.water_factor * (
            -t[HY] + t[RE] + 6 * (t[MA] + t[GR]))

    def water_shape(self):
        seg = self.segment
        (m0, m1), (r0, r1) = self.uptake_shapes()
        offset = seg.water_flow + seg.water_factor * ((1 + 6 * seg.gamma) * r0 + 6 * m0)
        factor = seg.water_factor * (-D("0.5") + (1 + 6 * seg.gamma) * r1 + 6 * m1)
        supply0, supply1 = seg.supply_shape
        return offset + factor * supply0, factor * supply1

    def water_contact(self):
        base, excess = self.water_shape()
        pivot = self.segment.exponential_root(base, excess)
        checkpoints = [self.left, self.right]
        if pivot is not None and self.left < pivot < self.right:
            checkpoints.insert(1, pivot)
        for left, right in zip(checkpoints, checkpoints[1:]):
            w_left, w_right = self.water(left), self.water(right)
            if w_left == 0:
                return left, left
            if w_right <= 0:
                if not excess:
                    root = left + rational_ratio(w_left, -base)
                    return root, root
                return crossing(left, right, self.water)
        return None


@dataclass
class AcceptedPiece:
    piece: Piece
    stop: D
    cumulative_prior: dict[str, D]

    @property
    def start_time(self):
        return self.piece.segment.start + self.piece.left

    @property
    def end_time(self):
        seg = self.piece.segment
        return seg.end if self.stop == seg.length else seg.start + self.stop


@dataclass
class Witness:
    rows: list[dict]
    minutes: list[D]
    pieces: list[AcceptedPiece]
    brackets: dict[str, tuple[D, D]]
    status: str


def make_segment(row, params, start, opening, units):
    temperature = binary64(row["temperature_c"])
    multiplier = D(2) ** ((temperature - 20) / 10)
    forcing = {key: binary64(row[key + "_per_min"]) * units.factor(key + "_per_min")
               for key in FORCING}
    return Segment(start, binary64(row["end_min"]) * units.time, opening,
                   MASS[3] * units.mass / units.amount,
                   binary64(params["hydrolysis_per_min"]) * multiplier / units.time,
                   binary64(params["maintenance_umol_per_min"]) * multiplier * units.amount / units.time,
                   binary64(params["construction_umol_per_min"]) * multiplier * units.amount / units.time,
                   binary64(params["growth_oxidation_per_repeat"]), forcing, temperature)


def _point(t, accepted, water_zero, hexose_zero, units):
    seg = accepted.piece.segment
    local = accepted.stop if t == accepted.end_time else t - seg.start
    cumulative = accepted.piece.cumulative(local)
    state = (
        seg.sucrose(local),
        D(0) if hexose_zero else seg.hexose(local),
        seg.opening[2] + cumulative[RE],
        D(0) if water_zero else accepted.piece.water(local),
    )
    totals = {key: cumulative[key] + accepted.cumulative_prior[key] for key in CHANNELS}
    return tuple(value / units.factor(key) for key, value in zip(STATE, state)), {
        key: totals[key] / units.factor(key) for key in CHANNELS}


def _rates(accepted, t, units):
    piece = accepted.piece
    clock = accepted.stop if t == accepted.end_time else t - piece.segment.start
    rates = {key + "_per_min": value / units.factor(key + "_per_min")
             for key, value in piece.transfers(clock, instantaneous=True).items()}
    rates["temperature_c"] = piece.segment.temperature
    return rates


def witness(request, *, precision=80, alternate_units=False):
    with localcontext() as ctx:
        ctx.prec = precision
        units = Units(D(1000), D("0.001"), D(1) / 60) if alternate_units else Units()
        return _witness(request, units)


def canonical_dense_rates(expected, time):
    with localcontext() as ctx:
        ctx.prec = 100
        accepted = next(p for p in expected.pieces if p.start_time <= time <= p.end_time)
        return _rates(accepted, time, Units())


def wet_extrema(expected):
    """Strictly interior stationary water witnesses on canonical accepted phases."""
    with localcontext() as ctx:
        ctx.prec = 100
        locations = []
        for accepted in expected.pieces:
            piece = accepted.piece
            pivot = piece.segment.exponential_root(*piece.water_shape())
            if pivot is not None and piece.left < pivot < accepted.stop:
                locations.append({"time_min": float(piece.segment.start + pivot),
                                  "water_g": float(piece.water(pivot))})
        return locations


def _witness(request, units):
    opening = tuple(binary64(request["opening"][key]) * units.factor(key) for key in STATE)
    cumulative = {key: D(0) for key in CHANNELS}
    pieces = []
    brackets = {}
    contacts = set()
    knots = set()
    start = end = D(0)
    depleted = not opening[3]
    horizon = binary64(request["forcing"][-1]["end_min"]) * units.time
    for row in request["forcing"]:
        if depleted:
            break
        seg = make_segment(row, request["parameters"], start, opening, units)
        cuts, roots = seg.divisions()
        before = {key: D(0) for key in CHANNELS}
        for left, right in zip(cuts, cuts[1:]):
            mid = (left + right) / 2
            piece = Piece(seg, left, right, before, seg.hexose(mid) == 0,
                          seg.supply(mid) < seg.maintenance)
            water_bracket = piece.water_contact()
            stop = water_bracket[1] if water_bracket else right
            accepted = AcceptedPiece(piece, stop, cumulative)
            pieces.append(accepted)
            end = accepted.end_time
            before = piece.cumulative(stop)
            if stop in roots:
                contacts.add(end)
                brackets[f"hexose:{end}"] = tuple((start + value) / units.time for value in roots[stop])
            if stop == seg.length and end != horizon:
                knots.add(end)
            if water_bracket:
                brackets["water"] = tuple((start + value) / units.time for value in water_bracket)
                depleted = True
                break
        new, total = _point(end, pieces[-1], depleted, end in contacts, units)
        opening = tuple(value * units.factor(key) for key, value in zip(STATE, new))
        cumulative = {key: total[key] * units.factor(key) for key in CHANNELS}
        start = end

    samples = {binary64(x) * units.time for x in request["sample_minutes"]}
    samples = {t for t in samples if t <= end}
    left = {piece.end_time: piece for piece in pieces}
    right = {piece.start_time: piece for piece in pieces}
    release = {t for t in left.keys() & right.keys()
               if left[t].piece.empty and not right[t].piece.empty}
    for t in (left.keys() & right.keys()) - contacts:
        if (not left[t].piece.empty and right[t].piece.empty
                and left[t].piece.segment.hexose(left[t].stop) == 0):
            contacts.add(t)
    minutes = sorted({D(0), end} | samples | knots | contacts | release)
    rows = []
    for t in minutes:
        lpiece, rpiece = left.get(t), right.get(t)
        if pieces and lpiece is None and rpiece is None:
            lpiece = rpiece = next(p for p in pieces if p.start_time < t < p.end_time)
        endpoint = lpiece or rpiece
        if endpoint:
            state, extents = _point(t, endpoint, depleted and t == end, t in contacts, units)
        else:
            state = tuple(value / units.factor(key) for key, value in zip(STATE, opening))
            extents = cumulative
        s, h, r, w = state
        dry = s * MASS[0] + h * MASS[1] + r * MASS[2]
        flags = {"opening": not t, "sample": t in samples, "forcing_knot": t in knots,
                 "hexose_zero_contact": t in contacts, "hexose_release": t in release,
                 "horizon": t == horizon, "water_depleted": t == end and depleted}
        rows.append(dict(zip(STATE, state)) | {
            "time_min": t / units.time,
            "carbon_umol": 12 * s + 6 * (h + r), "dry_mass_g": dry, "fresh_mass_g": dry + w,
            "markers": [key for key, active in flags.items() if active], "cumulative": extents,
            "rates_left": _rates(lpiece, t, units) if lpiece else None,
            "rates_right": _rates(rpiece, t, units) if rpiece and t != end else None,
        })
    return Witness(rows, [t / units.time for t in minutes], pieces, brackets,
                   "water_depleted" if depleted else "completed")
