"""Compare a serialized trace and independently integrated dense accepted rates."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal as D, localcontext
from functools import lru_cache
from math import cos, fsum, isfinite, pi
import sys

from .oracle import (
    CHANNELS, CO, EV, FORCING, GASES, GR, HY, MA, MASS, OI, PH, RE, STATE, SU, XY,
    binary64, canonical_dense_rates, wet_extrema,
)

EPS = sys.float_info.epsilon
DERIVED = ("dry_mass_g", "fresh_mass_g", "carbon_umol")
PROJECTIONS = STATE + DERIVED


def unit_floor(key, scale):
    return scale * (0.001 if key.removesuffix("_per_min").endswith("_g") else 1)


def tolerance(key, actual, expected, scale=1):
    if key == "time_min":
        return 5e-9 + 64 * EPS * max(abs(actual), abs(expected), 1)
    return 2e-9 * (unit_floor(key, scale) + max(abs(actual), abs(expected)))


def close(metrics, key, actual, expected, *, scale=1, limit=None):
    actual, expected = float(actual), float(expected)
    error = abs(actual - expected)
    if limit is None:
        limit = tolerance(key, actual, expected, scale)
    if not isfinite(actual) or not isfinite(expected) or error > limit:
        raise AssertionError(f"{key}: actual={actual:.17g}, expected={expected:.17g}, "
                             f"absolute error {error:.6g} > {limit:.6g}")
    if key not in metrics or error / limit > metrics[key]["fraction_of_limit"]:
        metrics[key] = {"actual": actual, "expected": expected, "absolute_error": error,
                        "limit": limit, "fraction_of_limit": error / limit}


def compare_numeric(metrics, actual, expected, *, scale=1):
    if set(actual) != set(expected):
        raise AssertionError(f"Channel mismatch: {set(actual) ^ set(expected)}")
    for key in expected:
        close(metrics, key, actual[key], expected[key], scale=scale)


def compare_rows(actual, expected, *, scale=1, markers=True, require_signs=True):
    metrics = {}
    if len(actual) != len(expected):
        raise AssertionError(f"Expected {len(expected)} rows, got {len(actual)}")
    for output, oracle in zip(actual, expected):
        if markers and set(output["markers"]) != set(oracle["markers"]):
            raise AssertionError(f"Markers at {output['time_min']}: {output['markers']} != {oracle['markers']}")
        for key in PROJECTIONS + ("time_min",):
            close(metrics, key, output[key], oracle[key], scale=scale)
        compare_numeric(metrics, output["cumulative"], oracle["cumulative"], scale=scale)
        for side in ("rates_left", "rates_right"):
            if (output[side] is None) != (oracle[side] is None):
                raise AssertionError(f"{side} mismatch at {output['time_min']}")
            if output[side] is not None:
                compare_numeric(metrics, output[side], oracle[side], scale=scale)
        if require_signs:
            for key in PROJECTIONS:
                if output[key] < 0:
                    raise AssertionError(f"Negative stock {key} at {output['time_min']}")
            for columns in (output["cumulative"], output["rates_left"], output["rates_right"]):
                if columns:
                    for key, value in columns.items():
                        if key.removesuffix("_per_min") != XY and key != "temperature_c" and value < 0:
                            raise AssertionError(f"Negative realized channel {key}: {value}")
    return metrics


def legendre(order, x):
    previous, current = 1.0, x
    for n in range(2, order + 1):
        previous, current = current, ((2 * n - 1) * x * current - (n - 1) * previous) / n
    return current, order * (previous - x * current) / (1 - x*x)


@lru_cache(maxsize=3)
def nodes(order):
    rule = []
    for i in range(1, order // 2 + 1):
        x = cos(pi * (i - 0.25) / (order + 0.5))
        for _ in range(16):
            p, slope = legendre(order, x)
            new = x - p / slope
            if abs(new - x) <= 4 * EPS:
                x = new
                break
            x = new
        else:
            raise ArithmeticError(f"Gauss-Legendre nodes did not converge for order {order}")
        _, slope = legendre(order, x)
        weight = 2 / ((1 - x*x) * slope*slope)
        rule.extend(((D.from_float(-x), weight), (D.from_float(x), weight)))
    return tuple(sorted(rule))


def panel(evaluate, a, b, order):
    center, radius = (a + b) / 2, (b - a) / 2
    sampled = {key: [] for key in CHANNELS}
    for node, weight in nodes(order):
        rates = evaluate(center + radius * node)
        for key in CHANNELS:
            rate = float(rates[key + "_per_min"])
            if not isfinite(rate) or (key != XY and rate < 0):
                raise AssertionError(f"Invalid dense rate {key} between {a} and {b}: {rate}")
            sampled[key].append(weight * rate)
    return {key: float(radius) * fsum(values) for key, values in sampled.items()}


def quadrature(intervals, start, end, *, scale=1, refinement=0):
    """Integrate without serialized rates, cumulative channels or report sampling."""
    with localcontext() as ctx:
        ctx.prec = 100
        result = defaultdict(list)
        stack = []
        for interval in intervals:
            a, b = max(start, interval.start_min), min(end, interval.end_min)
            if b <= a:
                continue
            divisions = max(1, int((b - a) * binary64(interval.hydrolysis_per_min) / 4) + 1)
            divisions *= 2**refinement
            for index in range(divisions):
                left = a + (b - a) * index / divisions
                right = a + (b - a) * (index + 1) / divisions
                stack.append((left, right, 0, interval.rates))
        if len(stack) > 65536:
            raise ArithmeticError("Independent quadrature seed exceeds 65,536 panel cap")
        count = 0
        errors = defaultdict(list)
        while stack:
            a, b, depth, evaluate = stack.pop()
            count += 1
            if count > 65536:
                raise ArithmeticError("Independent quadrature exceeded 65,536 panels")
            small = panel(evaluate, a, b, 8)
            large = panel(evaluate, a, b, 16)
            diff = {key: abs(large[key] - small[key]) for key in CHANNELS}
            share = float((b - a) / (end - start))
            targets = {key: 2e-10 / (2**refinement) * (
                share * unit_floor(key, scale) + abs(large[key])) for key in CHANNELS}
            if any(diff[key] > targets[key] for key in CHANNELS):
                middle = (a + b) / 2
                if depth == 20 or middle in (a, b):
                    raise ArithmeticError(f"Independent quadrature cannot refine [{a}, {b}]")
                stack.extend(((a, middle, depth + 1, evaluate), (middle, b, depth + 1, evaluate)))
            else:
                for key in CHANNELS:
                    result[key].append(large[key])
                    errors[key].append(diff[key])
        return ({key: fsum(result[key]) for key in CHANNELS}, count,
                {key: fsum(errors[key]) for key in CHANNELS})


def forcing_extents(request, a, b):
    with localcontext() as ctx:
        ctx.prec = 100
        result = dict.fromkeys(FORCING, D(0))
        start = D(0)
        for row in request["forcing"]:
            end = binary64(row["end_min"])
            duration = max(D(0), min(b, end) - max(a, start))
            for channel in FORCING:
                result[channel] += duration * binary64(row[channel + "_per_min"])
            start = end
    return result


def inventory(row):
    s, h, r, w = (float(row[key]) for key in STATE)
    ms, mh, mr, *_ = map(float, MASS)
    carbon = fsum((12*s, 6*h, 6*r))
    dry = fsum((ms*s, mh*h, mr*r))
    return dict(zip(PROJECTIONS, (s, h, r, w, dry, fsum((dry, w)), carbon)))


def stock_changes(opening, ending):
    s, h, r, w = (float(ending[key]) - float(opening[key]) for key in STATE)
    ms, mh, mr, *_ = map(float, MASS)
    dry = fsum((ms*s, mh*h, mr*r))
    return dict(zip(PROJECTIONS, (s, h, r, w, dry, fsum((dry, w)), fsum((12*s, 6*h, 6*r)))))


def endpoint_budget(metrics, opening, ending, transfers, *, scale=1):
    left, right = inventory(opening), inventory(ending)
    compare_numeric(metrics, {key: ending[key] for key in DERIVED}, {key: right[key] for key in DERIVED},
                    scale=scale)
    ms, mh, _, mw, mo, mc = map(float, MASS)
    x = transfers
    turnover = fsum((x[MA], x[GR]))
    water = (x[PH], x[XY], -x[EV])
    expected_terms = dict(zip(PROJECTIONS, (
        (x[SU], -x[HY]), (2*x[HY], -x[RE], -x[MA], -x[GR]), (x[RE],),
        (*water, -mw*x[HY], mw*x[RE], 6*mw*turnover),
        (ms*x[SU], mw*x[HY], -mw*x[RE], -mh*turnover),
        (ms*x[SU], *water, mo*x[OI], -mc*x[CO]), (12*x[SU], -x[CO]),
    )))
    changes = stock_changes(opening, ending)
    for key in PROJECTIONS:
        entries = expected_terms[key]
        limit = (2e-9 * (unit_floor(key, scale) + fsum(abs(value) for value in entries))
                 + 64*EPS*(abs(left[key]) + abs(right[key])))
        close(metrics, key + "_budget", changes[key], fsum(entries), scale=scale, limit=limit)
    for key in GASES:
        close(metrics, key + "_extent_stoichiometry", x[key], 6 * turnover, scale=scale)


def verify_intervals(intervals, expected):
    if not intervals:
        assert expected.minutes[-1] == 0
        return []
    cursor = D(0)
    modes = []
    for interval in intervals:
        if interval.start_min != cursor or interval.end_min <= cursor:
            raise AssertionError(f"Gap, overlap or reversal in accepted intervals at {cursor}")
        modes.append([str(interval.start_min), str(interval.end_min), interval.mode])
        cursor = interval.end_min
    close({}, "time_min", cursor, expected.minutes[-1])
    return modes


def audit_minutes(output, intervals, expected, metrics):
    """Use certified reference branch endpoints, not its rounded event display time."""
    boundaries = [D(0)] + [interval.end_min for interval in intervals]
    receipts = iter(output["event_evidence"])
    minutes = []
    events = {"hexose_zero_contact", "hexose_release", "water_depleted"}
    for row, oracle_minute in zip(output["rows"], expected.minutes):
        marks = set(row["markers"])
        if marks & events:
            receipt = next(receipts)
            assert set(receipt["markers"]) == marks - {"sample"}
            lo, hi = map(D, receipt["bracket_min"])
            with localcontext() as ctx:
                ctx.prec = 200
                # The dense API returns a rounded Decimal midpoint of the bracket.
                width = hi - lo
                matches = [t for t in boundaries if lo - width <= t <= hi + width]
            if len(matches) != 1:
                raise AssertionError(f"Certificate [{lo}, {hi}] does not locate one accepted endpoint")
            with localcontext() as ctx:
                ctx.prec = 180
                difference = abs(matches[0] - oracle_minute)
            close(metrics, "semantic_event_time_min", difference, D(0), limit=2e-40)
            minutes.append(matches[0])
        else:
            minutes.append(oracle_minute)
    assert next(receipts, None) is None
    assert all(a < b for a, b in zip(minutes, minutes[1:]))
    return minutes


def audit(trace, request, expected, *, scale=1, refinement=0):
    output = trace.to_dict()
    if output["status"] != expected.status:
        raise AssertionError(f"{output['status']} != {expected.status}")
    rows = output["rows"]
    metrics = compare_rows(rows, expected.rows, scale=scale)
    modes = verify_intervals(trace.intervals, expected)
    checked_times = audit_minutes(output, trace.intervals, expected, metrics)
    with localcontext() as ctx:
        ctx.prec = 100
        for interval in trace.intervals:
            for fraction in (D("0.125"), D("0.5"), D("0.875")):
                minute = interval.start_min + fraction * (interval.end_min - interval.start_min)
                if minute < expected.minutes[-1]:
                    compare_numeric(metrics, interval.rates(minute), canonical_dense_rates(expected, minute),
                                    scale=scale)
    panels = 0
    error_bounds = defaultdict(list)
    windows = list(zip(range(len(rows) - 1), range(1, len(rows))))
    if len(rows) > 2:
        windows.append((0, len(rows) - 1))
    for i, j in windows:
        a, b = checked_times[i], checked_times[j]
        amounts, count, local_errors = quadrature(trace.intervals, a, b, scale=scale, refinement=refinement)
        panels += count
        for key in CHANNELS:
            error_bounds[key].append(local_errors[key])
            reported = float(rows[j]["cumulative"][key]) - float(rows[i]["cumulative"][key])
            limit = tolerance(key, reported, amounts[key], scale) + 16 * EPS * (
                abs(rows[i]["cumulative"][key]) + abs(rows[j]["cumulative"][key]))
            close(metrics, key + "_quadrature", reported, amounts[key], scale=scale, limit=limit)
        for key, forcing in forcing_extents(request, a, b).items():
            close(metrics, key + "_independent_forcing", amounts[key], forcing, scale=scale)
        endpoint_budget(metrics, rows[i], rows[j], amounts, scale=scale)
    return {"metrics": metrics, "panels": panels, "accepted_modes": modes,
            "oracle_contact_brackets": {key: [str(a), str(b)] for key, (a, b) in expected.brackets.items()},
            "oracle_interior_water_extrema": wet_extrema(expected),
            "max_local_gauss_disagreement": {key: max(errors) for key, errors in error_bounds.items()},
            "checked_windows": len(windows)}
