"""C4 harness tests: held-out leakage guard, parameter-set provenance, parsers, and a fast smoke calibration.

    python -I -X utf8 research/yield/calibrate/tests/test_calibrate.py

The smoke tests need a built cropsim.exe (preset msvc, Release) and the extracted 4TU dwarf data; they skip otherwise.
"""
from __future__ import annotations

import inspect
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import yaml  # noqa: E402

from calibrate import agc_data as A  # noqa: E402
from calibrate import calibrate_dwarf as C  # noqa: E402
from calibrate import dwarf_data as D  # noqa: E402
from calibrate import paramsets as PS  # noqa: E402
from calibrate import protocol as P  # noqa: E402
from calibrate.common import PARAM_DIR, find_exe, metrics  # noqa: E402


def have_runtime() -> bool:
    try:
        find_exe()
        D.verify_custody()
        return True
    except Exception:
        return False


class LeakageGuard(unittest.TestCase):
    def fd(self):
        return P.FitData("t", ("1", "2"), ("1a", "2a"), loader=lambda i: i)

    def test_holdout_id_refused(self):
        with self.assertRaises(P.HeldOutLeakageError):
            self.fd().get("1a")

    def test_unknown_id_refused(self):
        with self.assertRaises(P.HeldOutLeakageError):
            self.fd().get("9")

    def test_overlap_refused(self):
        with self.assertRaises(P.HeldOutLeakageError):
            P.FitData("t", ("1", "1a"), ("1a",), loader=lambda i: i)

    def test_calibration_ids_served_and_recorded(self):
        fd = self.fd()
        fd.get("1")
        fd.get("2")
        rec = P.freeze("t", "x", {"a": 1.0}, fd)
        self.assertEqual(rec["ids_served_to_fit"], ["1", "2"])
        self.assertFalse(set(rec["ids_served_to_fit"]) & set(rec["holdout_ids"]))

    def test_frozen_hash_enforced(self):
        fd = self.fd()
        rec = P.freeze("t", "x", {"a": 1.0}, fd)
        P.require_frozen(rec, {"a": 1.0})
        with self.assertRaises(P.HeldOutLeakageError):
            P.require_frozen(rec, {"a": 1.0000001})

    def test_dwarf_split_matches_righini_table3(self):
        self.assertEqual(D.CAL_IDS, ("1", "2", "3", "4"))
        self.assertEqual(D.HOLDOUT_IDS, ("1a", "2a", "3a"))
        self.assertFalse(set(D.CAL_IDS) & set(D.HOLDOUT_IDS))

    def test_agc_split(self):
        self.assertEqual(A.CAL, ("Reference",))
        self.assertNotIn("Reference", A.HOLDOUT)
        self.assertNotIn("TheAutomators", A.HOLDOUT + A.CAL)  # comparison-only, never fitted

    def test_fit_code_never_names_holdout_ids(self):
        # the optimiser objective and calibration driver go through FitData; neither may reference the held-out lists
        src = inspect.getsource(C.make_objective) + inspect.getsource(C.calibrate_cultivar)
        self.assertEqual(src.count("HOLDOUT"), 1)  # only the FitData constructor mentions the held-out list
        self.assertNotIn("1a", src)
        self.assertNotIn("evaluate_heldout", src)

    def test_objective_cannot_be_built_for_heldout_folder(self):
        fd = P.FitData("dwarf", D.CAL_IDS, D.HOLDOUT_IDS, loader=lambda i: i)
        with self.assertRaises(P.HeldOutLeakageError):
            C.make_objective(None, fd, "red", Path("x.yaml"), ("1", "1a"), ("rg_fruit",), {})


class Parsers(unittest.TestCase):
    def test_dates(self):
        import datetime as dt

        self.assertEqual(D._parse_date("16-5-2022"), dt.date(2022, 5, 16))
        self.assertEqual(D._parse_date("2022-05-12"), dt.date(2022, 5, 12))
        self.assertEqual(D._parse_date("20-May-2021"), dt.date(2021, 5, 20))
        self.assertEqual(D._parse_date("31-mei-21"), dt.date(2021, 5, 31))
        self.assertEqual(D._parse_date("1-3-22"), dt.date(2022, 3, 1))

    def test_metrics(self):
        m = metrics(np.array([1.0, 2.0, 3.0]), np.array([1.0, 2.0, 4.0]))
        self.assertAlmostEqual(m["rrmse_pct"], 100 * np.sqrt(1 / 3) / 2.0)
        self.assertAlmostEqual(m["re_final_pct"], 100 / 3)

    def test_righini_sets_have_provenance(self):
        for color in ("red", "orange"):
            for n in PS.righini_nodes(color).values():
                self.assertIn(n["conf"], "MEDC?")
                self.assertTrue(n["src"])
                if n["conf"] == "M":
                    self.assertIn("page", n)

    def test_calibrated_set_flags_c_with_dataset_id(self):
        fitted = {"rg_fruit": 0.5, "t_sum_final": 1500.0, "t_base_24": 15.0, "t_opt2_24": 22.0, "t_max_24": 30.0}
        nodes = PS.calibrated_nodes("red", fitted, {"stage1": "1", "stage2": "1-4"})
        cs = {k: v for k, v in nodes.items() if v["conf"] == "C"}
        self.assertEqual(set(cs), set(PS.FITTED))
        for v in cs.values():
            self.assertIn("1ab846cb", v["src"])
            self.assertNotIn("1a,", v["note"])


