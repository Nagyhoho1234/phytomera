"""Replay supplemental derived-fruit witnesses against an exact native CLI build."""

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

from .. import reference
from ..verification.checks import compare_rows
from .audit import (
    FEEDING, REACTIONS, STOCKS, W_MASS, check_water_minima, close, require, segment, solver_request,
)


MIN_SUBNORMAL = math.ulp(0.0)
TIE_HEXOSE = math.ldexp(1.0, -54)
TIE_WATER = Fraction(1, 2**53)
TEMP_FACTOR = 2 ** -0.275
EXAMPLES = Path("examples/research/derived_fruit")
FIXTURES = EXAMPLES / "fixtures"


def canonical_bytes(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_bytes())


def frozen_environment():
    manifest_path = EXAMPLES / "reference_evidence/manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    pins = json.loads(manifest_bytes)["input_pins"]
    for package in ("reference", "verification"):
        for path, digest in pins[package]["sha256"].items():
            require(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest,
                    f"{package} blob differs from the frozen source: {path}")
    return pins["reference"]["revision"], hashlib.sha256(manifest_bytes).hexdigest()


def positive_zero_proof(event, expected, label):
    require("exact_time_min" in event and Fraction(event["exact_time_min"]) == expected,
            f"{label} lacks the exact rational event time")
    lower, upper = [Fraction(bound) for bound in event["bracket_min"]]
    require(lower <= expected <= upper, f"{label} exact time lies outside its published bounds")
    require(event["time_min"] == float(expected), f"{label} is incorrectly rounded to binary64")


def certified_decreasing_bracket(event, stock, label):
    require("exact_time_min" not in event, f"{label} falsely claims exact time equality")
    lower, upper = [Fraction(bound) for bound in event["bracket_min"]]
    require(0 < upper - lower <= Fraction("1e-44"),
            f"{label} bracket has the wrong direction or width")
    with localcontext() as context:
        context.prec = 500
        left, right = [Decimal(value.numerator) / Decimal(value.denominator) for value in (lower, upper)]
        require(stock(left) > 0 > stock(right), f"{label} reported bracket fails independent signs")
    return float(upper - lower)


def event_for(data, marker):
    events = [entry for entry in data["event_evidence"] if marker in entry["markers"]]
    require(len(events) == 1, f"expected one {marker} certificate, got {len(events)}")
    return events[0]


def event_row(data, marker):
    rows = [row for row in data["rows"] if marker in row["markers"]]
    require(len(rows) == 1, f"expected one {marker} row, got {len(rows)}")
    return rows[0]


def double_rounding_payloads():
    for label, tiny in (
        ("hexose_just_above_binary64_midpoint", TIE_HEXOSE),
        ("hexose_just_below_binary64_midpoint", math.nextafter(TIE_HEXOSE, math.inf)),
    ):
        yield label, solver_request(
            hexose=1.0, m=1.0, r=tiny,
            forcing=[segment(1.0), segment(2.0, phloem=1 / 1024)],
            samples=[math.nextafter(1.0, 0.0), 1.0],
        )
    yield "water_midpoint_before_sample", solver_request(
        water=1.0, forcing=[segment(0.5, evaporation=2 ** -52), segment(2.0, evaporation=1.0)],
        samples=[math.nextafter(1.5, 0.0), 1.5],
    )
    yield "water_midpoint_after_sample", solver_request(
        water=1.0, forcing=[segment(0.5, phloem=2 ** -52), segment(2.0, evaporation=1.0)],
        samples=[1.5, math.nextafter(1.5, math.inf)],
    )


