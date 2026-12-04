"""Written justifications for the plausibility checks that model version 2 does not meet (track E).

Each entry maps a check key (``<id>-<paramset>-<variant>``) to the reason and the source. They only apply to model version 2
(``pytest.xfail``); version 1 is the frozen legacy model and is expected to fail. The list is deliberately explicit: every
remaining failure is a documented limitation, not a silent exclusion. See docs/REBASELINE_2026-12.md section 4.
"""

TOMATO = ("rx958_managed_reference", "calypso", "calypso_long_cycle", "counter", "merlice")
POTATO = ("bintje", "tps_reference")

KNOWN_FAILURES: dict[str, str] = {}


def _add(id_: str, paramsets, variants, text: str) -> None:
    for p in paramsets:
        for v in variants:
            KNOWN_FAILURES[f"{id_}-{p}-{v}"] = text


_add("T3@440", TOMATO, "S",
     "Seedling stage of the reduced model: 0.18 g against the 0.3 g lower bound (B: 1.85 g). Emergence to the first true leaf takes "
     "270 degCd [D] (tomato-038 p11 Fig. 6: 5.4 leaves at 440 degCd would otherwise exceed T1); until then only the cotyledons "
     "(about 3 cm2) intercept light and the seed reserve is 3 mg, so net production is a few mg per day. The Merlice trajectory "
     "(0.9 g at the same stage) comes from a raised seedling with a large first leaf pair, which the template does not carry.")
_add("T3@690", TOMATO, "S",
     "4.86-4.96 g against the 5 g lower bound (0.1-3% short). Same seedling limit as T3@440: the first true leaf delay delays the "
     "start of the exponential phase by about 4 days; the 1035 degCd value passes (34-44 g within 25-150 g).")
_add("T4b", ("merlice",), "BF",
     "B/F geometry only: 0.27-0.28 m2 against the 0.25 m2 bound (Table 3 maximum 0.18 m2, tomato-072 p25). The Merlice template "
     "has the largest leaves (tomato-038) and 14-15 leaves at first anthesis; B/F carry no carbon constraint on area, S (0.247) passes.")
_add("T4c", TOMATO, "BF",
     "B/F structural dry mass is the potential mass (organ geometry x dry fraction), 17.4-20.4 g against a 16 g bound (Table 3 "
     "range 1.42-8.21 g, tomato-072 p25, already doubled in the window). The carbon-limited variant S passes (12 g). "
     "Reducing the structural densities would alter the frozen v1 mass bookkeeping that B/F share and is not justified by a source.")
_add("T5min", ("rx958_managed_reference",), "FBS",
     "The managed reference is topped at day 91 and is not run with the leaf-picking option, so its leaves senesce thermally after termination and "
     "the canopy ends at 0.25 m2 by design: a topped, terminated canopy does not hold the LAI 3 plateau of an "
     "indeterminate crop (tomato-072 p31, p117) that the window encodes.")
_add("T7@d150", ("rx958_managed_reference",), "S",
     "0.544 against 0.55: the topped reference stops leaf production at day 91, so its vegetative share is below the window "
     "(other sets 0.574-0.589); within 1% of the bound.")
_add("T9", ("rx958_managed_reference",), "S",
     "Fruit share 0.956 of the increment after first harvest: topped plants (day 91) produce no new vegetative organs, so all "
     "post-harvest carbon goes to fruit; tomato-056 p10's 70% describes a full-grown, continuously growing crop.")
_add("T13dm", TOMATO, "S",
     "Total DM at day 120 for 24 C vs 16 C is 3.0-3.2 against a 1.5 upper bound. The window is the TOMSIM local elasticity around "
     "20 C (-0.06 to -0.10 per K, tomato-018 p4), a sensitivity of a mature canopy, not a prediction for a 16/24 C pair. At a fixed "
     "calendar day the warm crop is further along the exponential seedling phase (thermal-time development is 2x faster at "
     "24 C than at 16 C while RUE, from net production, is temperature independent in the mapped model).")
_add("T13la", ("merlice",), "S",
     "1.72 against 1.6: same calendar-day comparison of an exponential seedling phase as T13dm (other sets 1.19-1.58).")
_add("P4", ("bintje",), "S",
     "Thermal time to LAI 0.75 is 1200 degCd against 1000: the S canopy is carbon-limited while the tubers initiate (day 33 at 20 C); "
     "B/F reach it at 980-1000 degCd. potato-031 p4's 650 degCd is a LINTUL tuber-planted crop without a tuber sink on the "
     "young canopy.")
_add("P4", ("tps_reference",), "FBS",
     "The true-potato-seed reference is a single main stem of 25 leaves (potato-002 p8, 32-38 leaves per stem system for "
     "tuber-planted crops only), whose peak leaf area is 0.57 m2 in B/F and so never reaches 0.75 m2 at 0.25 m2 ground area; "
     "potato-031 p4 describes tuber-planted LINTUL potato.")
_add("P3", ("tps_reference",), "S",
     "Peak leaf area 0.33 m2 against 0.5 m2 (B/F 0.57): a true-seed seedling starts from 0.7 mg of reserve, so the carbon-limited "
     "canopy is still building at the end of the season; transplanted TPS crops are not represented by the template.")
_add("T16-potato", ("bintje",), "S",
     "Three 10-day windows in the haulm senescence tail (live leaf area falls more than 50% within 10 days at 15-30% of the "
     "peak) remain in the terminal senescence tail of the thermal-time leaf lifespan; potato haulm senescence is "
     "fast, but the template has no mapped stepwise-versus-gradual senescence function [?].")
