# Re-baseline proposal 2026-12 (track E: baseline model plausibility, model version 2)

Status: ADOPTED 2026-12-04 (track E4, section 7). The text below is the candidate proposal as reviewed; the v1 golden files were not changed.
This revision answers the follow-up review (`docs/science/TRACK_E_REVIEW.md` F.0-F.8) with coordinator option (a): P0-5 is met with
mapped organ sink potentials, the reserve is bounded and visible, and the review fixes F2-F7 are applied.

## 1. What changed and what did not

| Item | State |
|---|---|
| Model version 1 (`model_profile.version` 1 and every unversioned spec) | Frozen. Same daily hashes, same template hash, same embedded template. `daily-hashes-msvc.json` and `weather-checkpoint-v2.json` are byte-identical and their tests pass. Version 1 frames are unchanged; `metrics()` (CLI `metrics`, `cs_sim_metrics_json/table`) adds the reserve columns for every version, so `cs_sim_metrics_table` and the CLI CSV gain (appended) columns for version 1 as well; consumers that read by position are unaffected (B-track changelog item). |
| Model version 2 | Selectable per run through `model_profile.version: 2`; a versioned spec (`run_spec_version` 2) without `model_profile` resolves to version 2. Version 2 adds frame fields only when selected (`thermal_age`, `elongation`, `potential_area` per organ; `seed_pool_dry_g`, `sink_satisfaction`, `seed_supply_ended`, `nonstructural_reserve_dry_g`, `total_dry_matter_g` per day). |
| App-facing outputs | `cs_sim_metrics_table` gains `nonstructural_reserve_dry_g` and `total_dry_matter_g` (gDM); `cropsim metrics --csv` appends `dry_biomass_g`, `nonstructural_reserve_dry_g`, `total_dry_matter_g`; Unity comparison labels EN/HU. |
| W4 research kernels, `core/models/yield/**`, `core/models/coupling/**` | Untouched (main merged in at 0623d66, C6a WOFOST, and cd95461; their tests pass). |
| Candidate hashes | `tests/data/single_plant/baseline/daily-hashes-msvc-v2-candidate.json`, written by `capture_baseline_v2_candidate.py` (nine cases, version 2) from a clean committed build of this branch. |

## 2. Changed series (version 2 against version 1)

Every one of the nine golden cases changes under version 2, by design:

| Case | Reason |
|---|---|
| tomato/rx958_managed_reference F, B | Architecture: logistic internode elongation with tip shift (tomato-038), first-leaf lag 270 degCd (mapped, tomato-038 p11 Fig. 6A), rank-dependent leaf length ramp [C], thermal leaf lifespan with truss-linked picking, cotyledons in `leaf_area_m2`, young-radius stem ramp, anthesis delay 12 d [C] (was 25). |
| tomato/rx958_managed_reference S | All of the above plus the S version 2 sink model (section 3, TOMSIM). |
| potato/bintje F, B | Architecture: 18-leaf main stem capped by the terminal inflorescence, then successive sympodial levels of 5, 6, 3 and 6 leaves (potato-002 p8; 38 leaves per stem system at most), thermal root ontogeny, stem height 0.74 m (was 1.86 m). |
| potato/bintje S | Plus the S version 2 sink model (LINTUL-POTATO tuber sink, leaf area by rank). |
| maize/modern_hybrid F, B | Architecture: leaf-1 size fix, Gaussian rank-dependent leaf area (maize-052 p7, maize-057 p3), thermal internode elongation. |
| maize/modern_hybrid S | Plus the S version 2 sink model (kernel G5, gradual seed release 0.15 d-1, maize-009 p4). |

## 3. Method: reduced-dm S version 2 (`core/src/sim/resources_v2.cpp`)

