# Plausibility benchmark: evidence review and re-specification (2026-12-04)

Status: PLAN (track E). Answers the adversarial review `C:/cropsim_work/codex_review_harness/review.md` (Codex, against main
`45b101f`). No harness code here. The machine-readable form is `tests/plausibility/evidence_manifest.yaml`; the report and every
count must be generated from that file. Where this memo and the manifest differ, the manifest wins and the memo is corrected.

Map pages are physical PDF pages of `literature/maps/<id>.md` (map id + page). [D] marks a design decision taken under the user's
standing rule (the more complete and rigorous option). No window or definition below was chosen to raise a pass rate; where a
correction changes an outcome, both values are reported.

## 1. Summary

- **108/136 is withdrawn as a scientific headline.** It reproduces from `v22fix_plaus.json` with the committed classifier, but
  it counts 8 bookkeeping identities (C1), 6 copies of one fixed parameter (P5b), a check without a published target (Z6b),
  model assumptions (T8), the model's own partitioning constant (T9), TOMSIM simulation outputs (T12, T13), Hybrid-Maize
  simulation outputs (Z5a) and several checks that compare a different physical quantity, density or stage with the source.
- **322/385 stays as a dated regression-suite statistic** (all assertions, v2.2 build `d588c3f`, sim code identical to `45b101f`).
- **New headline, Independent Literature Agreement (ILA):** distinct model outcomes inside a pre-registered window, counted only
  for checks whose evidence is a *measured* published value that no model parameter shares, with the quantity, unit, stage and
  treatment matched (section 6).
- **Estimate on main (v2.2):** ILA **27 / 34 distinct outcomes** (30 / 38 scenario checks) against **9 independent evidence
  contrasts** (5 with every outcome inside, 8 with at least one). With the pending v2.3 seedling checks: **36 / 49** distinct
  outcomes (45 / 68 scenario checks, 11 contrasts). Sources of the estimate: section 7.

## 2. Rules applied to every check [D]

### 2.1 Classes and precedence

| Class | Meaning | Counted in ILA |
|---|---|---|
| `calibrated` | The outcome flips (or a parameter was set) when a [C] value is reverted; key-level, from the probe (2.6). | no |
| `shared_source` | A parameter that is a first-order determinant of the checked output was taken from the same evidence row or the same quantity (any source), or from the same experimental dataset. In-sample consistency check. | no |
| `model_sensitivity` | A response to an imposed contrast compared with another model's sensitivity, or a seed-started contrast with no matched measured response. | no |
| `parameter_check` | The checked output equals an input parameter ([E]/[D]) and the evidence is an independent published range for that parameter. Counted once per parameter, not per scenario. | no |
| `design_sanity` | No published target for the quantity, a structural rule, or evidence that is a simulation output, a model parameter or a mismatched treatment that cannot be matched. | no |
| `invariant` | Bookkeeping or code identity (C1, A3-A8). Must hold; it is not agreement with literature. | no |
| `literature_independent` | Measured published value, page-verified, quantity/unit/stage/treatment matched, no shared determinant. | yes |

Precedence when several apply: calibrated > shared_source > model_sensitivity > parameter_check > design_sanity > invariant >
literature_independent.

**Shared-source test [D].** Three levels are recorded per record in `shared_source_params`:
1. *quantity*: the parameter is the checked quantity or algebraically fixes it (T7 7:3, T8 0.15, T9 2.96, P5b 0.20, Z2 rank
   profile, T2s-angle 43.5 deg, Z-early-tips 50 degCd). Always `shared_source`.
2. *dataset*: a first-order determinant comes from the same experiment(s) as the evidence (T5 picking/senescence from the same
   p31 LAI plateau; T11 SLA from the same Ch 2 crops as Table 5). `shared_source`.
3. *document*: same document, different experiment and different quantity (T6, T10-S, Z5b). Stays `literature_independent`
   with `same_document: true`; the headline is also reported without these contrasts.

**Evidence-type test.** Only `measured` evidence enters ILA. `simulation_output` (tomato-018 Table 2, maize-092 Fig. 5,
maize-037 Table III, maize-015 Table 3), `model_parameter` (maize-009 Table 1, potato-031 TSUM 650 and LAI 3), `model_assumption`
(tomato-072 root fractions) and `secondary_statement` (tomato-056 p10, p16 background text) cannot. Raster reads (L?) stay
eligible but are flagged and reported as a sensitivity.

