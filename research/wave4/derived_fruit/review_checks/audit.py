"""Independent W4-82 audit of committed reference artifacts and trajectories."""

import argparse
from copy import deepcopy
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

import numpy
from numpy.polynomial.legendre import leggauss
import scipy
from scipy.integrate import solve_ivp
from scipy.optimize import brentq


ATOMS_MG_PER_MOL = (12011, 1008, 15999)
FORMULAS = ((12, 22, 11), (6, 12, 6), (6, 10, 5), (0, 2, 1), (0, 0, 2), (1, 0, 2))
S_MASS, H_MASS, R_MASS, W_MASS, O2_MASS, CO2_MASS = (
    Fraction(sum(a * n for a, n in zip(ATOMS_MG_PER_MOL, formula)), 10**9)
    for formula in FORMULAS
)
STOCKS = ("sucrose_umol", "hexose_umol", "repeat_umol", "water_g")
FEEDING = (
    "accepted_sucrose_umol_per_min",
    "phloem_solvent_g_per_min",
    "xylem_solvent_g_per_min",
    "evaporation_g_per_min",
)
REACTIONS = (
    "hydrolysis_umol_per_min",
    "repeat_construction_umol_per_min",
    "maintenance_oxidation_umol_per_min",
    "growth_oxidation_umol_per_min",
    "oxygen_in_umol_per_min",
    "carbon_dioxide_out_umol_per_min",
    "unmet_maintenance_umol_per_min",
    "unmet_construction_umol_per_min",
    "unmet_growth_oxidation_umol_per_min",
)
RULES = {order: leggauss(order) for order in (8, 16)}
EPSILON = sys.float_info.epsilon


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode("utf-8")


def solver_request(*, sucrose=0.0, hexose=0.0, repeat=0.0, water=0.125,
                   k=0.0, m=0.0, r=0.0, gamma=0.0, forcing, samples):
    return {
        "contract": "derived-fruit/1",
        "opening": dict(zip(STOCKS, (sucrose, hexose, repeat, water))),
        "parameters": dict(zip((
            "hydrolysis_per_min", "maintenance_umol_per_min", "construction_umol_per_min",
            "growth_oxidation_per_repeat",
        ), (k, m, r, gamma))),
        "forcing": forcing,
        "sample_minutes": samples,
    }


def segment(end, *, feed=0.0, phloem=0.0, xylem=0.0, evaporation=0.0, temp=20.0):
    return dict(zip(("end_min", *FEEDING, "temperature_c"),
                    (end, feed, phloem, xylem, evaporation, temp)))


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def close(actual, expected, scale, label, factor=2e-9):
    require(math.isfinite(actual) and math.isfinite(expected), f"nonfinite {label}")
    difference = abs(actual - expected)
    threshold = factor * (scale + max(abs(actual), abs(expected)))
    require(difference <= threshold, f"{label}: {actual:.17g} vs {expected:.17g}")
    return difference / threshold


def compare_budget(change, contributions, stocks, scale, label):
    difference = abs(change - math.fsum(contributions))
    threshold = (2e-9 * (scale + math.fsum(map(abs, contributions)))
                 + 64 * EPSILON * math.fsum(map(abs, stocks)))
    require(difference <= threshold, f"{label}: residual {difference:.17g} exceeds {threshold:.17g}")
    return difference / threshold


def close_time(actual, expected, label):
    require(abs(actual - expected) <= 5e-9 + 64 * EPSILON * max(abs(actual), 1.0), label)


def audit_stock(row):
    s, h, r, water = (row[name] for name in STOCKS)
    require(all(math.isfinite(value) and value >= 0.0 for value in (s, h, r, water)),
            f"invalid accepted stock at {row['time_min']}")
    dry = math.fsum((float(S_MASS) * s, float(H_MASS) * h, float(R_MASS) * r))
    fresh = math.fsum((dry, water))
    carbon = math.fsum((12 * s, 6 * h, 6 * r))
    return max(close(row["dry_mass_g"], dry, 1e-3, "dry projection"),
               close(row["fresh_mass_g"], fresh, 1e-3, "fresh projection"),
               close(row["carbon_umol"], carbon, 1.0, "carbon projection"))


