# Re-baseline proposal 2026-12 (track E: baseline model plausibility, model version 2)

Status: CANDIDATE, not approved. No approved golden file was changed. The coordinator decides the re-baseline (track E4) separately.
This revision answers the independent review (`docs/science/TRACK_E_REVIEW.md`, verdict "merge after fixes") and implements audit P0-5.

## 1. What changed and what did not

| Item | State |
|---|---|
| Model version 1 (`model_profile.version` 1 and every unversioned spec) | Frozen. Same daily hashes, same template hash, same embedded template (the unused `simulation_v2` block is dropped from a version 1 template). `daily-hashes-msvc.json` and `weather-checkpoint-v2.json` are byte-identical and their tests pass. |
| Model version 2 (new) | Selectable per run through `model_profile.version: 2`. A versioned spec (`run_spec_version` 2) that omits `model_profile` resolves to version 2. Version 2 adds fields to frames only when selected (`thermal_age`, `elongation`, `potential_area` per organ; `seed_pool_dry_g`, `sink_satisfaction`, `seed_supply_ended` per day). |
| W4 research kernels, `core/models/yield/**`, `core/models/coupling/**` | Untouched (main 388704b merged in; their tests pass). |
| Candidate hashes | `tests/data/single_plant/baseline/daily-hashes-msvc-v2-candidate.json`, written by `capture_baseline_v2_candidate.py` (nine cases, version 2) at the final commit of this branch. |

## 2. Changed series (version 2 against version 1)

Every one of the nine golden cases changes under version 2, by design:

| Case | Reason |
|---|---|
| tomato/rx958_managed_reference F, B | Architecture: logistic internode elongation with tip shift (tomato-038), first-leaf lag 270 degCd (mapped, tomato-038 p11 Fig. 6A), rank-dependent leaf length ramp [C], thermal leaf lifespan with truss-linked picking, cotyledons in `leaf_area_m2`, young-radius stem ramp, anthesis delay 12 d [C] (was 25). |
| tomato/rx958_managed_reference S | All of the above plus the S v2 source/sink budget (section 3). |
| potato/bintje F, B | Architecture: 18-leaf main stem capped by the terminal inflorescence, then successive sympodial levels of 5, 6, 3 and 6 leaves (potato-002 p8; 38 leaves per stem system at most), thermal root ontogeny, stem height 0.74 m (was 1.86 m). |
| potato/bintje S | Plus the S v2 budget with the harvest-index-limited tuber share (potato-031 p4). |
| maize/modern_hybrid F, B | Architecture: leaf-1 size fix, Gaussian rank-dependent leaf area (maize-052 p7, maize-057 p3), thermal internode elongation. |
| maize/modern_hybrid S | Plus the S v2 budget (gradual seed release 0.15 d-1, maize-009 p4). |

## 3. Method changes

Reduced-dm S version 2 (`core/src/sim/resources_v2.cpp`) is a genuine source/sink model (audit P0-5, implemented in this revision):

1. Supply = free reserve + gradual propagule release + net production (Beer-Lambert interception x RUE x stress; no separate maintenance, `respired_dry_g` stays 0).
2. Sink demand of each organ = its potential growth RATE today. The potentials of the architecture only cap the demand of the organ; they are not a target the organ is brought to. Stem sink = fixed fraction of the leaf sink (3/7 for tomato, tomato-072 p33, tomato-056 p137); root sink = 15% of the aboveground vegetative sink (tomato-072 p238).
3. Every sink receives R x its demand, R = min(1, supply / demand) (maize-009 p12 Eqs. 33-34). Leaf area = carbon x SLA(light); a source-limited leaf stays permanently smaller. **There is no catch-up rule any more**: `leaf_catchup_until_lai` and the 25% d-1 `organ_deficit_recovery_per_day` were removed (the light response of leaf area now emerges from source limitation: T12la passes with no tuned parameter).
4. Surplus assimilate is not discarded: it stays in the free reserve and is available the next day (reserve rule [E]; the non-structural carbohydrate cap and its records were removed).
5. Potato: tubers take at most the LINTUL harvest-index share of the day's supply, rising linearly in thermal time from tuber initiation to the target 0.75 (potato-031 p4; ramp duration 2000 degCd [E]). This replaced the tuned `reproductive_sink_full_at_lai` (which cited a page that does not say it).
6. Source-dependent tomato fruit set is now effective: fruits = round((7.1 + 0.37 VW) x PFS(T)/100) with VW = dry weight of the vegetative unit below the truss (tomato-056 p53 eqn 3.3.2), PFS = 97.2 - 1.70 (T-20) - 1.174 (T-20)^2 (p50 eqn 3.3.1, valid 17-23 degC, temperature clamped [E]) and at most 10 fruits (p187), no longer capped at the version 1 count of 7; plus the [E] source/sink abortion rule. Measured: 8-9 fruits per truss at 20 degC, 7 at 24 degC, 1-3 on the first trusses at half light.
7. A single-harvest crop (maize, potato) is finished at its harvest (no assimilation, no growth, stocks carried over): this fixes the true-potato-seed leaf regrowth after harvest found in the review (guard test).
8. The mother-tuber supply stop is latched in the day state (`seed_supply_ended`): a canopy that senesces below LAI 0.75 does not restart the supply (guard test).