### 2.2 Treatment, stage and applicability

- **Density** is matched by running the single plant at the source density (`ground_area_m2 = 1 / density`); per-plant evidence is
  converted with the same density. Matched scenarios: tomato 2.1 pl m-2 (0.47619 m2) for tomato-072 crops; maize 10.3 pl m-2
  (0.097087 m2, maize-016) and 7 pl m-2 (0.142857 m2, maize-006); potato 3.33 pl m-2 (0.30 m2, potato-062) and TPS 6.7 pl m-2
  (0.149254 m2, potato-005 D1).
- **Stage** is an actual model event or crossing (first anthesis, first harvest, physiological maturity, main-stem length). No
  fallback day: a missing event is an `unavailable` measurement, which counts as a failure in ILA and is reported separately
  (review finding 11).
- **Applicability** is declared before running. A scenario whose management cannot reach the source stage is `not_applicable`,
  excluded from numerator and denominator, and listed: `rx958_managed_reference` is a topped crop (architecture stops at
  truss 10, `reference_topping_truss`, tomato-052 p2; last leaf on day 117), so it is not applicable to checks whose source crop
  was untopped at the evaluated stage (T5i, T6, T11). TPS is not applicable to seed-tuber evidence (P1i, P3i, P4) and vice versa.
- **Environment** stays the constant chamber (20 C, PAR 6 MJ m-2 d-1) except where a record names a scenario. Greenhouse/field
  seasonality is an unmatched treatment for every check; the window tolerance (2.3) is the declared allowance for it.

### 2.3 Windows

1. Quantity and evidence unchanged: the committed window is kept.
2. Same evidence, corrected conversion (density, organs): the window is converted with the same factors, so the window/evidence
   ratios stay as committed (T11: 79-410 g with window 60-500 becomes 93.8-488.1 g with window 71.2-595.2 g).
3. New or re-matched evidence: `[lo / 1.5, hi x 1.5]` of the matched observed range, written into the manifest before any run.
   Factor 1.5 [D] is the tolerance for an uncalibrated stand-proxy model in a constant chamber.

### 2.4 Measurement validity (review findings 6, 7, 11)

Every check returns a value or raises `MeasurementUnavailable`; the harness must not substitute days, clamp out-of-range days or
read the last frame. Inputs must be finite and frame days contiguous from 0. A valid value outside the window raises `WindowMiss`
with the side (`below`/`above`); only `WindowMiss` may be strict-xfailed, and `known_failures.py` records the expected side. An
evaluation error is never an xfail. T15 and T16 report a coverage count and are `unavailable` when no window qualifies. C1 tests
the maximum absolute daily residual over all days, not the last frame.

### 2.5 Scenario duplicates and contrasts

A **scenario check** is one harness key `<id>-<paramset>-<variant>`. A **distinct outcome** merges scenario checks of the same
contrast whose values agree within 1e-9 relative (Calypso and Calypso long-cycle before their schedules diverge, F and B when
both read the same parameter, rx958/calypso/calypso_long_cycle seedlings). An **evidence contrast** is one published observation
set matched in quantity, stage and treatment (`contrast_id`), whatever the number of paramsets and variants. Reports give all
three numbers; ILA uses distinct outcomes.

### 2.6 Calibration probe (review finding 9)

The probe must fingerprint the executable (sha256), template hash, model version and the complete key set of the baseline, fail
on a missing or invalid baseline key, report the numerical delta of every check (not only flips), and include the new and
redefined checks. My scratch probe on the main-equivalent build (2.6 not yet implemented) adds one key: reverting
`anthesis_delay_days` 12 -> 25 moves T5i S by +1.0 to +1.3 LAI and flips `T5i-calypso_long_cycle-S` (4.99 -> 6.03, window 1.8-5.1).
T6 and T10-S do not flip (T6 S changes by at most 1.7 g m-1).

## 3. Tomato (T1-T16)

Treatment of all tomato-072 crops: cv. Counter, Venlo glasshouse Wageningen, soil, single stem high-wire, side shoots removed,
trusses pruned to 7 fruits, 2.1 pl m-2, no CO2 enrichment, leaves picked below the lowest truss (tomato-072 p21-25). Roots were
never measured (soil-grown; p115, p134, p238).