def audit_rate(rates, parameters):
    require(rates.keys() >= {*REACTIONS, *FEEDING, "temperature_c"}, "missing dense rate")
    require(all(math.isfinite(value) and (name == FEEDING[2] or value >= 0)
                for name, value in rates.items()), "invalid dense rate")
    q, r, m, g, o2, co2, um, ur, ug = (rates[name] for name in REACTIONS)
    gamma = parameters["growth_oxidation_per_repeat"]
    factor = 2 ** ((rates["temperature_c"] - 20) / 10)
    requested_m = factor * parameters["maintenance_umol_per_min"]
    requested_r = factor * parameters["construction_umol_per_min"]
    checks = [
        close(g, gamma * r, 1.0, "paired growth oxidation rate"),
        close(o2, 6 * (m + g), 1.0, "oxygen consumption rate"),
        close(co2, 6 * (m + g), 1.0, "carbon dioxide exit rate"),
        close(m + um, requested_m, 1.0, "maintenance funding split"),
        close(r + ur, requested_r, 1.0, "construction funding split"),
        close(ug, gamma * ur, 1.0, "unmet growth oxidation rate"),
    ]
    return max(checks)


def quadrature(trace, parameters):
    """Reintegrate own-sided dense rates over the exact ordered accepted panels."""
    panels = []
    max_rate_error = 0.0
    max_panel_disagreement = 0.0

    def integral(interval, a, b, order):
        nonlocal max_rate_error
        x, weights = RULES[order]
        terms = []
        width = b - a
        for node, weight in zip(x, weights):
            point = a + width * Decimal.from_float(float((1 + node) / 2))
            rates = interval.rates(point)
            max_rate_error = max(max_rate_error, audit_rate(rates, parameters))
            terms.append([float(weight) * rates[name] for name in REACTIONS])
        return [float(width) / 2 * math.fsum(channel) for channel in zip(*terms)]

    with localcontext() as context:
        context.prec = 200
        preceding = Decimal(0)
        for interval in trace.intervals:
            low, high = map(Decimal, (interval.start_min, interval.end_min))
            require(low == preceding and low < high, "gap or overlap in accepted dense intervals")
            preceding = high
            chunks = max(1, math.ceil(float(high - low) * interval.hydrolysis_per_min / 4))
            edges = [low + (high - low) * i / chunks for i in range(chunks)] + [high]
            queue = [(start, stop, 0) for start, stop in zip(edges, edges[1:])]
            while queue:
                start, stop, depth = queue.pop()
                coarse = integral(interval, start, stop, 8)
                fine = integral(interval, start, stop, 16)
                relative_difference = max(abs(a - b) / (1.0 + abs(b))
                                          for a, b in zip(coarse, fine))
                if relative_difference > 2e-11:
                    mid = (start + stop) / 2
                    require(depth < 20 and start < mid < stop, "independent quadrature cap")
                    queue.extend(((mid, stop, depth + 1), (start, mid, depth + 1)))
                else:
                    panels.append(fine)
                    max_panel_disagreement = max(max_panel_disagreement, relative_difference)
                require(len(panels) + len(queue) <= 65536, "independent quadrature panel cap")
    return (dict(zip(REACTIONS, map(math.fsum, zip(*panels)))) if panels
            else dict.fromkeys(REACTIONS, 0.0)), preceding, len(panels), (
                max_panel_disagreement), max_rate_error