def supplemental_payloads():
    yield from double_rounding_payloads()
    yield "decreasing_donor", solver_request(
        sucrose=4.0, water=0.125, k=1.0, m=1.0, r=2.5, gamma=1.0,
        forcing=[segment(3.0)], samples=[0.1, 0.5, 0.9, 1.5, 2.2, 2.8],
    )
    yield "empty_equilibrium_release", solver_request(
        sucrose=1.0, k=1.0, m=1.0, r=0.5, gamma=1.0,
        forcing=[segment(1.0, feed=1.0), segment(2.0, feed=2.0)],
        samples=[0.75, 1.0, 1.125, 1.75],
    )
    yield "subnormal_k_water_contact", solver_request(
        sucrose=float(2**19), water=16 * MIN_SUBNORMAL, k=MIN_SUBNORMAL,
        forcing=[segment(20.0, temp=0.0)], samples=[1.0, 2.0, 10.0],
    )
    yield "positive_contact_time_rounds_to_zero", solver_request(
        water=MIN_SUBNORMAL, forcing=[segment(1.0, evaporation=16.0)], samples=[0.0],
    )
    yield "positive_dry_projection_rounds_to_zero", solver_request(
        water=1.0, forcing=[segment(1.0, feed=MIN_SUBNORMAL)], samples=[],
    )
    yield "nonintegral_temperature", solver_request(
        sucrose=2.0, hexose=16.0, water=0.25, k=0.37, m=0.35, r=0.8, gamma=0.2,
        forcing=[segment(2.0, feed=3.0, phloem=0.125, xylem=-0.0625,
                         evaporation=0.015625, temp=17.25)],
        samples=[0.1, 0.125, 0.75, 1.375, 1.9],
    )


def check_midpoint_hexose(payload, data):
    construction = payload["parameters"]["construction_umol_per_min"]
    expected = 1 / (1 + Fraction(construction))
    markers = "hexose_zero_contact", "forcing_knot"
    first, following = [event_row(data, marker) for marker in markers]
    positive_zero_proof(event_for(data, markers[0]), expected, "midpoint hexose")
    require(data["rows"].index(first) < data["rows"].index(following), "midpoint contact reordered")
    require(first["rates_left"][REACTIONS[1]] == construction
            and first["rates_right"][REACTIONS[1]] == 0
            and first["cumulative"][REACTIONS[1].removesuffix("_per_min")] > 0,
            "tiny paid construction was lost or assigned to the wrong side")
    shared = [row for row in data["rows"] if row["time_min"] == float(expected)]
    require(len(shared) == 2, "contact must retain the distinct coincident binary64 row")
    contact_index = 0 if expected > 1 - TIE_WATER / 2 else 1
    require(shared[contact_index] is first, "mathematical order of sample and midpoint contact was lost")
    return {"semantic_contact_min": str(expected), "reported_contact_min": first["time_min"]}


def check_midpoint_water(data, contact_before_sample):
    expected = Fraction(3, 2) + (-TIE_WATER if contact_before_sample else TIE_WATER)
    positive_zero_proof(event_for(data, "water_depleted"), expected, "midpoint water")
    final = data["rows"][-1]
    require(data["status"] == "water_depleted" and final["water_g"] == 0
            and final["rates_left"][FEEDING[3]] == 1.0 and final["rates_right"] is None,
            "midpoint water terminal state or sided rate")
    shared = [row for row in data["rows"] if row["time_min"] == 1.5]
    require(len(shared) == (1 if contact_before_sample else 2), "midpoint water row ordering")
    require(shared[-1]["markers"] == ["water_depleted"], "midpoint water contact marker")
    if not contact_before_sample:
        require(shared[0]["markers"] == ["sample"] and shared[0]["water_g"] == float(TIE_WATER),
                "reached sample sharing the terminal report time was lost")
    return {"semantic_contact_min": str(expected), "reported_contact_min": final["time_min"]}


def check_decreasing_donor(data):
    event = event_for(data, "hexose_zero_contact")
    width = certified_decreasing_bracket(event, lambda t: 8 * (1 - (-t).exp()) - 6 * t,
                                         "decreasing hexose")
    t_contact = event["time_min"]
    pivot = math.log(8.0)
    rate_error = 0.0
    for row in data["rows"]:
        t = row["time_min"]
        limited = t >= t_contact and "opening" not in row["markers"]
        supply = 8 * math.exp(-t)
        maintenance = min(1.0, supply) if limited else 1.0
        construction = max(0.0, (supply - 1.0) / 2) if limited else 2.5
        rates = row["rates_right"] or row["rates_left"]
        rate_error = max(rate_error,
                         close(rates[REACTIONS[1]], construction, 1.0, "decreasing-donor construction"),
                         close(rates[REACTIONS[2]], maintenance, 1.0, "decreasing-donor maintenance"))
        if t >= pivot:
            require(row["hexose_umol"] == row["rates_left"][REACTIONS[1]] == 0, "late maintenance-only mode")
    return {"contact_min": t_contact, "certificate_width_min": width,
            "max_rate_tolerance_fraction": rate_error}


