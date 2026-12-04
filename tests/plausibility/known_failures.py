"""Written justifications for the plausibility checks that model version 2 does not meet (track E).

Each entry maps a check key (``<id>-<paramset>-<variant>``) to the reason and the source. They only apply to model version 2
(strict ``xfail``: a documented failure that starts to pass fails the run until its entry is removed); version 1 is the
frozen legacy model and is expected to fail. This list documents limitations; it is not a claim that the failing quantity
is acceptable, and no window was widened and no value was tuned to remove an entry. Values quoted are from the
2026-12-04 run of the TOMSIM/LINTUL/G5 sink model (docs/REBASELINE_2026-12.md section 5).
"""

TOMATO = ("rx958_managed_reference", "calypso", "calypso_long_cycle", "counter", "merlice")

KNOWN_FAILURES: dict[str, str] = {}


def _add(id_: str, paramsets, variants, text: str) -> None:
    for p in paramsets:
        for v in variants:
            KNOWN_FAILURES[f"{id_}-{p}-{v}"] = text


_SEEDLING = (
    "TOMSIM's domain starts at first-truss anthesis with vegetative units already growing (tomato-072 p192, model axiom); it "
    "gives no sink for the seedling before the first true leaf. The first leaf appears 270 degCd after emergence (tomato-038 "
    "p11 Fig. 6A, mapped, L?); until then the only S sinks are the cotyledons ([E] template expansion, finished about day 12) "
    "and the roots scaled to them (tomato-072 p238). With no sink left, the free reserve reaches its bound of 30% of the leaf "
    "dry mass (TOMGRO feedback, tomato-065 p3) and net assimilation is downregulated to zero until leaf 1 appears. Leaf "
    "primordia, hypocotyl and root growth during the lag are real but have no mapped potential, so no sink was invented.")

_add("T15-nominal", TOMATO, "S", "Week starting day 15 has no assimilation (seedling stall). " + _SEEDLING)
_add("T15-cool", TOMATO, "S", "Weeks starting days 18 and 25 (16 C, longer lag in days) have no assimilation. " + _SEEDLING)
_add("T15-warm", ("rx958_managed_reference", "calypso", "calypso_long_cycle"), "S",
     "Week starting day 14 has no assimilation (24 C; the counter and merlice warm runs pass narrowly). " + _SEEDLING)
_add("T3@440", TOMATO, "S",
     "0.05 g against the 0.3 g lower bound (B 1.85-2.04 g is the potential mass, not carbon-limited). The 3 mg seed and the "
     "cotyledons (about 1 cm2 of carbon-built area) are the only source, and the first-leaf-lag stall (see T15) loses about "
     "two weeks of exponential growth. The audit value 210 degCd for the lag would shorten the stall but fails T1/T4b (track "
     "E review probe), so the mapped 270 degCd is kept.")
_add("T3@690", TOMATO, "S",
     "1.35 g against the 5 g lower bound (B 10.7-14.1 g): the same seedling limit as T3@440, compounded through the exponential "
     "phase; the 1035 degCd value passes (25-150 g).")
_add("T4b", ("merlice",), "BF",
     "B/F geometry only: 0.27-0.28 m2 against the 0.25 m2 bound (Table 3 maximum 0.18 m2, tomato-072 p25). Merlice has the "
     "largest leaves and 15 leaves at first anthesis; B/F carry no carbon constraint on area (S passes at 0.07 m2).")
_add("T4c", TOMATO, "BF",
     "B/F structural dry mass is the potential mass: 17.4-20.4 g against a 16 g bound (Table 3 range 1.42-8.21 g, tomato-072 p25, "
     "window already doubled). The drivers are the young-stem radius rule (stem_young_radius_fraction [E]) and the structural "
     "fresh density (structural_fresh_density_g_cm3 [D], 1 g cm-3); no source fixes either value and changing them only to pass "
     "the benchmark would be calibration, so it was not done. The carbon-limited variant S passes (3.7-5.5 g).")