def audit_endpoint(trace, payload, data):
    actual_rows = data["rows"]
    opening, closing = actual_rows[0], actual_rows[-1]
    extents, end, panels, quadrature_error, largest_rate_error = quadrature(
        trace, payload["parameters"])
    close_time(float(end), closing["time_min"], "end of dense intervals")
    largest_projection = max(map(audit_stock, actual_rows))
    starting = Decimal(0)
    gross = dict.fromkeys(FEEDING, Decimal(0))
    with localcontext() as context:
        context.prec = 200
        for entry in payload["forcing"]:
            endpoint = min(end, Decimal.from_float(float(entry["end_min"])))
            if endpoint <= starting:
                break
            elapsed = endpoint - starting
            for name in FEEDING:
                gross[name] += elapsed * Decimal.from_float(float(entry[name]))
            starting = endpoint
    transfers = {**{name: float(value) for name, value in gross.items()}, **extents}
    largest_extent = max(
        close(closing["cumulative"][name.removesuffix("_per_min")], value,
              1e-3 if "_g_" in name else 1.0, name)
        for name, value in transfers.items()
    )
    js, p, x, e = (transfers[name] for name in FEEDING)
    h, r, m, g, o2, co2, *_ = (extents[name] for name in REACTIONS)
    a_s, a_h, a_r, a_w, a_o2, a_co2 = map(float, (S_MASS, H_MASS, R_MASS, W_MASS, O2_MASS, CO2_MASS))
    ds, dh, dr, dw = (closing[name] - opening[name] for name in STOCKS)
    ox = m + g
    amounts = [opening[name] for name in STOCKS] + [closing[name] for name in STOCKS]
    budget_ratios = [
        compare_budget(ds, [js, -h], (amounts[0], amounts[4]), 1.0, "sucrose"),
        compare_budget(dh, [2 * h, -r, -m, -g], (amounts[1], amounts[5]), 1.0, "hexose"),
        compare_budget(dr, [r], (amounts[2], amounts[6]), 1.0, "repeat"),
        compare_budget(dw, [p, x, -e, -a_w * h, a_w * r, 6 * a_w * ox],
                       (amounts[3], amounts[7]), 1e-3, "free water"),
        compare_budget(math.fsum((a_s * ds, a_h * dh, a_r * dr)),
                       [a_s * js, a_w * h, -a_w * r, -a_h * ox],
                       [amount * mass for amount, mass in zip(amounts, (a_s, a_h, a_r, 0.0) * 2)],
                       1e-3, "dry mass"),
        compare_budget(math.fsum((12 * ds, 6 * dh, 6 * dr)), [12 * js, -co2],
                       [amount * count for amount, count in zip(amounts, (12, 6, 6, 0) * 2)],
                       1.0, "carbon"),
        compare_budget(math.fsum((a_s * ds, a_h * dh, a_r * dr, dw)),
                       [a_s * js, p, x, -e, a_o2 * o2, -a_co2 * co2],
                       [amount * mass for amount, mass in zip(amounts, (a_s, a_h, a_r, 1.0) * 2)],
                       1e-3, "fresh mass"),
        compare_budget(o2, [6 * ox], (), 1.0, "quadrature oxygen"),
        compare_budget(co2, [6 * ox], (), 1.0, "quadrature carbon dioxide"),
    ]
    return {
        "panels": panels, "max_quadrature_disagreement": quadrature_error,
        "max_projection_tolerance_fraction": largest_projection,
        "max_rate_tolerance_fraction": largest_rate_error,
        "max_extent_tolerance_fraction": largest_extent,
        "max_budget_tolerance_fraction": max(budget_ratios),
    }


def check_witnesses(traces):
    repeated = traces["repeated_output_time"]["rows"]
    delta = Fraction(1, 2**55)
    earlier = 1 / (1 + delta)
    require(earlier < 1 and float(earlier) == 1, "review repeated-time witness")
    same = [row for row in repeated if row["time_min"] == 1]
    require(len(same) == 2, "distinct times must remain distinct")
    contact, knot = same
    require(set(contact["markers"]) == {"hexose_zero_contact"}, "contact row marker or order")
    require(set(knot["markers"]) == {"forcing_knot", "sample"}, "knot row marker or order")
    construction = REACTIONS[1]
    require(contact["rates_left"][construction] == float(delta)
            and contact["rates_right"][construction] == 0.0
            and contact["cumulative"][construction.removesuffix("_per_min")] > 0.0,
            "tiny construction must fund the left side only")
    require(contact["rates_right"][FEEDING[1]] == knot["rates_left"][FEEDING[1]] == 0.0
            and knot["rates_right"][FEEDING[1]] == 1 / 1024, "forcing sidedness at repeated time")

    triple = traces["triple_contact"]["rows"][-1]
    require(Fraction(4397, 512) + W_MASS * 390625 == Fraction(125, 8), "review triple equality")
    require(triple["time_min"] == 62.5 and triple["hexose_umol"] == triple["water_g"] == 0.0
            and triple["repeat_umol"] == 390625.0 and triple["rates_right"] is None
            and {"water_depleted", "hexose_zero_contact", "forcing_knot"} <= set(triple["markers"])
            and triple["rates_left"][construction] == 6250.0, "terminal triple markers or sidedness")

    open_rows = traces["open_oxidation"]["rows"]
    mass_errors = []
    for row in open_rows:
        t = row["time_min"]
        oxygen = 30 - 12 * t
        carbon_dioxide = 3 + 12 * t
        require(oxygen >= 0 and carbon_dioxide >= 0, "invalid enlarged boundary gas stock")
        close(row["carbon_umol"] + carbon_dioxide, 51.0, 1.0, "enlarged boundary carbon")
        total = row["fresh_mass_g"] + float(O2_MASS) * oxygen + float(CO2_MASS) * carbon_dioxide
        initial = open_rows[0]["fresh_mass_g"] + float(O2_MASS) * 30 + float(CO2_MASS) * 3
        close(total, initial, 1e-3, "enlarged boundary total mass")
        mass_errors.append(abs(total - initial))
    return {"purely_rational_triple_time": triple["time_min"],
            "contact_before_reported_knot_exact_gap_min": str(1 - earlier),
            "enlarged_boundary_max_total_mass_residual_g": max(mass_errors)}


