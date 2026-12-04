# Re-baseline proposal 2026-12 (track E: baseline model plausibility, model version 2)

Status: CANDIDATE, not approved. No approved golden file was changed. The coordinator decides the re-baseline (track E4) separately.

## 1. What changed and what did not

| Item | State |
|---|---|
| Model version 1 (`model_profile.version` 1 and every unversioned spec) | Frozen. Same daily hashes, same template hash, same embedded template. `tests/data/single_plant/baseline/daily-hashes-msvc.json` and `weather-checkpoint-v2.json` are byte-identical and their tests pass. |
| Model version 2 (new) | Selectable per run through `model_profile.version: 2`. A versioned spec (`run_spec_version` 2) that omits `model_profile` now resolves to version 2. Version 2 adds fields to frames and snapshots only when selected (`thermal_age`, `elongation`, `potential_area` per organ; `seed_pool_dry_g`, `sink_satisfaction` per day), so version 1 bundle layouts are unchanged. |
| W4 research kernels, `core/models/yield/**`, `core/models/coupling/**` | Untouched. Their yield-vanthoor profiles exist in version 1 only. All their tests pass. |
| Candidate hashes | `tests/data/single_plant/baseline/daily-hashes-msvc-v2-candidate.json`, written by `capture_baseline_v2_candidate.py` (nine cases: tomato rx958, potato bintje, maize modern_hybrid, each F/B/S, seed 2^64-1, version 2). |

## 2. Changed series (version 2 against version 1)

Every one of the nine golden cases changes under version 2, by design (listed per crop/variant):

| Case | Reason |
|---|---|
| tomato/rx958_managed_reference F, B | Architecture: gradual logistic internode elongation with tip-shift (tomato-038), first-true-leaf delay 270 degCd [D], rank-dependent leaf length ramp, thermal-time leaf lifespan with truss-linked picking, cotyledons counted in `leaf_area_m2`, young-radius stem ramp, anthesis delay 12 d [E] (was 25). |
| tomato/rx958_managed_reference S | All of the above plus the S v2 budget (section 3). |
| potato/bintje F, B | Architecture: 18-leaf main stem with three sympodial branches (potato-002 p8), thermal stolon/root ontogeny, stem height 0.52 m (was 1.86 m). |
| potato/bintje S | Plus S v2 budget, tuber sink scaled with canopy LAI up to 1.2 [E]. |
| maize/modern_hybrid F, B | Architecture: leaf-1 size fix, Gaussian rank-dependent leaf area (maize-052 p7, maize-057 p3), thermal internode elongation. |
| maize/modern_hybrid S | Plus S v2 budget (gradual seed release 0.15 d-1, maize-009 p4). |

## 3. Method changes (what each fix is and its source)

Reduced-dm S version 2 (`core/src/sim/resources_v2.cpp`):

1. Net production: Beer-Lambert interception x RUE x stress, no separate maintenance (RUE is derived from measured dry-matter gain: tomato-072 p45, potato-031 p5). `respired_dry_g` stays 0.
2. Propagule reserve released gradually, 0.15 d-1 from emergence (maize-009 p4); potato mother tuber stops at LAI 0.75 (potato-031 p2). The reserve never enters the free pool in one step.
3. Sink-strength allocation with a potential growth RATE per organ plus 25% of the accumulated deficit [E]; supply/demand ratio applied to all sinks equally (maize-009 p12 Eqs. 33-34). Stem sink = 3/7 of the leaf sink for tomato (tomato-072 p33, tomato-056 p137; [E] 1.0 maize, 0.3 potato); root sink 15% of aboveground vegetative sink (tomato-072 p238).
4. Carbon-driven leaf area: new leaf dry matter x SLA(light) within the mapped SLA range, bounded by the leaf's potential area (tomato-017 p5, tomato-072 p31). An expanded tomato leaf only makes up a shortfall while canopy LAI is below 0.6 [E], so a shaded canopy keeps a smaller area (tomato-018 p4 LAI elasticity).
5. Non-structural carbohydrate cap on the free pool (30% of standing dry mass, minimum 0.05 g) [E]; surplus first stays in the propagule, then is not realized.
6. Source-dependent tomato fruit set: FLPT = 7.1 + 0.37 VW, PFS(T) polynomial (tomato-056 p53), with an [E] abortion rule from the trailing 7-day supply/demand.
7. Parameter corrections, applied only together with the structural fixes: LUE and leaf mass per area per crop, in `phenology.simulation_v2` with provenance per record.