| Check | Published quantity, unit, stage, treatment, type (map, page) | Shared source | Correction | Class |
|---|---|---|---|---|
| T1@440, @1035 | Leaves >= 5 cm long: 5.4 and 17.4 at 440 and 1035 degCd since emergence (base 4), Merlice, NPEC greenhouse, LED + CO2, pots, single stem; measured, raster read L? (tomato-038 p11 Fig. 6A; count rule p6) | quantity: 270 degCd count lag from the same figure (`first_leaf_delay_degC_day`, tomato-038 p11, applies to every paramset); Merlice phyllochron 32.5 (p8) | none | shared_source |
| T2@440, @560, @1035 | Plant height 13 / 27.5 / 110 cm, same plants (tomato-038 p11 Fig. 6C), measured L? | dataset: internode logistic klen/tmlen/maxlen from the same experiment (p8, p10), transferred to all cultivars | none | shared_source |
| T3@440, @690, @1035 (S, B) | Plant DW 0.9 / 14.8 / 60.5 g, same plants, measured L? | quantity/dataset: the S initiation stage offset is derived from the 270 degCd lag (`leaf_initiation_stage_offset`); B mass from tomato-038 internode geometry; T3@440 B keys calibrated (rank ramp, probe) | none; note high light + CO2 vs PAR 6 chamber | shared_source (calibrated keys) |
| T4a | Leaves longer than 0.5 cm at planting = first-truss anthesis: 11.1-17.0 (tomato-072 p25 Table 3); transplants raised in pots, 35-70 d, partly winter low light; measured | `anthesis_delay_days` 12 [C] set against T4a/T4b/T4c on the same Table 3 (tomato.yaml note) | **count every live true leaf whose drawn length is >= 0.5 cm** on the first-anthesis event day (the harness counted the 5 cm counter). Main: F/B 14-15, S 21-24 (window 9-20, S fails); v2.3: F/B 19-21 | calibrated |
| T4b, T4c | Leaf area 446-1842 cm2, plant DW 1.42-8.21 g at planting (p25 Table 3) | as T4a | none; raising (low-light transplants) does not match the chamber | calibrated |
| T5min, T5max | LAI plateau about 3, maximum almost 5, low-light 2 (tomato-072 p31 Fig. 4A), measured | dataset: `leaf_senescence_days_with_picking` [E] and `leaf_removal_margin_leaves` [E] were justified from the same p31 plateau | none | shared_source (calibrated keys) |
| **T5i** (new) | LAI 2.7 (winter, 11 Jan) and 3.4 (summer, 9 Aug), cv. Kommeet, high-wire single stem on slabs, 2.5 stems m-2, Bleiswijk NL; measured (tomato-010 p3) | none (tomato-010 p3 also gives the 130 deg divergence, which does not set leaf area) | **median live LAI from the first harvest event to season end, ground 0.4 m2 (2.5 pl m-2)**; window LAI 1.8-5.1; rx958 not applicable (topped) | literature_independent |
| T6 (replaces T6@d100, T6@d190) | Stem DW per metre of stem at the end of the Ch 5.2 experiments: **controls (single shoot with fruit) 10.9 (Exp 1) and 15.5 g m-1 (Exp 2)**; 9.9-26.4 includes fruitless shoots, which are thicker; shoot length at the end 3.02-3.96 m (tomato-072 p165 Table 5, p161 Table 3; map CSV note); measured | document: S stem sink = 3/7 of the leaf sink from Ch 2 (tomato-072 p33), a different dataset and quantity; stem length from tomato-038 | **main-stem dry mass / main-stem path length (sum of live main-axis internode lengths, plus the hypocotyl in v2.3)**, evaluated on the first day the main-stem path length reaches 3.02 m; S only (B/F stem mass is radius x density, a parameter check); window 7.27-23.25 g m-1; rx958 not applicable (stem stops at 2.28 m) | literature_independent, same_document |
| T7@d100, @d150 | Leaf:stem ratio of **produced** DM 7:3, constant with development (tomato-072 p33 Fig. 5B; tomato-056 p137 citing it) | quantity: `stem_to_leaf_sink_ratio` 0.428571 from the same rows | **(standing + picked leaf DM) / (standing + picked leaf DM + stem DM)**. S returns 0.7000 at both days (by construction); F/B 0.62-0.68. The 5 S xfails at d150 disappear | shared_source |
| T8a | Root share 13% at planting: a TOMSIM **model assumption** (tomato-072 p115; p238 cites Heuvelink 1989 young plants); tomato-056 p16: 13% young to about 6% mature, background statement | quantity: `root_sink_fraction_of_aboveground_vegetative` 0.15 (tomato-072 p238) gives 0.15/1.15 = 0.130; S returns 0.1296-0.1297 | none | shared_source (model assumption) |
| T8b | 4% from first harvest, model assumption (tomato-072 p134); about 6% mature (tomato-056 p16) | as T8a; three keys calibrated (probe) | none | shared_source (calibrated keys) |
| T9 | Fraction of DM to fruits: nf/(nf + 2.96), 0.70 at 7 fruits (tomato-072 p152-153, Ch 5.1 pruning experiments, measured); about 70% in a full-grown crop (tomato-056 p10, background) | quantity: `vegetative_unit_to_fruit_sink_ratio` 2.96 from the same rows | none. The Ch 2 regression slope FDW = 0.642 (TDW - 80) (tomato-072 p33 Fig. 6A) measures the same quantity and is shared by quantity, so it cannot rescue T9 | shared_source |
| T10 (S) | Mean DM per harvested fruit 2.6-5.4 g (tomato-056 p165, commercial Calypso/Pronto 1990, 1992); 2.98-4.04 g, trusses 1-4 at 7 fruits per truss (tomato-072 p34 Table 8); measured | document: Richards `a` (tomato-072 p190, Ch 5.5) sets the potential, not the achieved mean; fruit setting from tomato-056 p53 | none; window 1.5-8 g kept | literature_independent, same_document |
| T10 (B) | as above | quantity: `fruit_mass_g` 75 g x dry-matter content from tomato-056 p165 | none | shared_source |
| T11 | Total DM produced 95-101 d after planting (= first anthesis) **197-1025 g m-2 at 2.1 pl m-2**, incl. picked leaves and harvested fruit, roots not measured (tomato-072 p27 Table 5; CSV row conditions) | dataset: S/B SLA records and the B leaf mass per area come from the same Ch 2 crops (tomato-072 p31) | **run at 0.47619 m2; aboveground produced DM = standing + harvested + removed - live roots at first anthesis + 98 d; evidence 93.8-488.1 g per plant; window 71.2-595.2 g.** Main: B 397-494 g (pass), S 682-708 g (fail); rx958 (B 353, S 670 g) not applicable (topped, last leaf day 117) | shared_source |
| T12dm@d120, @end; T12la@d120, @peak | TOMSIM partial sensitivities to global radiation from first anthesis, 2.5 pl m-2, 20 C, 8 fruits per truss: total aboveground DM 0.66 (days 1-60) / 0.89 (61-250), LAI 0.51 / 0.92, CGR 1.00 / 0.89; **simulation output** (tomato-018 p4 Table 2) | structure: S implements TOMSIM partitioning; `ground_area_m2` from the same page | the seed-started PAR 3/PAR 6 ratios are reported as model sensitivity, outside the literature count | model_sensitivity |
| T13dm, T13la | TOMSIM sensitivity to temperature: total DM -0.06 / -0.10 K-1, LAI -0.07 / -0.10 K-1, CGR -0.07 / -0.05 K-1, same settings (tomato-018 p4 Table 2), simulation output | as T12 | as T12. T13la currently passes at 1.015 with the warmer plant larger, against a negative mapped direction: the seed-started contrast cannot test the sign | model_sensitivity |
| **T12e, T13e** (new) | as T12/T13 | as T12 | **stage-aligned local perturbation**: identical runs to the baseline first-anthesis day, then `daily_weather` with PAR x1.1 / x0.9 or T +1 / -1 K from that day; central-difference elasticity (radiation) or relative change per K (temperature) of period-mean aboveground CGR, period-mean LAI and aboveground DM at the period end, periods 1-60 and 61-250 d after first anthesis (or season end); ground 0.4 m2; window = mapped value x[0.5, 2] with the mapped sign | model_sensitivity |
| T14 | No mapped single-plant evidence for the imposed multiplier [?] (audit section 7) | - | none | design_sanity |
| T15-*, T16-* | Structural rules [D] (audit section 7, amendment A1) | - | finite inputs, coverage count, `unavailable` when no week or window qualifies (review finding 6) | design_sanity |