def check_water_minima(traces, requests):
    results = {}
    with localcontext() as context:
        context.prec = 150
        mass = Decimal(W_MASS.numerator) / Decimal(W_MASS.denominator)
        for case, dries in (("water_minimum_positive", False), ("water_minimum_negative", True)):
            payload = requests[case]
            k = Decimal.from_float(payload["parameters"]["hydrolysis_per_min"])
            sucrose = Decimal.from_float(payload["opening"]["sucrose_umol"])
            water = Decimal.from_float(payload["opening"]["water_g"])
            net = Decimal.from_float(payload["forcing"][0][FEEDING[1]])
            minimum_time = (mass * k * sucrose / net).ln() / k

            def wet_stock(t):
                return water + net * t - mass * sucrose * (1 - (-k * t).exp())

            minimum_water = wet_stock(minimum_time)
            endpoint = wet_stock(Decimal(2))
            require(0 < minimum_time < 2 and endpoint > 0 and (minimum_water < 0) == dries,
                    f"independent exact-input minimum failed for {case}")
            data = traces[case]
            require(data["status"] == ("water_depleted" if dries else "completed"),
                    f"reference status disagrees with interior water minimum for {case}")
            results[case] = {"minimum_time_min": float(minimum_time), "minimum_water_g": float(minimum_water),
                             "trial_horizon_water_g": float(endpoint)}
            if dries:
                contact = next(event for event in data["event_evidence"] if "water_depleted" in event["markers"])
                left, right = map(Decimal, contact["bracket_min"])
                require(left <= right < minimum_time and wet_stock(left) > 0 > wet_stock(right),
                        "independent water extent does not enclose first root in reported bracket")
                results[case]["contact_min"] = contact["time_min"]
    return results


def independent_donor_case(simulate):
    """Decreasing hydrolysis supplies first the full request, then the two scarce branches."""
    payload = solver_request(sucrose=4.0, water=0.125, k=1.0, m=1.0, r=2.5, gamma=1.0,
                             forcing=[segment(3.0)], samples=[0.1, 0.5, 0.9, 1.5, 2.2, 2.8])
    trace = simulate(payload)
    data = trace.to_dict()
    exhaustion = brentq(lambda t: -8.0 * math.expm1(-t) - 6.0 * t, 0.1, 0.9, xtol=1e-15)
    maintenance_pivot = math.log(8.0)
    events = [row for row in data["rows"] if "hexose_zero_contact" in row["markers"]]
    require(data["status"] == "completed" and len(events) == 1, "decreasing donor events")
    require(not any("hexose_release" in row["markers"] for row in data["rows"]),
            "positive stock immediately after opening is not a release")
    close_time(events[0]["time_min"], exhaustion, "decreasing donor exhaustion")
    close(events[0]["rates_left"][REACTIONS[1]], 2.5, 1.0, "decreasing donor incoming construction")
    close(events[0]["rates_right"][REACTIONS[1]], (8 * math.exp(-exhaustion) - 1) / 2,
          1.0, "decreasing donor immediately limited construction")
    max_stock = 0.0
    for row in data["rows"]:
        t = row["time_min"]
        sucrose = 4 * math.exp(-t)
        hydrolysis = -4 * math.expm1(-t)
        stop = max(exhaustion, min(t, maintenance_pivot))
        repeat = 2.5 * min(exhaustion, t) + 4 * (math.exp(-exhaustion) - math.exp(-stop)) - (
            stop - exhaustion) / 2
        maintenance = min(t, maintenance_pivot) + (
            1 - 8 * math.exp(-t) if t > maintenance_pivot else 0)
        water = 0.125 + float(W_MASS) * (-hydrolysis + 7 * repeat + 6 * maintenance)
        hexose = 2 * hydrolysis - 6 * t if t < exhaustion else 0.0
        for name, expected in zip(STOCKS, (sucrose, hexose, repeat, water)):
            max_stock = max(max_stock, close(row[name], expected, 1e-3 if name == STOCKS[-1]
                                             else 1.0, f"decreasing donor {name}"))
        rates = row["rates_right"] or row["rates_left"]
        supply = 2 * sucrose
        if t < exhaustion and row is not events[0]:
            expected_m, expected_r = 1.0, 2.5
        else:
            expected_m, expected_r = min(1.0, supply), max(0.0, (supply - 1.0) / 2)
        close(rates[REACTIONS[2]], expected_m, 1.0, "decreasing donor maintenance")
        close(rates[REACTIONS[1]], expected_r, 1.0, "decreasing donor construction")
    return {"exhaustion_min": exhaustion, "maintenance_pivot_min": maintenance_pivot,
            "max_stock_tolerance_fraction": max_stock, **audit_endpoint(trace, payload, data)}


