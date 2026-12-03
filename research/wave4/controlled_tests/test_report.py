"""Synthetic arithmetic and native-shaped contract fixtures for the W4 report."""

import copy
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

import pytest

WAVE4 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WAVE4))

import controlled_report as report  # noqa: E402


@pytest.mark.parametrize(
    ("x4", "x5", "unit", "status", "direction_pass", "reversal", "unresolved"),
    [
        (1, -.5, report.DM, "locally-agrees", True, True, True),
        (2.1, 1.99, report.DM, "resolution-sensitive", False, False, True),
        (2, 0, report.DM, "locally-agrees", True, False, True),
        (math.nextafter(2.0, math.inf), 0, report.DM, "resolution-sensitive", False, False, True),
        (-2, -2, report.DM, "locally-agrees", True, False, True),
        (1010, 1000, report.CH2O, "locally-agrees", True, False, False),
        (1011, 1000, report.CH2O, "resolution-sensitive", True, False, False),
        (1, -1, report.COUNT, "resolution-sensitive", False, True, False),
        (0, 0, report.COUNT, "locally-agrees", True, False, True),
        (.0002, 0, report.INTERCEPTED, "locally-agrees", True, False, True),
    ],
)
def test_prespecified_signed_rules(x4, x5, unit, status, direction_pass, reversal, unresolved):
    result = report.refinement(x4, x5, unit, contrast=True)
    assert result["status"] == status
    assert result["direction_pass"] is direction_pass
    assert result["raw_sign_reversal"] is reversal
    assert result["direction_unresolved"] is unresolved
    assert result["signed_change_4_minus_5"] == x4 - x5
    assert (result["relative_change_percent"] is None) is (x5 == 0)


def test_missing_invalid_and_metric_tolerances():
    assert report.refinement(56, None, report.CH2O)["status"] == "inconclusive"
    invalid = report.refinement(None, None, report.CH2O, status4="invalid", status5="inconclusive")
    assert invalid["status"] == "invalid" and invalid["magnitude_pass"] is None
    assert report.refinement(1, 0, report.COUNT)["status"] == "resolution-sensitive"
    assert report.refinement(1, 0, report.DM)["magnitude_pass"]
    assert report.refinement(201.005, 200, report.DM)["status"] == "resolution-sensitive"
    assert report.refinement(201, 200, report.DM)["tolerance"] == 1
    assert report.refinement(1e-10, 0, report.INCIDENT)["status"] == "locally-agrees"
    assert report.refinement(float("inf"), 0, report.DM)["status"] == "invalid"


def test_factorial_contrasts_and_absent_operands():
    shift = {"REF": 0, "SHA": -10, "LOD": -20}
    cases = {}
    multiplier = {1: 2, 4: 1, 5: 1.1}
    for depth in (1, 4, 5):
        for case_id in report.CASE_IDS:
            treatment = case_id[10:13]
            demand, source = int(case_id[-3]), int(case_id[-1])
            value = (100 + 11 * demand + 3 * source + 7 * demand * source + shift[treatment]) * multiplier[depth]
            cases[case_id, depth] = {"status": "valid", "endpoint": dict.fromkeys(report.ESTIMANDS, value)}
    metric = "attached_plus_removed_fruit_dm_mg"
    rows = report.contrast_rows(cases, synthetic=True)
    assert len(rows) == 23 * 3 * len(report.ESTIMANDS)
    by_name = {r["contrast"]: r for r in rows if r["depth"] == 4 and r["metric"] == metric}
    assert [by_name[f"REF {label}"]["value"] for label in
            ("S at D0", "S at D1", "D at S0", "D at S1", "D by S")] == [3, 10, 11, 18, 7]
    factor = by_name["REF D by S"]
    assert factor["interaction_via_source_effects"] == factor["interaction_via_demand_effects"] == 7
    assert by_name["SHA − REF at D0S0"]["value"] == -10
    assert by_name["LOD − REF at D1S1"]["value"] == -20
    cases["CTRLPLANT-REF-D1S1", 5]["status"] = "invalid"
    cases["CTRLPLANT-SHA-D1S1", 5]["status"] = "inconclusive"
    rows = report.contrast_rows(cases, synthetic=True)
    refined = report.refinement_rows(cases, rows, synthetic=True)
    broken = next(row for row in refined if row["quantity"] == "SHA − REF at D1S1" and row["metric"] == metric)
    assert broken["status"] == "invalid" and broken["depth5"] is None
    assert broken["depth4"] == -10
    assert all(r["synthetic"] for r in rows + refined)


def ledger():
    groups = ("root_dm_mg", "stem_dm_mg", "leaf_dm_mg", "truss_support_dm_mg", "fruit_dm_mg")
    return {"gross_ch2o_mg": 0., "maintenance_paid_ch2o_mg": 0., "maintenance_unpaid_ch2o_mg": 0.,
            "allocation_ch2o_mg": 0., "structural_gain": dict.fromkeys(groups, 0.),
            **{name: {"structure": dict.fromkeys(groups, 0.), "reserve_ch2o_mg": 0.}
               for name in ("management", "harvest", "shedding")}}


