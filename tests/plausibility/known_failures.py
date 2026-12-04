"""Written justifications for the plausibility checks that model version 2 does not meet (track E).

Each entry maps a check key (``<id>-<paramset>-<variant>``) to the reason and the source. They only apply to model version 2
(strict ``xfail``: a documented failure that starts to pass fails the run until its entry is removed); version 1 is the
frozen legacy model and is expected to fail. This list documents limitations; it is not a claim that the failing quantity
is acceptable. See docs/REBASELINE_2026-12.md.
"""

TOMATO = ("rx958_managed_reference", "calypso", "calypso_long_cycle", "counter", "merlice")

KNOWN_FAILURES: dict[str, str] = {}


def _add(id_: str, paramsets, variants, text: str) -> None:
    for p in paramsets:
        for v in variants:
            KNOWN_FAILURES[f"{id_}-{p}-{v}"] = text


_add("T3@440", TOMATO, "S",
     "Seedling stage: 0.09 g against the 0.3 g lower bound (B: 1.85 g, which is the potential mass, not carbon-limited). The first "
     "true leaf appears 270 degCd after emergence (mapped, tomato-038 p11 Fig. 6A, L?); until then only the cotyledons (about "
     "3 cm2) intercept light and the seed reserve is 3 mg. The audit value 210 degCd would pass T3 but fails T1/T4b "
     "(track E review probe), so the mapped value is kept. S has no catch-up of leaf shortfalls any more (removed with P0-5), "
     "so the early shortfall is not recovered.")
_add("T3@690", TOMATO, "S",
     "2.4 g against the 5 g lower bound: the same seedling limit as T3@440 (exponential phase starts late and without catch-up); "
     "the 1035 degCd value passes (25-150 g).")
_add("T4b", ("merlice",), "BF",
     "B/F geometry only: 0.27-0.28 m2 against the 0.25 m2 bound (Table 3 maximum 0.18 m2, tomato-072 p25). Merlice has the "
     "largest leaves and 15 leaves at first anthesis; B/F carry no carbon constraint on area (S passes).")
_add("T4c", TOMATO, "BF",
     "B/F structural dry mass is the potential mass: 17.4-20.4 g against a 16 g bound (Table 3 range 1.42-8.21 g, tomato-072 p25, "
     "window already doubled). The drivers are the young-stem radius rule (stem_young_radius_fraction [E]) and the structural "
     "fresh density (structural_fresh_density_g_cm3 [D], 1 g cm-3), both version 2 records that could be changed without touching "
     "version 1; no source fixes either value and changing them only to pass the benchmark would be calibration, so it was not done. "
     "The carbon-limited variant S passes.")
_add("T5min", ("rx958_managed_reference",), "FBS",
     "Truss-linked leaf picking is enabled in the reference (management leaf_removal; removed dry mass rises to about 42 g): every leaf "
     "below the lowest ripening truss minus the margin (leaf_removal_margin_leaves [E]) is removed, and the plant is topped at day 91, "
     "so after termination only the leaves above the last truss remain (0.25 m2 live area, no growth afterwards). This end-of-season "
     "state is a defensible practice outcome but does not hold the LAI-3 plateau (tomato-072 p31, p117) that the window encodes.")
_add("T9", ("rx958_managed_reference",), "S",
     "Fruit share 0.97 of the increment after first harvest: the topped plant (day 91) makes no new vegetative organs, so all "
     "post-harvest carbon goes to fruit; tomato-056 p10's 70% describes a continuously growing crop.")
_add("T11", ("counter", "merlice"), "S",
     "516 and 557 g against the 500 g upper bound (3-11% over). Net production is no longer discarded above a reserve cap (P0-5: surplus "
     "goes to the reserve), RUE 3.0 g MJ-1 [E] lies inside the mapped 2.60-4.04 (tomato-072 p45 Table 2) and source-dependent fruit "
     "set now gives up to 9-10 fruits per truss (tomato-056 p53); the two sets with the largest leaves intercept most.")