def independent_equality_release(simulate):
    payload = solver_request(sucrose=1.0, k=1.0, m=1.0, r=0.5, gamma=1.0,
                             forcing=[segment(1.0, feed=1.0), segment(2.0, feed=2.0)],
                             samples=[0.75, 1.0, 1.125, 1.75])
    trace = simulate(payload)
    data = trace.to_dict()
    knot = next(row for row in data["rows"] if row["time_min"] == 1.0)
    require(data["status"] == "completed" and knot["hexose_umol"] == 0.0
            and set(knot["markers"]) == {"forcing_knot", "sample", "hexose_release"},
            "equality regime must release at knot despite zero instantaneous stock slope")
    require(knot["rates_left"][REACTIONS[1]] == knot["rates_right"][REACTIONS[1]] == 0.5,
            "forcing must not invent an impulse in construction")
    error = 0.0
    for row in data["rows"]:
        t = row["time_min"]
        u = max(0, t - 1)
        expected = 1 - math.expm1(-u), 2 * (u + math.expm1(-u)), t / 2
        for name, value in zip(STOCKS, expected):
            error = max(error, close(row[name], value, 1.0, f"equality release {name}"))
    return {"release_min": knot["time_min"], "max_stock_tolerance_fraction": error,
            **audit_endpoint(trace, payload, data)}


def independent_subnormal_case(simulate, numerical_failure):
    unit = Fraction(1, 2**1074)
    payload = solver_request(sucrose=float(2**19), water=float(16 * unit), k=float(unit),
                             forcing=[segment(20.0, temp=0.0)], samples=[1.0, 2.0, 10.0])
    # k/S are exact dyadics. Relative series correction is < 2**-1072 over the
    # whole horizon, far below the time tolerance and the spacing of this root.
    expected_time = float(Fraction(16, 2**17) / W_MASS)
    try:
        data = simulate(payload).to_dict()
    except numerical_failure as error:
        require(error.channel and error.bracket and error.checkpoint,
                "subnormal numerical failure needs a channel, bracket, and checkpoint")
        return {"diagnosed_numerical_failure": str(error), "expected_contact_min": expected_time}
    require(data["status"] == "water_depleted", "subnormal k is not a license to skip water contact")
    final = data["rows"][-1]
    close_time(final["time_min"], expected_time, "subnormal actual contact")
    require(final["water_g"] == 0 and final["hexose_umol"] > 0
            and final["rates_left"][REACTIONS[0]] > 0, "subnormal witness stock/rate signs")
    require(final["cumulative"][REACTIONS[0].removesuffix("_per_min")] == float(16 * unit / W_MASS),
            "subnormal hydrolysis ledger")
    return {"actual_contact_min": final["time_min"], "expected_contact_min": expected_time}