## 4. Maize (Z1-Z6) and potato (P1-P6)

| Check | Published quantity, unit, stage, treatment, type (map, page) | Shared source | Correction | Class |
|---|---|---|---|---|
| Z1 | Total leaf number 17.27-19.76 by cultivar (n = 960), 16.40-21.10 over sowing dates, Xinxiang field, irrigated, 7.5 pl m-2, measured (maize-021 p4 Fig. 3); 4-7 leaves above the ear (maize-020 p2) | the output is `max_leaf_count` 20 [E] | counted once as a parameter check | parameter_check |
| Z2a | Area of leaves 1-4 = 9.8 x rank cm2 (maize-057 p3) | quantity: `leaf_area_linear_*` from the same row | lower bound > 0 for each of leaves 1-4 (the committed [0, 80] accepts zero areas) | shared_source |
| Z2b, Z2c | Largest leaf 855 cm2 at rank 13.8, width 4.5 (maize-052 p7); 639-816 cm2 for TLN 17-19 is a **model prediction** (maize-015 p7 Table 3) | quantity: Gaussian rank profile from maize-052 p7 | none | shared_source |
| Z3 | maize-041 p7 Table I: LAI 4.5 at **60 DAS and 20 pl m-2** (0.225 m2 per plant), Grignon, cv. Dea; no matched density, no peak, no thermal time | - | **re-matched [D]**: peak LAI **6.0 at 10.3 pl m-2**, P3790, Morris MN, about 58 d after planting, measured, raster read L? (maize-016 p12 Fig. 8). Run at 0.097087 m2, season-peak live leaf area; window LAI 4.0-9.0 (0.388-0.874 m2 per plant). maize-041 kept as unscored context (per-plant 0.29-0.49 m2 at 10 pl m-2) | literature_independent (L?) |
| Z4 | maize-020 p5 Table 1: 104-150 cm (inbred parents), 70-246 cm (F2:3 families) - inbreds, not a hybrid; window 1.2-3.2 m not derived from them | - | **re-matched [D]**: final plant height 210 cm, Pioneer 31H50 hybrid, irrigated, 7 pl m-2, Gatton, raster read L? (maize-006 p5 Fig. 3); height = internodes + peduncle + tassel (maize-006 p4). Model: **highest point of live culm (stem) and tassel organs**, not leaf tips; run at 0.142857 m2; window 140-315 cm | literature_independent (L?) |
| Z5a | Aboveground DM 24.15 Mg ha-1 at 79,000 pl ha-1 (305 g per plant), Lincoln, **Hybrid-Maize simulation**, 2323 MJ m-2 solar to maturity (maize-092 p7 Fig. 5) | `physiological_maturity_day` and ground area from maize-092 p6-7 | none; also a radiation mismatch (chamber PAR 6) | design_sanity (simulation output) |
| Z5b | Harvest index 0.49-0.54 measured, 33A14/33P67, irrigated, 6.9-11.3 pl m-2 (maize-032 p15 Table 5); 0.48 simulated (maize-092 p7) as context | document: kernel G5 8.7 mg d-1 (maize-032 p21, CERES coefficient from Jones & Kiniry 1986) | evaluated at the physiological-maturity event (no last-frame fallback); window kept | literature_independent, same_document |
| Z6a | Seed DM 0.29 g, seed supply 0.15 d-1: **GRAAL model parameters** (maize-009 p4 Table 1) | quantity: `propagule_release_rate_per_day` 0.15 from the same row | none | shared_source (model parameter) |
| Z6b | none: p4 gives seed mass and supply rate, no leaf share of seed carbon | - | **demoted**; seed-carbon tracing is not available in the frame output | design_sanity |
| T15-maize, T16-maize | structural [D] | - | as T15/T16 | design_sanity |
| P1 | Main-stem length 27.2 cm (Kennebec, chambers, potato-015 p12 Table 4); internode 1.6 / 2.3 cm TPS / seedling tuber (potato-004 p5 Table 2) | quantity: internode length records (potato-015 p12, potato-004 p5) | none | shared_source |
| **P1i** (new) | Plant height of **controls** 59 cm (induced, 10 h, 21/11 C) and 64 cm (non-induced, 16 h, 28/25 C), Katahdin, detached sprouts, growth chambers (potato-020 p20 Table 3.2); growth-regulator treatments (47-64 cm) excluded | none | maximum plant height, bintje only (vegetative propagule); window 39.3-96 cm | literature_independent |
| P2a, P2b | About 18 main-stem leaves, then sympodial; 32-38 leaves per stem system at 70-75 DAE (potato-002 p8) | quantity: `max_leaf_count` 38 and sympodial levels from the same rows | none | shared_source |
| P3 | "LAI 3 = full cover" at 4 pl m-2: a LINTUL-POTATO-DSS **model parameter** (potato-031 p3-4) | dataset: SLA 270 (potato-031 p3), ground area (p4), supply stop (p2) | none | shared_source (model parameter) |
| **P3i** (new) | Maximum LAI 2.0-4.0 (Danshakuimo, Norin No. 1), halved seed tubers, Hokkaido field, 75 x 40 cm (3.33-3.42 pl m-2), regression maxima of measured series (potato-062 p1) | none | season-peak live leaf area at 0.30 m2 (3.33 pl m-2), bintje only; window LAI 1.33-6.0 (0.40-1.80 m2). potato-027 p16 Table 13 (LAI 3.0-6.8, Iwama 1999 via review, density not stated) is context only | literature_independent |
| P4 | 650 degCd (base 0) emergence to 100% cover at LAI 3, 4 pl m-2, no stress: **model parameter** TSUM of LINTUL-POTATO-DSS, seed tubers (potato-031 p4) | dataset: as P3 | **restricted to bintje**; the three TPS keys (and their xfails) are removed: no TPS-specific evidence is mapped | shared_source (model parameter) |
| P5a (TPS) | Tuber DM 511.2 +- 7.8 g m-2, TPS D1, **6.7 plants m-2** (0.75 x 0.20 m, one plant per hole), Wageningen 2021, final harvest 2180 degCd, measured (potato-005 p12 Table 5; p2) | none | **run at 0.149254 m2**; tuber DM (standing + harvested) at season end; 76.3 g per plant; window 50.9-114.5 g | literature_independent |
| P5a (bintje) | no seed-tuber evidence: the cited values are TPS (potato-005) and a tuber RUE (potato-025 p10) | - | **demoted** until a seed-tuber tuber yield at known density is mapped (candidates in section 8) | design_sanity |
| P5b | Tuber DM content 19.6% (TPS D1; potato-005 p12 Table 5) | output = `fruit_dry_matter_fraction` 0.20 [E] | **counted once** as a parameter check | parameter_check |
| P6a | none (gradual supply rule, [E] rate transferred from maize-009 p4) | - | none | design_sanity |
| P6b | Mother tuber stops supplying at LAI 0.75 (potato-031 p2) | quantity: `mother_tuber_supply_end_lai` from the same row | none | shared_source |
| T15-potato, T16-potato | structural [D] | - | as T15/T16 | design_sanity |

