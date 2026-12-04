"""Train/held-out site-year overlap check and water-regime stratification for the C6 report.

Post-hoc arithmetic on the STORED per-case outputs in report.json (no simulation, no new held-out access).
A site-year key identifies the weather environment of a case:
  potato: (experiment-site code, planting year) parsed from the case id, e.g. pot_DITY8101_DITY_19810430_... -> (DITY, 1981)
  maize DROPS: environment code, e.g. mz_drops_Gai13W -> Gai13
  maize Welcker: panel environment code; l1 and l2 are identified as the DROPS site-years Gai13 and Ner13 [E]
    (same dates, Tmax within 1.2 C, radiation ratio 1.000-1.005, near-identical default yields; C6_CALIBRATION_REVIEW.md s.1).
"hard" overlap = same site-year AND same water regime (same weather, same treatment family).
"soft" overlap = same site-year, different water regime (same weather, different treatment).
"""
from __future__ import annotations

import math
import re

WELCKER_IDENT = {"l1": "Gai13", "l2": "Ner13"}  # [E]


def site_year_key(crop: str, case_id: str):
    if crop == "potato":
        m = re.match(r"pot_[A-Z0-9]+_([A-Z0-9]+)_(\d{4})\d{4}_", case_id)
        if not m:
            raise ValueError(f"unparsable potato case id {case_id}")
        return (m.group(1), int(m.group(2)))
    m = re.match(r"mz_drops_([A-Za-z]+\d\d)[WR]$", case_id)
    if m:
        return m.group(1)
    m = re.match(r"mz_welcker_(\w+)$", case_id)
    if m:
        return WELCKER_IDENT.get(m.group(1), "welcker_" + m.group(1))
    raise ValueError(f"unparsable maize case id {case_id}")


def overlap_check(crop: str, groups: dict) -> dict:
    """groups: report.json crops[crop]['groups'] (each has 'default' rows with id and mode).
    Returns {group: {"hard": [ids], "soft": [ids]}} for every non-train group."""
    train = {}
    for r in groups["train"]["default"]:
        train.setdefault(site_year_key(crop, r["id"]), set()).add(r["mode"])
    out = {}
    for g, v in groups.items():
        if g == "train":
            continue
        hard, soft = [], []
        for r in v["default"]:
            k = site_year_key(crop, r["id"])
            if k in train:
                (hard if r["mode"] in train[k] else soft).append(r["id"])
        out[g] = {"hard": hard, "soft": soft}
    return out


def _metrics(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    o = [r["obs_kg_ha"] for r in rows]
    s = [r["sim_kg_ha"] for r in rows]
    mo, ms = sum(o) / n, sum(s) / n
    rmse = math.sqrt(sum((a - b) ** 2 for a, b in zip(s, o)) / n)
    return {"n": n, "mean_obs_kg_ha": mo, "mean_sim_kg_ha": ms, "bias_pct": 100 * (ms - mo) / mo, "rrmse_pct": 100 * rmse / mo}


def stratified(crop: str, groups: dict, variants=("default", "pheno_only", "calibrated")) -> dict:
    """{group: {regime: {variant: {"all": m, "no_overlap": m}}}}; regime in pp, wlp_fd, both. no_overlap drops hard-overlap cases."""
    ov = overlap_check(crop, groups)
    res = {}
    for g, v in groups.items():
        if g == "train":
            continue
        drop = set(ov[g]["hard"])
        res[g] = {}
        for regime in ("both", "pp", "wlp_fd"):
            res[g][regime] = {}
            for var in variants:
                rows = [r for r in v[var] if regime == "both" or r["mode"] == regime]
                res[g][regime][var] = {"all": _metrics(rows), "no_overlap": _metrics([r for r in rows if r["id"] not in drop])}
    return res