Architecture version 2 (`core/src/sim/development_v2.cpp`, shared by F, B and S): thermal-time ontogeny, logistic internode, stem and root elongation, first-leaf lag, maize leaf-1 size, potato successive sympodia (replaces the three parallel branches; terminal inflorescence now caps the main stem at node 18), thermal leaf lifespan with truss-linked picking, cotyledons in `leaf_area_m2`, water/nitrogen stress on production only. Anchors preserved (tomato trusses end each sympodial unit, potato tubers on stolon tips, maize ear five leaves below the tassel). Every constant that was hard-coded in the first version-2 commit is now a template record with a flag (young-stem radius fraction, branch radius, root initial length, ripening maturity, thermal reference temperature, structural fresh density `structural_fresh_density_g_cm3` [D], the fruit-set polynomial and window constants).

Provenance corrections (review section 2 and 6): `first_leaf_delay_degC_day` is [M] (tomato-038 p11 Fig. 6A, L?); klen/tmlen are [E transfer] for the non-Merlice cultivars; SLA 245 is [E within M]; potato SLA 270 is [M value, E role] (potato-031 p3 calls it conservative, not low-light); `sla_par_*` carry the new unit `MJ_per_m2_day`; the fruit-set polynomial cites tomato-056 p50. Parameters chosen to make a benchmark pass are flagged [C] in the record note and named: `anthesis_delay_days` (T4a/T4b/T4c), `leaf_rank_first_length_fraction` and `leaf_rank_full_size_rank` (T4b/T4c). The template schema has no [C] evidence flag, so the record stays [E] with a leading "[C] calibrated against ..." note; the benchmark classification in `plausibility_lib.py` mirrors it. The review's other calibrated parameters no longer exist (`leaf_catchup_until_lai`, `reproductive_sink_full_at_lai`).

## 4. Benchmark outcome (385 checks)

Version 1: 144 pass under the final rules (136 under the original T15/T16 rules). Version 2: **333 pass, 52 fail**, every failure documented with a source in `tests/plausibility/known_failures.py` (strict xfail). Documenting a failure does not make it acceptable.

| Evidence category | v1 pass | v2 pass |
|---|---|---|
| independent (no parameter set from this source or tuned to this benchmark) | 114 / 200 | 170 / 200 |
| in-sample (a parameter under test set from the same source and quantity) | 21 / 140 | 130 / 140 |
| calibrated [C] | 9 / 45 | 33 / 45 |
| **independent and not dependent on the amended T15/T16 rules** | 106 | **143** |
| pass only under the amended T15/T16 rules (audit section 7, amendment A1) | 8 | 27 |

The headline 333 / 385 must not be quoted without this table: the independent agreement is 143 of 385 benchmarks.