def seed_state():
    inventory = ((0, "root", 0, 0, 148.715 / 9, 390, None),
                 (0, "internode", 0, 0, 40, 390, (100, 300, 513)),
                 (2, "cotyledon", 0, 1, 6.6575, 300, (6.6575, 150, 300)),
                 (2, "cotyledon", 0, 2, 6.6575, 300, (6.6575, 150, 300)),
                 (2, "internode", 1, 0, 40, 75, (177, 228, 513)),
                 (5, "leaf", 1, 1, 25.2, 0, (111, 15, 298)),
                 (5, "leaf", 1, 2, 25.2, 0, (111, 15, 298)),
                 (5, "internode", 2, 0, 2.5, 0, (177, 228, 513)),
                 (8, "leaf", 2, 1, 2.5, 0, (547, 271, 464)))
    keys = ("maximum_structural_dm_mg", "peak_age_degree_days", "end_age_degree_days")
    organs = [
        {"id": i, "parent_id": parent, "kind": kind, "rank": rank, "axis_id": 0, "slot": slot,
         "structural_dm_mg": mass, "age_degree_days": age, "birth_day": 0, "removal_day": None,
         "curve": dict(zip(keys, curve, strict=True)) if curve else None, "attached": True, "ripe": False,
         "exported_structural_dm_mg": 0., "leaf_tissues": None,
         "intrinsic_lamina_area_m2": mass * 21.72114e-6 if kind in ("leaf", "cotyledon") else 0.,
         "stem_length_m": 0., "stem_diameter_m": 0.}
        for i, (parent, kind, rank, slot, mass, age, curve) in enumerate(inventory, 1)]
    axes = [{"axis_id": id_, "attachment_id": attachment, "largest_rank": rank}
            for id_, attachment, rank in ((0, 0, 2), (1, 5, 0), (2, 8, 0), (7, 0, 0))]
    return {"day": 0, "plant_age_degree_days": 390., "reserve_ch2o_mg": 0.,
            "relative_growth_rates_per_day": [0.] * 5, "cumulative": ledger(),
            "organs": organs, "axes": axes, "trusses": []}


def fixture_scenario():
    root = WAVE4.parents[1]
    pinned = json.loads((root / "examples/research/w4_plant_v1.json").read_text(encoding="utf-8"))
    provenance = {key: pinned["provenance"][key] for key in ("/initial", "/parameter_set")}
    for pointer in ("/case_id", "/demand_rule", "/source_rule", "/initial/subdivision_depth", "/days"):
        provenance[pointer] = {"confidence": "D", "origin": "W4_CONTROLLED_COMPARISON_CONTRACT.md v1",
                               "units": "see resolved parameters", "description": pointer}
    return {"format": "cropsim-w4-controlled-scenario-1", "case_id": "CTRLPLANT-REF-D0S0",
            "model_profile": {"id": "twiggy-red-controlled-comparison", "version": 1},
            "parameter_set": "twiggy35-inventory-v1", "demand_rule": "absolute-headroom",
            "source_rule": "linear-beer-quantum-slope", "provenance": provenance,
            "initial": {"reserve_ch2o_mg": 0., "relative_growth_rates_per_day": [0.] * 5,
                        "subdivision_depth": 4, "light_mode": "geometry-resolved-direct", "par_absorptance": 1.},
            "days": [{"day": day, "mean_temperature_c": 21., "events": [],
                      "intervals": [{"start_hour": 0., "end_hour": 16., "beams": [
                          {"toward_light": [0., 0., 1.], "normal_par_umol_photons_m2_s": 230.}]}]}
                     for day in range(1, 81)]}


