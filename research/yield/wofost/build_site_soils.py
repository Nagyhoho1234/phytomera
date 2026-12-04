"""Write the single-layer WOFOST soil YAML files for the site profiles fetched by fetch_soilgrids.py (rule SITE_SOIL_RULE_v1).

One file per site and crop (RDMSOL = crop RDMCR [M-sw], so the averaging depth is crop-specific):
  data/params/yield/wofost/soils/sites/<site>_<crop>.yaml     plus a derivation table <site>_<crop>.layers.json
DROPS rainfed sites: maize only.  Scenario sites (Debrecen, Martonvasar): maize and potato.
Run: python -I -X utf8 build_site_soils.py
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import field_runner as fr  # noqa: E402
import site_soil as ss  # noqa: E402

ROOT = fr.ROOT
SOILS = ROOT / "data/params/yield/wofost/soils"
OUT = SOILS / "sites"
REF = "Wosten et al. 1999 Table 4, shared-093 physical p. 9 (doi:10.1016/S0016-7061(98)00132-3); class rules Table 3 p. 7"


def yaml_text(site: str, crop: str, prof: dict, d: dict) -> str:
    cls = "/".join(f"{r['layer_cm']}:{r['hypres_class']}" for r in d["layers"])
    src = (f"SITE_SOIL_RULE_v1: SoilGrids 2.0 ({prof['status']}; CC BY 4.0) -> HYPRES class per layer [M class rules and parameters, {REF}] -> "
           f"thickness-weighted 0-{d['RDMSOL']:.0f} cm mean, pF 2.0/4.2 conventions and coarse-fragment reduction [E]; layers {cls}")
    e = lambda v, u, s, c="E": f'{{v: {v:.4f}, unit: "{u}", conf: {c}, src: "{s}"}}'
    ks = "Ks unit not printed in Table 4: cm d-1 assumed [D], map flag L?"
    return "\n".join([
        f"# Site soil {site} / {crop}: rule SITE_SOIL_RULE_v1 (fixed 2026-12-04); SoilGrids {prof['lat']},{prof['lon']} ({prof['status']}).",
        f"# Layers (0-{d['RDMSOL']:.0f} cm): {cls}.  Initial water WAV = field capacity over RDMSOL [E]; RDMSOL = crop RDMCR [M-sw], soil limitation unknown [E].",
        "format: cropsim-wofost72-params-1", f"id: site_{site}_{crop}", 'crop: ""', "params:",
        f"  SMW:    {e(d['SMW'], 'cm3 cm-3', src)}",
        f"  SMFCF:  {e(d['SMFCF'], 'cm3 cm-3', src)}",
        f"  SM0:    {e(d['SM0'], 'cm3 cm-3', src)}",
        f"  SMLIM:  {e(d['SM0'], 'cm3 cm-3', 'initial moisture limit set equal to SM0 [E]')}",
        '  CRAIRC: {v: 0.06, unit: "cm3 cm-3", conf: E, src: "pcse DummySoilDataProvider default"}',
        f"  SOPE:   {e(d['SOPE'], 'cm d-1', src + '; Ks of the topsoil layers used as maximum percolation rate [E]; ' + ks)}",
        f"  KSUB:   {e(d['KSUB'], 'cm d-1', src + '; harmonic mean Ks of the subsoil layers; ' + ks)}",
        f"  K0:     {e(d['K0'], 'cm d-1', src + '; harmonic mean Ks of the topsoil layers; ' + ks)}",
        f'  RDMSOL: {{v: {d["RDMSOL"]:.1f}, unit: "cm", conf: E, src: "= crop RDMCR (WOFOST crop file, M-sw, shared-090); soil limitation to rooting unknown, not limiting [E]"}}',
        '  IFUNRN: {v: 0.0, unit: "-", conf: D, src: "no intensity-dependent non-infiltrating rain [D]"}',
        '  NOTINF: {v: 0.0, unit: "-", conf: D, src: "all rain infiltrates [D]"}',
        '  SSMAX:  {v: 0.0, unit: "cm", conf: D, src: "no surface storage [D]"}',
        '  SSI:    {v: 0.0, unit: "cm", conf: D, src: "no initial surface storage [D]"}',
        f"  WAV:    {e(d['WAV'], 'cm', 'initial available water = (SMFCF - SMW) x RDMSOL: profile at field capacity at start [E]')}",
        ""])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    n = 0
    for pf in sorted((SOILS / "site_profiles").glob("*.json")):
        prof = json.loads(pf.read_text(encoding="utf-8"))
        if prof["profile"] is None:
            print("unresolved", prof["site"])
            continue
        site = prof["site"]
        crops = ("maize", "potato") if site.endswith("_scenario") else ("maize",)
        for crop in crops:
            d = ss.derive(prof["profile"], float(fr.base_value(crop, "RDMCR")))
            (OUT / f"{site}_{crop}.yaml").write_text(yaml_text(site, crop, prof, d), encoding="utf-8")
            (OUT / f"{site}_{crop}.layers.json").write_text(json.dumps(d, indent=1), encoding="utf-8")
            print(site, crop, {k: round(d[k], 4) for k in ("SM0", "SMFCF", "SMW", "K0", "KSUB", "WAV")}, [r["hypres_class"] for r in d["layers"]])
            n += 1
    print("files", n)


if __name__ == "__main__":
    main()