## 5. Invariants, acceptance tests and the v2.3 seedling checks

| Check | Evidence | Shared source | Correction | Class |
|---|---|---|---|---|
| C1 (8 keys) | bookkeeping identity [D] | - | **max absolute daily residual** over every day (review finding 6) | invariant |
| A1 (ctest `[seedling-v22]`) | liveness rule [D] | - | - | design_sanity |
| A2 | cotyledon pair <= template blade; 0.9 cm2 floor at 20 C is the fallback-F1 trigger taken from A2-006 p20 (0.91-2.17 cm2) | trigger from the same range | - | design_sanity (diagnostic) |
| A3, A4, A5, A6, A8 | drawn = exported area; timing identity; F/B/maize/potato golden identity; pose identity; closure and determinism | - | - | invariant |
| A7 | 270 degCd count lag and stage at count | quantity: tomato-038 p11 | - | shared_source (design) |
| A9 | root:shoot 0.10-0.20 to first anthesis | quantity: 0.15 rule, tomato-072 p238 | - | shared_source (design) |
| `[seedling-v23]` ctests | hypocotyl lift, 5 cm at count, 33-54 deg, count/anthesis identity, maize sheaths | mirror the pre-registered checks below | - | invariant / shared_source |
| **T2s-a** | Plant height 9 cm (Exp 1) and 14 cm (Exp 2) of seedlings with 3-4 leaves, Ingar F1, greenhouse raising before LED treatments; measured (tomato-011 p5); leaf-count criterion not stated | none (tomato-011 sets no parameter) | none; drawn height on the day the 4th leaf is counted | literature_independent |
| **T2s-b** | Stem length 15.7-21.3 cm at 5.0-5.3 leaves, 21 d after germination, plug raising at Sakai lowland (38.1/25.5 C) or Kawakami highland (31.4/16.4 C), 22% shade; measured (tomato-060 p3 Table 1) | none (tomato-060 p3 also gives NL1 vs night temperature, an alternative record that does not set stem length) | none; hot raising is a stretch-promoting treatment the chamber does not reproduce (flag) | literature_independent |
| T2s-leaf5 | leaf counted at >= 5 cm (tomato-038 p6, p11 Fig. 6A) | quantity: the same rule defines the count and the 270 degCd lag | none | shared_source |
| T2s-angle | petiole-stem angle 36-57 deg (tomato-044 p5 Fig. 1B), 49-55.5 deg (tomato-013 p63 Fig. 2) | quantity: young-leaf elevation 43.5 deg [D] is the midpoint of the same range (every variant returns 43.5) | none | shared_source |
| Z-early-tips | 45.5-55.5 degCd per tip from emergence to 5 tips (maize-018 p7 Table 3a), measured | quantity: `leaf_tip_phyllochron_degC_day` 50 [D] is the midpoint of the same rows | none | shared_source |
| Z-early-h4, -h8 | Canopy height 0.09 / 0.20 m at leaf stage 4 / 8, **synthetic stand** (simulation output of the España maize model), 7.14 pl m-2; height definition unresolved (maize-037 p14 Table III) | document and model: the vertical-leaf rule comes from the same model (maize-037 p5-6) | **demoted** | design_sanity (simulation output) |
| Z-early-vertical | three youngest leaves vertical (maize-037 p5-6), a model rule | quantity: 85 deg rule and count from the same page | none | shared_source |
| Zs-sheath2, -sheath6 | Sheath length 7-9 cm rank 2 (maize-060 p5 Fig. 3); 17.2-19.5 cm rank 6 (maize-061 p4 Fig. 1c) | quantity: sheath-by-rank record from the same figures | none | shared_source |

