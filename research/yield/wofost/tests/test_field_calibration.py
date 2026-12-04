"""Tests for the C6 field-weather format, the split guard, determinism and the 24-case golden hashes.
Run: python -I -X utf8 -m pytest research/yield/wofost/tests -q
"""
import json
import pathlib
import subprocess
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import calibrate_field as cf  # noqa: E402
import field_runner as fr  # noqa: E402
import field_weather as fw  # noqa: E402

ROOT = fr.ROOT
SPLIT = json.loads((ROOT / "data/params/yield/wofost/field_split_v1.json").read_text(encoding="utf-8"))


def good_rows(n=5):
    return [{"date": f"2012-05-{d:02d}", "tmin_degC": 8.0, "tmax_degC": 20.0, "irrad_MJ_m2_d": 18.0, "vap_hPa": 12.0,
             "wind2m_m_s": 2.0, "rain_mm": 0.0} for d in range(1, n + 1)]


def test_roundtrip_and_header(tmp_path):
    fc = fw.Forcing({"site": "t", "lat": 47.5, "lon": 19.0, "elev": 100}, good_rows())
    p = tmp_path / "a.csv"
    sha = fw.write(p, fc)
    back = fw.load(p)
    assert len(sha) == 64 and back.lat == 47.5 and len(back.rows) == 5
    assert back.rows[0]["tmax_degC"] == 20.0


@pytest.mark.parametrize("mutate,msg", [
    (lambda r: r.pop(2), "consecutive"),
    (lambda r: r[1].update(tmax_degC=1.0), "tmax below tmin"),
    (lambda r: r[1].update(irrad_MJ_m2_d=80.0), "radiation above 45"),
    (lambda r: r[1].update(rain_mm=-1.0), "negative"),
    (lambda r: r[1].update(vap_hPa=float("nan")), "NaN"),
    (lambda r: r[1].update(tmax_degC=99.0), "temperature outside"),
])
def test_validator_rejects(mutate, msg):
    rows = good_rows()
    mutate(rows)
    with pytest.raises(fw.ForcingError, match=msg):
        fw.validate(rows)


def test_parse_negatives():
    ok = fw.Forcing({"site": "t", "lat": 47.5}, good_rows()).to_csv()
    with pytest.raises(fw.ForcingError, match="missing column"):
        fw.parse_csv(ok.replace("wind2m_m_s", "wind_kmh"))
    with pytest.raises(fw.ForcingError, match="lat"):
        fw.parse_csv(ok.replace("# lat: 47.5\n", ""))


def test_unit_conversions():
    assert abs(fw.vap_from_dewpoint(10.0) - 12.28) < 0.02           # hPa
    assert abs(fw.wind_to_2m(10.0) - 7.48) < 0.01                    # FAO-56 factor 0.748
    assert abs(fw.vap_from_rh(10, 20, rh_mean=50) - 0.5 * (fw.svp_hpa(10) + fw.svp_hpa(20)) / 2 * 2 / 2 * 1.0) < 5
    gaps = good_rows(6)
    gaps[2]["tmax_degC"] = None
    notes = fw.fill_gaps(gaps)
    assert gaps[2]["tmax_degC"] == 20.0 and notes
    long = good_rows(8)
    for i in range(2, 7):
        long[i]["irrad_MJ_m2_d"] = None
    with pytest.raises(fw.ForcingError, match="gap of 5"):
        fw.fill_gaps(long)


def test_all_built_forcings_load_in_python_and_cpp():
    exe = fr.find_exe()
    n = 0
    for crop in ("potato", "maize"):
        cases = json.loads((ROOT / f"data/weather/field/cases_{crop}.json").read_text(encoding="utf-8"))["cases"]
        for c in cases:
            fw.load(ROOT / c["forcing"])
            n += 1
    assert n >= 100
    c = json.loads((ROOT / "data/weather/field/cases_potato.json").read_text(encoding="utf-8"))["cases"][0]
    s = fr.run_case(c, None, ROOT / "out/c6cal/tests")
    assert s["days"] > 50 and exe.exists()