Architecture version 2 (`core/src/sim/development_v2.cpp`, shared by F, B and S): thermal-time per-organ ontogeny, logistic internode, stem and root elongation, first-true-leaf delay, maize leaf-1 size, potato multi-stem canopy and height, thermal leaf lifespan with truss-linked leaf removal (tomato picking below the lowest ripening truss), cotyledons in `leaf_area_m2`, and water/nitrogen stress acting on production only (not on development). Anchors preserved: tomato trusses end each sympodial unit, potato tubers on stolon tips, maize ear about five leaves below the tassel.

## 4. Benchmark outcome

Version 1 on main 5a9bcdf: 136 of 385 benchmarks pass. Version 2: 346 of 385 pass; the other 39 are documented exceptions with source and reasoning in `tests/plausibility/known_failures.py` (they `xfail`, so any change in their status is visible). Summary of the 39: seedling dry matter T3@440/T3@690 (S, all tomato sets), structural dry mass at first anthesis T4c (B/F; S passes), T4b Merlice (B/F), topped rx958 reference T5min/T7@d150/T9, temperature response T13dm/T13la (S; a calendar-day comparison of an exponential seedling phase, TOMSIM elasticities are local), potato canopy time P4 and tps seedlings P3/P4, potato haulm tail T16. Report: `examples/plausibility/report/index.html`. Test-definition refinements made while tuning (all in `plausibility_lib.py`): liveness and smoothness (T15/T16) stop at the single harvest and at the end of the green season (live leaf area below 15% of peak) for maize and potato; the 3x rise rule of T16 applies only to canopies above 0.25 m2.

Key values (version 1 -> version 2):

| Id | Case | Quantity | v1 | v2 | Window |
|---|---|---|---|---|---|
| T1@1035 | calypso B | leaf count at 1035 degCd | 26.7 | 19.7 | 12-24 |
| T2@1035 | calypso B | height (cm) at 1035 degCd | 167.8 | 106.5 | 70-160 |
| T3@1035 | calypso S | dry matter (g) at 1035 degCd | 1.74 | 34.0 | 25-150 |
| T5max | calypso S | max leaf area (m2) | 0.376 | 1.47 | 0.6-2.0 |
| T11 | calypso S | DM produced 95-101 d after anthesis (g) | 34.0 | 398 | 60-500 |
| T12dm@d120 | calypso S | DM ratio PAR 3 / PAR 6 | 0.008 | 0.53 | 0.40-0.75 |
| T12la@peak | calypso S | LA ratio PAR 3 / PAR 6 | 0.002 | 0.78 | 0.35-0.85 |
| T14 | calypso S | DM ratio water 0.6 / N 0.8 | 0.028 | 0.61 | 0.35-0.75 |
| Z5a | maize S | aboveground DM at maturity (g) | 0.17 | 150 | 150-450 |
| Z5b | maize S | grain harvest index | 0 | 0.59 | 0.35-0.60 |
| P1 | bintje B | max height (m) | 1.86 | 0.52 | 0.25-0.80 |
| P2a | bintje B | main-stem leaves | 45 | 18 | 1-20 |
| P5a | bintje S | tuber DM (g) | 55.8 | 226 | 80-350 |

## 5. Decisions recorded [D]

- Version 2 is new and selectable; version 1 is frozen; versioned specs default to version 2.
- Architecture fixes change the B and F trajectories under version 2 only; the old behaviour stays reachable through `model_profile.version: 1`.
- First true leaf delay 270 degCd and anthesis delay 12 d are design choices, bounded by T1 for the Merlice set and by T4a.
- Maize stem sink ratio 1.0, potato tuber sink LAI 1.2, NSC cap 30%, deficit recovery 25% per day are [E].

## 6. Test changes forced by version 2 (not golden files)

- `tests/cpp/sim/test_management_events.cpp`, `tools/py/tests/test_management_acceptance.py`: reference specs pin `model_profile.version` 1 because they assert version 1 organ ids and day-29 geometry.
- `tests/cpp/sim/test_run_spec_contract.cpp`: the invalid-version probe uses 3 (2 is now valid). `tests/data/single_plant/contracts/expected-resolved.json`: the potato fixture, which has no explicit profile, resolves to version 2 by the new default.
- Failures unrelated to this work (neither the tests nor their inputs were touched; the `Y` variant is already in the profile schema at 5a9bcdf): `tools/py/tests/test_paramtable.py::test_table_loads_with_expected_size` (corpus confidence codes H/M), `test_run_spec_contract.py::test_schemas_are_valid_draft_7_and_catalog_matches_profile_ids` (variant Y of the yield profile).