_add("T5min", ("rx958_managed_reference",), "FB",
     "0.25 m2 at season end. The plant is not topped by an event: the reference architecture stops at truss 10 plus two leaves "
     "(reference_topping_truss 10, tomato-052 p2, the grower's cut), so the last leaf appears on day 117 (38 leaves). Truss-linked "
     "leaf picking (management leaf_removal, margin leaf_removal_margin_leaves [E]) keeps removing the leaves below each ripening "
     "truss, and from about day 180 to termination on day 211 only the five leaves above the last truss remain. A defensible "
     "end-of-season practice state, but not the LAI-3 plateau (tomato-072 p31, p117) the window encodes. S passes (0.70 m2) "
     "because its carbon-built leaves are larger.")
_add("T5max", TOMATO, "S",
     "Peak leaf area 2.6-2.9 m2 (LAI 6.5-7.3) against 2.0 m2 (LAI 5). S leaf area is leaf carbon x SLA with no cap by the B "
     "blade (P0-5). From about day 65 to 100 the young crop is sink-limited (free reserve at its 30% bound, sink satisfaction 1), "
     "so every vegetative unit grows at its full TOMSIM potential (2.96 x one fruit, tomato-072 p152-153, p191) and the leaves "
     "become larger than the B blades. The peak (2.76 m2 at day 120, calypso) is reached with R = 0.66, so supply covers only 66% "
     "of demand and the canopy is not limited to the sink-limited window. Drivers in S (track E review 3, R1): (1) the TOMSIM "
     "vegetative-unit sink (about 2.8 g d-1 at 20 C, comparable to TOMSIM's calibrated 2.8 g d-1, tomato-072 p191); (2) SLA 334 "
     "cm2 g-1 at the peak, an interpolation between the mapped 245 [E within M] and 400 cm2 g-1 (tomato-072 p31) with the light "
     "thresholds sla_par_low/high_mj_m2_day [E]; (3) the RUE-LAI feedback (more leaf area, more interception, more supply). "
     "Source evidence is only that TOMSIM's own LAI was over-predicted (6.8 simulated vs 3.9 measured, one fruit-pruning "
     "treatment, Exp 3, tomato-072 p247, map row 'simulated vs measured final LAI in Exp 3 pruning treatment'; SLA cause in p247 text, Fig. 7A), which the author attributes to a strong overestimation "
     "of SLA over the whole experimental period (Fig. 7A). p247 does not attribute it to a missing canopy-level limit. p191 "
     "adds that storage of excess assimilates may over-estimate vegetative sink strength. A leaf-area or SLA feedback would "
     "need its own source.")
_add("T7@d150", TOMATO, "S",
     "Standing leaf/(leaf+stem) 0.45-0.49 against 0.55 at day 150 (day 100 passes). The evidence is the ratio of PRODUCED dry "
     "matter (7:3, tomato-072 p33 'leaf:stem dry matter ratio (produced), constant with development'), which S reproduces by "
     "construction (in-sample). Truss-linked picking removes 21 leaves by day 150 while the stem stays, so the STANDING ratio "
     "falls below the produced one. The check compares a standing ratio with produced-matter evidence.")
_add("T11", TOMATO, "S",
     "595-609 g against the 500 g upper bound (measured 197-1025 g m-2 -> 79-410 g per plant, tomato-072 p27). The S crop "
     "intercepts with the large S canopy (T5max: unit sink, SLA 334 cm2 g-1 with [E] light thresholds, RUE-LAI feedback; TOMSIM's own "
     "LAI over-prediction, 6.8 vs 3.9 in one pruning treatment, is attributed by its author to overestimated SLA, tomato-072 p247) at "
     "a net RUE of 3.0 g MJ-1 [E inside the mapped 2.60-4.04, tomato-072 p45] with no separate maintenance term; TOMSIM's "
     "full-model validation overestimated final crop dry weight by 0-31% (tomato-072 p245). B: 358-499 g.")