def day1_fixture():
    before = seed_state()
    after = copy.deepcopy(before)
    after.update(day=1, plant_age_degree_days=405.3)
    gross = 21.943397356308957
    demand = 72.77200933738352
    duration = 16
    patches = []
    leaf_gross = 0.
    # An artificial full-absorption diagnostic deliberately differs from the selected Beer gross.
    absorbed = 230.
    x = .06 * absorbed
    rate = (x + 27 - math.sqrt((x + 27) ** 2 - 4 * .7 * x * 27)) / 1.4
    for organ in before["organs"]:
        area = organ["intrinsic_lamina_area_m2"]
        if not area:
            continue
        assimilated = rate * area * duration * 3600
        ngross = assimilated * .044010 * .682
        leaf_gross += ngross
        patches.append({"leaf_id": organ["id"], "patch_id": organ["id"], "facet_id": 1, "child_path": 0,
                        "active_area_m2": area, "absorbed_par_umol_photons_m2_s": absorbed,
                        "potential_umol_co2_m2_s": rate, "adjusted_umol_co2_m2_s": rate,
                        "assimilated_co2_umol": assimilated, "assimilated_co2_mg": assimilated * .044010,
                        "gross_ch2o_mg": ngross})
    opening_patches = [{key: patch[key] for key in ("leaf_id", "patch_id", "facet_id", "child_path", "active_area_m2")}
                       for patch in patches]
    def target(age, maximum, peak, end):
        fraction = min(age / end, 1)
        shape = end / (end - peak)
        return maximum * (1 + shape * (1 - fraction)) * fraction ** shape

    rows = []
    class_gains = {"root_dm_mg": 0., "stem_dm_mg": 0., "leaf_dm_mg": 0.,
                   "truss_support_dm_mg": 0., "fruit_dm_mg": 0.}
    for organ in after["organs"]:
        old_age = organ["age_degree_days"]
        organ["age_degree_days"] += 15.3
        old, new = 0., 0.
        if organ["curve"]:
            curve = tuple(organ["curve"].values())
            old, new = target(old_age, *curve), target(organ["age_degree_days"], *curve)
        i = organ["id"]
        eligible = {1: 5.039612834998859, 2: 45.35651551498973}.get(i, 0.)
        cost = 1.45 if i == 2 else 1.39
        draw = eligible * cost * gross / demand
        gain = draw / cost
        organ["structural_dm_mg"] += gain
        if i in (1, 2):
            class_gains["root_dm_mg" if i == 1 else "stem_dm_mg"] += gain
        rows.append({"organ_id": i, "opening_potential_dm_mg": old, "closing_potential_dm_mg": new,
                     "eligible_gain_dm_mg": eligible, "demand_ch2o_mg": eligible * cost,
                     "allocation_ch2o_mg": draw, "structural_gain_dm_mg": gain})
    rgr = math.fsum(class_gains.values()) / (148.715 * 10 / 9)
    after["relative_growth_rates_per_day"][-1] = rgr
    after["cumulative"].update(gross_ch2o_mg=gross, allocation_ch2o_mg=gross, structural_gain=class_gains)
    day = {"day": 1, "events": [], "opening_reserve_ch2o_mg": 0., "post_management_reserve_ch2o_mg": 0.,
           "capacity_ch2o_mg": (148.715 * 10 / 9) * .2, "remaining_photosynthesis_fraction": 1.,
           "opening_lamina_area_m2": .0014382652851, "beer_opening_lamina_area_m2": .0014382652851,
           "opening_patches": opening_patches, "intervals": [{"start_hour": 0., "end_hour": 16.,
           "duration_hours": 16., "patches": patches}], "source_rule": "linear-beer-quantum-slope",
           "incident_par_mj_m2": 2.578922552209827, "beer_intercepted_par_mj_per_plant": .0023719463104837834,
           "beer_model_gross_ch2o_mg": gross, "leaf_model_gross_ch2o_mg": leaf_gross, "gross_ch2o_mg": gross,
           "maintenance_requested_ch2o_mg": 0., "maintenance_paid_ch2o_mg": 0., "maintenance_unpaid_ch2o_mg": 0.,
           "net_input_ch2o_mg": gross, "thermal_increment_degree_days": 15.3,
           "total_demand_ch2o_mg": demand, "total_allocation_ch2o_mg": gross, "growth": rows,
           "pre_shedding_reserve_ch2o_mg": 0., "reserve_exhaustion_roundoff_ch2o_mg": 0.,
           "closing_reserve_ch2o_mg": 0., "relative_growth_rate_per_day": rgr,
           "ledger": copy.deepcopy(after["cumulative"])}
    scenario = fixture_scenario()
    raw_case = json.dumps(scenario, sort_keys=True, separators=(",", ":")).encode()
    native_digest = hashlib.sha256(raw_case).hexdigest()
    receipt = {"case_id": scenario["case_id"], "depth": 4, "committed_day": 1,
               "case_sha256": native_digest, "build": {"source_revision": "a" * 40, "compiler": "test fixture"}}
    bundle = {"format": "cropsim-w4-controlled-run-1", "case_id": scenario["case_id"],
              "subdivision_depth": 4, "case_sha256": receipt["case_sha256"], "scenario": scenario,
              "demand_rule": "absolute-headroom", "source_rule": "linear-beer-quantum-slope",
              "forcing_horizon": 80, "committed_day": 1,
              "implementation": {"profile_revision": 1, "base_revision": "b8fa660",
                  "base_file_sha256": "4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083",
                  "hash_policy": {"case": "sha256-nlohmann-json-compact-utf8-v1",
                                  "biology": "xxh3-128-nlohmann-json-compact-le-bytes-v1"},
                  "build": {"git_hash": "a" * 12, "git_dirty": False, "compiler": "test fixture",
                            "nlohmann_json_version": "3.12.0"}},
              "closing_state": copy.deepcopy(after), "snapshots": [before, after], "days": [day],
              "daily_hashes": [[7] * 16, [8] * 16]}
    return bundle, receipt