1. **Supply** = free reserve + propagule release (k_seed 0.15 d-1 x pool, maize-009 p4; mother tuber latched stop at LAI 0.75, potato-031 p2) + net production (Beer-Lambert interception x net RUE x stress; no separate maintenance term, `respired_dry_g` stays 0).
2. **Sink strength of every organ = its potential growth rate from a mapped organ potential**, never from the B blade growth, the B area cap or `fruit_mass_g`:

   | Crop | Organ | Potential growth rate | Source |
   |---|---|---|---|
   | tomato | fruit | dW/dt of the TOMSIM Richards curve on the fruit stage s: a b (1+e^{-b(s-c)})^{1/(1-d)} / ((d-1)(e^{b(s-c)}+1)), a 0.138 g, b 4.34, c 0.278, d 1.31 (about 0.19 g d-1 at its maximum, 6.6 g DM final at full supply and 20 C) | [M] tomato-072 p190 eqn 5 |
   | tomato | vegetative unit (3 leaves + internodes) | 2.96 x one fruit's rate at the unit's own stage; the stage advances at the fruit development rate (de Koning clock) from leaf appearance; each phytomer carries 1/3 | [M] tomato-072 p152-153, p191 eqn 6 |
   | tomato | leaf : stem within the unit | 7 : 3 (produced dry matter) | [M] tomato-072 p33 |
   | all | roots | 15% of the aboveground vegetative sink (tomato); 20% (potato, SUBSTOR) | [M] tomato-072 p238; [M] potato-035 p4 |
   | maize | kernel | G5 8.7 mg kernel-1 d-1 after a 170 degCd lag from silking (temperature-independent use [E]) | [M] maize-032 p21, p9 |
   | maize | leaf | mapped blade-area rank profile x mapped LMA | [M] maize-052 p7, maize-057 p3, maize-004 p8 |
   | potato | tuber | LINTUL-POTATO rgr_tb x E_T x W_tb, rgr 0.37 d-1, W_tb >= W_tb0 1 g m-2 shared by the tubers, E_T trapezoid 2/19/21/26 C | [M] potato-033 p58 eqn 3.1a (growth rate of the sink only; allocation uses the generic proportional R rule, not LINTUL's f_tb = P_tb/(dW + P_tb), eqn 3.1d [D]), p59, p123, p55, p95, p117 (L?) |
   | potato | leaf | final area by rank of one stem system (L1-L32; L2 interpolated [D], ranks above 32 use L32 [E]) x expansion fraction x main stems per plant | [M] potato-002 p8 Fig. 3.8; axes_per_propagule 3 [E] (seed tuber), 1 [L] (TPS) |
   | maize, potato | stem | 0.3-0.43 x leaf sink (stem_to_leaf_sink_ratio) | [E] |
   | all | cotyledons | template cotyledon expansion x reference LMA (no mapped potential) | [E] |

3. **Allocation**: every sink receives R x its rate, R = min(1, supply / total demand) (TOMSIM f_i = S_i / sum S, tomato-072 p189 eqn 1; GRAAL, maize-009 p12 Eqs. 33-34). **Leaf area = S leaf carbon x SLA(light)** with no cap by the B blade; a source-limited leaf stays permanently smaller, a sink-limited one follows its mapped potential.
4. **Reserve rule.** Surplus stays in the free reserve and is available the next day (TOMSIM, tomato-072 p189). It is bounded at **30% of the leaf dry mass**: [M] for tomato (TOMGRO end-product feedback "if starch storage exceeds 30% of leaf weight, net assimilation is reduced to meet sink demand", tomato-065 p3; consistent with TOMSIM's simulated store 170-420 mg g-1 vegetative DW against measured starch 140-590, tomato-072 p195), [E transfer] for maize and potato. Above the bound the propagule release is reduced first (demand-driven mobilisation [E]), then net assimilation; the downregulated production is never assimilated, so nothing is discarded and the conservation identity (seed source + assimilated = standing + harvested + removed + respired + reserve) closes to 1e-12 in every S run (C1).
5. **Visibility.** `nonstructural_reserve_dry_g` = free reserve (without the unmobilised propagule pool) and `total_dry_matter_g` = standing structural DM + free reserve, per day in v2 frames, in `metrics()`, the CLI CSV and `cs_sim_metrics_table`. The benchmarks are still scored on structural DM as first committed; every result also carries `value_incl_reserve` / `pass_incl_reserve`, shown in report table 1c.
6. **Removed**: the potato harvest-index ramp and cap (`harvest_index_target`, `storage_sink_ramp_degC_day`; review F4 is therefore moot), the earlier `min(area, potential_area)` area cap, the unbounded reserve.
7. **Kept from the previous round**: source-dependent tomato fruit set (tomato-056 p53 eqn 3.3.2, PFS p50, at most 10 fruits p187); a single-harvest crop stops growing and assimilating at its harvest; the latched mother-tuber stop.

Architecture version 2 (`core/src/sim/development_v2.cpp`, shared by F, B and S) is unchanged from the previous round except: S live leaf area follows the blade's thermal lifespan as a relative daily change, so the S canopy now also senesces after a single harvest and after the last truss (review non-blocking item); tomato S leaves carry the TOMSIM unit stage; the golden-angle sympodium azimuth 2.399963 rad is the record `sympodium_azimuth_step_rad` [D] (review F7).

### 3.1 S versus B under nominal conditions (20 C, PAR 6 MJ m-2 d-1)

| Run, day | B live LA (m2) | B DM produced (g) | S live LA (m2) | S DM produced (g) | S free reserve (g) | S sink satisfaction R |
|---|---|---|---|---|---|---|
| tomato calypso d60 | 0.31 | 20.9 | 0.19 | 9.8 | 0.00 | 0.82 |
| tomato calypso d90 | 0.84 | 93.9 | 1.26 | 141.4 | 7.97 | 1.00 |
| tomato calypso d120 | 1.43 | 234.5 | 2.76 | 355.3 | 0.00 | 0.66 |
| tomato calypso d211 | 1.22 | 658.9 (fruit 498) | 1.95 | 987.6 (fruit 617) | 0.00 | 0.75 |
| maize d90 | 0.88 | 179.2 | 0.85 | 83.5 | 0.00 | 0.59 |
| maize d120 | 0.80 | 263.3 (grain 96) | 0.76 | 161.9 (grain 91) | 0.00 | 0.75 |
| potato bintje d90 | 0.86 | 228.5 | 0.86 | 171.8 | 0.00 | 0.08 |
| potato bintje d140 | 0.04 | 257.2 (tubers 240) | 0.01 | 251.7 (tubers 189) | 0.00 | 0.00 |
| potato TPS d100 | 0.57 | 214.5 | 0.07 | 12.0 | 0.00 | 0.23 |

Mechanisms: **(1) seedling.** B organs follow their template potentials with no carbon budget; S starts from the seed reserve (tomato 3 mg, maize 0.25 g, TPS 0.7 mg) and is source-limited, so it is behind B until canopy closure (tomato d60: 9.8 vs 20.9 g). The tomato seedling also stalls during the first-leaf lag (no mapped sink; section 4). **(2) Sink-limited young tomato.** From about day 65 to 100 the TOMSIM vegetative units and the few young fruits demand less than the supply (R = 1, reserve at its bound); leaves then grow at the full unit potential and become larger than the B blades, so S LAI reaches 6.9 against B's 3.6. TOMSIM's own LAI was also over-predicted (6.8 simulated vs 3.9 measured, one fruit-pruning treatment), but tomato-072 p247 attributes that to a strong overestimation of SLA over the whole experimental period, not to a missing canopy-level limit; map row "simulated vs measured final LAI in Exp 3 pruning treatment"; the SLA cause is in the p247 text, Fig. 7A. The actual drivers in S at the day-120 peak (2.76 m2, R = 0.66, so supply covers 66% of demand and the canopy is not confined to the sink-limited window) are the vegetative-unit sink (about 2.8 g d-1 at 20 C, comparable to TOMSIM's calibrated 2.8 g d-1, p191), SLA 334 cm2 g-1 from an interpolation with [E] light thresholds (`sla_par_low/high_mj_m2_day`), and the RUE-LAI feedback (review 3, R1). **(3) Fruit-loaded tomato.** From day 100 S is source-limited (R 0.66-0.75); fruit takes 62% of the season's dry matter (B 76%). **(4) Maize.** Kernels fill at G5 with R 0.6-0.75 while the vegetative organs stopped with the last leaf; S produces less than B because its seedling is source-limited at 6 MJ PAR. **(5) Potato.** The exponential LINTUL tuber sink makes R fall to 0.08 by day 90 and nearly all new carbon goes to tubers; the leaf-area-by-rank canopy (largest leaves on old ranks) senesces earlier than B. The TPS plant tuberises at the inherited day-35 prior while it weighs about 0.05 g and its canopy never builds.

## 4. Benchmark outcome (385 checks)

| Evidence category (passing / total) | v1 | v2 previous round (a3e1ce0, re-tagged per review F2) | v2 this round |
|---|---|---|---|
| **independent and not dependent on the amended T15/T16 rules** | 93 | 120 | **113** |
| independent, with literature evidence only (T14/T15/T16 excluded, see below) | see report | not recomputed | **109 / 140** |
| independent | 101 / 181 | 147 / 177 | 120 / 181 |
| in-sample | 32 / 150 | 146 / 156 | 134 / 150 |
| calibrated [C] | 11 / 54 | 40 / 52 | 42 / 54 |
| pass only under the amended T15/T16 rules (A1) | 8 | 27 | 7 |
| all checks | 144 / 385 | 333 / 385 | 296 / 385 |

The independent count is the headline; 296 / 385 must not be quoted without this table.

**Independent checks without literature numbers (track E review 3, N6).** T14 (5 checks), T15 (18) and T16 (18) are tagged "independent" because no parameter was tuned to them, but they are design/consistency checks (stress multiplier [D], liveness and smoothness rules [D]) with no literature numbers. They are not re-tagged; the table above is unchanged. Without them the independent count is 109 of 140 (113 -> 109 not dependent on A1; 120 -> 109 in all), i.e. 41 checks of which 11 pass (4 of those not dependent on A1). Quote 109 when only checks backed by a literature number count.

**Fragile pass.** Maize Z5a passes at 150.04 g against the 150 g bound and flips to a fail if the [E transfer] maize reserve bound is 0.2 of leaf DM (0.4 and no bound also pass, so 0.30 was not tuned). Treat it as an edge pass, not as agreement. The previous round's numbers reproduce the review's corrected accounting (147 / 120 / 146 / 40). Category tags (review F2): P2b is in-sample (potato-002 p8); T10-B is in-sample (fruit_mass_g, tomato-056 p165) while T10-S is now independent (TOMSIM potential, tomato-072 p190); calibrated checks outside T4 are those that flip when a [C] record is reverted on the current model (probe `tests/plausibility/probe_calibration.py`: `anthesis_delay_days` 12 -> 25 and the leaf-rank ramp off): T5min calypso/calypso_long_cycle/counter/merlice S, T5max-merlice F/B, T9-rx958-S, T11-merlice-B, T3@440-merlice-B. In the previous round the probe also flagged T13la calypso/calypso_long_cycle/counter S and T5max-merlice-S; with the new S they no longer depend on the delay (T5max-merlice-S fails anyway).

Why the independent count fell (147 -> 120): the previous S drew its organ sizes from the B potentials, so S inherited B's plausible canopy. With mapped potentials S has three new systematic tomato failures, each documented: the seedling stall in the first-leaf lag (T15 x 13, T3), the large S canopy (unit sink, SLA 334 cm2 g-1 with [E] light thresholds, RUE-LAI feedback; T5max x 5, T11 x 5, T16 rise x 10), and the standing leaf:stem ratio after picking (T7@d150 x 5, in-sample). Against the previous round 42 checks newly fail and 5 newly pass: T5min-rx958-S, T9-rx958-S (calibrated), T12dm@end-calypso-S, T13la-merlice-S and Z5a (at its edge, 150.0 g).

Remaining failures (89, all strict xfail with written, sourced reasons in `tests/plausibility/known_failures.py`; documenting a failure does not make it acceptable):

- tomato S seedling: T15 nominal/cool x 10, warm x 3 (no assimilation in the week after cotyledon expansion: TOMSIM's domain starts at first anthesis, tomato-072 p192, and no mapped sink exists before leaf 1); T3@440/@690 x 10.
- tomato S canopy: T5max x 5 (LAI 6.5-7.3), T11 x 5 (595-609 g), T16 nominal/warm x 10 (exponential LA rise at LAI 0.5-1.5, about 0.12-0.15 d-1); T7@d150 x 5.
- tomato S contrasts: T12dm@d120 x 5, T12dm@end x 3, T13dm x 5 (1.57-1.85; 1.68-1.76 including the reserve: the 16 C plant spends 65 days at the reserve bound with downregulated assimilation), T14 x 5.
- tomato B/F geometry: T4c x 10, T4b-merlice x 2, T5min-rx958 F/B (the rx958 architecture stops at truss 10 plus two leaves on day 117 and picking leaves five leaves; it is not topped at day 91, review F.6 corrected).
- maize S: Z5b 0.606 (Z5a now passes at 150.0).
- potato: T15/T16 bintje S (haulm senescence before maturity), P6b bintje S (26.7% of the tuber unmobilised with demand-driven mobilisation, in-sample), P3/P4/P5a TPS (P4 also B/F). The TPS cause is the inherited Bintje tuber-initiation prior plus the exponential LINTUL tuber sink on a 0.7 mg seedling; the harvest-index ramp of the previous round was not the cause (review F.6 corrected).

Test-definition amendment A1 (audit section 7, dated 2026-12-04 [D]): T15 uses assimilation only; maize/potato windows end at maturity or harvest; the T16 rise rule uses LAI >= 0.5 at the window start **instead of** "after day 60". The code now matches that text (review F6: the previous code required both). No window was widened and no value was chosen to pass a benchmark in this round.

Key values (version 1 -> previous round -> this round; `!` = fails):

| Id | Case | Quantity | v1 | v2 prev. | v2 now | Window |
|---|---|---|---|---|---|---|
| T3@1035 | calypso S | dry matter (g) at 1035 degCd | 1.74! | 31.4 | 42.9 | 25-150 |
| T4c | calypso S | DM at first anthesis (g) | 0.48! | 8.18 | 5.50 | 0.7-16 |
| T5max | calypso S / B | max leaf area (m2) | 0.38! / 1.63 | 1.46 / 1.47 | 2.80! / 1.47 | 0.6-2.0 |
| T9 | calypso S | fruit share after first harvest | 0.63 | 0.84 | 0.68 | 0.50-0.85 |
| T10 | calypso S | DM per harvested fruit (g) | 0.52! | 4.20 | 5.23 | 1.5-8 |
| T11 | calypso S / B | DM produced 95-101 d after anthesis (g) | 34! / 407 | 473 / 402 | 601! / 402 | 60-500 |
| T12dm@d120 | calypso S | DM ratio PAR 3 / PAR 6 | 0.008! | 0.31! | 0.26! | 0.40-0.75 |
| T12la@peak | calypso S | LA ratio PAR 3 / PAR 6 | 0.002! | 0.58 | 0.69 | 0.35-0.85 |
| T13dm | calypso S | DM ratio 24 C / 16 C | 0.12! | 3.23! | 1.85! | 0.4-1.5 |
| T14 | calypso S | DM ratio water 0.6 / N 0.8 | 0.028! | 0.38 | 0.30! | 0.35-0.75 |
| Z5a / Z5b | maize S | aboveground DM (g) / harvest index | 0.17! / 0! | 141! / 0.63! | 150 / 0.61! | 150-450 / 0.35-0.60 |
| P3 / P5a | bintje S | peak leaf area (m2) / tuber DM (g) | 0.51 / 56! | 0.98 / 167 | 0.93 / 190 | 0.5-1.6 / 80-350 |
| P3 / P5a | TPS S | peak leaf area (m2) / tuber DM (g) | 0.04! / 1.1! | 0.40! / 32! | 0.07! / 34! | 0.5-1.6 / 40-250 |

### 4.1 Open follow-ups (recorded, not implemented)

- **Tomato S seedling sink before the first leaf (review 3, N1).** Between cotyledon completion (about day 12) and leaf 1 (about day 26 at 20 C) S has no sink, and the 30% reserve bound on about 3.2 mg of leaf DM stops assimilation for 10-19 days in every tomato S run (T15 x 13, T3). Needed before E4/G1, because an unprofiled versioned spec selects version 2. Candidate fixes, to be recorded [D] when chosen: start each leaf's sink at initiation on the template `leaf_initiation` clock rather than at appearance, or add an [E] hypocotyl/root sink before leaf 1; then rerun the probe and the tags.
- **Potato leaf area drawn on one stem (review 3, N4; adopted in section 9).** The potato S leaf carbon is for 3 main stems (`axes_per_propagule` 3 [E]) but is drawn on one stem system, so drawn leaves are about 3x the mapped area (display clamp 2x length). Documented [D]; mention it in the app notes.

## 5. Decisions and provenance recorded

- [D] Version 2 is new and selectable; version 1 is frozen; versioned specs default to version 2.
- [D] P0-5 met with mapped sink potentials (coordinator option (a)); the cost is an honest set of failures where the mapped models (TOMSIM, LINTUL) are used outside their validated domain (seedling, sink-limited young crop).
- New records: `vegetative_unit_to_fruit_sink_ratio` 2.96 [M tomato-072 p152-153, p191]; `fruit_potential_richards_a_g/b/c/d` [M tomato-072 p190]; `reserve_max_fraction_of_leaf_dm` 0.30 [M tomato-065 p3, tomato-072 p195; E transfer for maize, potato]; `kernel_potential_growth_mg_per_day` 8.7 [M maize-032 p21; temperature-independent use E]; `kernel_growth_lag_degC_day` 170 [M maize-032 p9]; `tuber_relative_growth_rate_per_day` 0.37 [M potato-033 p59, p123]; `tuber_initial_dry_mass_g_m2` 1.0 [M potato-033 p55, p95]; `tuber_growth_temp_*` 2/19/21/26 C [M potato-033 p117, L?]; `leaf_final_area_by_rank_cm2` [M potato-002 p8; L2 interpolated D; ranks above 32 E]; `root_sink_fraction_of_aboveground_vegetative` potato 0.2 now [M potato-035 p4]; `sympodium_azimuth_step_rad` 2.399963 [D]; unit `mg_per_day`.
- Values that could not be sourced and stay [E]/[?]: demand-driven propagule mobilisation [E]; the reserve bound for maize and potato [E transfer]; maize/potato stem-to-leaf sink ratio [E]; cotyledon sink (template expansion) [E]; temperature independence of G5 [E]; TPS tuber-initiation day (Bintje prior) [E]; potato main stems per seed tuber 3 [E]; leaf lifespan and decline [E]; no mapped sink for the tomato seedling before the first leaf [?]; no mapped tomato canopy RGR [?].
- [C] records (unchanged): `anthesis_delay_days` 12 (T4a-c), `leaf_rank_first_length_fraction` and `leaf_rank_full_size_rank` (T4b/T4c); their dependent checks are counted as calibrated (section 4).

## 6. Test changes forced by version 2 (not golden files)

- `tests/cpp/sim/test_management_events.cpp`, `tools/py/tests/test_management_acceptance.py`: reference specs pin `model_profile.version` 1 (version 1 organ ids and day-29 geometry).
- `tests/cpp/sim/test_run_spec_contract.cpp`: the invalid-version probe uses 3. `tests/data/single_plant/contracts/expected-resolved.json`: the potato fixture without an explicit profile resolves to version 2.
- `tests/plausibility/test_guards.py` (latched supply stop, no growth after the single harvest); `tests/plausibility/probe_calibration.py` (review aid, not a test).
- `data/schema/units.yaml` and the generated `crop_template.schema.json` gained the units `MJ_per_m2_day` and `mg_per_day`.

## 7. E4 adoption and change log (2026-12-04, deliberate re-baseline)

| Item | Change |
|---|---|
| Version 2 goldens | `daily-hashes-msvc-v2-candidate.json` is promoted to `tests/data/single_plant/baseline/daily-hashes-msvc-v2.json` (status "approved 2026-12-04"; `capture_baseline_v2_candidate.py` renamed `capture_baseline_v2.py`). A fresh Release build of the merged tree (main d4a6a67) reproduces every one of the nine series; `test_model_version_2_golden_hashes` (9 cases) guards them. Rerunning the capture script is a deliberate re-baseline and must be logged here. |
| Version 1 | Frozen. `daily-hashes-msvc.json` and `weather-checkpoint-v2.json` are unchanged and pass. The crop templates are byte-identical to the merged tree, so the version 1 template hash is unchanged. |
| Defaults and profiles | The six scenario-pack examples (`examples/single-plant/*.json`) and every new scenario made in the Unity app (`ScenarioModel.Create`, `SetProfile`) select `model_profile.version` 2 for F, B and S (`ScenarioModel.ProfileVersion`); the editor accepts versions 1 and 2, so saved version 1 scenarios still load and replay. Yield profiles (Y) stay at version 1 (their schema allows only 1). A versioned spec without `model_profile` already resolved to version 2; an unversioned spec stays version 1. |
| Topping example | `topped.json` tops on day 70 (was 43). Under version 2 the first inflorescence appears on day 45 and the fourth on day 67, so the old day 43 predates every truss; at day 70 four trusses exist and keep developing. The topping lesson and its EN/HU labels follow. |
| Data validation (repair) | The merged tree failed `tools/py` validation: the version 2 block cited ten registered maps (tomato-017, tomato-018, tomato-065, potato-015, potato-035, maize-004, maize-009, maize-032, maize-052, maize-057) that were not in `data/sources/sources.yaml`, and three rank fields carried an area dimension. Entries added with status `mapped`; `leaf_area_rank_peak_position`, `leaf_area_rank_width` and `leaf_area_rank_linear_until` are counts (`schemagen.py`, schema regenerated); the checker no longer requires version 2 block sources in the template `sources` list, because that list is part of the frozen version 1 template hash. |
| Tests adapted to version 2 behaviour | `test_single_plant_workflow.py`: profile version 2; cotyledons count in `leaf_area_m2`; light levels identical only before emergence (the seed-supplied cotyledons use the light-dependent SLA) and the first-source assimilation scales with the cotyledon area; topping day 70 and the ripe fruit of all four opening trusses. |
| Counts | ctest 243 of 243. Plausibility suite (385 checks): 296 pass in version 2, 144 in version 1, as in the merged report; the 89 strict xfail reasons are unchanged. See section 8 for the final pytest total. |
| Not done | Review 3 N1 (tomato S seedling stall, T15 x 13, T3) is not fixed here: fixing it changes the v2 series and the 296/385 count and needs its own re-baseline. The released app shows a tomato S seedling that assimilates nothing for 10-19 days after cotyledon expansion (S profile only). N4 (potato S leaves drawn on one stem system, about 3x the mapped area) is unchanged. Both are listed in the release note. |

## 8. E4 verification (2026-12-04, clean Release build of the adopted tree, `msvc` preset)

- ctest: 243 of 243 pass.
- `tools/py/tests` plus `tests` (pytest, `CROPSIM_NATIVE_EXE`, worktree package on `PYTHONPATH`): 740 passed, 13 skipped, 89 xfailed, no failure (731 in the merged review plus the nine version 2 golden tests).
- Plausibility benchmarks (`tests/plausibility/run_benchmarks.py`): 296 of 385 in version 2, 144 of 385 in version 1.
- C# functional checks (`tools/dotnet/CropSim.Core.Tests`): 77 of 77.

## 9. v2 potato N4 adoption (2026-12-04)

Deliberate potato-only re-baseline (model version 2 -> version 2 with potato N4). Source: the N4 part of the v2.1 candidate (`docs/science/V2_1_REVIEW.md` on branch `worktree-agent-ac995e32760b47df4`), extracted without the tomato seedling sink (N1), which is NOT adopted here. Tomato and maize are untouched. Goldens captured from the clean commit `5bcf7bb` (git_dirty false, Release, msvc). `daily-hashes-msvc-v2.json` changes for the three potato series only; `daily-hashes-msvc.json` (version 1) is unchanged.

**Plausibility counts (385 checks, no window changed), before -> after: no check changes outcome.** Literature-backed independent (T14-T16 excluded) **109 / 140 -> 109 / 140**; independent (all) 120 / 181 -> 120 / 181; in-sample 134 / 150 -> 134 / 150; calibrated 42 / 54 -> 42 / 54; all checks 296 / 385 -> 296 / 385. Version 1 is unchanged (144 / 385). Potato values that move: P1 plant height bintje F 0.748 -> 0.725 m, B and S 0.743 -> 0.719 m (all still inside 0.25-0.8); P3 F peak leaf area 0.960 -> 0.973 m2 (B 0.976 and S 0.930 unchanged). P2a stays 18 leaves per stem system.

**Change log**

| Item | Change |
|---|---|
| Architecture (`development_v2.cpp`) | A seed tuber draws all `propagule.axes_per_propagule` main stems (3 [E]; true seed 1 [L]), created together by rank on a base circle (`potato_stem_base_radius_m` 0.03 m [E]), azimuth spread evenly. F/B blade scale 1/sqrt(axes) [D] so the template leaf-area budget is unchanged. Extra stems draw from new keys of the existing streams (n + 1e6 x axis), deterministic. Stolons leave one stem base each; tubers stay on the stolon tips (binding rule 4; checked: 12 of 12 tubers on stolon ends, F/B/S). |
| Resources (`resources_v2.cpp`) | S gives each drawn stem one mapped stem system (potato-002 p8 Fig. 3.8; multiplier 1 instead of axes), so the S plant total is unchanged. Templates without the branched architecture keep the old multiplier. |
| Harness (`plausibility_lib.py`) | P2a counts main-axis leaves per stem system. No window changed. |
| Template (`potato.yaml`) | New record `potato_stem_base_radius_m` 0.03 [E] with the [D] note below. |

**[D] record: stem count and structural dry matter.** F and B structural dry matter is drawn geometry x density (pi r2 L x `structural_fresh_density_g_cm3`), so it scales with the number of drawn stems while leaf area is held per plant. Bintje, 20 C, PAR 6, `axes_per_propagule` overridden:

| Stems | B structural DM (g) | B stem DM (g) | B peak leaf area (m2) | S structural DM (g) | S peak leaf area (m2) | Plant height (m) | Inflorescences |
|---|---|---|---|---|---|---|---|
| 1 | 15.4 | 7.3 | 0.976 | 9.4 | 0.391 | 0.743 | 1 |
| 3 (default) | 29.9 | 21.8 | 0.976 | 22.4 | 0.930 | 0.719 | 3 |
| 5 | 44.4 | 36.3 | 0.976 | 30.0 | 1.244 | 0.712 | 5 |

(The 1 / 3 / 5 table is the candidate review's measurement; it was not re-run here.) Season-end F/B structural DM goes about 16 -> 31 g with 3 stems. S is unchanged: peak leaf area 0.930 m2, tuber DM 189.7 g, season-end plant dry matter (stem + root + stolon + leaf 70.0 g, tuber 243.8 g) are identical before and after on this build (differences below 1e-12).

**Side effects (disclosed).** P1 plant height falls 0.743 -> 0.719 m (shorter blades set the top); 3 inflorescences instead of 1; `leaf_count` counts leaves per stem system (38) while 114 are drawn, so dataset and UI must label it per stem; the drawn F/B blade is 0.25/sqrt(3) = 14 cm, below the template's 20-30 cm validation range (weak L); the 1/sqrt(axes) rule and the 1-5 clamp are hard-coded [D].

**Golden verification.** Against the promoted v2 file, tomato F/B/S and maize F/B/S daily hashes are bit-identical (212 and 151 days); potato F/B/S differ from day index 15 (161 days).

**Verification** (Release build of `5bcf7bb`, ASCII worktree path, logs `out/logs/n4_*.log`): ctest 256 of 256; template check ok for tomato (283 records), potato (309), maize (260), 0 errors and 0 warnings; pytest (`tools/py/tests` plus `tests`, `CROPSIM_NATIVE_EXE` set, includes the plausibility suite and the v2 golden test against the updated file): 748 passed, 20 skipped, 89 xfailed, 0 failed; plausibility benchmarks 296 of 385 before and after.

## 10. v2.2 tomato S seedling (2026-12-04, promoted after the independent review fixes)

Source: `docs/science/V2_2_SEEDLING_DESIGN.md`, independent review `docs/science/V2_2_REVIEW.md` (PASS with fixes; all required fixes applied, branch `v22-seedling`). Tomato S only: leaf primordia are initiated from emergence at 3 x FR (tomato-056 p31, p47, [M]) and carry a sink from initiation; the counted leaf number stays the unchanged v2 counter, lagged by 270 degCd (tomato-038 p11, [D]); the cotyledon pair is finite (area cap = template size, excess left in the free reserve) and the display clamp is removed for tomato S. Records: `leaf_initiation_from_emergence`, `leaf_initiation_stage_offset` (-270/(16 x 59) = -0.286, [D]), `cotyledon_expansion_days`, `cotyledon_reserve_first` (F1, [D], below); notes rewritten for `first_leaf_delay_degC_day` and `anthesis_delay_days` (not refitted). Tomato F/B, potato and maize are unchanged.

**Fallback F1 [D] adopted (review section 1).** The memo's pre-registered trigger fired: the cotyledon pair was 0.88 cm2 at 20 C (PAR 6), below the 0.9 cm2 trigger. Reasoning, as in the memo: tomato cotyledons are epigeal and their expansion is fed by the seed reserve, so the day's propagule release serves the cotyledon demand first and only the remainder joins the common pool shared by all sinks. No new number. After F1 (calypso, PAR 6): pair 0.97 cm2 at 20 C (PAR 3: 0.92) and 1.39 cm2 at 16 C, both at or below the 3.9 cm2 template size (test A2, plus a 0.9 cm2 floor at 20 C). Side effect, disclosed: the root takes its 0.15 share of the pool-fed growth only, so the root:shoot share needs about 3 more days after emergence to reach 0.10 (day 8 at 16 C PAR 3, day 6 at 20 C, day 7 at 24 C; 0.147-0.150 from about day 20); test A9 is checked from day 10 after emergence.

**Reported height (review section 2, should-fix).** `height_m` took the full template end point of uncounted leaves, which are drawn at their own growth scale. S height now uses the drawn end point of an uncounted leaf (regression test). T2@440 S is 13.4 cm again (it had risen to 16.4 cm), equal to B.

**Harness bug (pre-existing, review section 4).** `plausibility_lib.py` referenced `root_share` as a free name in T8a/T8b, so every paramset used the last definition (Merlice). T8a and T8b of rx958, calypso, calypso_long_cycle and counter were Merlice's values evaluated at their own day. Both closures now bind `root_share`. Correct T8b (S, v2.2): 0.092 / 0.093 / 0.093 / 0.097 / 0.093 for rx958 / calypso / calypso_long_cycle / counter / merlice, all inside the 0.02-0.10 window; the three strict T8b xfails were wrong and are removed. This explains the earlier 0.0960 -> 0.1002 "shift": the Merlice series moved with the initiation-rate fix while the calypso runs did not; it was not non-determinism. Effect on main (v2): none on any pass/fail (v2 under the fixed harness is 296 / 385, per-check flags identical to the recorded main run); only values move (T8b 0.092 -> 0.087 rx958/calypso/calypso_long_cycle, 0.085 -> 0.089 counter; T8a by at most 0.0003). No count in section 7 or 9 changes.

**Bit-identical proof (clean build of `d588c3f`, golden captured twice, byte-identical).** Against the promoted v2 file, tomato F and B, potato F/B/S and maize F/B/S daily hashes are identical for all 150 days of each series (8 of 9); only tomato S differs. The tomato S series is promoted into `daily-hashes-msvc-v2.json` (status line updated); the separate candidate file was removed.

**Seedling (calypso S, structural DM as the T3 check reads it, `seedling_report.py`).** The earlier REBASELINE figures (0.89 / 13.27 / 74.9 and 2.51 / 21.45 / 112.6 g) were `total_dry_matter_g` (including the free reserve) at the day rounded up, not the T3 quantity. T3 metric after F1, PAR 6:

| | 440 degCd | 690 | 1035 |
|---|---|---|---|
| 20 C | 0.85 g | 10.3 g | 63.4 g |
| 16 C | 2.04 g | 17.5 g | 93.8 g |
| 16 C / 20 C | 2.4x | 1.7x | 1.5x |
| Merlice (tomato-038 p11) | 0.9 | 14.8 | 60.5 |

Zero-assimilation days: 0 in every run inside the seedling window (emergence to first anthesis); the earlier "2 (16 C)" counted the emergence day and the day-113 management event. First anthesis day 77 (16 C) / 57 (20 C) / 48 (24 C), identical to v2.

**Plausibility counts (385 checks, no window changed), before (main, v2) -> after (v2.2).** Literature-backed independent (T14-T16 excluded) **109 / 140 -> 108 / 136** with T12dm; **107 / 130 -> 103 / 126** without T12dm. `CALIBRATED_KEYS` was regenerated from the probe output (`probe_calibration.py`, not by hand) and now contains `T5min-merlice-S` (dropped by hand before) and, new with the fixed harness, `T8b` for rx958, calypso and calypso_long_cycle S (their pass flips when `anthesis_delay_days` is reverted to 25 d, because the check reads first harvest + 14 d). Those three passing checks therefore move from independent to calibrated, which is why the literature-backed denominator is 136, not 139. With T8b left independent the same results read 111 / 139 and 106 / 129. Like for like under the new key set, v2 is 105 / 136 (with T12dm) and 103 / 126 (without), so v2.2 gains 3 with T12dm and 0 without. Independent (all) 120 / 181 -> 142 / 177; in-sample 134 / 150 -> 144 / 150; calibrated 42 / 54 -> 36 / 58; all 296 / 385 -> 322 / 385. Flips against v2: T15 x 13, T3@440 x 5, T3@690 x 5, T14 x 5, T16-nominal x 5 and T12dm@end x 3 fail -> pass (the seedling is alive and light-responsive); T4b and T4c S x 5 each pass -> fail.

**Calibrated 42 -> 32 (before the key regeneration), explained.** The 10 calibrated passes lost are exactly T4b S x 5 and T4c S x 5 (calibrated by base id). T4b is 0.39-0.43 m2 against <= 0.25 (v2 0.075-0.111) and T4c is 19.5-21.5 g against <= 16 (v2 3.7-5.5): the S plant is about 3.7x heavier on the same anthesis day (anthesis, leaf number and truss nodes are identical to v2 in all 5 paramsets at 16/20/24 C, test A4). Probe, information only: anthesis cannot move before day 55, so no `anthesis_delay_days` value makes T4b/T4c S pass; a refit would be both forbidden and ineffective. `anthesis_delay_days` (12 d) is retained and not invalidated: it only sets timing, and its [C] support now rests on T4a (leaf number at anthesis) and the days-to-first-anthesis check only. Before it is cited as evidence-backed it should be re-derived from mapped timing alone (leaves above the truss-1 node at anthesis, tomato-072 p25 Table 3, x 3 FR phyllochron, tomato-056 p31, p47) and pre-registered; that touches F/B/S and is its own re-baseline. The memo's 57 d from sowing is a result: inside tomato-028 (57-62 d) and tomato-072 (35-70 d), but about 6-11 d late against tomato-060 (39.0-44.4 d from germination).

**New known failures.** T4b/T4c S (above) and the existing S entries with updated ranges (T5max 2.67-2.81 m2, T13dm 1.63-1.84, T12dm@d120 0.34-0.37). Strict xfails in `known_failures.py`; the v2 entries for T15, T3, T12dm@end, T14 and T16-nominal that now pass were removed, and so were the T8b entries.

**Known pre-existing issue, out of scope here: temperature response of the seedling.** The 16 C seedling grows much more per degCd than the 20 C one (table above; v2 shows 2.4x at 440 degCd and 6.0x at 690 degCd, so v2.2 reduces it, it does not create it). Cause, inherited from v2: the source has no temperature term (net RUE is temperature independent, no maintenance respiration), the TOMSIM sink per day depends on stage only and its clock clamps at P_fruit(17 C) below 17 C, and the initiation law (valid for 17-27 C, tomato-056 map) is extrapolated at 16 C. The per-day relative growth is almost temperature independent (0.178 d-1 at 16 C against 0.203 d-1 at 20 C), so the cool plant gets more days per degCd. tomato-048 p3 Table 2 shows a strong temperature effect (leaf-area relative growth 0.06-0.11 d-1 at 14/14 C against 0.16-0.18 at 22/22 C), so the cool seedling is too large. A mapped lead for later work is the TOMGRO temperature factor on node initiation and sink strength (tomato-072 p216 eqn 2). T3 is scored at 20 C only; the same mechanism sits in the T13dm xfail.

**Stage bias.** The TOMSIM stage at the count is 0.019 (20 C), 0.047 (16 C) and 0.020 (24 C) against the memo's 0 / +0.03 / -0.01: the stage advances on the birth day, a one-day bias, inside the A7 bound of +-0.05.

**Dataset (corrected).** An earlier version of this section claimed that v2.2 fixes the dataset leaf share. That was wrong: `cli/src/cmd_dataset.cpp` builds an unversioned run spec, so the dataset command runs model version 1 for every variant, and v2.2 cannot change the dataset (tomato S leaf+cotyledon share of points about 0.003 against the 0.005 `MIN_CLASS_SHARE`, unchanged). Selecting the model version explicitly in the dataset generator is fixed on the separate `dataset-fixes` branch, not here.

**Sensitivities (report only).** S1 (lag 210 degCd) and S2 (the 0.040 per degCd seedling initiation rate of tomato-048 p5) are in `seedling_sensitivity.py`; neither is adopted.

**Verification** (clean Release build of `d588c3f`, `msvc` preset, logs `out/logs/v22fix_*.log`): ctest 268 / 268 (12 `[seedling-v22]` cases); template check ok (tomato 287 records, potato 309, maize 260; 0 errors, 0 warnings); pytest `tools/py` (with `CROPSIM_NATIVE_EXE`): 435 passed, 12 skipped, 0 failed (including `test_model_version_2_golden_hashes` for all 9 series against the promoted file); pytest `tests` (plausibility, strict xfails): 346 passed, 1 skipped, 63 xfailed, 0 XPASS; plausibility benchmarks 296 / 385 (v2) -> 322 / 385.
