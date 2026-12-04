"""Site soil derivation for the C6 WOFOST scenarios and rainfed trial sites (rule SITE_SOIL_RULE_v1, fixed 2026-12-04).

Pure functions only; no yield, no case observation and no simulation result is read or needed here.  The fixed rule
is documented in data/params/yield/wofost/soils/SITE_SOIL_RULE_v1.json and .md.

Inputs : SoilGrids 2.0 layer means (clay, sand, silt %, bulk density kg dm-3, SOC g kg-1, coarse fragments vol %)
         for the standard layers 0-5, 5-15, 15-30, 30-60, 60-100 cm.
Output : single-layer WOFOST 7.2 classic soil parameters.  Per layer: HYPRES texture class from the Table 3 class
         rules [M: shared-093 p. 7], van Genuchten class parameters from Table 4 [M: shared-093 p. 9], theta_s,
         theta(pF 2.0) and theta(pF 4.2) from the class curve [E conventions], reduced by the coarse-fragment volume [E];
         the root zone (0 .. RDMSOL cm) value is the thickness-weighted mean.  Ks unit cm d-1 assumed [D] (L?).
"""
from __future__ import annotations

import statistics as st

LAYERS = [(0, 5), (5, 15), (15, 30), (30, 60), (60, 100)]
TOPSOIL_BASE_CM = 30          # [E] HYPRES topsoil/subsoil split: layers above 30 cm use topsoil rows (Table 4 does not print the depth)
ORGANIC_SOC_G_KG = 120.0      # [E] organic class when SOC >= 120 g/kg (12 %, FAO organic soil material threshold)
FC_H_CM = 100.0               # pF 2.0 [E WOFOST convention]
WP_H_CM = 15849.0             # pF 4.2 [E WOFOST convention]

# HYPRES class means, Wosten et al. 1999 Table 4 [M: shared-093 physical p. 9]:
# (theta_r, theta_s, alpha cm-1, n, Ks).  Ks unit not printed: cm d-1 assumed [D], map flag L?.
HYPRES = {
    ("coarse", "top"): (0.025, 0.403, 0.0383, 1.3774, 60.000), ("coarse", "sub"): (0.025, 0.366, 0.0430, 1.5206, 70.000),
    ("medium", "top"): (0.010, 0.439, 0.0314, 1.1804, 12.061), ("medium", "sub"): (0.010, 0.392, 0.0249, 1.1689, 10.755),
    ("medium_fine", "top"): (0.010, 0.430, 0.0083, 1.2539, 2.272), ("medium_fine", "sub"): (0.010, 0.412, 0.0082, 1.2179, 4.000),
    ("fine", "top"): (0.010, 0.520, 0.0367, 1.1012, 24.800), ("fine", "sub"): (0.010, 0.481, 0.0198, 1.0861, 8.500),
    ("very_fine", "top"): (0.010, 0.614, 0.0265, 1.1033, 15.000), ("very_fine", "sub"): (0.010, 0.538, 0.0168, 1.0730, 8.235),
    ("organic", "top"): (0.010, 0.766, 0.0130, 1.2039, 8.000), ("organic", "sub"): (0.010, 0.766, 0.0130, 1.2039, 8.000)}
CLASSES = ["coarse", "medium", "medium_fine", "fine", "very_fine"]


def vg(theta_r, theta_s, alpha, n, h_cm):
    return theta_r + (theta_s - theta_r) / (1.0 + (alpha * h_cm) ** n) ** (1.0 - 1.0 / n)


def texture_class(clay_pct: float, sand_pct: float) -> str:
    """HYPRES Table 3 classes [M: shared-093 p. 7]; the same rules are applied to topsoil and subsoil layers [E] (the paper
    prints the subsoil definitions only as horizon counts).  Boundary values (clay exactly 18/35/60, sand exactly 15/65) are
    assigned to the finer class / the class with the lower sand limit, in the order tested below."""
    if clay_pct > 60.0:
        return "very_fine"
    if clay_pct >= 35.0:
        return "fine"
    if sand_pct < 15.0:
        return "medium_fine"
    if clay_pct < 18.0 and sand_pct > 65.0:
        return "coarse"
    return "medium"