def parsed_records(bundle):
    for key, value in bundle.items():
        if key in ("snapshots", "days", "daily_hashes"):
            for index, row in enumerate(value):
                yield key, index, row
        else:
            yield key, None, value


def test_native_schema_accounting_is_separate_from_summary_arithmetic():
    bundle, receipt = day1_fixture()
    audited = report.audit_bundle(None, receipt, bundle["scenario"], parsed_records(bundle))
    opening, closing = audited["days"]
    assert opening["attached_structure_dm_mg"] == pytest.approx(165.238888888889)
    assert opening["selected_gross_ch2o_mg"] == 0
    assert closing["cumulative_selected_gross_ch2o_mg"] == pytest.approx(21.943397356308957)
    assert closing["leaf_model_gross_ch2o_mg"] != closing["selected_gross_ch2o_mg"]
    assert closing["attached_structure_dm_mg"] == pytest.approx(
        opening["attached_structure_dm_mg"] + closing["structural_gain_total_dm_mg"])
    assert closing["cumulative_export_management_fruit_dm_mg"] == 0
    assert audited["daily_biology_hashes"] == ["07" * 16, "08" * 16]
    assert audited["load_preflight"] is None


@pytest.mark.parametrize(
    ("keypath", "replacement", "error"),
    [
        (("days", 0, "gross_ch2o_mg"), 100, "gross_ch2o_mg"),
        (("days", 0, "intervals", 0, "patches", 3, "assimilated_co2_mg"), 100, "assimilated_co2_mg"),
        (("days", 0, "maintenance_unpaid_ch2o_mg"), 1, "maintenance_unpaid"),
        (("days", 0, "growth", 0, "allocation_ch2o_mg"), 3, "proportional organ allocation"),
        (("days", 0, "ledger", "shedding", "reserve_ch2o_mg"), 1, "shedding reserve export"),
        (("days", 0, "events"), [{"kind": "thin_fruit", "organ_id": 34}], "scheduled event"),
        (("snapshots", 0, "organs", 1, "rank"), 2, "transplant organ"),
        (("daily_hashes", 1), "ab" * 16, "biology hash"),
        (("committed_day",), 80, "committed_day mismatch"),
        (("implementation", "build", "git_hash"), "b" * 12, "native build"),
    ],
)
def test_rejects_tampered_native_shaped_records(keypath, replacement, error):
    bundle, receipt = day1_fixture()
    parent = bundle
    for key in keypath[:-1]:
        parent = parent[key]
    parent[keypath[-1]] = replacement
    with pytest.raises(report.EvidenceError, match=error):
        report.audit_bundle(None, receipt, bundle["scenario"], parsed_records(bundle))


def test_exactly_once_and_proportional_reserve_export():
    previous = {34: {"kind": "fruit", "attached": True, "ripe": False}}
    after = {34: {"attached": False, "removal_day": 28, "exported_structural_dm_mg": 6}}
    event = {"kind": "thin_fruit", "organ_id": 34, "exported_structural_dm_mg": 6,
             "exported_reserve_ch2o_mg": 1.5}
    removed, reason = report.audit_exports([event], {34: 6, 1: 14}, 5, previous, after, 28)
    assert removed == {34: 6}
    assert reason == {"management": {"fruit": 6, "reserve": 1.5}}
    with pytest.raises(report.EvidenceError, match="exported twice"):
        report.audit_exports([event, event], {34: 6, 1: 14}, 5, previous, after, 28)
    with pytest.raises(report.EvidenceError, match="reserve export share"):
        report.audit_exports([{**event, "exported_reserve_ch2o_mg": 0}], {34: 6, 1: 14}, 5, previous, after, 28)


def test_si_light_boundaries_and_slope():
    scenario = fixture_scenario()
    forcing = scenario["days"][0]
    incident, intercepted, gross = report.beer_source(forcing, .0014382652851)
    assert incident == pytest.approx(2.578922552209827)
    assert intercepted == pytest.approx(.0023719463104837834)
    assert gross == pytest.approx(21.943397356308957)
    assert report.beer_source(forcing, 0)[1:] == (0, 0)
    assert report.beer_source(forcing, 1e-20)[1] > 0
    assert report.beer_source(forcing, 100)[1] == pytest.approx(incident / 35)
    forcing["intervals"][0]["beams"][0]["normal_par_umol_photons_m2_s"] = 0
    assert report.beer_source(forcing, .0014382652851) == (0, 0, 0)
    assert report.leaf_rate(0) == 0
    assert report.leaf_rate(1e-8) / 1e-8 == pytest.approx(.06)
    assert report.leaf_rate(1e9) == pytest.approx(27)


