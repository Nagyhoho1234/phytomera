"""Plausibility benchmark library for the baseline F/B/S single-plant models (track E).

Specification: docs/science/BASELINE_MODEL_AUDIT.md section 7. Evidence values are [M] mapped values quoted from
literature/maps/<id>.md (map id + one-based physical PDF page). The test windows are [D] plausibility bounds that
were derived from those values and widened because the model is uncalibrated. They are NOT calibration targets
and must never be used to fit parameters. Pheno4D and TomatoWUR are held out and do not appear here.

Pure standard library: the module runs under ``python -I`` and drives the native ``cropsim`` CLI.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
CROPS = ROOT / "data" / "crops"

PROFILES = {"F": "fractal-anchored", "B": "botanical", "S": "reduced-dm"}
GROUND_AREA_M2 = {"tomato": 0.4, "maize": 0.127, "potato": 0.25}  # 2.5 pl/m2 tomato-018 p4; 79000 pl/ha maize-092 p7; 4 pl/m2 potato-031 p4
LEAF_BASE_C = {"tomato": 4.0, "maize": 8.0, "potato": 0.0}
TOMATO_SETS = ["rx958_managed_reference", "calypso", "calypso_long_cycle", "counter", "merlice"]
POTATO_SETS = ["bintje", "tps_reference"]
MAIZE_SETS = ["modern_hybrid"]
VARIANTS = ["F", "B", "S"]


def model_version() -> int:
    """Model profile version under test (1 = frozen legacy behaviour, 2 = plausibility-fixed models)."""
    return int(os.environ.get("CROPSIM_PLAUSIBILITY_MODEL_VERSION", "2"))


def native_exe() -> Path:
    configured = os.environ.get("CROPSIM_NATIVE_EXE")
    if not configured:
        raise RuntimeError("set CROPSIM_NATIVE_EXE to the cropsim CLI under test")
    path = Path(configured)
    if not path.is_file():
        raise RuntimeError(f"native executable missing: {path}")
    return path


# ---------------------------------------------------------------------------------------------------------------
# Running and summarising
# ---------------------------------------------------------------------------------------------------------------

def make_spec(crop: str, paramset: str, variant: str, *, temperature: float = 20.0, par: float = 6.0,
              water: float = 1.0, nitrogen: float = 1.0, version: int | None = None) -> dict[str, Any]:
    return {
        "run_spec_version": 2,
        "template": str(CROPS / crop / f"{crop}.yaml"),
        "paramset": paramset,
        "model_profile": {"id": PROFILES[variant], "version": version or model_version()},
        "seed": 42,
        "environment": {"mode": "chamber", "temperature": temperature, "par_mj_m2_day": par,
                        "ground_area_m2": GROUND_AREA_M2[crop], "water_stress": water,
                        "nitrogen_stress": nitrogen},
    }


@dataclass
class Series:
    """Per-day summary of one native run (everything the benchmarks need, bundle dropped)."""

    crop: str
    paramset: str
    variant: str
    spec: dict[str, Any]
    days: list[int] = field(default_factory=list)
    m: dict[str, list[float]] = field(default_factory=dict)       # metrics by name
    agg: dict[str, list[float]] = field(default_factory=dict)     # organ aggregates by name
    events: list[list[str]] = field(default_factory=list)         # event kinds per day
    leaf_area_max: dict[int, float] = field(default_factory=dict)  # organ id -> max realized area
    fruit_harvested: int = 0
    lifecycle: dict[str, Any] = field(default_factory=dict)
    temperature: float = 20.0

    def first_event_day(self, kind: str) -> int | None:
        for day, kinds in zip(self.days, self.events):
            if kind in kinds:
                return day
        return None

    @property
    def emergence_day(self) -> int:
        return int(self.lifecycle["actual_emergence_day"])

    def at(self, name: str, day: float, source: str = "m") -> float:
        """Linear interpolation of a per-day series at a (fractional) day."""
        if _WITH_RESERVE and source == "m" and name == "dry_biomass_g" and not math.isnan(self.m["total_dry_matter_g"][0]):
            name = "total_dry_matter_g"  # reporting view: standing structural DM plus the free non-structural reserve
        values = getattr(self, source)[name]
        day = min(max(day, self.days[0]), self.days[-1])
        lo = int(math.floor(day))
        hi = min(lo + 1, self.days[-1])
        w = day - lo
        return values[lo] * (1 - w) + values[hi] * w

    def day_at_thermal_time(self, tt: float, base: float) -> float:
        return self.emergence_day + tt / max(1e-9, self.temperature - base)

    def total_dm(self, day: float) -> float:
        """Total dry matter produced above and below ground: standing + harvested + removed."""
        return self.at("dry_biomass_g", day) + self.at("harvest_dry_g", day) + self.at("removed_dry_g", day)


def _summarise(bundle: dict[str, Any], crop: str, paramset: str, variant: str, spec: dict[str, Any]) -> Series:
    s = Series(crop=crop, paramset=paramset, variant=variant, spec=spec,
               temperature=float(spec["environment"]["temperature"]))
    metric_names = ["height_m", "leaf_area_m2", "leaf_count", "dry_biomass_g", "harvest_dry_g", "removed_dry_g",
                    "assimilated_dry_g", "respired_dry_g", "reserve_dry_g", "seed_source_dry_g", "biomass_g",
                    "harvest_g", "seed_pool_dry_g", "seed_supply_ended", "sink_satisfaction",
                    "nonstructural_reserve_dry_g", "total_dry_matter_g"]
    for frame in bundle["frames"]:
        s.days.append(frame["day"])
        metrics = frame["metrics"]
        for name in metric_names:
            s.m.setdefault(name, []).append(float(metrics.get(name, math.nan)))
        leaf_dry = stem_dry = root_dry = fruit_dry = fruit_all_dry = leaf_area = 0.0
        fruit_count = removed = fruit_fresh = main_leaves = 0.0
        stem_len = 0.0
        # main axis = a vertical stem of the main chain (parent 0). Potato N4: a potato seed tuber draws
        # several main stems at different base positions, so the leaves are counted per stem system (divided by the
        # number of distinct main-stem bases; always 1 for the single-stem architectures and for version 1).
        main_stems = [o for o in frame["organs"]
                      if o["type"] == "stem" and o["parent"] == 0
                      and abs(o["end"][0] - o["start"][0]) + abs(o["end"][1] - o["start"][1]) < 1e-9]
        main_axis = {o["id"] for o in main_stems}
        stem_systems = max(1, len({(round(o["start"][0], 6), round(o["start"][1], 6)) for o in main_stems}))
        for o in frame["organs"]:
            t = o["type"]
            live = not o["removed"] and not o["harvested"]
            if o["removed"] and t in ("leaf", "cotyledon"):
                removed += 1
            if t in ("leaf", "cotyledon") and not o["removed"]:
                leaf_dry += o["dry_mass_g"]
                leaf_area += o["leaf_area_m2"]
                if t == "leaf" and o["parent"] in main_axis:
                    main_leaves += 1
                if t == "leaf":
                    s.leaf_area_max[o["id"]] = max(s.leaf_area_max.get(o["id"], 0.0), o["leaf_area_m2"])
            elif t == "stem" and live:
                stem_dry += o["dry_mass_g"]
                a, b = o["start"], o["end"]
                stem_len += math.dist(a, b)
            elif t in ("root", "stolon") and live:
                root_dry += o["dry_mass_g"]
            elif t in ("fruit", "tuber", "kernel"):
                fruit_all_dry += o["dry_mass_g"] if not o["removed"] else 0.0
                if live:
                    fruit_dry += o["dry_mass_g"]
                    fruit_fresh += o["mass_g"]
                    fruit_count += 1
        s.agg.setdefault("leaf_dry", []).append(leaf_dry)
        s.agg.setdefault("stem_dry", []).append(stem_dry)
        s.agg.setdefault("root_dry", []).append(root_dry)
        s.agg.setdefault("fruit_dry", []).append(fruit_dry)
        s.agg.setdefault("live_leaf_area", []).append(leaf_area)
        s.agg.setdefault("removed_leaves", []).append(removed)
        s.agg.setdefault("stem_length", []).append(stem_len)
        s.agg.setdefault("fruit_count", []).append(fruit_count)
        s.agg.setdefault("fruit_fresh", []).append(fruit_fresh)
        s.agg.setdefault("main_axis_leaves", []).append(main_leaves / stem_systems)
        s.events.append([e.get("kind", "") for e in frame["events"]])
    last = bundle["frames"][-1]
    s.lifecycle = last["lifecycle"]
    s.fruit_harvested = sum(1 for o in last["organs"] if o["type"] in ("fruit", "tuber", "kernel") and o["harvested"])
    # Aboveground standing dry mass (excludes roots/stolons/mother tuber is not tracked as organ dry mass)
    return s


_cache: dict[str, Series] = {}
# Reporting view only (never used for pass/fail): when True, "dry_biomass_g" reads the standing DM including the free
# non-structural reserve (metric total_dry_matter_g), the quantity an oven-dry destructive harvest measures.
_WITH_RESERVE = False


def run(crop: str, paramset: str, variant: str, **kwargs: Any) -> Series:
    spec = make_spec(crop, paramset, variant, **kwargs)
    key = json.dumps(spec, sort_keys=True)
    if key in _cache:
        return _cache[key]
    with tempfile.TemporaryDirectory(prefix="plaus_") as tmp:
        spec_path = Path(tmp) / "spec.json"
        out_path = Path(tmp) / "run.json"
        spec_path.write_text(json.dumps(spec), encoding="utf-8")
        result = subprocess.run([str(native_exe()), "run", str(spec_path), "--out", str(out_path)],
                                capture_output=True, text=True, encoding="utf-8", timeout=300,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if result.returncode != 0:
            raise RuntimeError(f"native run failed for {crop}/{paramset}/{variant}: {result.stderr[-1500:]}")
        bundle = json.loads(out_path.read_text(encoding="utf-8"))
    series = _summarise(bundle, crop, paramset, variant, spec)
    _cache[key] = series
    return series


def prefetch(jobs: list[tuple[str, str, str, dict[str, Any]]], workers: int = 4) -> None:
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda j: run(j[0], j[1], j[2], **j[3]), jobs))


# ---------------------------------------------------------------------------------------------------------------
# Check definitions
# ---------------------------------------------------------------------------------------------------------------

@dataclass
class Check:
    id: str
    quantity: str
    source: str
    window: tuple[float, float]
    crop: str
    paramset: str
    variant: str
    func: Callable[[], float | None]
    unit: str = ""
    scope: str = "all"

    @property
    def key(self) -> str:
        return f"{self.id}-{self.paramset}-{self.variant}"

    def evaluate(self) -> dict[str, Any]:
        global _AMENDED
        try:
            value = self.func()
            error = None
        except Exception as exc:  # noqa: BLE001 - a failing run must show up as a failed benchmark, not a crash
            value, error = None, f"{type(exc).__name__}: {exc}"
        ok = value is not None and self.window[0] <= value <= self.window[1]
        category, basis = classify(self.id, self.paramset, self.variant)
        amended_dependent = False
        if self.id.startswith(("T15", "T16")) and ok:
            _AMENDED = False
            try:
                original = self.func()
                amended_dependent = not (original is not None and self.window[0] <= original <= self.window[1])
            except Exception:  # noqa: BLE001
                amended_dependent = True
            finally:
                _AMENDED = True
        global _WITH_RESERVE
        _WITH_RESERVE = True
        try:
            with_reserve = self.func()
        except Exception:  # noqa: BLE001
            with_reserve = None
        finally:
            _WITH_RESERVE = False
        if with_reserve is not None and value is not None and abs(with_reserve - value) <= 1e-12 * max(1.0, abs(value)):
            with_reserve = value
        return {"key": self.key, "id": self.id, "quantity": self.quantity, "source": self.source,
                "crop": self.crop, "paramset": self.paramset, "variant": self.variant, "unit": self.unit,
                "window": list(self.window), "value": value, "pass": bool(ok), "error": error,
                "scope": self.scope, "model_version": model_version(), "category": category, "basis": basis,
                "amended_rule_dependent": amended_dependent, "value_incl_reserve": with_reserve,
                "pass_incl_reserve": with_reserve is not None and self.window[0] <= with_reserve <= self.window[1]}



# Evidence category of every benchmark (track E review, F.5 and F2): ``in_sample`` = a parameter under test was set from the
# same source and quantity as the benchmark evidence (a consistency check, not independent agreement); ``calibrated`` = the check
# depends on a value chosen so that a benchmark passes ([C]); everything else is ``independent``.
IN_SAMPLE = {
    "T1": "tomato-038 p11 (first-leaf lag, klen/tmlen set from the same source)", "T2": "tomato-038 p8/p11 (klen/tmlen, lag)",
    "T3": "tomato-038 p11 (lag)", "T7": "tomato-072 p33 (stem:leaf sink ratio defines the share)",
    "Z2a": "maize-057 p3 (leaf area profile)", "Z2b": "maize-052 p7 (leaf area profile)", "Z2c": "maize-052 p7",
    "Z6a": "maize-009 p4 (seed supply rate)", "P1": "potato-015 p12/potato-004 p5 (internode length)",
    "P2a": "potato-002 p8 (main-stem leaf count)",
    "P2b": "potato-002 p8 (max_leaf_count 38 and sympodial levels 5/6/3 from the same 32-38 leaves per stem system)",
    "P6a": "potato-031 p2 (supply stop)", "P6b": "potato-031 p2 (supply stop)",
}
# Per-variant in-sample tags (a quantity that only one variant takes from the benchmark source).
IN_SAMPLE_VARIANT = {
    ("T10", "B"): "tomato-056 p165 (B/F fruit dry mass = fruit_mass_g 75 g x dry-matter content, the same page as the evidence)",
}
CALIBRATED = {
    "T4a": "anthesis_delay_days [C]", "T4b": "anthesis_delay_days, leaf_rank_first_length_fraction, leaf_rank_full_size_rank [C]",
    "T4c": "anthesis_delay_days, leaf_rank_first_length_fraction, leaf_rank_full_size_rank [C]",
}
# Checks outside T4 that flip from pass to fail when a [C] record is reverted (anthesis_delay_days 12 -> v1 25; rank ramp
# off), probe tests/plausibility/probe_calibration.py on the current model (track E, 2026-12-04). Re-run the probe after
# any model change; the review's list for the earlier model (a3e1ce0) is kept in docs/REBASELINE_2026-12.md.
_DELAY = "anthesis_delay_days [C] (flips when reverted to 25 d)"
_RAMP = "leaf_rank_first_length_fraction / leaf_rank_full_size_rank [C] (flips when the ramp is off)"
CALIBRATED_KEYS = {  # regenerated from the probe output (tests/plausibility/probe_calibration.py, v2.2 fixes, 2026-12-04)
    "T11-merlice-B": _DELAY + "; " + _RAMP,
    "T3@440-merlice-B": _RAMP,
    "T5max-merlice-B": _DELAY,
    "T5max-merlice-F": _DELAY,
    "T5min-calypso-S": _DELAY,
    "T5min-calypso_long_cycle-S": _DELAY,
    "T5min-counter-S": _DELAY,
    "T5min-merlice-S": _DELAY,
    "T5min-rx958_managed_reference-S": _DELAY,
    "T8b-calypso-S": _DELAY,
    "T8b-calypso_long_cycle-S": _DELAY,
    "T8b-rx958_managed_reference-S": _DELAY,
    "T9-rx958_managed_reference-S": _DELAY,
}


def classify(check_id: str, paramset: str = "", variant: str = "") -> tuple[str, str]:
    key = f"{check_id}-{paramset}-{variant}"
    base = check_id.split("@")[0]
    if key in CALIBRATED_KEYS:
        return "calibrated", CALIBRATED_KEYS[key]
    if base in CALIBRATED:
        return "calibrated", CALIBRATED[base]
    if base in IN_SAMPLE:
        return "in_sample", IN_SAMPLE[base]
    if (base, variant) in IN_SAMPLE_VARIANT:
        return "in_sample", IN_SAMPLE_VARIANT[(base, variant)]
    return "independent", ""


def _live_la(s: Series, day: float) -> float:
    return s.at("live_leaf_area", day, "agg")


def _first_harvest_day(s: Series) -> int:
    day = s.first_event_day("harvest")
    return day if day is not None else int(s.lifecycle["first_harvest_day"])


def tomato_checks() -> list[Check]:
    checks: list[Check] = []
    src_mer = "tomato-038 p11 Fig. 6 (raster read, +-15 degCd)"

    def add(id_, qty, src, win, p, v, f, unit="", scope="all"):
        checks.append(Check(id_, qty, src, win, "tomato", p, v, f, unit, scope))

    for p in TOMATO_SETS:
        for v in VARIANTS:
            S = lambda p=p, v=v, **kw: run("tomato", p, v, **kw)  # noqa: E731
            base = LEAF_BASE_C["tomato"]

            def at_tt(name, tt, p=p, v=v, source="m"):
                s = run("tomato", p, v)
                return s.at(name, s.day_at_thermal_time(tt, base), source)

            for tt, win in ((440, (3, 9)), (1035, (12, 24))):
                add(f"T1@{tt}", f"Leaf count at {tt} degCd since emergence (base 4)", f"{src_mer}: 5.4 / 17.4 leaves",
                    win, p, v, lambda tt=tt, at_tt=at_tt: at_tt("leaf_count", tt), "leaves")
            for tt, win in ((440, (5, 30)), (560, (12, 55)), (1035, (70, 160))):
                add(f"T2@{tt}", f"Plant height at {tt} degCd", f"{src_mer}: 13 / 27.5 / 110 cm",
                    win, p, v, lambda tt=tt, at_tt=at_tt: 100 * at_tt("height_m", tt), "cm")
            if v in ("S", "B"):
                for tt, win in ((440, (0.3, 3)), (690, (5, 45)), (1035, (25, 150))):
                    add(f"T3@{tt}", f"Plant dry matter at {tt} degCd", f"{src_mer}: 0.9 / 14.8 / 60.5 g",
                        win, p, v, lambda tt=tt, at_tt=at_tt: at_tt("dry_biomass_g", tt), "g DM", "S,B")

            def anthesis(p=p, v=v):
                s = run("tomato", p, v)
                d = s.first_event_day("anthesis")
                if d is None:
                    raise RuntimeError("no truss reached anthesis")
                return s, d

            add("T4a", "Leaves at first-truss anthesis", "tomato-072 p25 Table 3: 11.1-17.0 leaves",
                (9, 20), p, v, lambda anthesis=anthesis: anthesis()[0].at("leaf_count", anthesis()[1]), "leaves")
            add("T4b", "Leaf area at first-truss anthesis", "tomato-072 p25 Table 3: 446-1842 cm2",
                (0.03, 0.25), p, v, lambda anthesis=anthesis: _live_la(*anthesis()), "m2")
            add("T4c", "Plant dry matter at first-truss anthesis", "tomato-072 p25 Table 3: 1.42-8.21 g",
                (0.7, 16), p, v, lambda anthesis=anthesis: anthesis()[0].at("dry_biomass_g", anthesis()[1]), "g DM")

            def la_extremes(p=p, v=v):
                s = run("tomato", p, v)
                d0, d1 = _first_harvest_day(s), s.days[-1]
                vals = [s.agg["live_leaf_area"][d] for d in range(d0, d1 + 1)]
                return min(vals), max(vals)

            add("T5min", "Minimum leaf area per plant, first harvest to season end (ground 0.4 m2)",
                "tomato-072 p31, p117: LAI ~3 plateau, 1.69-2.41 commercial; tomato-010 p3: 2.7-3.4",
                (0.6, 2.0), p, v, lambda la_extremes=la_extremes: la_extremes()[0], "m2")
            add("T5max", "Maximum leaf area per plant, first harvest to season end (ground 0.4 m2)",
                "tomato-072 p31, p117: LAI max ~5", (0.6, 2.0), p, v,
                lambda la_extremes=la_extremes: la_extremes()[1], "m2")

            if v == "S":
                def stem_per_m(day, p=p):
                    s = run("tomato", p, "S")
                    day = min(day, s.days[-1])
                    return s.at("stem_dry", day, "agg") / max(1e-9, s.at("height_m", day))

                for day in (100, 190):
                    add(f"T6@d{day}", f"Stem dry matter per metre of stem at day {day}", "tomato-072 p165: 9.9-26.4 g/m",
                        (5, 40), p, v, lambda day=day, stem_per_m=stem_per_m: stem_per_m(day), "g/m", "S")

                def leaf_frac(day, p=p):
                    s = run("tomato", p, "S")
                    day = min(day, s.days[-1])
                    leaf, stem = s.at("leaf_dry", day, "agg"), s.at("stem_dry", day, "agg")
                    return leaf / max(1e-9, leaf + stem)

                for day in (100, 150):
                    add(f"T7@d{day}", f"Leaf/(leaf+stem) of vegetative dry matter at day {day}",
                        "tomato-072 p33; tomato-056 p137: 7:3", (0.55, 0.80), p, v,
                        lambda day=day, leaf_frac=leaf_frac: leaf_frac(day), "-", "S")

                def root_share(day, p=p):
                    s = run("tomato", p, "S")
                    return s.at("root_dry", day, "agg") / max(1e-9, s.at("dry_biomass_g", day))

                def root_at_anthesis(p=p, root_share=root_share):
                    s = run("tomato", p, "S")
                    return root_share(s.first_event_day("anthesis") or 60)

                add("T8a", "Root share of standing dry matter at first anthesis",
                    "tomato-072 p115, p134: 13%; tomato-056 p16", (0.05, 0.20), p, v, root_at_anthesis, "-", "S")
                add("T8b", "Root share of standing dry matter after first harvest",
                    "tomato-072 p115, p134: 4%; tomato-056 p16: ~6%", (0.02, 0.10), p, v,
                    lambda p=p, root_share=root_share: root_share(_first_harvest_day(run("tomato", p, "S")) + 14), "-", "S")

                def fruit_share(p=p):
                    s = run("tomato", p, "S")
                    d0, d1 = _first_harvest_day(s), s.days[-1]
                    fruit0 = s.at("fruit_dry", d0, "agg") + s.at("harvest_dry_g", d0)
                    fruit1 = s.at("fruit_dry", d1, "agg") + s.at("harvest_dry_g", d1)
                    return (fruit1 - fruit0) / max(1e-9, s.total_dm(d1) - s.total_dm(d0))

                add("T9", "Fruit share of dry-matter increment, first harvest to season end",
                    "tomato-056 p10: ~70% full-grown crop; tomato-072 p152 nf/(nf+2.96)", (0.50, 0.85), p, v,
                    fruit_share, "-", "S")

            if v in ("S", "B"):
                def fruit_dm(p=p, v=v):
                    s = run("tomato", p, v)
                    if s.fruit_harvested == 0:
                        raise RuntimeError("no fruit harvested")
                    return s.m["harvest_dry_g"][-1] / s.fruit_harvested

                add("T10", "Mean dry matter per harvested fruit", "tomato-056 p165: 2.6-5.4 g; tomato-072 p34: 2.98-4.04 g",
                    (1.5, 8), p, v, fruit_dm, "g DM", "S,B")

                def produced_after_anthesis(p=p, v=v):
                    s = run("tomato", p, v)
                    return s.total_dm(min(s.days[-1], (s.first_event_day("anthesis") or 0) + 98))

                add("T11", "Total dry matter produced 95-101 d after first anthesis",
                    "tomato-072 p27: 197-1025 g/m2 -> 79-410 g/plant at 2.5 pl/m2", (60, 500), p, v,
                    produced_after_anthesis, "g DM", "S,B")

            if v == "S":
                def ratio(name, run_b, day, p=p):
                    a, b = run("tomato", p, "S", **run_b), run("tomato", p, "S")
                    day = min(day, a.days[-1], b.days[-1])
                    if name == "dm":
                        return a.total_dm(day) / max(1e-12, b.total_dm(day))
                    if name == "la":
                        return _live_la(a, day) / max(1e-12, _live_la(b, day))
                    peak = lambda s: max(s.agg["live_leaf_area"])  # noqa: E731
                    return peak(a) / max(1e-12, peak(b))

                tom = "tomato-018 p4 Table 2 (TOMSIM sensitivity)"
                for day in (120, 10000):
                    tag = "d120" if day == 120 else "end"
                    add(f"T12dm@{tag}", f"Total DM ratio PAR 3 / PAR 6 at {tag}", f"{tom}: DM elasticity 0.66-0.89 -> 0.50-0.63",
                        (0.40, 0.75), p, v, lambda day=day, ratio=ratio: ratio("dm", {"par": 3.0}, day), "-", "S")
                add("T12la@d120", "Leaf-area ratio PAR 3 / PAR 6 at day 120", f"{tom}: LAI elasticity 0.51-0.92",
                    (0.35, 0.85), p, v, lambda ratio=ratio: ratio("la", {"par": 3.0}, 120), "-", "S")
                add("T12la@peak", "Peak leaf-area ratio PAR 3 / PAR 6", f"{tom}: LAI elasticity 0.51-0.92",
                    (0.35, 0.85), p, v, lambda ratio=ratio: ratio("lapeak", {"par": 3.0}, 120), "-", "S")
                add("T13dm", "Total DM ratio 24 C / 16 C at day 120", f"{tom}: -0.06 to -0.10 per K around 20 C",
                    (0.4, 1.5), p, v,
                    lambda p=p: run("tomato", p, "S", temperature=24.0).total_dm(120)
                    / max(1e-12, run("tomato", p, "S", temperature=16.0).total_dm(120)), "-", "S")
                add("T13la", "Leaf-area ratio 24 C / 16 C at day 120", f"{tom}: -0.07 to -0.10 per K",
                    (0.3, 1.6), p, v,
                    lambda p=p: _live_la(run("tomato", p, "S", temperature=24.0), 120)
                    / max(1e-12, _live_la(run("tomato", p, "S", temperature=16.0), 120)), "-", "S")
                add("T14", "Total DM ratio water 0.6 / N 0.8 (multiplier 0.6) vs none at day 120",
                    "no mapped single-plant evidence [?]; expected ~ multiplier once growth is linear in light [D]",
                    (0.35, 0.75), p, v,
                    lambda p=p: run("tomato", p, "S", water=0.6, nitrogen=0.8).total_dm(120)
                    / max(1e-12, run("tomato", p, "S").total_dm(120)), "-", "S")
                for tag, kw in (("nominal", {}), ("warm", {"temperature": 24.0}), ("cool", {"temperature": 16.0})):
                    add(f"T15-{tag}", "Weekly assimilation increase > 1% while live (liveness), minimum weekly increase",
                        "structural [D]", (0.01, math.inf), p, v, lambda kw=kw, p=p: liveness(run("tomato", p, "S", **kw)),
                        "-", "S")
                    add(f"T16-{tag}", "Smoothness: worst 10-day live-LA drop/rise violations (0 = none)", "structural [D]",
                        (0, 0), p, v, lambda kw=kw, p=p: smoothness(run("tomato", p, "S", **kw)), "count", "S")
    return checks


# T15/T16 rule set. ORIGINAL = the rules as first committed with the suite (2c05c3d: assimilation and standing-plus-removed
# dry matter must both rise; windows run to the end of the series). AMENDED = the dated [D] amendment of audit section 7
# (2026-12-04, track E): see docs/science/BASELINE_MODEL_AUDIT.md. Checks that pass only under the amended rules are
# reported separately (``amended_rule_dependent``).
_AMENDED = True
GROUND_AREA_M2 = {"tomato": 0.4, "maize": 0.127, "potato": 0.25}


def _season_end_day(s: Series) -> int | None:
    """Amended rule: a single-harvest crop (maize, potato) is finished at physiological maturity or its harvest event."""
    if s.crop == "tomato":
        return None
    days = [d for d in (s.first_event_day("harvest"), s.lifecycle.get("physiological_maturity_day")) if d]
    return int(min(days)) if days else None


def liveness(s: Series) -> float:
    """Minimum weekly relative increase of assimilated dry matter, emergence to cessation (T15)."""
    end = s.days[-1]
    maturity = s.lifecycle.get("physiological_maturity_day")
    if maturity:
        end = min(end, int(maturity))
    leaf_count = s.m["leaf_count"]
    if _AMENDED and _season_end_day(s) is not None:
        end = min(end, _season_end_day(s))
    if s.crop == "tomato":
        top = max((d for d in s.days[1:] if leaf_count[d] > leaf_count[d - 1]), default=None)
        if top is not None and top < s.days[-1] - 1:
            end = min(end, top + 30)
    worst = math.inf
    d = s.emergence_day + 1
    while d + 7 <= end:
        if s.agg["live_leaf_area"][d] > 0:
            # ORIGINAL additionally required the standing-plus-removed dry matter to rise; with the net-LUE profile
            # there is no respiration, so a plant that banks assimilate in its reserve (first-leaf lag) is not frozen
            series_list = [s.m["assimilated_dry_g"]] if _AMENDED else [s.m["assimilated_dry_g"], [s.total_dm(k) for k in (d, d + 7)]]
            for series in series_list:
                a0, a1 = (series[d], series[d + 7]) if len(series) > 2 else (series[0], series[1])
                if a0 > 0:
                    worst = min(worst, (a1 - a0) / a0)
                elif a1 <= 0:
                    worst = min(worst, 0.0)
        d += 7
    return worst


def smoothness(s: Series) -> float:
    """Count 10-day windows with an unexplained >50% live-LA drop or a >3x rise once the canopy is established (T16).

    ORIGINAL: rise rule after day 60 whatever the canopy. AMENDED (A1, crop-consistent, LAI based): the LAI >= 0.5 condition
    at the start of the window REPLACES "after day 60" (a cool or late seedling is still exponential at day 60), and windows
    after the season end event (maturity or harvest) of a single-harvest crop are excused.
    """
    la = s.agg["live_leaf_area"]
    removed = s.agg["removed_leaves"]
    ground = GROUND_AREA_M2[s.crop]
    stop = len(la)
    if _AMENDED and _season_end_day(s) is not None:
        stop = min(stop, _season_end_day(s) + 1)
    bad = 0
    for d in range(10, stop):
        before = la[d - 10]
        if before > 1e-4 and la[d] < 0.5 * before and removed[d] == removed[d - 10]:
            bad += 1
        established = (before / ground >= 0.5) if _AMENDED else (d > 60)
        if established and before > 1e-4 and la[d] > 3 * before:
            bad += 1
    return float(bad)


def maize_checks() -> list[Check]:
    checks: list[Check] = []
    p = "modern_hybrid"
    for v in VARIANTS:
        def add(id_, qty, src, win, f, unit="", scope="all", v=v):
            checks.append(Check(id_, qty, src, win, "maize", p, v, f, unit, scope))

        r = lambda v=v, **kw: run("maize", p, v, **kw)  # noqa: E731
        add("Z1", "Final leaf number", "maize-021 p4, p8: 11.6 below + 5.7 above ear; maize-020 p2", (16, 22),
            lambda r=r: r().m["leaf_count"][-1], "leaves")

        def leaf_areas(r=r):
            s = r()
            return sorted(s.leaf_area_max.items())

        add("Z2a", "Largest realized area of leaves 1-4", "maize-057 p3: 9.8 x rank cm2", (0, 80),
            lambda leaf_areas=leaf_areas: 1e4 * max(a for _, a in leaf_areas()[:4]), "cm2")
        add("Z2b", "Largest single-leaf area", "maize-052 p7: 855 cm2; maize-015 p7: 640-990 cm2", (500, 1100),
            lambda leaf_areas=leaf_areas: 1e4 * max(a for _, a in leaf_areas()), "cm2")
        add("Z2c", "Rank of the largest leaf", "maize-052 p7: rank 13.8, width 4.5", (11, 16),
            lambda leaf_areas=leaf_areas: 1 + max(range(len(leaf_areas())), key=lambda i: leaf_areas()[i][1]), "rank")
        add("Z3", "Peak plant leaf area (ground 0.127 m2)", "maize-041 p7: LAI 4.5; maize-032 p22; maize-092 p7",
            (0.4, 1.0), lambda r=r: max(r().agg["live_leaf_area"]), "m2")
        add("Z4", "Maximum plant height", "maize-020 p5: 104-150 cm parents, 70-246 cm F2:3", (1.2, 3.2),
            lambda r=r: max(r().m["height_m"]), "m")

        def agb(r=r):
            s = r()
            end = int(s.lifecycle.get("physiological_maturity_day") or s.days[-1])
            end = min(end, s.days[-1])
            above = s.total_dm(end) - s.at("root_dry", end, "agg")
            return above, s.at("harvest_dry_g", end) + s.at("fruit_dry", end, "agg")

        add("Z5a", "Aboveground dry matter at maturity", "maize-092 p7: 305-325 g/plant (Hybrid-Maize simulation)",
            (150, 450), lambda agb=agb: agb()[0], "g DM")
        add("Z5b", "Grain harvest index at maturity", "maize-092 p7: 0.48-0.52; maize-032 p15: 0.49-0.54", (0.35, 0.60),
            lambda agb=agb: agb()[1] / max(1e-9, agb()[0]), "-")
        if v == "S":
            def pool(s, day):
                values = s.m["seed_pool_dry_g"]
                if not math.isnan(values[0]):
                    return s.at("seed_pool_dry_g", day)
                return s.at("reserve_dry_g", day)  # legacy profile: the whole reserve is one pool

            add("Z6a", "Seed reserve fraction left 7 d after emergence", "maize-009 p4: seed DM 0.29 g, supply 0.15 d-1",
                (0.10, 1.0), lambda r=r: pool(r(), r().emergence_day + 7) / max(1e-9, r().m["seed_source_dry_g"][0]),
                "-", "S")

            def leaf_share_v4(r=r):
                s = r()
                day = next(d for d in s.days if s.m["leaf_count"][d] >= 4)
                return s.at("leaf_dry", day, "agg") / max(1e-9, s.at("dry_biomass_g", day))

            add("Z6b", "Leaf share of standing dry matter at V4", "maize-009 p4 [D interpretation: leaves, not the first internode, receive seed carbon]",
                (0.40, 1.0), leaf_share_v4, "-", "S")
            add("T15-maize", "Weekly assimilation increase > 1% while live", "structural [D]", (0.01, math.inf),
                lambda r=r: liveness(r()), "-", "S")
            add("T16-maize", "Smoothness violations", "structural [D]", (0, 0), lambda r=r: smoothness(r()), "count", "S")
    return checks


def potato_checks() -> list[Check]:
    checks: list[Check] = []
    for p in POTATO_SETS:
        for v in VARIANTS:
            def add(id_, qty, src, win, f, unit="", scope="all", p=p, v=v):
                checks.append(Check(id_, qty, src, win, "potato", p, v, f, unit, scope))

            r = lambda p=p, v=v, **kw: run("potato", p, v, **kw)  # noqa: E731
            add("P1", "Maximum plant height", "potato-015 p12: main stem 27-45 cm; potato-004 p5; potato-020 p20: 47-64 cm",
                (0.25, 0.8), lambda r=r: max(r().m["height_m"]), "m")

            add("P2a", "Leaves on the main stem axis (nodes below the first sympodial branch)",
                "potato-002 p8: ~18 leaves, then sympodial", (1, 20),
                lambda r=r: max(r().agg["main_axis_leaves"]), "leaves")
            add("P2b", "Total leaves per plant at 70-75 DAE", "potato-002 p8: 32-38 leaves per stem system", (25, 45),
                lambda r=r: r().at("leaf_count", r().emergence_day + 72), "leaves")
            add("P3", "Peak leaf area per plant (ground 0.25 m2)", "potato-031 p3-4: LAI 3; potato-062 p1; potato-027 p16",
                (0.5, 1.6), lambda r=r: max(r().agg["live_leaf_area"]), "m2")

            def tt_to_la(r=r):
                s = r()
                for d in s.days:
                    if s.agg["live_leaf_area"][d] >= 0.75:
                        return (d - s.emergence_day) * s.temperature  # base 0 C
                return math.inf

            add("P4", "Thermal time (base 0 C) from emergence to leaf area 0.75 m2", "potato-031 p4: 650 degCd, no stress",
                (450, 1000), tt_to_la, "degCd")

            def tuber_dm(r=r):
                s = r()
                return s.at("fruit_dry", s.days[-1], "agg") + s.m["harvest_dry_g"][-1]

            lo, hi = (80, 350) if p == "bintje" else (40, 250)
            add("P5a", "Tuber dry matter per plant at season end", "potato-005 p12: TPS 511 g/m2; potato-025 p10", (lo, hi),
                tuber_dm, "g DM")
            add("P5b", "Tuber dry fraction", "potato-005 p12: 19.6% DM", (0.17, 0.23),
                lambda r=r: tuber_dm(r) / max(1e-9, r().agg["fruit_fresh"][-1] + r().m["harvest_g"][-1]), "-")
            if v == "S":
                add("P6a", "Seed-pool fraction left on the emergence day (gradual supply)", "potato-031 p2", (0.5, 1.0),
                    lambda r=r: (r().m["seed_pool_dry_g"][r().emergence_day]
                                 if not math.isnan(r().m["seed_pool_dry_g"][0]) else r().m["reserve_dry_g"][r().emergence_day])
                    / max(1e-9, r().m["seed_source_dry_g"][0]), "-", "S")
                if p == "bintje":
                    def pool_at_lai1(r=r):
                        s = r()
                        d = next((d for d in s.days if s.agg["live_leaf_area"][d] / 0.25 >= 1.0), s.days[-1])
                        pool = s.m["seed_pool_dry_g"][d]
                        pool = s.m["reserve_dry_g"][d] if math.isnan(pool) else pool
                        return pool / max(1e-9, s.m["seed_source_dry_g"][0])

                    add("P6b", "Seed-pool fraction left when LAI reaches 1.0", "potato-031 p2: supply stops at LAI 0.75",
                        (0.0, 0.25), pool_at_lai1, "-", "S")
                add("T15-potato", "Weekly assimilation increase > 1% while live", "structural [D]", (0.01, math.inf),
                    lambda r=r: liveness(r()), "-", "S")
                add("T16-potato", "Smoothness violations", "structural [D]", (0, 0), lambda r=r: smoothness(r()), "count", "S")
    return checks


def all_checks() -> list[Check]:
    return tomato_checks() + maize_checks() + potato_checks()


def conservation_checks() -> list[Check]:
    """Dry-matter bookkeeping identity for every S run (audit section 8 invariant)."""
    out: list[Check] = []
    for crop, sets in (("tomato", TOMATO_SETS), ("maize", MAIZE_SETS), ("potato", POTATO_SETS)):
        for p in sets:
            def f(crop=crop, p=p):
                s = run(crop, p, "S")
                m = {k: v[-1] for k, v in s.m.items()}
                lhs = m["seed_source_dry_g"] + m["assimilated_dry_g"]
                rhs = m["dry_biomass_g"] + m["harvest_dry_g"] + m["removed_dry_g"] + m["respired_dry_g"] + m["reserve_dry_g"]
                return abs(lhs - rhs)

            out.append(Check("C1", "Dry-matter conservation residual (S)", "bookkeeping identity [D]", (0, 1e-7), crop, p, "S", f,
                             "g DM", "S"))
    return out


def prefetch_all() -> None:
    jobs: list[tuple[str, str, str, dict[str, Any]]] = []
    for p in TOMATO_SETS:
        for v in VARIANTS:
            jobs.append(("tomato", p, v, {}))
        for kw in ({"par": 3.0}, {"temperature": 24.0}, {"temperature": 16.0}, {"water": 0.6, "nitrogen": 0.8}):
            jobs.append(("tomato", p, "S", kw))
    for p in MAIZE_SETS:
        for v in VARIANTS:
            jobs.append(("maize", p, v, {}))
    for p in POTATO_SETS:
        for v in VARIANTS:
            jobs.append(("potato", p, v, {}))
    prefetch(jobs)