## 6. Headline metric for the paper [D]

**Independent Literature Agreement (ILA).** Over all scenario checks whose manifest record has
`classification: literature_independent`, `counted_in_headline: true`, measured evidence, an applicable scenario and a key that is
not in the probe's calibrated set:

    ILA = (distinct outcomes inside the window) / (distinct applicable outcomes)

An `unavailable` measurement counts in the denominator as outside. ILA is always published with:
1. the number of evidence contrasts, how many have every outcome inside and how many at least one;
2. the scenario-check count (k / n) and the per-variant split (F, B, S are different models);
3. two sensitivity lines: without `same_document` contrasts, and without raster-read (L?) evidence;
4. the regression-suite statistic (all assertions) with its build and date, labelled as such;
5. the parameter checks (one line each) and the in-sample consistency checks as separate tables, never added to ILA.

The report must state the executable fingerprint, the manifest version and the classifier output used, and generate every count
from the manifest (review findings 9 and 13).

## 7. Estimate of the new headline

Inputs: (a) `.claude/worktrees/v22-seedling/out/logs/v22fix_plaus.json` (v2.2 = main model; reproduces 108/136 with the committed
classifier) for unchanged quantities (T10-S, Z5b); (b) scratch runs of `.claude/worktrees/v22-seedling/out/install/msvc/bin/cropsim.exe`
(sim sources identical to `45b101f`; nominal values reproduce the archive) for every redefined or new quantity; (c)
`.claude/worktrees/v23-geom/out/baseline/after_reclass.json` and `cropsim_after.exe` with the v2.3 templates for the pending branch.
The scratch runs are an estimate, not a result; the implementation regenerates the count.