def test_missing_cells_receipt_escape_and_report_no_clobber(tmp_path, capsys):
    run_root = tmp_path / "runs"
    run_root.mkdir()
    manifest = run_root / "manifest.json"
    manifest.write_text(json.dumps({"schema_version": "controlled-experiment-1", "synthetic": True,
                        "build": None, "cases": [], "runs": []}), encoding="utf-8")
    output = tmp_path / "report"
    result = report.build_report(manifest, output)
    assert len(result["cells"]) == 36
    assert all(counts["inconclusive"] == 12 for counts in result["coverage_by_depth"].values())
    assert all(row["value"] is None for row in result["dat80_endpoints"])
    observed = next(row for row in result["dat80_endpoints"]
                    if row["depth"] == 1 and row["metric"] == "attached_structure_dm_mg")
    contrast = next(row for row in result["contrasts"] if row["depth"] == 1 and row["metric"] == observed["metric"])
    observed.update(value=1234.125, status="valid")
    contrast.update(value=-27.625, status="valid")
    rendered = report.report_html(result, {})
    assert "Depth 1 exploration and regression" in rendered
    assert "<td>1234.125</td>" in rendered and "<td>-27.625</td>" in rendered
    depth5 = next(row for row in result["dat80_endpoints"]
                  if row["depth"] == 5 and row["metric"] == observed["metric"])
    depth5.update(value=5678.25, status="valid")
    rendered = report.report_html(result, {})
    assert "Depth 5 endpoints and signed effects" in rendered
    assert "<td>5678.25</td>" in rendered
    html = (output / "index.html").read_text(encoding="utf-8")
    assert "Synthetic demonstration" in html
    assert "no completed bundle evidence" in html
    assert "continuum error bound and whole-trajectory agreement require separate evidence" in html
    manifest.write_text(json.dumps({"schema_version": "controlled-experiment-1", "synthetic": False,
                                    "build": None, "cases": [], "runs": []}), encoding="utf-8")
    real_plan = tmp_path / "real-plan"
    report.main(["--manifest", str(manifest), "--out", str(real_plan)])
    assert "Wrote coverage report" in capsys.readouterr().out
    assert "Experiment plan · no completed bundle evidence" in (real_plan / "index.html").read_text(encoding="utf-8")
    assert (output / "days.csv").read_text(encoding="utf-8").count("\n") == 1
    with pytest.raises(report.EvidenceError, match="output root already exists"):
        report.build_report(manifest, output)
    for path in ("../escape", "/absolute", "C:/file", "dir\\file", "dir/../file", "file."):
        with pytest.raises(report.EvidenceError):
            report.receipt_path(run_root.resolve(), path)
    assert "<img" not in report.table(("receipt_path",), [{"receipt_path": "<img src=x>"}])



def test_canonical_provenance_and_numeric_type_faults():
    scenario = fixture_scenario()
    scenario["provenance"]["/days"]["description"] = "forged provenance"
    with pytest.raises(report.EvidenceError, match="provenance"):
        report.check_scenario(scenario, scenario["case_id"], 4)
    scenario = fixture_scenario()
    scenario["days"][27]["mean_temperature_c"] = 21
    with pytest.raises(report.EvidenceError, match="DAT 28"):
        report.check_scenario(scenario, scenario["case_id"], 4)


@pytest.mark.parametrize("compressed", [False, True])
def test_native_indent2_stream_and_native_case_digest(tmp_path, compressed):
    pytest.importorskip("controlled_runner")
    pytest.importorskip("controlled_cases")
    bundle, receipt = day1_fixture()
    bundle_path = tmp_path / ("synthetic.csrun.gz" if compressed else "synthetic.csrun")
    scenario_path = tmp_path / "scenario.json"
    scenario_path.write_text(json.dumps(bundle["scenario"]), encoding="utf-8")
    raw_bundle = json.dumps(bundle, indent=2, sort_keys=True).encode()
    bundle_path.write_bytes(gzip.compress(raw_bundle, mtime=0) if compressed else raw_bundle)
    result = report.audit_bundle(bundle_path, receipt, bundle["scenario"], scenario_path=scenario_path)
    assert result["audited_through_dat"] == 1
    bundle["case_sha256"] = receipt["case_sha256"] = "5" * 64
    raw_bundle = json.dumps(bundle, indent=2, sort_keys=True).encode()
    bundle_path.write_bytes(gzip.compress(raw_bundle, mtime=0) if compressed else raw_bundle)
    with pytest.raises(ValueError, match="native case SHA-256 mismatch"):
        report.audit_bundle(bundle_path, receipt, bundle["scenario"], scenario_path=scenario_path)