def independent_temperature(simulate):
    payload = solver_request(sucrose=2.0, hexose=16.0, water=0.25, k=0.37, m=0.35, r=0.8, gamma=0.2,
                             forcing=[segment(2.0, feed=3.0, phloem=0.125, xylem=-0.0625,
                                              evaporation=0.015625, temp=17.25)],
                             samples=[0.1, 0.125, 0.75, 1.375, 1.9])
    trace = simulate(payload)
    data = trace.to_dict()
    require(data["status"] == "completed", "nonintegral Q10 exponent")
    factor = 2 ** -0.275
    rate = 0.37 * factor
    largest = 0.0
    for row in data["rows"]:
        t = row["time_min"]
        consumed_fraction = -math.expm1(-rate * t)
        sucrose = 2 * math.exp(-rate * t) + 3 * consumed_fraction / rate
        hydrolysis = 2 + 3 * t - sucrose
        repeat = 0.8 * factor * t
        oxidation = 0.35 * factor * t + 0.2 * repeat
        hexose = 16 + 2 * hydrolysis - repeat - oxidation
        water = 0.25 + 0.046875 * t + float(W_MASS) * (-hydrolysis + repeat + 6 * oxidation)
        for name, value in zip(STOCKS, (sucrose, hexose, repeat, water)):
            largest = max(largest, close(row[name], value, 1e-3 if name == STOCKS[-1]
                                         else 1.0, f"nonintegral temperature {name}"))
    return {"factor": factor, "max_stock_tolerance_fraction": largest,
            **audit_endpoint(trace, payload, data)}


def independent_fast_methods(rows):
    """Independent stiff ODE methods with refinement and a closed-form wet trajectory."""
    def fast_rhs(t, state):
        sucrose, _, _ = state
        return -4 * sucrose, 8 * sucrose, -float(W_MASS) * 4 * sucrose

    times = numpy.array([row["time_min"] for row in rows])
    exact_s = 8 * numpy.exp(-4 * times)
    exact_h = -16 * numpy.expm1(-4 * times)
    exact_w = 1 / 256 + 8 * float(W_MASS) * numpy.expm1(-4 * times)
    exact = numpy.stack((exact_s, exact_h, exact_w))
    reported = numpy.array([[row[field] for row in rows]
                            for field in (STOCKS[0], STOCKS[1], STOCKS[3])])
    scales = numpy.array([1., 1., 1e-3])[:, numpy.newaxis]
    result = {"reference_max_scaled_error": float(numpy.max(abs(reported - exact) / (scales + abs(exact))))}
    for method in ("Radau", "BDF"):
        errors = []
        for tolerance, max_step in ((1e-6, 1.0), (1e-8, 0.5), (1e-10, 0.25)):
            solved = solve_ivp(fast_rhs, (0.0, 20.0), (8.0, 0.0, 1 / 256), method=method,
                               rtol=tolerance, atol=tolerance * scales[:, 0] / 10,
                               max_step=max_step, t_eval=times)
            require(solved.success, f"{method} failed: {solved.message}")
            errors.append(float(numpy.max(abs(solved.y - exact) / (scales + abs(exact)))))
        require(errors[-1] < 2e-9 and errors[0] > errors[1] > errors[2], f"{method} refinement")
        result[method] = errors
    return result


def validate_case_grid(trace, data):
    final = data["rows"][-1]["time_min"]
    shared = [final / 16, final * 0.333] if final else []
    alternate = sorted([*shared, *(final * u for u in (0.001, 0.13, 0.825))]) if final else []
    sparse = trace.to_dict(shared)
    dense = trace.to_dict(alternate)

    def without_samples(value):
        minimized = deepcopy(value)
        reduced = []
        for row in minimized["rows"]:
            row["markers"] = [marker for marker in row["markers"] if marker != "sample"]
            if row["markers"]:
                reduced.append(row)
        minimized["rows"] = reduced
        return minimized

    require(without_samples(data) == without_samples(sparse) == without_samples(dense),
            "sampling changes the accepted event or terminal stream")
    for time in shared:
        require([row for row in sparse["rows"] if row["time_min"] == time]
                == [row for row in dense["rows"] if row["time_min"] == time],
                f"shared off-grid state or rates vary at {time}")
    return len(sparse["rows"]), len(dense["rows"])