def layer_class(layer: dict) -> str:
    if layer["soc_g_kg"] >= ORGANIC_SOC_G_KG:
        return "organic"
    return texture_class(layer["clay_pct"], layer["sand_pct"])


def class_theta(cls: str, horizon: str):
    tr, ts, a, n, ks = HYPRES[(cls, horizon)]
    return ts, vg(tr, ts, a, n, FC_H_CM), vg(tr, ts, a, n, WP_H_CM), ks


def derive(layers: dict, rdmsol_cm: float) -> dict:
    """layers: {"0-5": {clay_pct, sand_pct, silt_pct, bdod_kg_dm3, soc_g_kg, cfvo_pct}, ...}; returns soil parameters + per-layer table."""
    rows, wsum = [], 0.0
    acc = {"SM0": 0.0, "SMFCF": 0.0, "SMW": 0.0}
    inv_top, w_top, inv_sub, w_sub = 0.0, 0.0, 0.0, 0.0
    for top, bot in LAYERS:
        th = max(0.0, min(bot, rdmsol_cm) - top)
        if th <= 0:
            continue
        lay = layers[f"{top}-{bot}"]
        hz = "top" if bot <= TOPSOIL_BASE_CM else "sub"
        cls = layer_class(lay)
        ts, fc, wp, ks = class_theta(cls, hz)
        keep = 1.0 - lay["cfvo_pct"] / 100.0   # coarse fragments hold no water [E]
        ts, fc, wp = ts * keep, fc * keep, wp * keep
        acc["SM0"] += ts * th
        acc["SMFCF"] += fc * th
        acc["SMW"] += wp * th
        wsum += th
        if hz == "top":
            inv_top += th / ks
            w_top += th
        else:
            inv_sub += th / ks
            w_sub += th
        rows.append({"layer_cm": f"{top}-{bot}", "used_thickness_cm": th, "horizon": hz, "hypres_class": cls,
                     "clay_pct": lay["clay_pct"], "sand_pct": lay["sand_pct"], "silt_pct": lay["silt_pct"],
                     "soc_g_kg": lay["soc_g_kg"], "cfvo_pct": lay["cfvo_pct"], "bdod_kg_dm3": lay.get("bdod_kg_dm3"),
                     "theta_s": ts, "theta_fc": fc, "theta_wp": wp, "Ks_cm_d": ks})
    out = {k: v / wsum for k, v in acc.items()}
    k0 = w_top / inv_top
    ksub = (w_sub / inv_sub) if w_sub else k0
    out.update({"K0": k0, "SOPE": k0, "KSUB": ksub, "RDMSOL": float(rdmsol_cm),
                "WAV": (out["SMFCF"] - out["SMW"]) * rdmsol_cm, "layers": rows})
    return out


def parse_soilgrids(body: dict) -> dict:
    """SoilGrids 2.0 REST response -> {layer label: {...}} in target units; None where the pixel has no data."""
    names = {"clay": "clay_pct", "sand": "sand_pct", "silt": "silt_pct", "bdod": "bdod_kg_dm3", "soc": "soc_g_kg", "cfvo": "cfvo_pct"}
    out = {}
    for lay in body["properties"]["layers"]:
        key = names.get(lay["name"])
        if not key:
            continue
        f = lay["unit_measure"]["d_factor"]
        for d in lay["depths"]:
            v = d["values"]["mean"]
            out.setdefault(f"{d['range']['top_depth']}-{d['range']['bottom_depth']}", {})[key] = None if v is None else v / f
    return out


def is_valid(profile: dict) -> bool:
    need = ("clay_pct", "sand_pct", "silt_pct", "soc_g_kg", "cfvo_pct")
    return all(profile.get(f"{t}-{b}", {}).get(k) is not None for t, b in LAYERS for k in need)


def median_profile(profiles: list[dict]) -> dict:
    """Per layer and property median across valid neighbour pixels (rule: first ring with at least one valid pixel)."""
    out = {}
    for t, b in LAYERS:
        lab = f"{t}-{b}"
        out[lab] = {}
        for k in ("clay_pct", "sand_pct", "silt_pct", "bdod_kg_dm3", "soc_g_kg", "cfvo_pct"):
            v = [p[lab][k] for p in profiles if p.get(lab, {}).get(k) is not None]
            out[lab][k] = st.median(v) if v else None
    return out