def test_receipt_plan_identity_and_synthetic_mismatch(tmp_path):
    run_id = "ref-direct"
    case_id = "CTRLPLANT-REF-D0S0"
    descriptor = {"case_id": case_id, "depth": 4, "input_raw_sha256": "a" * 64}
    planned = {"run_id": run_id, "case_id": case_id, "depth": 4, "mode": "direct", "target_day": 80,
               "status": "planned", "depends_on": []}
    native = {"executable_sha256": "b" * 64, "source_revision": "a" * 40, "compiler": "test fixture"}
    receipt_file = tmp_path / "receipt.json"
    manifest = {"build": native, "synthetic": False, "cases": [descriptor], "plan": [planned],
                "runs": ["receipt.json"], "receipt_sha256": {}}
    receipt = {**planned, "schema_version": "controlled-run-receipt-1", "status": "completed",
               "synthetic": True, "build": native, "validation": {"status": "valid", "checks": []}}
    receipt_file.write_text(json.dumps(receipt), encoding="utf-8")
    manifest["receipt_sha256"]["receipt.json"] = report.digest_file(receipt_file)
    indexed, _ = report.receipt_index(manifest, {(case_id, 4): descriptor}, tmp_path.resolve())
    assert indexed[run_id]["audit_status"] == "invalid"
    assert "mixed synthetic" in indexed[run_id]["audit_error"]
    receipt.update(synthetic=False, case_id="CTRLPLANT-SHA-D0S0")
    receipt_file.write_text(json.dumps(receipt), encoding="utf-8")
    manifest["receipt_sha256"]["receipt.json"] = report.digest_file(receipt_file)
    indexed, _ = report.receipt_index(manifest, {(case_id, 4): descriptor}, tmp_path.resolve())
    assert indexed[run_id]["audit_status"] == "invalid"
    assert "plan: case_id" in indexed[run_id]["audit_error"]
    assert indexed[run_id]["case_id"] == case_id
    receipt_file.write_text("{}", encoding="utf-8")
    indexed, _ = report.receipt_index(manifest, {(case_id, 4): descriptor}, tmp_path.resolve())
    assert indexed[run_id]["audit_status"] == "invalid"
    assert "receipt hash differs" in indexed[run_id]["audit_error"]


def test_gzip_archive_integrity_and_deduplicated_roles(tmp_path):
    pytest.importorskip("controlled_runner")
    root = tmp_path.resolve()
    directory = root / "archives"
    directory.mkdir()
    raw = b'{"value": "lossless fixture"}\n'
    raw_sha = hashlib.sha256(raw).hexdigest()
    archive = directory / f"{raw_sha}.csrun.gz"
    archive.write_bytes(gzip.compress(raw, mtime=0))
    record = {"path": archive.relative_to(root).as_posix(), "compression": "gzip",
              "sha256": report.digest_file(archive), "size_bytes": archive.stat().st_size,
              "raw_sha256": raw_sha, "raw_size_bytes": len(raw)}
    cache = {}
    receipt = {"artifacts": {"bundle": dict(record), "checkpoint": dict(record)}}
    assert report.checked_artifacts(root, receipt, cache) == {"bundle": archive, "checkpoint": archive}
    assert len(cache) == 1
    receipt["artifacts"]["checkpoint"]["raw_size_bytes"] += 1
    with pytest.raises(ValueError, match="conflicting descriptions"):
        report.checked_artifacts(root, receipt, cache)
    with pytest.raises(ValueError, match="archive raw digest or size mismatch"):
        report.checked_artifacts(root, {"artifacts": {"bundle": receipt["artifacts"]["checkpoint"]}}, cache)

    # Replacing the gzip container with bytes of the same size must be detected.
    data = archive.read_bytes()
    archive.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    with pytest.raises(ValueError, match="stored archive artifact digest"):
        report.checked_artifacts(root, {"artifacts": {"bundle": record}}, cache)

    # A verifiable compressed container can still claim the wrong raw identity.
    other_digest = hashlib.sha256(b"a different claimed payload").hexdigest()
    other = directory / f"{other_digest}.csrun.gz"
    other.write_bytes(data)
    other_record = {**record, "path": other.relative_to(root).as_posix(), "raw_sha256": other_digest}
    with pytest.raises(ValueError, match="archive raw digest"):
        report.checked_artifacts(root, {"artifacts": {"bundle": other_record}}, cache)


def test_same_build_replay_checks_raw_bytes_across_storage_formats():
    raw = {"sha256": "a" * 64, "size_bytes": 100}
    archive = {"compression": "gzip", "sha256": "b" * 64, "size_bytes": 10,
               "raw_sha256": raw["sha256"], "raw_size_bytes": raw["size_bytes"]}
    def run(mode, bundle, **fields):
        return {"mode": mode, "artifacts": {"bundle": bundle}, "audit_status": "valid",
                "committed_day": 80, "target_day": 80, **fields}
    receipts = {
        "direct": run("direct", raw),
        "repeat": run("repeat", archive, depends_on=["direct"]),
        "no-op": run("noop", {**archive, "sha256": "c" * 64}, checkpoint_run_id="direct"),
        "split": run("continuation", {**archive, "raw_sha256": "d" * 64}, depends_on=["direct"]),
    }
    report.check_exact_replays(receipts)
    assert receipts["repeat"]["audit_status"] == receipts["no-op"]["audit_status"] == "valid"
    assert receipts["split"]["audit_status"] == "invalid"
    assert "raw bundle bytes differ" in receipts["split"]["audit_error"]