def test_split_is_intact_and_disjoint():
    assert cf.canon_hash(SPLIT["groups"]) == SPLIT["groups_sha256"]
    assert SPLIT["written_before_fitting"] is True
    for crop, gs in SPLIT["groups"].items():
        seen = {}
        for g, ids in gs.items():
            for i in ids:
                assert i not in seen, f"{i} in {seen[i]} and {g}"
                seen[i] = g
    hu = ("Deb", "Mar", "Mur")
    for i in SPLIT["groups"]["maize"]["train"]:
        assert not any(i.startswith("mz_drops_" + h) for h in hu), "Hungarian experiment in training"
        assert i.endswith("W"), "rainfed experiment in training"
    assert all(i.startswith("mz_drops_") for i in SPLIT["groups"]["maize"]["train"])
    for g in ("heldout_hu", "heldout_welcker"):
        assert not set(SPLIT["groups"]["maize"][g]) & set(SPLIT["groups"]["maize"]["train"])
    assert all("bintje" in i for i in SPLIT["groups"]["potato"]["train"])
    assert not any(k in i for i in SPLIT["groups"]["potato"]["train"] for k in ("CHBE", "CHIT", "SCDU", "_eco2"))


def test_fit_guard_refuses_heldout_and_changed_params():
    cases = cf.Cases("maize", SPLIT)
    fd = cf.FitData(cases)
    with pytest.raises(cf.HeldOutLeakageError):
        fd.get("mz_drops_Deb12W")
    with pytest.raises(cf.HeldOutLeakageError):
        fd.get("mz_welcker_i1")
    assert fd.get(fd.train_ids[0])["group"] == "train"
    ho = cf.HeldOut(cases, "abc", "test")
    with pytest.raises(cf.HeldOutLeakageError):
        ho.get("mz_drops_Deb12W", "different")


def test_every_case_matches_split_group():
    for crop in ("potato", "maize"):
        cases = cf.Cases(crop, SPLIT)  # raises on any mismatch
        assert sum(len(v) for v in cases.ids_by_group.values()) > 40


def test_calibrated_parameter_files_load_with_provenance():
    for crop, name in (("potato", "wofost72_potato_701"), ("maize", "wofost72_grain_maize_203")):
        for suf in ("_c6cal", "_c6cal_pheno"):
            p = ROOT / f"data/params/yield/{crop}/calibrated/{name}{suf}.yaml"
            text = p.read_text(encoding="utf-8")
            assert "conf: C" in text and "conf: M-sw" in text
            case = json.loads((ROOT / f"data/weather/field/cases_{crop}.json").read_text(encoding="utf-8"))["cases"][0]
            spec = fr.make_spec(case, None)
            spec["yield"]["params"] = str(p)
            out = fr.run_spec(spec, ROOT / "out/c6cal/tests", f"load_{crop}{suf}")
            assert out["summary"]["twso_kg_ha"] > 0


def test_determinism_two_runs_equal():
    case = json.loads((ROOT / "data/weather/field/cases_maize.json").read_text(encoding="utf-8"))["cases"][0]
    a = fr.run_case(case, {"TSUM1": 900.0}, ROOT / "out/c6cal/tests")
    b = fr.run_case(case, {"TSUM1": 900.0}, ROOT / "out/c6cal/tests")
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def fnv1a(b: bytes) -> str:
    h = 1469598103934665603
    for c in b:
        h = ((h ^ c) * 1099511628211) % (1 << 64)
    return f"{h:016x}"