@unittest.skipUnless(have_runtime(), "needs cropsim.exe and the extracted 4TU dwarf data")
class Smoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rn = C.Runner(workers=4)
        PS_dir = PARAM_DIR
        for color in ("red", "orange"):
            p = PS_dir / f"righini2026_{D.CULTIVAR[color].lower()}.yaml"
            if not p.exists():
                raise unittest.SkipTest("run run_dwarf.py --stage cal once to write the parameter sets")

    def test_righini_set_runs_and_scores(self):
        c = self.rn.case("1", "red")
        sim = self.rn.cum_dm(self.rn.simulate(c, C.set_path("red")))
        m = self.rn.score(c, sim)
        self.assertEqual(len(sim), c["n_days"])
        self.assertTrue(np.isfinite(m["rrmse_pct"]))
        self.assertGreater(m["sim_final"], 0.3)  # plausible chamber yield, kg DM m-2 (obs 0.83)
        self.assertLess(m["sim_final"], 1.5)

    def test_mini_calibration_uses_only_folder_1(self):
        fd = P.FitData("dwarf", D.CAL_IDS, D.HOLDOUT_IDS, loader=lambda i: i)
        obj = C.make_objective(self.rn, fd, "red", C.set_path("red"), ("1",), C.STAGE1, {})
        r = C.de_fit(obj, C.STAGE1, C.SEED, self.rn.pool, maxiter=1, popsize=4)
        self.assertTrue(np.isfinite(r["rrmse_mean_pct"]))
        for k, v in r["x"].items():
            lo, hi = C.BOUNDS[k]
            self.assertTrue(lo <= v <= hi)
        self.assertEqual(set(fd.served), {"1"})
        r2 = C.de_fit(obj, C.STAGE1, C.SEED, self.rn.pool, maxiter=1, popsize=4)  # same seed -> identical result
        self.assertEqual(r["x"], r2["x"])

    def test_calibrated_sets_do_not_depend_on_heldout(self):
        # the frozen record of a finished calibration lists only calibration folders (skipped before the first full run)
        import json

        rec = Path(C.OUT_DIR) / "dwarf_calibration_f12414.json"
        if not rec.exists():
            self.skipTest("no calibration record yet")
        d = json.loads(rec.read_text(encoding="utf-8"))
        self.assertFalse(set(d["ids_served_to_fit"]) & set(D.HOLDOUT_IDS))
        self.assertTrue(set(d["ids_served_to_fit"]) <= set(D.CAL_IDS))
        fitted = yaml.safe_load((PARAM_DIR / "dwarf_f12414_c4.yaml").read_text(encoding="utf-8"))["params"]
        self.assertEqual(P.canonical_hash({k: float(fitted[k]["v"]) for k in PS.FITTED}), d["fitted_sha256"])


class ScenarioLibrary(unittest.TestCase):
    SCEN = Path(__file__).resolve().parents[4] / "examples/yield/scenarios"

    def test_every_forcing_has_provenance_header(self):
        files = list((self.SCEN / "forcing").glob("*.csv"))
        self.assertGreaterEqual(len(files), 5)
        for f in files:
            head = f.read_text(encoding="utf-8").splitlines()[:12]
            joined = "\n".join(h for h in head if h.startswith("#"))
            self.assertIn("source:", joined, f.name)
            self.assertIn("licence:", joined, f.name)

    def test_required_scenarios_present_and_open_field_labelled_out_of_domain(self):
        import json

        names = {p.stem for p in self.SCEN.glob("*.json")}
        for prefix in ("dwarf_chamber_reference", "dutch_agc_reference", "hungary_greenhouse_spring", "hungary_openfield_season"):
            self.assertTrue(any(n.startswith(prefix) for n in names), prefix)
        spec = json.loads((self.SCEN / "hungary_openfield_season_vanthoor_default.json").read_text(encoding="utf-8"))
        self.assertIn("OUT-OF-DOMAIN", spec["scenario_info"]["label"])
        self.assertIn("[E]", spec["scenario_info"]["label"])
        csv = (self.SCEN / "forcing/hungary_openfield_season.csv").read_text(encoding="utf-8")
        self.assertIn("OUT-OF-DOMAIN", csv)

    def test_default_params_file_values_unchanged(self):
        # Y defaults unchanged unless a calibrated set is selected: the base file has none of the extension keys / [C] flags
        base = yaml.safe_load((PARAM_DIR / "vanthoor2011.yaml").read_text(encoding="utf-8"))["params"]
        self.assertFalse({"t_sum_final", "t_base_dev", "h24_from_cardinals"} & set(base))
        self.assertFalse([k for k, v in base.items() if v["conf"] == "C"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