@pytest.mark.parametrize(("code", "process", "expected"), [
    ("disk-budget", None, "inconclusive"),
    ("timeout", {"exit_code": 1}, "inconclusive"),
    ("disk-monitor", {"exit_code": 1}, "inconclusive"),
    ("dependency-missing", None, "inconclusive"),
    ("boundary-unavailable", None, "inconclusive"),
    ("nonzero-exit", {"exit_code": 1}, "invalid"),
    ("dependency-failed", None, "invalid"),
    ("bundle-validation", {"exit_code": 0}, "invalid"),
])
def test_failed_finer_receipts_classify_coverage(tmp_path, code, process, expected):
    root = tmp_path.resolve()
    case_id = "CTRLPLANT-REF-D0S0"
    scenario = root / "scenario.json"
    scenario.write_bytes(b"synthetic archived scenario fixture")
    artifact = {"path": "scenario.json", "sha256": report.digest_file(scenario),
                "size_bytes": scenario.stat().st_size}
    build = {"executable_sha256": "b" * 64, "source_revision": "a" * 40, "compiler": "test fixture"}
    receipt = {"schema_version": "controlled-run-receipt-1", "run_id": "ref-direct-depth-5",
               "case_id": case_id, "depth": 5, "mode": "direct", "synthetic": True,
               "input_raw_sha256": artifact["sha256"], "build": build, "status": "failed",
               "validation": {"status": "inconclusive"}, "errors": [{"code": code, "message": "fixture"}],
               "artifacts": {"scenario": artifact}, "process": process}
    manifest = {"build": build, "synthetic": True}
    descriptors = {(case_id, 5): {"input_raw_sha256": artifact["sha256"]}}
    status, _ = report.validate_receipt(receipt, manifest, descriptors, root)
    assert status == expected
    verdict = report.refinement(55, None, report.DM, status5=status)
    assert verdict["status"] == expected
    assert verdict["depth5"] is None and verdict["magnitude_pass"] is None

    scenario.write_bytes(b"synthetic TAMPERED scenario fixture")
    with pytest.raises(report.EvidenceError, match="artifact (size|hash) mismatch"):
        report.validate_receipt(receipt, manifest, descriptors, root)


def test_descriptive_coarse_comparison_and_depth4_html(tmp_path):
    case_id = "CTRLPLANT-REF-D1S1"
    metric = "attached_structure_dm_mg"
    root = tmp_path.resolve()
    reports = {}
    manifest = root / "manifest.json"
    manifest.write_text(json.dumps({"schema_version": "controlled-experiment-1", "synthetic": True,
                                    "build": None, "cases": [], "runs": []}), encoding="utf-8")
    for depth, endpoint, effect, dat in ((1, 120, -5, 28), (4, 115, -8, 29)):
        data = report.build_report(manifest, root / f"report{depth}")
        cell = next(row for row in data["cells"] if row["case_id"] == case_id and row["depth"] == depth)
        cell["status"] = "valid"
        row = next(row for row in data["dat80_endpoints"]
                   if row["case_id"] == case_id and row["depth"] == depth and row["metric"] == metric)
        row.update(value=endpoint, status="valid")
        change = next(row for row in data["contrasts"]
                      if row["depth"] == depth and row["metric"] == metric and row["contrast"] == "REF S at D1")
        change.update(value=effect, status="valid")
        data["events"] = [{"case_id": case_id, "depth": depth, "dat": dat, "kind": "natural_shedding",
                           "organ_id": 17, "organ_kind": "leaf", "parent_id": 16, "rank": 6, "axis_id": 0, "slot": 1}]
        reports[depth] = data
    depth4 = reports[4]
    depth4["depth1_vs_depth4"] = report.compare_coarse_reports(reports[1], depth4, "a" * 64)
    comparison = depth4["depth1_vs_depth4"]
    observed = [row for row in comparison["comparison"] if row["status"] == "valid"]
    assert len(observed) == 2 and len(comparison["comparison"]) == 35 * 47
    assert comparison["baseline_depth1_coverage"] == {"valid": 1, "inconclusive": 11, "invalid": 0}
    assert {row["kind"]: row["signed_change_4_minus_1"] for row in observed} == {"cell": -5, "contrast": -3}
    assert all("magnitude_pass" not in row for row in observed)
    histories = [item for item in comparison["event_histories"] if item["status"] == "valid"]
    assert len(histories) == 1 and not histories[0]["ordered_history_equal"]
    event, = histories[0]["changed_events"]
    assert (event["organ_id"], event["dat1"], event["dat4"]) == (17, 28, 29)
    assert all(row["status"] == "inconclusive" for row in depth4["refinement"])
    report.publish_report(depth4, root, root / "compared")
    rendered = (root / "compared/index.html").read_text(encoding="utf-8")
    assert "Depth 4 endpoints and signed effects" in rendered and "<td>115</td>" in rendered
    assert "Descriptive depth 1 to 4 change" in rendered and "<td>-3</td>" in rendered
    assert "archived depth-1 report supplies 1 valid baseline cell " in rendered
    assert (root / "compared/depth1-vs-depth4.csv").is_file()
    assert (root / "compared/depth1-vs-depth4-events.csv").is_file()