_add("T12dm@d120", TOMATO, "S",
     "DM ratio 0.24-0.26 against 0.40-0.75 at day 120. At PAR 3 the seedling is source-limited from emergence (sink "
     "satisfaction 0.01-0.13 until day 75) and the halved supply compounds through the exponential phase (0.5 vs 9.8 g at day "
     "60). TOMSIM's elasticities (tomato-018 p4 Table 2) describe an established crop planted at first anthesis, not a "
     "seed-started plant; the comparison should be redefined and pre-registered before it is used as a pass/fail "
     "(review section 3). The leaf-area ratios T12la pass.")
_add("T12dm@end", ("rx958_managed_reference", "counter", "merlice"), "S",
     "0.39-0.40 against the 0.40 lower bound: same cause as T12dm@d120 (calypso and calypso_long_cycle pass at 0.40-0.43).")
_add("T13dm", TOMATO, "S",
     "Total DM at day 120, 24 C vs 16 C: 1.57-1.85 on structural DM, 1.68-1.76 including the free reserve, against a 1.5 upper "
     "bound. Two mechanisms: (1) thermal-time development is faster at 24 C (first anthesis day 48 vs 77) while the net RUE is "
     "temperature independent and there is no maintenance respiration; (2) the slowly developing 16 C plant is sink-limited for "
     "65 days at the 30% reserve bound (days 17-35 in the first-leaf lag and days 70-114, free reserve up to 21.2 g in calypso at 16 C, 16.3 g in rx958), so the TOMGRO feedback (tomato-065 p3) "
     "downregulates its assimilation, and 11 g of its day-120 dry matter is non-structural reserve. TOMSIM's local elasticity "
     "around 20 C is -0.06 to -0.10 K-1 (tomato-018 p4) for crops planted at first anthesis; T13 should be redefined for "
     "seed-started runs and pre-registered. The sign disagreement is real.")
_add("T14", TOMATO, "S",
     "0.28-0.30 against the 0.35 lower bound: the stress multiplier is min(water 0.6, nitrogen 0.8) = 0.6 (simulation.cpp:370; it "
     "scales the RUE only, development is not slowed), not the product 0.48. The day-120 ratio of about 0.29 is roughly half of 0.6 "
     "because the lower production compounds through leaf area (leaf carbon x SLA) and interception during the source-limited "
     "seedling and exponential phase (same mechanism as T12dm); the window's expectation 'about the multiplier' [D] holds only "
     "once growth is linear in light. T14 has no literature number (design/consistency check).")
_RISE = ("Exponential canopy expansion of the young S crop, not a discontinuity: live leaf area rises from 0.23 m2 (LAI 0.58) "
         "to 0.73-1.06 m2 within 10 days (relative rate about 0.115-0.15 d-1) while the crop is sink-limited and its leaves "
         "follow the TOMSIM unit potential (see T5max). Cross-crop evidence for such rates: the LINTUL juvenile relative leaf "
         "growth rate 0.012 (degCd)-1 (potato-033 p40, p124) is 0.19 d-1 at 16 degCd per day. No tomato canopy RGR is mapped.")
_add("T16-nominal", TOMATO, "S", "One or two 10-day windows (day 71-72) with a >3x rise. " + _RISE)
_add("T16-warm", TOMATO, "S", "Two or three 10-day windows (days 66-68, 24 C) with a >3x rise. " + _RISE)
_add("Z5b", ("modern_hybrid",), "S",
     "Grain harvest index 0.606 against the 0.60 upper bound (maize-032 p15: 0.49-0.54, maize-092 p7: 0.48-0.52). The "
     "aboveground dry matter is at the lower edge (Z5a 150 g, Hybrid-Maize 305-325 g at field radiation) because the runs use "
     "6 MJ PAR m-2 d-1, low for field maize, while 400 kernels fill at the mapped potential G5 8.7 mg kernel-1 d-1 after the "
     "170 degCd lag (maize-032 p21, p9) with sink satisfaction 0.6-0.75. The vegetative organs stop with the last leaf (no "
     "stem-reserve remobilisation is modelled), so the grain share is high.")