_add("T12dm@d120", TOMATO, "S",
     "DM ratio 0.26-0.32 against 0.40-0.75 at day 120. The leaf-area response emerges from source limitation (T12la passes without any "
     "catch-up rule) but the seed-started crop compounds the lower relative growth rate through the whole exponential phase. TOMSIM's "
     "elasticities (tomato-018 p4 Table 2) describe an established crop planted at first anthesis, not a seedling; the seed-started "
     "comparison should be redefined and pre-registered before it is used as a pass/fail (review section 3).")
_add("T12dm@end", ("calypso", "counter", "merlice"), "S",
     "0.35-0.40 against the 0.40 lower bound, same cause as T12dm@d120 (the end value passes for rx958 and calypso_long_cycle).")
_add("T13dm", TOMATO, "S",
     "Total DM at day 120 for 24 C vs 16 C is 3.0-3.2 against a 1.5 upper bound. This is a real disagreement, not a test artifact: the "
     "model is warmer-is-larger at a fixed calendar day because thermal-time development is faster while the mapped net RUE is "
     "temperature independent, whereas TOMSIM's local elasticity around 20 C is -0.06 to -0.10 K-1 (tomato-018 p4). TOMSIM starts "
     "from transplants at first anthesis; T13 should be redefined for seed-started runs and pre-registered.")
_add("T13la", ("merlice",), "S",
     "1.69 against 1.6: the same calendar-day comparison as T13dm (the other sets pass at 1.19-1.58).")
_add("T14", ("counter", "merlice"), "S",
     "0.34 and 0.32 against the 0.35 lower bound: a stress multiplier of 0.6 on production compounds during the seedling exponential "
     "phase of a source-limited plant (ratio below the multiplier); the other three sets pass (0.38).")
_add("Z5a", ("modern_hybrid",), "S",
     "Aboveground DM at maturity 141 g against the 150 g lower bound (Hybrid-Maize simulation 305-325 g at field radiation, maize-092 p7). "
     "The runs use 6 MJ PAR m-2 d-1, a low value for field maize; with the catch-up rule removed (P0-5) the source-limited seedling "
     "reaches fewer leaves of full size.")
_add("Z5b", ("modern_hybrid",), "S",
     "Grain harvest index 0.625 against the 0.60 upper bound (maize-032 p15: 0.49-0.54, maize-092 p7: 0.48-0.52): vegetative mass is "
     "low (same cause as Z5a) while the kernel sink is filled to its potential.")
_add("T16-potato", ("bintje",), "S",
     "13 ten-day windows before maturity in which live leaf area falls by more than 50% (haulm senescence, when the live area is below "
     "about a third of its peak). The uniform thermal-time leaf lifespan (80 d plus a 30 d linear decline) empties the canopy "
     "gradually but ends in relative drops above 50%. The mapped rank-dependent Bintje lifespan (potato-002 p8 Fig. 3.8: 32 d for L1, "
     "103 d for L12, 71 d for L32, L?) was implemented and tried: it makes all 38 leaves die within about 30 days around day 130 "
     "(synchronous death) and breaks P4 and T15, so it was reverted. Needs a leaf-age-structured senescence rule fitted to the figure.")
_add("P4", ("tps_reference",), "FBS",
     "Peak leaf area 0.56-0.64 m2 in B/F never reaches 0.75 m2 at 0.25 m2 ground area, so the time to LA 0.75 is undefined. TPS uses "
     "the same 18-leaf main stem plus sympodia as the tuber-planted crop (25 leaves at 72 DAE, 38 later; potato-002 p8 maps 32-38 "
     "leaves per stem system for seed-tuber plants); potato-031 p4's 650 degCd describes a tuber-planted LINTUL crop.")
_add("P3", ("tps_reference",), "S",
     "Peak leaf area 0.40 m2 against 0.5 m2 (B/F 0.56-0.64): a true-seed seedling starts from 0.7 mg of reserve and the canopy is "
     "still building at season end (the tuber share is limited by the harvest-index ramp, potato-031 p4).")
_add("P5a", ("tps_reference",), "S",
     "Tuber dry matter 32 g against the 40 g lower bound: the source-limited true-seed seedling has built only part of its canopy "
     "(P3), and the tuber share of the supply follows the harvest-index ramp (potato-031 p4).")
