"""Execute all synthetic requests, audit accepted trajectories, and freeze evidence."""

from __future__ import annotations

import argparse
from copy import deepcopy
from decimal import Decimal as D
from hashlib import sha256
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from .checks import audit, close, compare_rows, quadrature, verify_intervals
from .oracle import CO, MASS, OI, STATE, witness

ROOT = Path(__file__).resolve().parents[4]
FIXTURES = ROOT / "examples/research/derived_fruit/fixtures"
CONTRACT_FILES = (
    "docs/science/W4_DERIVED_FRUIT_MATERIAL_CONTRACT.md",
    "docs/science/W4_DERIVED_FRUIT_BOUNDARY_CONTRACT.md",
    "docs/science/W4_DERIVED_FRUIT_NUMERICAL_CONTRACT.md",
    "research/wave4/derived_fruit/contracts/material_contract.json",
    "research/wave4/derived_fruit/contracts/boundary_contract.json",
)


def encoded(payload):
    return (json.dumps(payload, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def fixture_catalog():
    return json.loads((FIXTURES / "index.json").read_bytes())


def fixture(name):
    return json.loads((FIXTURES / (name + ".json")).read_bytes())


def simulate(reference, request):
    return reference.simulate(reference.parse_request(encoded(request)))


def check_manufactured(name, output):
    rows = output["rows"]
    last = rows[-1]
    exact_targets = {
        "sealed_hydrolysis": (4, 8, 0, 0.00383419),
        "sealed_construction": (0, 0, 6, 0.003996325),
        "open_oxidation": (0, 4, 0, 0.00433861),
        "feeding_and_drying": (8, 0, 0, 1/512),
        "starvation": (0, 0, 0, 1/256),
        "substrate_exhaustion": (0, 0, 1.2, 0.00412243),
        "coupled_refill": (2.164042561333445, 0.156096230637253, 2.142267459832193, 0.004818741572819392),
        "hydrolysis_water_contact": (1, 2, 0, 0),
        "triple_contact": (0, 0, 390625, 0),
    }
    for key, target in zip(STATE, exact_targets.get(name, ())):
        close({}, key, last[key], target)
    expected_contact_markers = {
        "water_interior_contact": {"sample", "water_depleted"},
        "water_horizon_contact": {"sample", "horizon", "water_depleted"},
        "water_knot_contact": {"sample", "forcing_knot", "water_depleted"},
        "dry_opening": {"opening", "sample", "water_depleted"},
        "triple_contact": {"sample", "forcing_knot", "hexose_zero_contact", "water_depleted"},
    }
    if name in expected_contact_markers:
        assert set(last["markers"]) == expected_contact_markers[name]
        assert last["water_g"] == 0 and last["rates_right"] is None
    if name == "triple_contact":
        assert last["time_min"] == 62.5 and last["hexose_umol"] == 0
        assert last["rates_left"]["repeat_construction_umol_per_min"] == 6250
        assert last["cumulative"]["evaporation_g"] == 15.625
    if name == "repeated_output_time":
        event, knot = [row for row in rows if row["time_min"] == 1]
        assert set(event["markers"]) == {"hexose_zero_contact"}
        assert set(knot["markers"]) == {"sample", "forcing_knot"}
        key = "repeat_construction_umol_per_min"
        assert event["rates_left"][key] == 2**-55 and event["rates_right"][key] == 0
        assert event["cumulative"][key.removesuffix("_per_min")] > 0
    if name == "water_minimum_negative":
        assert 0.95 < last["time_min"] < 0.98 and last["water_g"] == 0
    if name == "water_minimum_positive":
        minimum_sample = next(row for row in rows if row["time_min"] == 1)
        assert 0 < minimum_sample["water_g"] < 1.01e-8
    if name == "small_hydrolysis":
        assert 1.81e-6 < last["cumulative"]["hydrolysis_umol"] < 1.83e-6


def larger_boundary(trace, expected, boundary):
    first = trace.to_dict()["rows"][0]
    oxygen0 = boundary["oxygen_opening_umol"]
    carbon_dioxide0 = boundary["carbon_dioxide_opening_umol"]
    mo, mc = map(float, MASS[-2:])
    initial_mass = first["fresh_mass_g"] + mo * oxygen0 + mc * carbon_dioxide0
    initial_carbon = first["carbon_umol"] + carbon_dioxide0
    closed_rows = []
    for row, t in zip(trace.to_dict()["rows"], expected.minutes):
        flows, _, _ = quadrature(trace.intervals, D(0), t)
        oxygen = oxygen0 - flows[OI]
        carbon_dioxide = carbon_dioxide0 + flows[CO]
        closed_mass = row["fresh_mass_g"] + mo * oxygen + mc * carbon_dioxide
        closed_carbon = row["carbon_umol"] + carbon_dioxide
        close({}, "oxygen_umol", oxygen, oxygen0 - 12 * float(t))
        close({}, "carbon_dioxide_umol", carbon_dioxide, carbon_dioxide0 + 12 * float(t))
        close({}, "sealed_mass_g", closed_mass, initial_mass)
        close({}, "sealed_carbon_umol", closed_carbon, initial_carbon)
        assert oxygen > 0 and carbon_dioxide >= 0
        closed_rows.append({"time_min": float(t), "oxygen_umol": oxygen,
                            "carbon_dioxide_umol": carbon_dioxide, "total_mass_g": closed_mass,
                            "carbon_umol": closed_carbon, "mass_residual_g": closed_mass - initial_mass,
                            "carbon_residual_umol": closed_carbon - initial_carbon})
    return closed_rows


def sample_key(row):
    return row["time_min"], frozenset(set(row["markers"]) - {"sample"})


def data_without_sample_flag(row):
    return {key: value for key, value in row.items() if key != "markers"}


def sampling_check(reference, request, base_trace, expected):
    anchor = {sample_key(row): row for row in base_trace.to_dict()["rows"]}
    horizon = request["forcing"][-1]["end_min"]
    results = []
    grids = [[], sorted(set(request["sample_minutes"]) | {horizon * x for x in (0.017, 0.267, 0.4, 0.931)})]
    for grid in grids:
        variant = dict(request, sample_minutes=grid)
        candidate = simulate(reference, variant)
        candidate_result = candidate.to_dict()
        assert encoded(candidate_result) == encoded(base_trace.to_dict(sample_minutes=grid))
        assert verify_intervals(candidate.intervals, expected) == verify_intervals(base_trace.intervals, expected)
        assert candidate_result["event_evidence"] == base_trace.to_dict()["event_evidence"]
        audited = audit(candidate, variant, witness(variant))
        shared = [row for row in candidate_result["rows"] if sample_key(row) in anchor]
        assert shared
        for row in shared:
            assert encoded(data_without_sample_flag(row)) == encoded(data_without_sample_flag(anchor[sample_key(row)]))
        results.append({"samples_requested": grid, "shared_rows_identical": len(shared),
                        "audited_windows": audited["checked_windows"],
                        "same_accepted_intervals": True, "same_event_evidence": True})
    return results


def split_forcing(request, divisions):
    start = 0
    forcing = []
    for row in request["forcing"]:
        end = row["end_min"]
        for i in range(1, divisions):
            forcing.append(dict(row, end_min=start + (end - start) * i / divisions))
        forcing.append(dict(row))
        start = end
    return dict(request, forcing=forcing)


def subsegment_check(reference, request, trace):
    def checkpoints(rows):
        return [row for row in rows if {"sample", "opening", "horizon"} & set(row["markers"])]

    anchor = checkpoints(trace.to_dict()["rows"])
    levels = []
    for divisions in (2, 4):
        variant = split_forcing(request, divisions)
        candidate = simulate(reference, variant)
        expected = witness(variant, precision=120)
        outcome = audit(candidate, variant, expected, refinement=divisions // 2)
        actual = checkpoints(candidate.to_dict()["rows"])
        errors = compare_rows(actual, anchor, markers=False)
        levels.append({"subintervals_per_span": divisions, "checked_checkpoints": len(actual),
                       "checked_windows": outcome["checked_windows"], "quadrature_panels": outcome["panels"],
                       "maximum_errors": errors})
    return levels


def rescale(request, scale):
    changed = deepcopy(request)
    for key in STATE:
        changed["opening"][key] *= scale
    for key in ("maintenance_umol_per_min", "construction_umol_per_min"):
        changed["parameters"][key] *= scale
    for row in changed["forcing"]:
        for key in tuple(row):
            if key.endswith("_per_min"):
                row[key] *= scale
    return changed


def rescale_rows(rows, scale):
    result = deepcopy(rows)
    for row in result:
        for key in STATE + ("fresh_mass_g", "dry_mass_g", "carbon_umol"):
            row[key] *= scale
        for key in ("cumulative", "rates_left", "rates_right"):
            if row[key] is not None:
                row[key] = {channel: (value if channel == "temperature_c" else value * scale)
                            for channel, value in row[key].items()}
    return result


def scale_check(reference, request, trace, catalog):
    expected_unit_change = witness(request, precision=120, alternate_units=True)
    canonical = trace.to_dict()["rows"]
    reexpression = compare_rows(canonical, expected_unit_change.rows)
    scaled = []
    for factor in catalog["rate_scales"]:
        variant = rescale(request, factor)
        candidate = simulate(reference, variant)
        verification = audit(candidate, variant, witness(variant), scale=factor)
        errors = compare_rows(rescale_rows(candidate.to_dict()["rows"], 1/factor), canonical)
        scaled.append({"factor": factor, "rows_checked": len(canonical), "maximum_errors": errors,
                       "checked_windows": verification["checked_windows"]})
    return {"unit_reexpression": {"units": ["hour", "mmol", "mg"],
                                 "checked_rows": len(canonical), "maximum_errors": reexpression},
            "uniform_amount_and_flux_scaling": scaled}


def bad_requests(reference):
    valid_request = fixture("coupled_refill")
    mutations = []
    for name, key, value in (("nonfinite_opening", "opening", float("nan")),
                             ("nonfinite_parameter", "parameters", float("inf"))):
        bad = deepcopy(valid_request)
        bad[key][next(iter(bad[key]))] = value
        mutations.append((name, json.dumps(bad).encode()))
    for name, key, value in (("nonfinite_future_forcing", "xylem_solvent_g_per_min", float("inf")),
                             ("unordered_forcing", "end_min", 0.5),
                             ("reversed_phloem", "phloem_solvent_g_per_min", -0.5),
                             ("invalid_boolean_temperature", "temperature_c", True)):
        bad = deepcopy(valid_request)
        bad["forcing"][-1][key] = value
        mutations.append((name, json.dumps(bad).encode()))
    mutations.extend((name, json.dumps(dict(valid_request, sample_minutes=samples)).encode())
                     for name, samples in (("nonfinite_query", [float("nan")]),
                                           ("out_of_range_query", [3]), ("repeated_query", [1, 1])))
    mutations.append(("duplicate_request_key", encoded(valid_request).replace(
        b'"contract":', b'"contract":"derived-fruit/1","contract":', 1)))
    mutations.append(("underflowed_numeric_token", encoded(valid_request).replace(
        b'"sucrose_umol": 0', b'"sucrose_umol": 1e-1000', 1)))
    receipts = []
    for name, payload in mutations:
        try:
            reference.parse_request(payload)
        except ValueError as exc:
            receipts.append({"case": name, "status": "rejected", "error": str(exc)})
        else:
            raise AssertionError(f"Reference accepted malformed fixture {name}")
    return receipts


def custody_check(reference, late_name):
    command = [sys.executable, "-m", "research.wave4.derived_fruit.reference"]
    with TemporaryDirectory(prefix="df82-custody-") as temporary:
        path = Path(temporary)
        original = FIXTURES / "coupled_refill.json"
        late = FIXTURES / late_name
        bad = path / "bad.json"
        bad.write_bytes(b'{"contract":"derived-fruit/1"}')
        published = path / "trace.json"
        rerun = path / "clean-rerun.json"
        blocked = path / "directory-target.json"
        never_created = path / "failed-trace.json"
        blocked.mkdir()
        marker = blocked / "original.txt"
        marker.write_bytes(b"preserve this evidence\n")

        def cli(source, destination):
            return subprocess.run(command + ["--input", str(source), "--output", str(destination)],
                                  cwd=ROOT, timeout=30, check=False, capture_output=True, text=True)

        for dest in (published, rerun):
            result = cli(original, dest)
            if result.returncode:
                raise AssertionError(f"Reference CLI failed: {result.stderr}")
        good_bytes = published.read_bytes()
        assert good_bytes == rerun.read_bytes()
        failed_validation = cli(bad, published)
        assert failed_validation.returncode != 0 and published.read_bytes() == good_bytes
        failed_advance = cli(late, published)
        assert failed_advance.returncode == 3 and published.read_bytes() == good_bytes
        assert cli(late, never_created).returncode == 3 and not never_created.exists()
        failed_publication = cli(original, blocked)
        assert failed_publication.returncode != 0 and list(blocked.iterdir()) == [marker]
        assert marker.read_bytes() == b"preserve this evidence\n"
        assert set(p.name for p in path.iterdir()) == {p.name for p in (bad, published, rerun, blocked)}
    failure = json.loads(failed_advance.stderr)
    assert failure["status"] == "numerical_failure" and failure["channel"] == "accepted_state"
    assert [D(t) for t in failure["bracket_min"]] == [D(1), D("1.75")]
    checkpoint = failure["checkpoint"]
    assert checkpoint["time_min"] == 1 and checkpoint["water_g"] == 5e-324
    assert all(value == 0 for value in checkpoint["cumulative"].values())
    late_request = reference.load_request(late)
    try:
        reference.simulate(late_request)
    except reference.NumericalFailure as exc:
        assert exc.to_dict() == failure
    else:
        raise AssertionError("API accepted a positive exact water inventory that serializes to zero")
    return {"same_runtime_replay_sha256": sha256(good_bytes).hexdigest(),
            "validation_failure_exit": failed_validation.returncode, "late_numerical_failure_exit": 3,
            "late_numerical_failure": failure, "publication_failure_exit": failed_publication.returncode,
            "prior_artifact_bytes_preserved": True, "no_partial_outputs": True}


def run_all(reference):
    catalog = fixture_catalog()
    checks, trajectories, traces = {}, {}, {}
    for item in catalog["requests"]:
        name = item["id"]
        request = fixture(name)
        if item["file"] != name + ".json":
            raise AssertionError(f"Mismatched fixture index: {item}")
        trace = simulate(reference, request)
        expected = witness(request)
        output = trace.to_dict()
        check_manufactured(name, output)
        verification = audit(trace, request, expected)
        lower = witness(request, precision=40)
        finer = witness(request, precision=120)
        verification["oracle_precision_ladder"] = {
            "40_vs_80_digits": compare_rows(lower.rows, expected.rows, require_signs=False),
            "120_vs_80_digits": compare_rows(finer.rows, expected.rows, require_signs=False),
        }
        verification["rows_checked"] = len(output["rows"])
        checks[name], trajectories[name], traces[name] = verification, output, trace
    sealed = catalog["enlarged_boundary"]
    oxidation = sealed["request_id"]
    trajectories["sealed_oxidation_enlarged_boundary"] = larger_boundary(
        traces[oxidation], witness(fixture(oxidation)), sealed)
    sampling, splitting = {}, {}
    for name in ("coupled_refill", "fast_hydrolysis", "repeated_output_time", "water_minimum_negative"):
        request = fixture(name)
        sampling[name] = sampling_check(reference, request, traces[name], witness(request))
    for name in ("coupled_refill", "fast_hydrolysis", "small_hydrolysis"):
        splitting[name] = subsegment_check(reference, fixture(name), traces[name])
    return trajectories, {
        "cases": checks, "sampling_grid_independence": sampling, "forcing_subsegmentation": splitting,
        "dimensions": scale_check(reference, fixture("coupled_refill"), traces["coupled_refill"], catalog),
        "invalid_requests": bad_requests(reference),
        "artifact_custody": custody_check(reference, catalog["required_numerical_failure"]),
    }


def git(*args):
    return subprocess.check_output(("git", *args), cwd=ROOT)


def pins(revision, paths):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError(f"Expected a full pinned Git commit SHA: {revision}")
    result = {}
    for name in sorted(paths):
        blob = git("show", f"{revision}:{name}")
        worktree = (ROOT / name).read_bytes()
        if blob != worktree:
            raise ValueError(f"Working copy differs from pinned blob {revision}:{name}")
        result[name] = sha256(blob).hexdigest()
    return {"revision": revision, "sha256": result}


def tracked(revision, directory):
    return git("ls-tree", "-r", "--name-only", revision, directory).decode().splitlines()


def write_bundle(output, manifest, trajectories, verification):
    output = output.resolve()
    if output.exists():
        raise FileExistsError(output)
    with TemporaryDirectory(prefix="df82-stage-", dir=output.parent) as stage:
        pending = Path(stage) / "evidence"
        pending.mkdir()
        payloads = {"trajectories.json": trajectories, "verification.json": verification}
        for name, payload in payloads.items():
            value = encoded(payload)
            (pending / name).write_bytes(value)
            manifest["outputs"][name] = sha256(value).hexdigest()
        (pending / "manifest.json").write_bytes(encoded(manifest))
        pending.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract-revision", required=True)
    parser.add_argument("--reference-revision", required=True)
    parser.add_argument("--verification-revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    from research.wave4.derived_fruit import reference

    verification_paths = [*tracked(args.verification_revision, "research/wave4/derived_fruit/verification"),
                          *tracked(args.verification_revision, str(FIXTURES.relative_to(ROOT).as_posix()))]
    manifest = {
        "contract": "derived-fruit/1", "schema": "derived-fruit-verification/1",
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "python_implementation": platform.python_implementation(),
                        "dependencies": "Python standard library"},
        "input_pins": {
            "contracts": pins(args.contract_revision, CONTRACT_FILES),
            "reference": pins(args.reference_revision, tracked(args.reference_revision,
                                                               "research/wave4/derived_fruit/reference")),
            "verification": pins(args.verification_revision, verification_paths),
        }, "outputs": {},
    }
    trajectories, verification = run_all(reference)
    write_bundle(args.output, manifest, trajectories, verification)
    print(f"Audited {len(verification['cases'])} requests and published {args.output}")


if __name__ == "__main__":
    main()