_add("T15-potato", ("bintje",), "S",
     "Week starting day 127 gains 0.8% (< 1%): the haulm has nearly senesced (live leaf area 0.049 falling to 0.016 m2, LAI 0.20 to 0.06) 13 days before "
     "physiological maturity on day 140. S leaf areas follow the mapped rank profile (potato-002 p8 Fig. 3.8), whose largest "
     "leaves (ranks 11-14, about 350 cm2) are among the oldest, so with the uniform thermal leaf lifespan [E] the canopy empties "
     "earlier than in B (live LA at day 120: S 0.13 m2, B 0.33 m2). Near-zero growth just before haulm maturity is the expected "
     "end state; the 1% weekly threshold [D] is not met in the last countable week.")
_add("T16-potato", ("bintje",), "S",
     "29 ten-day windows before maturity in which live leaf area falls by more than 50% (haulm senescence from about day 100). "
     "The uniform thermal-time leaf lifespan (80 d plus a 30 d linear decline, [E]) ends in relative drops above 50% once most "
     "leaves are old; with the rank profile (see T15-potato) the large leaves go first. The mapped rank-dependent Bintje lifespan "
     "(potato-002 p8 Fig. 3.8: 32 d for L1, 103 d for L12, 71 d for L32, L?) was implemented and tried in the earlier model: it "
     "made all 38 leaves die within about 30 days (synchronous death) and was reverted. Needs a leaf-age-structured senescence "
     "rule fitted to the figure.")
_add("P6b", ("bintje",), "S",
     "26.7% of the mother tuber is left when LAI reaches 1 (bound 25%; in-sample, potato-031 p2 supply stop at LAI 0.75). "
     "Mobilisation of the propagule reserve is demand-driven in the new S [E]: when the free reserve would exceed its bound "
     "(30% of the leaf dry mass), today's release is reduced before photosynthesis is downregulated, so the sprouts do not "
     "stop assimilating while the tuber still supplies. The supply stop at LAI 0.75 (latched, mapped) then leaves 2.7 g of "
     "the 10 g tuber unmobilised. No source gives the residual mother-tuber dry matter.")
_add("P4", ("tps_reference",), "FBS",
     "Leaf area never reaches 0.75 m2 at 0.25 m2 ground area (B/F peak 0.56-0.57 m2, S 0.07 m2), so the time to LA 0.75 is "
     "undefined. B/F: TPS uses the same 18-leaf main stem plus sympodia as the tuber-planted crop (potato-002 p8 maps 32-38 "
     "leaves per stem system for seed-tuber plants) with one stem; potato-031 p4's 650 degCd describes a tuber-planted LINTUL "
     "crop. S: see P3.")
_TPS = ("The true-seed plant starts from 0.7 mg of reserve and is source-limited from emergence (sink satisfaction 0.01-0.15). "
        "TPS inherits the Bintje seed-tuber tuber-initiation prior (tuber_initiation_day 35 d [E], 'emergence 14 d + 21 d'; "
        "no TPS value), so 12 tubers start on day 45 when the plant weighs about 0.05 g. Their LINTUL sink rgr_tb x E_T x W_tb "
        "(0.37 d-1, potato-033 p59, p123; floor W_tb0 1 g m-2, p55) grows exponentially with the tubers and, under proportional "
        "allocation, takes most of the supply from about day 85 (days 90-100: +4.8 g tubers vs +0.8 g vegetative), so the "
        "canopy stops building at LA 0.073 m2 (LAI 0.29). The harvest-index ramp of the earlier model is gone and was not the "
        "cause (review F.6).")
_add("P3", ("tps_reference",), "S", "Peak leaf area 0.073 m2 against 0.5 m2 (B/F 0.56-0.57 m2). " + _TPS)
_add("P5a", ("tps_reference",), "S", "Tuber dry matter 34 g against the 40 g lower bound. " + _TPS)