def test_pcse_golden_hashes_unchanged(tmp_path):
    golden = json.loads((ROOT / "data/params/yield/wofost/golden/csv_hashes.json").read_text(encoding="utf-8"))
    exe = fr.find_exe()
    for spec, want in golden.items():
        out = tmp_path / f"{spec}.json"
        p = subprocess.run([str(exe), "run", str(ROOT / f"examples/yield/wofost/{spec}.json"), "--out", str(out)],
                           capture_output=True, text=True, creationflags=fr.CREATE_NO_WINDOW)
        assert p.returncode == 0, p.stderr
        assert fnv1a(out.with_suffix(".csv").read_bytes()) == want, spec


def test_hungary_results_complete_and_water_balance_closed():
    import csv
    rows = list(csv.DictReader(open(ROOT / "examples/yield/wofost/hungary/results.csv", encoding="utf-8")))
    assert len(rows) == 2 * 2 * 2 * 2 * 40
    assert max(abs(float(r["wbal_profile_cm"])) for r in rows) < 1e-9
    assert {r["finish"] for r in rows} == {"maturity"}
    pp = {(r["site"], r["crop"], r["paramset"], r["year"]): float(r["twso_kg_ha"]) for r in rows if r["mode"] == "pp"}
    for r in rows:
        if r["mode"] == "wlp_fd":
            # WLP can exceed PP by a fraction of a percent in unstressed years (PCSE case 10: 9750 vs 9714 kg/ha)
            assert float(r["twso_kg_ha"]) <= 1.02 * pp[(r["site"], r["crop"], r["paramset"], r["year"])]


def test_train_heldout_site_year_overlap_is_detected_and_disclosed():
    """Overlap check on the stored case ids (no simulation): Welcker l1/l2 repeat DROPS Gai13/Ner13; 12 potato Tylstrup cases."""
    import heldout_overlap as ho
    assert ho.site_year_key("potato", "pot_DITY8101_DITY_19810430_kaptah_rf") == ("DITY", 1981)
    assert ho.site_year_key("maize", "mz_drops_Gai13W") == ho.site_year_key("maize", "mz_welcker_l1") == "Gai13"
    rep = json.loads((ROOT / "examples/yield/wofost/calibration/report.json").read_text(encoding="utf-8"))
    mz = ho.overlap_check("maize", rep["crops"]["maize"]["groups"])
    assert mz["heldout_welcker"]["hard"] == ["mz_welcker_l1", "mz_welcker_l2"]
    assert mz["heldout_hu"] == {"hard": [], "soft": []}
    pt = ho.overlap_check("potato", rep["crops"]["potato"]["groups"])
    assert len(pt["heldout_cultivar"]["hard"]) == 12 and not pt["heldout_central_eu"]["hard"]
    # stratified numbers are reproduced from stored rows
    s = ho.stratified("maize", rep["crops"]["maize"]["groups"])
    w = s["heldout_welcker"]["both"]["default"]
    assert (w["all"]["n"], w["no_overlap"]["n"]) == (22, 20)
    assert round(w["no_overlap"]["bias_pct"], 1) == 1.2 and round(w["no_overlap"]["rrmse_pct"], 1) == 46.7
    hu = s["heldout_hu"]["pp"]["calibrated"]["all"]
    assert round(hu["bias_pct"], 1) == 1.8 and round(hu["rrmse_pct"], 1) == 19.7
    # synthetic case: a held-out id sharing a site-year and mode with a train id must be flagged
    g = {"train": {"default": [{"id": "mz_drops_Aaa11W", "mode": "pp"}]},
         "ho": {"default": [{"id": "mz_drops_Aaa11W", "mode": "pp"}, {"id": "mz_drops_Aaa11R", "mode": "wlp_fd"}, {"id": "mz_drops_Bbb11W", "mode": "pp"}]}}
    assert ho.overlap_check("maize", g)["ho"] == {"hard": ["mz_drops_Aaa11W"], "soft": ["mz_drops_Aaa11R"]}


def test_hungarian_soil_wav_is_labelled_estimate():
    for f in (ROOT / "data/params/yield/wofost/soils/hungary").glob("*.yaml"):
        wav = [ln for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("WAV:")][0]
        assert "conf: E" in wav, f