Remaining failures (52): seedling dry matter T3@440/T3@690 for S (the mapped 270 degCd lag and no catch-up); T4c for B/F and T4b for Merlice B/F (structural mass from records without a source value); topped rx958 reference T5min/T9; T11 for counter and merlice (3-11% over); the seed-started light and temperature contrasts T12dm@d120 (5), T12dm@end (3), T13dm (5, a real sign disagreement with TOMSIM, to be redefined for seed-started runs and pre-registered), T13la-merlice, T14 counter/merlice; maize S Z5a/Z5b (141 g, HI 0.625); bintje haulm tail T16; true-seed potato P3/P4/P5a. Four justifications in the first version were wrong and are corrected (T5min-rx958: picking is enabled; P4-tps: TPS has the 18-leaf main stem; T16-potato: rank lifespans exist in potato-002 p8, they were implemented, tried and reverted because they synchronise leaf death; T4c: version 2 records can be changed without touching version 1).

Test-definition amendment A1 (audit section 7, dated 2026-12-04 [D]): T15 follows the audit text (assimilation only); maize/potato windows end at maturity or harvest; the T16 rise rule uses LAI >= 0.5 instead of "after day 60". The 27 checks that pass only under it are reported separately. The 15%-of-peak and 0.25 m2 cut-offs of the first revision are gone.

Key values (version 1 -> version 2):

| Id | Case | Quantity | v1 | v2 | Window |
|---|---|---|---|---|---|
| T1@1035 | calypso B | leaf count at 1035 degCd | 26.7 | 19.7 | 12-24 |
| T2@1035 | calypso B | height (cm) at 1035 degCd | 167.8 | 106.5 | 70-160 |
| T3@1035 | calypso S | dry matter (g) at 1035 degCd | 1.74 | 31.4 | 25-150 |
| T5max | calypso S | max leaf area (m2) | 0.376 | 1.46 | 0.6-2.0 |
| T11 | calypso S | DM produced 95-101 d after anthesis (g) | 34.0 | 473 | 60-500 |
| T12dm@d120 | calypso S | DM ratio PAR 3 / PAR 6 | 0.008 | 0.31 (fails) | 0.40-0.75 |
| T12la@peak | calypso S | LA ratio PAR 3 / PAR 6 | 0.002 | 0.58 | 0.35-0.85 |
| T14 | calypso S | DM ratio water 0.6 / N 0.8 | 0.028 | 0.38 | 0.35-0.75 |
| Z5a / Z5b | maize S | aboveground DM (g) / harvest index | 0.17 / 0 | 141 (fails) / 0.63 (fails) | 150-450 / 0.35-0.60 |
| P1 | bintje B | max height (m) | 1.86 | 0.74 | 0.25-0.80 |
| P2a | bintje B | main-stem leaves | 45 | 18 | 1-20 |
| P3 / P5a | bintje S | peak leaf area (m2) / tuber DM (g) | 0.51 / 55.8 | 0.98 / 167 | 0.5-1.6 / 80-350 |

## 5. Decisions recorded [D]

- Version 2 is new and selectable; version 1 is frozen; versioned specs default to version 2.
- Architecture fixes change the B and F trajectories under version 2 only.
- P0-5 is implemented (coordinator decision): S is source/sink limited; there is no catch-up and no reserve cap; the cost is lower early growth and an honest set of seed-started failures instead of tuned passes.
- First true leaf lag 270 degCd is the mapped value; anthesis delay 12 d and the tomato leaf-rank ramp are [C] and named as such.
- Open limitations (not fixed): seedling carbon balance (T3), seed-started T12/T13/T14 comparisons, potato leaf-area-by-rank (potato-002 p8, not used: every potato leaf has the same size), potato rank-dependent leaf lifespan (tried and reverted), a frozen live canopy after topping (rx958, 0.25 m2), maize S biomass at 6 MJ PAR.

## 6. Test changes forced by version 2 (not golden files)

- `tests/cpp/sim/test_management_events.cpp`, `tools/py/tests/test_management_acceptance.py`: reference specs pin `model_profile.version` 1 (version 1 organ ids and day-29 geometry).
- `tests/cpp/sim/test_run_spec_contract.cpp`: the invalid-version probe uses 3. `tests/data/single_plant/contracts/expected-resolved.json`: the potato fixture without an explicit profile resolves to version 2.
- New: `tests/plausibility/test_guards.py` (latched supply stop, no growth after the single harvest).
- `data/schema/units.yaml` and the generated `crop_template.schema.json` gained the unit `MJ_per_m2_day`.