| Contrast | Main (v2.2) values | Inside / applicable |
|---|---|---|
| T5i tomato-010 p3 (LAI 1.8-5.1) | F 3.13-4.08, B 3.10-4.05; S 5.17 / 5.22 / 5.66 (calypso, counter, merlice); calypso_long_cycle S 4.99 is calibrated | 8 / 11 |
| T6 tomato-072 p165 controls (7.27-23.25 g m-1) | S 22.95 (calypso = long cycle), 21.64, 16.69 | 4 / 4 |
| T10-S (1.5-8 g) | 5.66, 5.19, 5.16, 4.69, 4.55 | 5 / 5 |
| Z3 maize-016 p12 (LAI 4.0-9.0 at 10.3 pl m-2) | F 8.90, B 9.14, S 7.55 | 2 / 3 |
| Z4 maize-006 p5 (140-315 cm, culm + tassel) | F 218, B 216, S 216 | 3 / 3 |
| Z5b maize-032 p15 (0.35-0.60) | F 0.373, B 0.374, S 0.606 | 2 / 3 |
| P1i potato-020 p20 (39.3-96 cm) | 72.5, 71.9, 71.9 | 3 / 3 |
| P3i potato-062 p1 (LAI 1.33-6.0 at 3.33 pl m-2) | 3.24, 3.25, 3.23 | 3 / 3 |
| P5a-TPS potato-005 p12 (50.9-114.5 g at 6.7 pl m-2) | F 240, B 240 (potential), S 36.5 | 0 / 3 |