def check_equilibrium_release(data):
    knot = event_row(data, "hexose_release")
    positive_zero_proof(event_for(data, "hexose_release"), Fraction(1), "equilibrium release")
    require(set(knot["markers"]) == {"forcing_knot", "sample", "hexose_release"}
            and knot["hexose_umol"] == 0.0
            and knot["rates_left"][REACTIONS[1]] == knot["rates_right"][REACTIONS[1]] == 0.5,
            "release from empty equilibrium changed stock or construction without elapsed time")
    for row in data["rows"]:
        u = max(0.0, row["time_min"] - 1.0)
        close(row["hexose_umol"], 2 * (u + math.expm1(-u)), 1.0, "equilibrium-release hexose")
    return {"release_min": knot["time_min"]}


def check_subnormal(data):
    unit = Fraction(MIN_SUBNORMAL)
    with localcontext() as context:
        context.prec = 500
        w = Decimal(W_MASS.numerator) / Decimal(W_MASS.denominator)
        k = Decimal(1) / Decimal(2**1076)
        initial = Decimal(16) / Decimal(2**1074)
        width = certified_decreasing_bracket(
            event_for(data, "water_depleted"),
            lambda t: initial - w * 2**19 * (1 - (-k * t).exp()),
            "subnormal hydrolysis water",
        )
    final = data["rows"][-1]
    expected_hydrolysis = float(16 * unit / W_MASS)
    require(data["status"] == "water_depleted"
            and final["water_g"] == 0 and final["hexose_umol"] > 0
            and final["rates_left"][REACTIONS[0]] > 0
            and final["cumulative"][REACTIONS[0].removesuffix("_per_min")] == expected_hydrolysis,
            "representable subnormal reaction failed to supply its material extent")
    return {"contact_min": final["time_min"], "certificate_width_min": width}


def check_temperature(data):
    factor = TEMP_FACTOR
    k = 0.37 * factor
    maximum = 0.0
    for row in data["rows"]:
        t = row["time_min"]
        sucrose = 2 * math.exp(-k * t) - 3 * math.expm1(-k * t) / k
        extent = 2 + 3 * t - sucrose
        repeat = 0.8 * factor * t
        oxidation = 0.35 * factor * t + 0.2 * repeat
        hexose = 16 + 2 * extent - repeat - oxidation
        water = 0.25 + 0.046875 * t + float(W_MASS) * (-extent + repeat + 6 * oxidation)
        for field, expected in zip(STOCKS, (sucrose, hexose, repeat, water)):
            floor = 1e-3 if field == "water_g" else 1.0
            maximum = max(maximum, close(row[field], expected, floor, f"nonintegral T {field}"))
    return {"max_closed_form_tolerance_fraction": maximum}


def check_time_underflow(data):
    contact = Fraction(1, 2**1078)
    positive_zero_proof(event_for(data, "water_depleted"), contact, "underflowed reported minute")
    require(data["status"] == "water_depleted" and len(data["rows"]) == 2,
            "positive termination time was conflated with dry opening")
    first, last = data["rows"]
    require(first["time_min"] == last["time_min"] == 0.0
            and first["markers"] == ["opening", "sample"] and last["markers"] == ["water_depleted"]
            and first["water_g"] == last["cumulative"]["evaporation_g"] == MIN_SUBNORMAL
            and last["rates_left"][FEEDING[3]] == 16.0 and last["rates_right"] is None,
            "nonzero contact with a zero reported minute lost stock, flux, marker or side")
    return {"semantic_contact_min": str(contact), "reported_contact_min": 0.0}


def check_projection_underflow(data):
    last = data["rows"][-1]
    require(data["status"] == "completed" and last["sucrose_umol"] == MIN_SUBNORMAL
            and last["cumulative"]["accepted_sucrose_umol"] == MIN_SUBNORMAL
            and last["dry_mass_g"] == 0.0,
            "public mass projection underflow changed the stored constituent or its cumulative receipt")
    return {"sucrose_umol": last["sucrose_umol"], "dry_mass_g": last["dry_mass_g"]}


def frozen_witness(name, data):
    if name == "repeated_output_time":
        return check_midpoint_hexose(fixture(name), data)
    if name == "triple_contact":
        positive_zero_proof(event_for(data, "water_depleted"), Fraction("62.5"), "triple contact")
        row = data["rows"][-1]
        require({"forcing_knot", "hexose_zero_contact", "water_depleted"} <= set(row["markers"])
                and row["hexose_umol"] == row["water_g"] == 0 and row["rates_right"] is None
                and row["rates_left"][REACTIONS[1]] == 6250, "triple contact sided termination")
        return {"contact_min": row["time_min"]}
    raise AssertionError(f"unrecognized frozen witness {name}")


