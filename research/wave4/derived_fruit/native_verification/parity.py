"""Independent parity and custody audit of the registered derived-fruit CLI."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from decimal import Decimal as D, localcontext
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from research.wave4.public_validation.native_witness import quiet_child_creation

from ..verification.checks import EPS, close, compare_rows, endpoint_budget, forcing_extents, tolerance
from ..verification.oracle import CHANNELS, CO, MASS, OI, witness
from ..verification.run import (
    FIXTURES, check_manufactured, encoded, fixture, fixture_catalog, rescale, rescale_rows, sample_key,
)

EVENTS = {"hexose_zero_contact", "hexose_release", "water_depleted"}
SCHEMA = "derived-fruit/1"
LATE = "late_unrepresentable_water"


def canonical_json(payload):
    def named_fields(pairs):
        fields = {}
        for key, value in pairs:
            if key in fields:
                raise ValueError(f"Duplicate JSON response key {key!r}")
            fields[key] = value
        return fields

    def nonfinite(value):
        raise ValueError(f"Non-finite JSON response constant {value}")

    return json.loads(payload, object_pairs_hook=named_fields, parse_constant=nonfinite)


def event_bounds(actual, expected, metrics):
    """Verify native certificates against independent roots and row semantics."""
    certificates = iter(actual["event_evidence"])
    prior = None
    count = 0
    result = []
    with localcontext() as ctx:
        ctx.prec = 200
        for row, oracle_time in zip(actual["rows"], expected.minutes):
            flags = set(row["markers"])
            if not flags & EVENTS:
                instant = Fraction(oracle_time)
                lo = hi = instant
            else:
                cert = next(certificates)
                if set(cert["markers"]) != flags - {"sample"} or cert["time_min"] != row["time_min"]:
                    raise AssertionError(f"Event certificate does not describe its row: {cert}")
                lower, upper = (D(str(v)) for v in cert["bracket_min"])
                if not lower.is_finite() or not upper.is_finite() or lower > upper:
                    raise AssertionError(f"Invalid native event bracket {cert}")
                lo, hi = Fraction(lower), Fraction(upper)
                window = tolerance("time_min", row["time_min"], float(oracle_time))
                close(metrics, "native_event_bracket_width_min", upper - lower, 0, limit=window)
                miss = max(D(0), lower - oracle_time, oracle_time - upper)
                close(metrics, "native_event_oracle_bracket_miss_min", miss, 0, limit=window)
                # Check the solver's published localization width separately from output tolerance.
                if "exact_time_min" not in cert:
                    close(metrics, "localized_event_bracket_width_min", upper - lower, 0, limit=1.01e-44)
                close(metrics, "independent_semantic_event_time_min", miss, 0, limit=2e-40)
                if "exact_time_min" in cert:
                    instant = Fraction(cert["exact_time_min"])
                    if not lo <= instant <= hi or float(instant) != row["time_min"]:
                        raise AssertionError(f"Exact rational outside certificate or printed time: {cert}")
                    lo = hi = instant
                if flags & {"sample", "forcing_knot", "horizon", "opening"}:
                    if lo != hi or lo != Fraction(oracle_time):
                        raise AssertionError(f"Coincident event lacks exact time proof: {cert}")
                result.append({"markers": cert["markers"], "time_min": row["time_min"],
                               "independent_time_min": str(oracle_time),
                               "distance_to_native_bracket_min": float(miss)})
                count += 1
            if prior is not None and prior >= lo:
                raise AssertionError(f"Event chronology not certified at {row['time_min']}: {row['markers']}")
            prior = hi
    if next(certificates, None) is not None:
        raise AssertionError("Extra native event certificate")
    return count, result


def analytic_budgets(output, request, oracle, metrics, scale):
    """Check native endpoints with independently integrated analytic transactions."""
    rows = output["rows"]
    windows = list(zip(range(len(rows) - 1), range(1, len(rows))))
    if len(rows) > 2:
        windows.append((0, len(rows) - 1))
    for i, j in windows:
        opening, ending = oracle.rows[i], oracle.rows[j]
        with localcontext() as ctx:
            ctx.prec = 100
            changes = {key: ending["cumulative"][key] - opening["cumulative"][key] for key in CHANNELS}
        changes.update(forcing_extents(request, oracle.minutes[i], oracle.minutes[j]))
        for key, value in changes.items():
            left = rows[i]["cumulative"][key]
            right = rows[j]["cumulative"][key]
            estimate = right - left
            limit = tolerance(key, estimate, float(value), scale) + 16 * EPS * (abs(left) + abs(right))
            close(metrics, key + "_independent_extent", estimate, value, limit=limit)
        endpoint_budget(metrics, rows[i], rows[j], {key: float(value) for key, value in changes.items()},
                        scale=scale)
    return len(windows)


def exact_named_events(name, trajectory):
    evidence = trajectory["event_evidence"]
    if name == "repeated_output_time":
        exact = Fraction(2**55, 2**55 + 1)
        assert Fraction(evidence[0]["exact_time_min"]) == exact
        assert exact < 1 and float(exact) == 1
    if name == "triple_contact":
        assert len(evidence) == 1 and Fraction(evidence[0]["exact_time_min"]) == Fraction(125, 2)


def verify_trace(name, output, request, *, canonical=None, scale=1):
    expected = witness(request)
    if set(output) != {"contract", "status", "rows", "event_evidence"}:
        raise AssertionError(f"Unexpected native result envelope: {set(output)}")
    if output["contract"] != SCHEMA or output["status"] != expected.status:
        raise AssertionError(f"Native status {output['status']} != {expected.status} for {name}")
    metrics = compare_rows(output["rows"], expected.rows, scale=scale)
    event_count, events = event_bounds(output, expected, metrics)
    windows = analytic_budgets(output, request, expected, metrics, scale)
    if canonical is not None:
        assert canonical["status"] == output["status"]
        reference_metrics = compare_rows(output["rows"], canonical["rows"], scale=scale)
        check_manufactured(name, output)
        exact_named_events(name, output)
    else:
        reference_metrics = {}
    return {"status": output["status"], "rows_checked": len(output["rows"]), "events_checked": event_count,
            "checked_windows": windows, "metrics": metrics, "python_reference_metrics": reference_metrics,
            "event_witnesses": events}


class Command:
    def __init__(self, executable, directory):
        self.executable = executable.resolve(strict=True)
        self.directory = directory
        self.calls = 0

    def invoke(self, *args):
        self.calls += 1
        with quiet_child_creation() as flags:
            return subprocess.run([self.executable, *args], cwd=self.directory, capture_output=True,
                                  creationflags=flags, timeout=30, check=False)

    def result(self, label, request_bytes):
        supplied = self.directory / f"request {label}.json"
        received = self.directory / f"result {label}.json"
        supplied.write_bytes(request_bytes)
        assert not received.exists()
        outcome = self.invoke("derived-fruit", "--input", supplied, "--output", received)
        if outcome.returncode or outcome.stdout or outcome.stderr:
            raise AssertionError(f"Native {label} failed, exit {outcome.returncode}, "
                                 f"stdout={outcome.stdout!r}, stderr={outcome.stderr!r}")
        if supplied.read_bytes() != request_bytes:
            raise AssertionError(f"Native {label} modified its request file")
        payload = received.read_bytes()
        return canonical_json(payload), payload

    def failure(self, source, destination, exit_code, category):
        outcome = self.invoke("derived-fruit", "--input", source, "--output", destination)
        if outcome.returncode != exit_code or outcome.stdout:
            raise AssertionError(f"Expected exit {exit_code}, got {outcome.returncode}, stdout={outcome.stdout!r}, "
                                 f"stderr={outcome.stderr!r}")
        receipt = canonical_json(outcome.stderr)
        if receipt["status"] != category or not receipt["message"]:
            raise AssertionError(f"Malformed diagnostic: {receipt}")
        return receipt


def altered_request_errors():
    request = fixture("coupled_refill")
    data = encoded(request)
    for label, token in (("nonfinite_NaN", b"NaN"), ("nonfinite_Inf", b"Infinity"),
                         ("numeric_overflow", b"1e999"), ("numeric_underflow", b"1e-1000"),
                         ("boolean_opening", b"true"), ("string_opening", b'"0"'),
                         ("excessive_nesting", b"[[[0]]]")):
        yield label, data.replace(b'"sucrose_umol": 0', b'"sucrose_umol": ' + token, 1)
    yield "duplicate_root", data.replace(b'"contract":', b'"contract":"derived-fruit/1","contract":', 1)
    yield "duplicate_nested", data.replace(b'"water_g":', b'"water_g":0,"water_g":', 1)
    yield "unknown_nested", data.replace(b'"water_g":', b'"extra":0,"water_g":', 1)
    yield "malformed_truncation", data[:-7]
    yield "trailing_NUL", data + b"\x00"
    yield "invalid_UTF8", data.replace(b'"derived-fruit/1"', b'"derived-fruit/1\xff"', 1)
    yield "over_input_limit", data + (b" " * (4194305-len(data)))
    yield "missing_parameters", encoded({key: value for key, value in request.items() if key != "parameters"})
    for name, grid in (("duplicate_sample", [1, 1]), ("out_of_horizon_sample", [3]),
                       ("nonfinite_sample", [float("nan")]),
                       ("oversized_sample_grid", [i/16384 for i in range(16385)])):
        yield name, json.dumps(dict(request, sample_minutes=grid)).encode("utf-8")
    for name, key, value in (("unordered_forcing", "end_min", 0.9),
                             ("negative_phloem", "phloem_solvent_g_per_min", -0.5),
                             ("negative_evaporation", "evaporation_g_per_min", -0.5),
                             ("invalid_temperature", "temperature_c", 41),
                             ("nonfinite_future_xylem", "xylem_solvent_g_per_min", float("inf"))):
        changed = deepcopy(request)
        changed["forcing"][-1][key] = value
        yield name, json.dumps(changed).encode("utf-8")


def validation_failures(cli):
    source = cli.directory / "invalid request.json"
    blocked = cli.directory / "invalid request result.json"
    results = []
    for name, data in altered_request_errors():
        source.write_bytes(data)
        receipt = cli.failure(source, blocked, 2, "invalid_request")
        if blocked.exists() or source.read_bytes() != data:
            raise AssertionError(f"Malformed request {name} published output or changed its input")
        results.append({"case": name, "status": receipt["status"], "exit_code": 2})
    return results


def verify_late(receipt, frozen):
    expected = frozen["late_numerical_failure"]
    assert receipt["channel"] == expected["channel"] == "accepted_state"
    assert [D(str(t)) for t in receipt["bracket_min"]] == [D(1), D("1.75")]
    checkpoint = receipt["checkpoint"]
    assert checkpoint == expected["checkpoint"]
    assert checkpoint["time_min"] == 1 and checkpoint["water_g"] == 5e-324
    assert all(value == 0 for value in checkpoint["cumulative"].values())


def directory_alias(target, link):
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        if os.name != "nt":
            raise
        # A Windows junction needs no SeCreateSymbolicLinkPrivilege.
        with quiet_child_creation() as flags:
            result = subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", link, target],
                                    capture_output=True, creationflags=flags, timeout=15, check=False)
        if result.returncode or not link.is_junction():
            raise OSError(f"Failed to create a test junction: {result.stdout!r} {result.stderr!r}")
        return "junction"
    return "symlink"


def custody(cli, frozen_failures):
    directory = cli.directory
    request = directory / "preserved canonical request.json"
    request_bytes = (FIXTURES / "coupled_refill.json").read_bytes()
    request.write_bytes(request_bytes)
    saved_doc, saved_bytes = cli.result("preservation checkpoint", request_bytes)
    saved = directory / "result preservation checkpoint.json"
    late = directory / "late failure request.json"
    late.write_bytes((FIXTURES / (LATE + ".json")).read_bytes())
    rejected = directory / "invalid request for preservation.json"
    rejected.write_bytes(b'{"contract":"derived-fruit/1"}')
    fresh = directory / "must stay absent.json"
    receipt = cli.failure(late, fresh, 3, "numerical_failure")
    verify_late(receipt, frozen_failures)
    assert not fresh.exists()
    verify_late(cli.failure(late, saved, 3, "numerical_failure"), frozen_failures)
    cli.failure(rejected, saved, 2, "invalid_request")
    assert saved.read_bytes() == saved_bytes and canonical_json(saved_bytes) == saved_doc

    hard_link = directory / "hard-link to request.json"
    os.link(request, hard_link)
    collection = directory / "directory as output.json"
    collection.mkdir()
    sentinel = collection / "original.txt"
    sentinel.write_bytes(b"directory evidence\n")
    alias = directory / "reparse output ancestor"
    alias_kind = directory_alias(collection, alias)
    missing_parent = directory / "absent parent"
    output_aliases = (
        ("same_input_output", request),
        ("equivalent_spelling", str(directory) + os.sep + "." + os.sep + request.name),
        ("hard_link_alias", hard_link),
        ("existing_success", saved),
        ("directory_destination", collection),
        ("missing_output_parent", missing_parent / "result.json"),
        ("reparse_output_ancestor", alias / "new result.json"),
        ("reparse_ancestor_before_parent_traversal", str(alias) + os.sep + ".." + os.sep + "new result.json"),
    )
    publication = []
    before_attempts = set(directory.iterdir())
    for name, output in output_aliases:
        cli.failure(request, output, 4, "publication_failure")
        publication.append({"case": name, "status": "publication_failure", "exit_code": 4})
    assert request.read_bytes() == request_bytes and hard_link.read_bytes() == request_bytes
    assert os.path.samefile(request, hard_link) and saved.read_bytes() == saved_bytes
    assert list(collection.iterdir()) == [sentinel] and sentinel.read_bytes() == b"directory evidence\n"
    assert set(directory.iterdir()) == before_attempts
    return {"late_numerical_failure": receipt, "late_numerical_failure_exit": 3,
            "publication_failures": publication, "validation_failure_exit": 2,
            "prior_artifact_bytes_preserved": True, "no_partial_outputs": True,
            "prior_artifact_sha256": sha256(saved_bytes).hexdigest(), "reparse_ancestor_kind": alias_kind}


def compare_grids(cli, traces):
    results = {}
    for name in ("coupled_refill", "fast_hydrolysis", "repeated_output_time", "water_minimum_negative"):
        request = fixture(name)
        canonical = traces[name]
        anchor = {sample_key(row): row for row in canonical["rows"]}
        horizon = request["forcing"][-1]["end_min"]
        sparse, irregular = [], sorted(set(request["sample_minutes"]) | {horizon*x for x in (.017, .267, .4, .931)})
        results[name] = []
        for label, grid in (("sparse", sparse), ("irregular", irregular)):
            changed = dict(request, sample_minutes=grid)
            result, _ = cli.result(name + " " + label, encoded(changed))
            check = verify_trace(name, result, changed)
            assert result["event_evidence"] == canonical["event_evidence"]
            shared = 0
            for row in result["rows"]:
                key = sample_key(row)
                if key in anchor:
                    cols = set(row) - {"markers"}
                    assert all(row[field] == anchor[key][field] for field in cols)
                    shared += 1
            assert shared
            results[name].append({"grid": label, "shared_rows_identical": shared,
                                  "rows_checked": check["rows_checked"], "same_event_evidence": True})
    return results


def dimensional_checks(cli, canonical, catalog):
    request = fixture("coupled_refill")
    alternate = witness(request, precision=120, alternate_units=True)
    reexpression = compare_rows(canonical["rows"], alternate.rows)
    scaled = []
    for factor in catalog["rate_scales"]:
        changed = rescale(request, factor)
        result, _ = cli.result(f"common scale {factor}", encoded(changed))
        verification = verify_trace("coupled_refill", result, changed, scale=factor)
        errors = compare_rows(rescale_rows(result["rows"], 1/factor), canonical["rows"])
        scaled.append({"factor": factor, "rows_checked": verification["rows_checked"], "maximum_errors": errors})
    return {"unit_reexpression": {"units": ["hour", "mmol", "mg"],
                                 "checked_rows": len(alternate.rows), "maximum_errors": reexpression},
            "uniform_amount_and_flux_scaling": scaled}


def augmented_reservoirs(trace, boundary):
    mo, mc = map(float, MASS[-2:])
    oxygen0 = boundary["oxygen_opening_umol"]
    carbon_dioxide0 = boundary["carbon_dioxide_opening_umol"]
    initial = trace["rows"][0]
    initial_mass = initial["fresh_mass_g"] + oxygen0*mo + carbon_dioxide0*mc
    initial_carbon = initial["carbon_umol"] + carbon_dioxide0
    records = []
    for row in trace["rows"]:
        oxygen = oxygen0 - row["cumulative"][OI]
        carbon_dioxide = carbon_dioxide0 + row["cumulative"][CO]
        mass = row["fresh_mass_g"] + oxygen*mo + carbon_dioxide*mc
        carbon = row["carbon_umol"] + carbon_dioxide
        close({}, "oxygen_umol", oxygen, oxygen0 - 12*row["time_min"])
        close({}, "carbon_dioxide_umol", carbon_dioxide, carbon_dioxide0 + 12*row["time_min"])
        close({}, "sealed_total_mass_g", mass, initial_mass)
        close({}, "sealed_carbon_umol", carbon, initial_carbon)
        assert oxygen > 0
        records.append({"time_min": row["time_min"], "oxygen_umol": oxygen,
                        "carbon_dioxide_umol": carbon_dioxide, "total_mass_g": mass, "carbon_umol": carbon,
                        "mass_residual_g": mass-initial_mass, "carbon_residual_umol": carbon-initial_carbon})
    return records


def run_suite(executable, frozen_trajectories, frozen_verification):
    with TemporaryDirectory(prefix="df83-native-") as temporary:
        unicode_directory = Path(temporary) / "gy\u00fcm\u00f6lcs \u6d4b\u8bd5"
        unicode_directory.mkdir()
        cli = Command(executable, unicode_directory)
        version_result = cli.invoke("version", "--json")
        if version_result.returncode or version_result.stderr:
            raise AssertionError(f"Cannot identify native CLI: {version_result.stderr!r}")
        version = canonical_json(version_result.stdout)
        cases, traces, hashes = {}, {}, {}
        catalog = fixture_catalog()
        for item in catalog["requests"]:
            name = item["id"]
            data = (FIXTURES / item["file"]).read_bytes()
            result, first = cli.result(name, data)
            _, second = cli.result(name + " exact replay", data)
            assert first == second, f"Non-deterministic native CLI output for {name}"
            cases[name] = verify_trace(name, result, fixture(name), canonical=frozen_trajectories[name])
            traces[name] = result
            hashes[name] = sha256(first).hexdigest()
        enclosed = catalog["enlarged_boundary"]
        traces["sealed_oxidation_enlarged_boundary"] = augmented_reservoirs(traces[enclosed["request_id"]], enclosed)
        verification = {
            "cases": cases,
            "status_counts": dict(Counter(case["status"] for case in cases.values())),
            "sampling_grid_independence": compare_grids(cli, traces),
            "dimensions": dimensional_checks(cli, traces["coupled_refill"], catalog),
            "invalid_requests": validation_failures(cli),
            "artifact_custody": custody(cli, frozen_verification["artifact_custody"]),
            "native_version": version, "successful_trace_sha256": hashes,
            "same_runtime_byte_replay_cases": len(cases), "non_ascii_paths": True,
        }
        verification["cli_processes"] = cli.calls
        return traces, verification