def test_parallel_manifest_keeps_origin_and_detects_conflicting_preflight(tmp_path):
    sys.path.insert(0, str(WAVE4 / "parallel_execution"))
    from merge_reports import aggregate_manifests

    pytest.importorskip("controlled_runner")
    camp = tmp_path.resolve()
    case_id = "CTRLPLANT-REF-D1S1"
    build = {"executable_sha256": "a" * 64, "source_revision": "a" * 40, "compiler": "test fixture"}
    preflight = {"run_id": "ref-preflight", "case_id": case_id, "depth": 4, "mode": "preflight",
                 "target_day": 27, "status": "planned", "depends_on": []}
    pending = {**preflight, "run_id": "ref-direct", "mode": "direct", "target_day": 80}

    def artifacts(source, bundle_data):
        (source / "archives").mkdir(parents=True)
        for file in ("scenario.json", "stdout.txt", "stderr.txt"):
            (source / file).write_text(file, encoding="utf-8")
        raw_sha = hashlib.sha256(bundle_data).hexdigest()
        archive = source / f"archives/{raw_sha}.csrun.gz"
        archive.write_bytes(gzip.compress(bundle_data, mtime=0))
        data = {"bundle": archive, "scenario": source / "scenario.json",
                "stdout": source / "stdout.txt", "stderr": source / "stderr.txt"}
        records = {role: {"path": path.relative_to(source).as_posix(), "sha256": report.digest_file(path),
                          "size_bytes": path.stat().st_size} for role, path in data.items()}
        records["bundle"].update(compression="gzip", raw_sha256=raw_sha, raw_size_bytes=len(bundle_data))
        return records

    def write_source(source, plan, bundle_payload):
        stored = artifacts(source, bundle_payload)
        input_hash = stored["scenario"]["sha256"]
        descriptor = {"case_id": case_id, "depth": 4, "input_raw_sha256": input_hash}
        receipt = {**preflight, "synthetic": True, "status": "completed", "committed_day": 27,
                   "schema_version": "controlled-run-receipt-1", "input_raw_sha256": input_hash,
                   "case_sha256": "d" * 64, "build": build, "validation": {"status": "valid", "checks": []},
                   "process": {"exit_code": 0}, "errors": [], "artifacts": stored}
        receipt_path = source / "receipt.json"
        receipt_path.write_text(json.dumps(receipt), encoding="utf-8")
        manifest = {"schema_version": "controlled-experiment-1", "synthetic": True,
                    "base_revision": "b8fa660", "base_file_sha256": "f" * 64,
                    "build": build, "cross_build": None, "cases": [descriptor], "plan": plan,
                    "runs": ["receipt.json", *plan[1:]], "receipt_sha256": {"receipt.json": report.digest_file(receipt_path)}}
        source_path = source / "manifest.json"
        source_path.write_text(json.dumps(manifest), encoding="utf-8")
        return source_path

    first = write_source(camp / "pilot", [preflight, pending], b"synthetic immutable bundle")
    second = write_source(camp / "case-ref", [preflight], b"synthetic immutable bundle")
    conflicting = write_source(camp / "case-lod", [preflight], b"different synthetic native bytes")
    result = aggregate_manifests([first, second], camp / "aggregate.json", artifact_workers=2)
    assert result["execution_status"] == "inconclusive"
    assert result["runs"] == ["pilot/receipt.json", pending]
    assert result["receipt_artifact_roots"] == {"pilot/receipt.json": "pilot"}
    origin = result["aggregate"]
    assert origin["active_source_receipts"] == 2 and origin["unique_active_receipts"] == 1
    duplicate, = origin["extra_preflights"]
    assert duplicate["retained"]["path"] == "pilot/receipt.json"
    assert duplicate["duplicate"]["path"] == "case-ref/receipt.json"
    assert (camp / duplicate["duplicate"]["path"]).is_file()
    assert not (camp / "archives").exists()

    with pytest.raises(report.EvidenceError, match="duplicate receipt conflicts"):
        aggregate_manifests([first, conflicting], camp / "conflicting.json")
    assert not (camp / "conflicting.json").exists()