**Main (v2.2): 30 / 38 scenario checks, ILA 27 / 34 distinct outcomes, 9 contrasts (5 all inside, 8 at least one).** Per variant
(scenario checks): F 9/10, B 8/10, S 13/18. Without same-document contrasts (T6, T10-S, Z5b): 19 / 26 scenario checks, 17 / 23
distinct. Without L? evidence (Z3, Z4): 25 / 32 scenario checks.

**With v2.3 (pending, `v23-geom`):** the nine contrasts keep the same outcomes (T5i F/B 3.14-4.13; Z3 S 0.852 m2 per plant, LAI
8.77; Z4 culm + tassel unchanged at 2.16-2.18 m; v2.3 `height_m` reaches 2.73-2.84 m only through vertical young blades), plus
T2s-a 15/15 (12.5-13.3 cm in 9-14) and T2s-b 0/15 (12.6-13.4 cm against 15.7-21.3): **45 / 68 scenario checks, ILA 36 / 49
distinct outcomes, 11 contrasts (6 all inside, 9 at least one).** The v2.3 probe has not been run on T5i/T6; the count assumes the
main result.

**Against 108/136.** The old figure fell into: C1 8/8 (invariant), P5b 6/6 and Z1 3/3 (parameter checks, one line each), Z6b 1/1
(design), T8a 5/5 + T8b 2/2 + T9 4/4 (shared source, model assumptions), T5min 8/10 + T5max 8/13 (shared source, replaced by
T5i), T11 4/9 (shared source; corrected B 4/4 inside 71-595 g, S 0/4 at 682-708 g), T12dm 5/10 + T12la 10/10 + T13dm 0/5 + T13la
5/5 (model sensitivity), Z5a 3/3 (simulation output), P3 5/6 and P4 3/6 (model parameters; P3i and seed-tuber P4 replace them),
P5a 5/6 (TPS re-matched 0/3, bintje demoted), T6 10/10 (now one stage-aligned check, 4/4), T10-S 5/5, Z3 3/3 (now 2/3), Z4 3/3
(now 3/3), Z5b 2/3, plus the new P1i 3/3.

Side results of the corrected definitions (outside ILA): T7 produced ratio S = 0.7000 at days 100 and 150 (in-sample by
construction; the five T7@d150 xfails go); T4a at the 0.5 cm criterion S 21-24 leaves (fails 9-20), F/B 14-15 (19-21 in v2.3);
T11 corrected as above.

## 8. Implementation notes and follow-ups (for the Sonnet agent)

1. Load `tests/plausibility/evidence_manifest.yaml`; every check key must match exactly one record (`key_pattern` + paramsets +
   variants); a key without a record or a record without keys fails the suite. Classification, headline inclusion,
   applicability and windows come from the manifest, not from `IN_SAMPLE`/`CALIBRATED` dictionaries.
2. Add scenarios: ground areas 0.47619 (tomato), 0.097087 and 0.142857 (maize), 0.30 and 0.149254 (potato); the stage-aligned
   `daily_weather` perturbation for T12e/T13e (the CLI accepts `environment.daily_weather`, `core/src/sim/config.cpp`).
3. Add frame views: main-axis stem dry mass and path length (+ hypocotyl), leaf drawn length per organ, picked-leaf dry mass,
   culm + tassel top, live root DM.
4. Implement section 2.4 (exceptions, side, coverage, daily C1) and the probe of section 2.6; regenerate
   `CALIBRATED_KEYS` into the manifest's `calibration.calibrated_keys` block with the fingerprint.
5. Correct the stale rationales flagged by the review (Merlice T4b "S passes at 0.07 m2", T4c "S passes 3.7-5.5 g").
6. Follow-ups, not part of this re-specification: map a seed-tuber tuber DM at known density for P5a-bintje (candidates:
   potato-012 SPAR Kennebec 12 pl m-2, potato-026 per-plant yields; page check required); verify on tomato-072 pp. 157-160 whether
   the Ch 5.2 experiments overlap the Ch 2 crops (would move T6 from same_document to shared_source); the provenance checker and
   golden-capture findings (review 8, 12) are separate work.
