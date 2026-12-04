"""C6 calibration of WOFOST 7.2 cultivar parameters against public field data, with a held-out guard enforced in code.

Procedure [D] (YIELD_MODEL_Y_POTATO_MAIZE.md section 4):
  1. phenology on observed dates only: potato TSUMEM (planting -> emergence) then TSUM1 (emergence -> tuber initiation,
     DVS 1); maize TSUM1 (emergence -> anthesis).  TSUM2 is not fitted (no maturity dates in the data; potato harvest dates
     are fixed by management).
  2. at most two growth parameters on final yield: a multiplier on AMAXTB (all DVS nodes) and a multiplier on SPAN.
  Deterministic grid searches (no RNG); plateau minima of the integer-day phenology objectives take the median of the
  minimising grid values.  Fitted values are labelled [C] with the dataset, case ids and split hash.
Guard: FitData serves only ids listed as train in field_split_v1.json and refuses held-out ids; HeldOut.get() requires the
frozen parameter hash and appends every access to the audit log.  Held-out data never enters an objective.

Run: python -I -X utf8 calibrate_field.py --out <report.json>   (logs: out/logs/c6cal_*.log)
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import math
import pathlib
import statistics as st
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import field_runner as fr  # noqa: E402

ROOT = fr.ROOT
SPLIT_PATH = ROOT / "data/params/yield/wofost/field_split_v1.json"
SCRATCH = ROOT / "out/c6cal"
LOGS = ROOT / "out/logs"
AUDIT = LOGS / "c6cal_heldout_access.jsonl"
WORKERS = 24


class HeldOutLeakageError(RuntimeError):
    pass


def canon_hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load_split():
    s = json.loads(SPLIT_PATH.read_text(encoding="utf-8"))
    if canon_hash(s["groups"]) != s["groups_sha256"]:
        # the stored hash uses compact separators and sorted keys exactly as make_split.py
        raise HeldOutLeakageError("field_split_v1.json was modified after it was written (hash mismatch)")
    return s


class Cases:
    """All built cases of a crop; raw access is private so objectives must go through FitData or HeldOut."""

    def __init__(self, crop, split):
        d = json.loads((ROOT / f"data/weather/field/cases_{crop}.json").read_text(encoding="utf-8"))
        self._by_id = {c["id"]: c for c in d["cases"]}
        self.dropped = d.get("dropped_after_split", [])
        self.crop = crop
        self.group_of = {cid: g for g, ids in split["groups"][crop].items() for cid in ids}
        for cid, c in self._by_id.items():
            if self.group_of.get(cid) != c["group"]:
                raise HeldOutLeakageError(f"{cid}: case group differs from the written split")
        self.ids_by_group = {}
        for cid in self._by_id:
            self.ids_by_group.setdefault(self.group_of[cid], []).append(cid)
        self.ids_by_group = {g: sorted(v) for g, v in self.ids_by_group.items()}


class FitData:
    def __init__(self, cases: Cases, train_group="train"):
        self._cases = cases
        self.train_ids = tuple(cases.ids_by_group[train_group])
        self.served = []

    def get(self, cid):
        g = self._cases.group_of.get(cid)
        if g != "train":
            raise HeldOutLeakageError(f"{cid} (group {g}) is held out or not a training id; fitting refused")
        self.served.append(cid)
        return self._cases._by_id[cid]


class HeldOut:
    def __init__(self, cases: Cases, frozen_hash: str, purpose: str):
        self._cases = cases
        self._hash = frozen_hash
        self.purpose = purpose
        self.n_access = 0

    def get(self, cid, fitted_now_hash: str):
        if fitted_now_hash != self._hash:
            raise HeldOutLeakageError("fitted parameters changed after freeze; held-out evaluation refused")
        LOGS.mkdir(parents=True, exist_ok=True)
        with open(AUDIT, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "crop": self._cases.crop,
                                 "id": cid, "group": self._cases.group_of[cid], "fitted_sha256": self._hash,
                                 "purpose": self.purpose}) + "\n")
        self.n_access += 1
        return self._cases._by_id[cid]


# ---- simulation helpers -----------------------------------------------------------------------------------------------
def sim_many(cases, overrides):
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        futs = [ex.submit(fr.run_case, c, overrides, SCRATCH, LOGS) for c in cases]
        return [f.result() for f in futs]


def days(a, b):
    return (dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days


def obs_yield(crop, c):
    return c["obs"]["tuber_dw_kg_ha" if crop == "potato" else "grain_dm_kg_ha"]


PHENO = {"potato": [("emergence", "date_emergence"), ("tuber_init", "date_anthesis")],
         "maize": [("anthesis_date", "date_anthesis")]}


def metrics(rows):
    """rows: list of dicts with obs and sim yield and per-event day differences."""
    out = {"n": len(rows)}
    if not rows:
        return out
    o = [r["obs_kg_ha"] for r in rows]
    s = [r["sim_kg_ha"] for r in rows]
    n = len(o)
    mo = sum(o) / n
    rmse = math.sqrt(sum((a - b) ** 2 for a, b in zip(s, o)) / n)
    out.update({"mean_obs_kg_ha": mo, "mean_sim_kg_ha": sum(s) / n, "bias_kg_ha": sum(s) / n - mo,
                "bias_pct": 100.0 * (sum(s) / n - mo) / mo, "rmse_kg_ha": rmse, "rrmse_pct": 100.0 * rmse / mo,
                "mae_kg_ha": sum(abs(a - b) for a, b in zip(s, o)) / n})
    if n > 2 and len(set(o)) > 1 and len(set(s)) > 1:
        mso = sum(s) / n
        cov = sum((a - mo) * (b - mso) for a, b in zip(o, s))
        out["r"] = cov / math.sqrt(sum((a - mo) ** 2 for a in o) * sum((b - mso) ** 2 for b in s))
    return out


def pheno_metrics(rows, ev):
    d = [r["pheno_days"][ev] for r in rows if r["pheno_days"].get(ev) is not None]
    if not d:
        return {"n": 0}
    return {"n": len(d), "bias_days": sum(d) / len(d), "mae_days": sum(abs(x) for x in d) / len(d),
            "rmse_days": math.sqrt(sum(x * x for x in d) / len(d))}


def evaluate(crop, cases_list, overrides):
    sims = sim_many(cases_list, overrides)
    rows = []
    for c, s in zip(cases_list, sims):
        pd_ = {}
        for obs_key, sim_key in PHENO[crop]:
            o = c["obs"].get(obs_key)
            pd_[obs_key] = days(s[sim_key], o) if (o and s.get(sim_key)) else None
        r = {"id": c["id"], "site": c.get("site"), "mode": c["mode"], "obs_kg_ha": obs_yield(crop, c), "sim_kg_ha": s["twso_kg_ha"],
             "finish": s["finish_type"], "pheno_days": pd_, "sim_dates": {k: s.get(k) for _, k in PHENO[crop]},
             "obs_dates": {k: c["obs"].get(k) for k, _ in PHENO[crop]}}
        if crop == "maize" and c["dataset"] == "Welcker2022":
            r["obs_modern_kg_ha"] = c["obs"].get("grain_dm_modern_kg_ha")
        rows.append(r)
    return rows


def summarise(crop, rows):
    m = {"yield": metrics(rows)}
    for ev, _ in PHENO[crop]:
        m[ev] = pheno_metrics(rows, ev)
    mod = [dict(r, obs_kg_ha=r["obs_modern_kg_ha"]) for r in rows if r.get("obs_modern_kg_ha")]
    if mod:
        m["yield_modern_hybrids"] = metrics(mod)
    return m


# ---- fitting ----------------------------------------------------------------------------------------------------------
def plateau_median(grid, sse):
    best = min(sse)
    arg = [g for g, s in zip(grid, sse) if abs(s - best) <= 1e-9]
    return st.median(arg), best, arg


def fit_pheno(crop, fd, cases, fixed):
    out, log = dict(fixed), {}
    train = [fd.get(i) for i in fd.train_ids]
    steps = {"potato": [("TSUMEM", range(40, 261, 5), "emergence", "date_emergence"),
                        ("TSUM1", range(20, 401, 5), "tuber_init", "date_anthesis")],
             "maize": [("TSUM1", range(500, 1101, 10), "anthesis_date", "date_anthesis")]}[crop]
    for key, grid, obs_key, sim_key in steps:
        sub = [c for c in train if c["obs"].get(obs_key)]
        sse = []
        for v in grid:
            sims = sim_many(sub, {**out, key: float(v)})
            sse.append(sum(days(s[sim_key], c["obs"][obs_key]) ** 2 for c, s in zip(sub, sims) if s.get(sim_key)))
        val, best, arg = plateau_median(list(grid), sse)
        out[key] = float(val)
        base = fr.base_value(crop, key)
        log[key] = {"fitted": float(val), "default": base, "n_cases": len(sub), "sse_days2_best": best,
                    "minimising_grid_values": [arg[0], arg[-1]], "sse_days2_default": sse[min(range(len(grid)), key=lambda i: abs(list(grid)[i] - base))]}
    return out, log


def amax_scaled(crop, s):
    tb = list(fr.base_value(crop, "AMAXTB"))
    return [v if i % 2 == 0 else v * s for i, v in enumerate(tb)]


def fit_growth(crop, fd, pheno):
    train = [fd.get(i) for i in fd.train_ids]
    span0 = fr.base_value(crop, "SPAN")
    sgrid = [round(0.70 + 0.05 * i, 2) for i in range(0, 13)]       # AMAXTB multiplier 0.70 .. 1.30 (+-30 %, [D] cultivar spread)
    mgrid = [round(0.7 + 0.1 * i, 2) for i in range(0, 7)]          # SPAN multiplier 0.7 .. 1.3
    best = None
    surface = []
    for sm in mgrid:
        for sa in sgrid:
            ov = {**pheno, "AMAXTB": amax_scaled(crop, sa), "SPAN": span0 * sm}
            sims = sim_many(train, ov)
            sse = sum((s["twso_kg_ha"] - obs_yield(crop, c)) ** 2 for c, s in zip(train, sims))
            surface.append((sa, sm, sse))
            # prefer the smaller departure from the default on exact ties
            key = (sse, abs(sa - 1.0) + abs(sm - 1.0))
            if best is None or key < best[0]:
                best = (key, sa, sm, sse)
    _, sa, sm, sse = best
    sse_def = next(s for a, m, s in surface if a == 1.0 and m == 1.0)
    rmse_best = math.sqrt(sse / len(train))
    near = sorted(surface, key=lambda t: t[2])[:5]
    return ({"AMAXTB_scale": sa, "SPAN_scale": sm},
            {"best": {"AMAXTB_scale": sa, "SPAN_scale": sm, "rmse_kg_ha": rmse_best},
             "default": {"rmse_kg_ha": math.sqrt(sse_def / len(train))},
             "five_lowest_sse": [{"AMAXTB_scale": a, "SPAN_scale": m, "rmse_kg_ha": math.sqrt(s / len(train))} for a, m, s in near],
             "grid": {"AMAXTB_scale": [sgrid[0], sgrid[-1]], "SPAN_scale": [mgrid[0], mgrid[-1]]},
             "at_grid_edge": sa in (sgrid[0], sgrid[-1]) or sm in (mgrid[0], mgrid[-1])})


def overrides_from(crop, pheno, growth):
    ov = dict(pheno)
    if growth:
        ov["AMAXTB"] = amax_scaled(crop, growth["AMAXTB_scale"])
        ov["SPAN"] = fr.base_value(crop, "SPAN") * growth["SPAN_scale"]
    return ov


HELD = {"potato": ["heldout_central_eu", "heldout_cultivar"],
        "maize": ["heldout_hu", "heldout_rainfed", "heldout_welcker"]}
DATASET = {"potato": ("Raymundo et al. 2018 global potato set", "https://doi.org/10.7910/DVN/4KJ5ME", "CC0 1.0"),
           "maize": ("DROPS maize network", "https://doi.org/10.15454/IASSTN", "CC BY-SA 4.0")}


def calibrate(crop, split):
    cases = Cases(crop, split)
    fd = FitData(cases)
    pheno, plog = fit_pheno(crop, fd, cases, {})
    growth, glog = fit_growth(crop, fd, pheno)
    fitted = {"pheno": pheno, "growth": growth}
    h = canon_hash(fitted)
    ov_cal = overrides_from(crop, pheno, growth)
    ov_pheno = overrides_from(crop, pheno, None)
    ov_def = {}
    # training metrics (training data: served through the guard)
    train = [fd.get(i) for i in fd.train_ids]
    res = {"fitted": fitted, "fitted_sha256": h, "train_ids": list(fd.train_ids), "n_fit_requests": len(fd.served),
           "pheno_fit": plog, "growth_fit": glog, "overrides_calibrated": ov_cal, "groups": {}}
    VARIANTS = {"default": ov_def, "pheno_only": ov_pheno, "calibrated": ov_cal}
    res["variants"] = {"default": "WOFOST 7.2 [M-sw] parameter set unchanged",
                       "pheno_only": "phenology parameters [C] only (TSUMEM/TSUM1)",
                       "calibrated": "phenology + AMAXTB and SPAN multipliers [C]"}
    res["overrides_pheno_only"] = ov_pheno
    res["groups"]["train"] = {k: evaluate(crop, train, v) for k, v in VARIANTS.items()}
    ho = HeldOut(cases, h, f"C6 held-out scoring, {crop}")
    for g in HELD[crop]:
        ids = cases.ids_by_group.get(g, [])
        hc = [ho.get(i, canon_hash(fitted)) for i in ids]
        res["groups"][g] = {k: evaluate(crop, hc, v) for k, v in VARIANTS.items()}
    for g, v in res["groups"].items():
        for k in list(VARIANTS):
            v[k + "_summary"] = summarise(crop, v[k])
    res["heldout_accesses"] = ho.n_access
    res["dropped_after_split"] = cases.dropped
    res["unscored_groups"] = {g: len(v) for g, v in split["groups"][crop].items() if g not in ["train"] + HELD[crop]}
    return res


# ---- calibrated parameter YAML -------------------------------------------------------------------------------------------
def write_param_yaml(crop, res, split_sha, variant="calibrated"):
    base = fr.PARAMS[crop].read_text(encoding="utf-8").splitlines()
    ds, doi, lic = DATASET[crop]
    ov = res["overrides_calibrated"] if variant == "calibrated" else res["overrides_pheno_only"]
    out = []
    changed = []
    for ln in base:
        key = ln.split(":")[0].strip() if ln.startswith("  ") and ":" in ln else None
        if key in ov:
            old = fr.base_value(crop, key)
            new = ov[key]
            unit = fr.base_params(crop)[key]["unit"]
            nv = "[" + ", ".join(repr(float(x)) for x in new) + "]" if isinstance(new, list) else repr(float(new))
            src = (f"C6 calibration on the train group of {ds} ({doi}, {lic}); {len(res['train_ids'])} cases; split sha256 "
                   f"{split_sha[:16]}; deterministic grid search; default {old} was [M-sw]")
            out.append(f'  {key}: {{v: {nv}, unit: "{unit}", conf: C, src: "{src}"}}')
            changed.append(key)
        else:
            out.append(ln)
    head = [f"# C6 CALIBRATED parameter set derived from {fr.PARAMS[crop].name}: keys {', '.join(changed)} are [C], all others unchanged [M-sw].",
            f"# Fitted on {ds} train group only (see examples/yield/wofost/calibration/report.json). Not a general cultivar set."]
    suffix = "c6cal" if variant == "calibrated" else "c6cal_pheno"
    ident = fr.PARAMS[crop].stem.replace("wofost72_", "") + "_" + suffix
    text = "\n".join(head + out) + "\n"
    text = text.replace(f"id: {fr.PARAMS[crop].stem.replace('wofost72_', '')}", f"id: {ident}")
    dst = ROOT / f"data/params/yield/{crop}/calibrated/{fr.PARAMS[crop].stem}_{suffix}.yaml"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text, encoding="utf-8")
    return str(dst.relative_to(ROOT)).replace("\\", "/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--crops", default="potato,maize")
    a = ap.parse_args()
    split = load_split()
    LOGS.mkdir(parents=True, exist_ok=True)
    report = {"format": "cropsim-wofost-calibration-1", "split_sha256": split["groups_sha256"],
              "engine": "WOFOST 7.2 (cropsim_wofost), no CO2 tables", "crops": {}}
    for crop in a.crops.split(","):
        res = calibrate(crop, split)
        res["calibrated_param_file"] = write_param_yaml(crop, res, split["groups_sha256"])
        res["pheno_only_param_file"] = write_param_yaml(crop, res, split["groups_sha256"], "pheno_only")
        report["crops"][crop] = res
        print(crop, json.dumps(res["fitted"]), "heldout accesses", res["heldout_accesses"], flush=True)
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