def run_native(executable, request, output):
    process = subprocess.run(
        [str(executable), "derived-fruit", "--input", str(request), "--output", str(output)],
        capture_output=True, timeout=60, check=False,
    )
    require(process.returncode == 0 and not process.stderr,
            f"{request.name} native execution failed ({process.returncode}): {process.stderr!r}")
    raw = output.read_bytes()
    return json.loads(raw), hashlib.sha256(raw).hexdigest()


def native_version(executable, revision, configuration):
    require(len(revision) == 40 and all(character in "0123456789abcdef" for character in revision),
            "expected the full native Git revision")
    completed = subprocess.run([str(executable), "version", "--json"], capture_output=True,
                               timeout=15, check=True)
    require(not completed.stderr, f"unexpected native version diagnostics: {completed.stderr!r}")
    version = json.loads(completed.stdout)
    reported_hash = version["git_hash"]
    require(len(reported_hash) >= 7 and revision.startswith(reported_hash)
            and not version["git_dirty"] and version["build_type"] == configuration,
            f"binary does not report the expected clean {configuration} source")
    return version


def dual_run(executable, label, payload, scratch):
    request_path = scratch / f"{label}.json"
    request_bytes = canonical_bytes(payload)
    request_path.write_bytes(request_bytes)
    python_result = reference.simulate(reference.parse_request(request_bytes)).to_dict()
    output = scratch / f"{label}.result.json"
    native_result, native_sha = run_native(executable, request_path, output)
    require(native_result["contract"] == python_result["contract"]
            and native_result["status"] == python_result["status"], f"{label} contract or status")
    compared = compare_rows(native_result["rows"], python_result["rows"])
    residual = max(entry["fraction_of_limit"] for entry in compared.values())
    return native_result, {
        "request_sha256": hashlib.sha256(request_bytes).hexdigest(),
        "native_result_sha256": native_sha,
        "rows_compared": len(native_result["rows"]), "max_comparison_tolerance_fraction": residual,
    }


def check_supplement(label, payload, result):
    if label.startswith("hexose_just_"):
        return check_midpoint_hexose(payload, result)
    if label.startswith("water_midpoint_"):
        return check_midpoint_water(result, label == "water_midpoint_before_sample")
    checks = {
        "decreasing_donor": check_decreasing_donor,
        "empty_equilibrium_release": check_equilibrium_release,
        "subnormal_k_water_contact": check_subnormal,
        "positive_contact_time_rounds_to_zero": check_time_underflow,
        "positive_dry_projection_rounds_to_zero": check_projection_underflow,
        "nonintegral_temperature": check_temperature,
    }
    return checks[label](result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", type=Path, required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--configuration", choices=("Release", "Debug"), default="Release")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x8003)
    executable = args.executable.resolve(strict=True)
    reference_version, manifest_hash = frozen_environment()
    version = native_version(executable, args.source_revision, args.configuration)
    results = {}
    with tempfile.TemporaryDirectory(prefix="cropsim-native-review-") as directory:
        scratch = Path(directory)
        for name in ("repeated_output_time", "triple_contact"):
            result, stats = dual_run(executable, name, fixture(name), scratch)
            results[name] = {**stats, **frozen_witness(name, result)}
        minima_inputs = {}
        minima_traces = {}
        for name in ("water_minimum_positive", "water_minimum_negative"):
            minima_inputs[name] = fixture(name)
            minima_traces[name], results[name] = dual_run(executable, name, minima_inputs[name], scratch)
        for name, measurements in check_water_minima(minima_traces, minima_inputs).items():
            results[name].update(measurements)
        for name, payload in supplemental_payloads():
            result, stats = dual_run(executable, name, payload, scratch)
            results[name] = {**stats, **check_supplement(name, payload, result)}
    args.output.write_bytes(canonical_bytes({
        "cases": results, "native_executable_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
        "native_source_revision": args.source_revision, "native_version": version,
        "reference_version": reference_version, "reference_manifest_sha256": manifest_hash,
        "python": sys.version, "platform": platform.platform(),
    }))


if __name__ == "__main__":
    main()