def failure_custody(source, directory, prior):
    water = math.ulp(0.0)
    late = solver_request(water=water, forcing=[segment(1.0), segment(1.75, xylem=-water)],
                          samples=[])
    nonfinite = deepcopy(late)
    nonfinite["forcing"][1]["temperature_c"] = float("inf")
    contents_before = prior.read_bytes()
    existing_hash = hashlib.sha256(contents_before).hexdigest()

    def failed(payload, case, code, status):
        test = directory / f"{case}.json"
        test.write_bytes(json.dumps(payload).encode("utf-8"))
        executed = subprocess.run(
            [sys.executable, "-B", "-m", "research.wave4.derived_fruit.reference",
             "--input", str(test), "--output", str(prior)],
            cwd=source, capture_output=True,
        )
        require(executed.returncode == code and not executed.stdout, f"{case}: {executed.stderr!r}")
        report = json.loads(executed.stderr)
        require(report["status"] == status and prior.read_bytes() == contents_before,
                f"{case} changed a successful artifact or returned the wrong failure")
        require(not list(directory.glob(".derived-fruit-*")), f"{case} left a staged artifact")
        return report

    failed(nonfinite, "invalid-nonfinite-future", 2, "invalid_request")
    underflow = failed(late, "late-positive-water-underflow", 3, "numerical_failure")
    checkpoint = underflow["checkpoint"]
    require(underflow["channel"] == "accepted_state"
            and list(map(Decimal, underflow["bracket_min"])) == [Decimal(1), Decimal("1.75")]
            and checkpoint["time_min"] == 1 and checkpoint["water_g"] == water
            and checkpoint["cumulative"][FEEDING[2].removesuffix("_per_min")] == 0,
            "late underflow changed the accepted checkpoint")
    accepted = solver_request(forcing=[segment(2.0)], samples=[])
    failed(accepted, "publication-existing-file", 4, "publication_failure")
    return {"prior_sha256": existing_hash, "late_failure": underflow}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--fixtures-root", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    source = args.source_root.resolve()
    fixtures = args.fixtures_root.resolve()
    sys.path.insert(0, str(source))
    from research.wave4.derived_fruit import reference

    def simulate(payload):
        return reference.simulate(reference.parse_request(canonical_bytes(payload)))

    index = json.loads((fixtures / "index.json").read_bytes())
    fixtures_data = {}
    fixture_requests = {}
    summary = {"environment": {"python": sys.version, "executable": sys.executable,
                               "platform": platform.platform(), "numpy": numpy.__version__,
                               "scipy": scipy.__version__}, "fixtures": {}}
    with tempfile.TemporaryDirectory(prefix="cropsim-fruit-review-") as directory:
        for entry in index["requests"]:
            path = fixtures / entry["file"]
            payload = json.loads(path.read_bytes())
            trace = reference.simulate(reference.load_request(path))
            data = trace.to_dict()
            fixtures_data[entry["id"]] = data
            fixture_requests[entry["id"]] = payload
            stats = audit_endpoint(trace, payload, data)
            stats["row_counts_sparse_irregular"] = validate_case_grid(trace, data)
            first = None
            for attempt in range(2):
                target = Path(directory) / f"{entry['id']}-{attempt}.json"
                command = [sys.executable, "-B", "-m", "research.wave4.derived_fruit.reference",
                           "--input", str(path), "--output", str(target)]
                executed = subprocess.run(command, cwd=source, capture_output=True, check=True)
                require(not executed.stderr, f"unexpected successful CLI stderr for {entry['id']}")
                body = target.read_bytes()
                require(json.loads(body) == data, f"CLI/API discrepancy for {entry['id']}")
                if first is None:
                    first = body
                else:
                    require(first == body, f"byte drift on replay of {entry['id']}")
            stats["input_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            stats["trace_sha256"] = hashlib.sha256(first).hexdigest()
            stats["status"] = data["status"]
            summary["fixtures"][entry["id"]] = stats
        summary["failure_custody"] = failure_custody(source, Path(directory),
                                                    Path(directory) / "open_oxidation-0.json")
    summary["exact_witnesses"] = check_witnesses(fixtures_data)
    summary["water_minima"] = check_water_minima(fixtures_data, fixture_requests)
    summary["supplemental"] = {
        "decreasing_donor": independent_donor_case(simulate),
        "equality_release": independent_equality_release(simulate),
        "subnormal_water_contact": independent_subnormal_case(simulate, reference.NumericalFailure),
        "nonintegral_temperature": independent_temperature(simulate),
        "fast_hydrolysis_refinement": independent_fast_methods(fixtures_data["fast_hydrolysis"]["rows"]),
    }
    result = canonical_bytes(summary) + b"\n"
    if args.output is None:
        sys.stdout.buffer.write(result)
    else:
        args.output.write_bytes(result)


if __name__ == "__main__":
    main()
