# Track E third review (2026-12-04)

Scope: branch `worktree-agent-ac3a54c5413ef10af` at b3e1d1a (track E commits 508484a, 1cf24cd, 4981811, 0a24437, merge c3e47d7,
913d663, b3e1d1a) against `main` cd95461. Read-only; this file is the only change. Checked against `TRACK_E_REVIEW.md` F.0-F.8,
`docs/PRODUCT_PLAN.md` track E acceptance and CLAUDE.md binding rules 2, 3 and 7.

## 0. Verdict

**FAIL, narrowly.** The science and the code now meet P0-5 (E2), the reserve is bounded, visible and conserved, the category tags
and counts are correct and reproducible, no window was loosened, no tuned value is presented as sourced, and hygiene is clean. What
blocks is the same class of defect that the follow-up review made a required fix (F3): two written justifications for strict xfails
are wrong, and one of them misattributes a cause to a source page that is then repeated in the headline documents (R1, R2). Both
are text-only fixes; no model value, test definition or golden file changes. After R1 and R2 the branch is mergeable; a re-review of
the model is not needed, a check of the corrected text is enough.

The fall of the independent count (120 -> 113 without A1; 147 -> 120 in all) is honest model behaviour, not a regression to block on
(section 4).

## 1. Reproduction

- Build `out/build/msvc` is current (no source newer than `cropsim.exe`; the version stamp reads `c3e47d78c460`, `git_dirty` false;
  b3e1d1a and 913d663 change only reports and the hash file).
- Plausibility v2, rerun from scratch: **296 / 385**, identical value by value to `tests/plausibility/reports/after_v2.json`.
- Category counts recomputed from the JSON: independent 120 / 181, of which **113** do not depend on amendment A1; in-sample
  134 / 150; calibrated 42 / 54. Previous round re-tagged with the current tags: 147 / 120 / 146 / 40. All claims match.
- Failing keys = `KNOWN_FAILURES` keys exactly (89 / 89), strict xfail (`test_plausibility.py`).
- Windows: identical to the first committed suite (`before_main_5a9bcdf.json`) and to the previous round for all 385 keys.
- Calibration probe (`probe_calibration.py`, rerun): the non-T4 keys it reports equal `CALIBRATED_KEYS` exactly (T9-rx958-S,
  T5min x4 S, T5max-merlice F/B, T11-merlice-B, T3@440-merlice-B).
- v2 candidate hashes: a fresh capture is byte-identical to the committed file (deterministic, clean stamp).
- ctest: **256 / 256** pass (run through a temporary `U:` subst to the worktree, created and removed by me; the build tree's test
  includes use `U:`).
- pytest (`tools/py/tests` + `tests`, `CROPSIM_NATIVE_EXE`): **731 passed, 13 skipped, 89 xfailed**, no failure and no XPASS.

## 2. P0-5: is S a genuine source/sink model?

Yes. Read in `core/src/sim/resources_v2.cpp` and `development_v2.cpp`:

- **Fruit (tomato):** sink = TOMSIM Richards rate on the fruit stage (`resources_v2.cpp:44-48, 241-242`). I checked the formula
  against p190 eqn 5: it is PGR/Nf exactly. Its maximum is 0.191 g d-1 at stage 0.55 and the daily sum over 56 d is 6.64 g, matching
  the map rows (0.19, 6.6 g at 20 C). `fruit_mass_g` is used only for the drawn radius (`:285`).
- **Vegetative unit (tomato):** 2.96/3 x the fruit rate at the leaf's own stage, split 7:3 to leaf and internode (`:186-202`). The
  stage starts at leaf appearance and advances on the de Koning fruit clock (`development_v2.cpp:481-489, 534-536`). The start at
  appearance and the per-phytomer split are flagged [D] in the record note. TOMSIM's 2.5x first-unit factor is not applied [D].
- **Leaf area = S leaf carbon x SLA, no B cap** (`:273`); the live area then follows the blade lifespan as a relative change
  (`development_v2.cpp:526-533`), so the canopy senesces after harvest and after the last truss.
- **Maize kernel** G5 8.7 mg d-1 after 170 degCd (`:243-244`); **potato tuber** rgr_tb x E_T x max(W, W0) (`:245-246`); **potato
  leaves** mapped rank area x expansion fraction x main stems (`:205-211`). Maize leaves use the B blade increment x LMA, but that
  increment is itself the mapped rank profile (maize-052 p7, maize-057 p3), so it is a mapped potential, not a B cap; realized area
  is uncapped. Cotyledons [E].
- **Roots** 15% (tomato) / 20% (potato) of the aboveground vegetative sink (`:261-263`).
- **S differs from B for mechanistic reasons** (report table 1d): seedling source limitation (S 9.8 vs B 20.9 g at d60), a sink-limited
  young tomato with R = 1 on 35 days (d62-96, calypso nominal), then source limitation (R 0.66-0.75) with fruit 62% vs B 76%;
  maize kernels at G5 with R 0.6-0.75; potato R 0.08 by d90 under the exponential tuber sink.

## 3. Provenance spot checks

Map rows (`PARAMETER_TABLE.csv`) and physical PDF pages (rendered or text-extracted by me):

| Value | Record flag | Map row | PDF page |
|---|---|---|---|
| Richards a 0.138, b 4.34, c 0.278, d 1.31 | M | tomato-072 p190 eqn 5 (L) | Heuvelink 1996 p190: all four values, a reduced 12% for 105 C drying ✓ |
| unit:fruit 2.96 | M (split/start D) | tomato-072 p152 Fig. 2, p153 text (L) | p152 "y = x/(x+2.96)", p153 "constant value of 2.96" ✓; p191 eqn 6 ratio 3.0 ✓ |
| leaf:stem 7:3 | M | tomato-072 p33 Fig. 5B (L) | p33 "30% ... stem, 70% ... leaves" ✓ |
| root 15% | M | tomato-072 p238 (L) | p238 "15% of above-ground vegetative sink strength", 7:3:1.5 ✓ |
| reserve 30% of leaf DM | M tomato; E transfer maize/potato | tomato-065 p3 (L) | Gary et al. 1995 p3 (printed 201): "If storage represents more than 30% of leaf weight, net assimilation is reduced to fit sink demand" ✓ |
| maize G5 8.7 mg kernel-1 d-1 | M | maize-032 p21 (L) | p21 Appendix A ✓ |
| maize lag 170 degCd | M | maize-032 p9 (L) | p9 "stage-4 ... fixed at GDD = 170" ✓ |
| tuber rgr 0.37 d-1 | M | potato-033 p59, p123 (L) | Kooman 1995 p59 ✓; eqn 3.1a P_tb = W_tb rgr_tb E_tb on p58 ✓ |
| W_tb0 1 g m-2 | M | potato-033 p55, p95 (L) | p55 "initial value of 1.0 g m-2" ✓ |
| E_T 2/19/21/26 C | M (L?) | potato-033 p117 Fig. 6.3D (L?) | figure read; not re-read by me |
| potato root 0.2 | M | potato-035 p4 (L) | SUBSTOR GRORT = (GROLF + GROSTM) x 0.2 ✓ |
| potato rank areas L1-L32 | M (L?, L2 D) | potato-002 p8 (L?) | all 31 mapped values match the record |

No new value was chosen to pass a benchmark. Sensitivity probes (review-only, temporary copy of `data/`):

- maize `reserve_max_fraction_of_leaf_dm` [E transfer] 0.2 / 0.4 / off: Z5a 149.3 / 150.7 / 152.2 g. Only 0.2 flips Z5a. 0.4 and off
  also pass, so 0.30 was not tuned. Z5a passes at its edge (150.04 against 150) and is fragile.
- maize stem ratio 0.8: no flip. Potato tuber initiation 42 d (schema maximum): no flip. Potato reserve off: P6b passes (the P6b
  failure is caused by the [E] demand-driven mobilisation, as its justification says).

## 4. Benchmark honesty and the count drop

Tags are correct. P2b in-sample (potato-002 p8), T10-B in-sample (tomato-056 p165), T10-S independent (TOMSIM potential from
Heuvelink and Marcelis 1989 climate-room data, p190; the T10 evidence is realized fruit DW in other experiments, tomato-056 p165 and
tomato-072 p34; same thesis, different data and quantity). Calibrated keys come from a rerunnable probe and reproduce.

Pass -> fail against the previous round: 42; fail -> pass: 5 (both as documented). The independent losses are:

| Group | Keys | Judgement |
|---|---|---|
| Seedling stall | T15 nominal/cool/warm x 13 | Real model behaviour, out of domain. Between cotyledon completion (~d12) and leaf 1 (~d26 at 20 C) S has no sink. Root demand is scaled to the leaf demand, so it is 0 as well. The 30% bound on 3.2 mg leaf DM then stops assimilation for 10-19 days in every tomato S run. TOMSIM starts at first anthesis, and "before anthesis of the first truss, vegetative growth is an input" (p192, verified). The justification is correct. Non-blocking, but see N1. |
| Canopy | T5max x 5, T11 x 3 | Real model behaviour: the TOMSIM unit sinks with SLA 334 cm2 g-1 and the LAI-production feedback. The justification's cause is wrong (R1). |
| Stress contrast | T14 x 3 | Real compounding under source limitation. The justification's arithmetic is wrong (R2). |
| T16 rise | x 10 (A1-dependent, not in the 113) | Honest exponential rise, about 0.12-0.15 d-1. |
| Potato | T15-bintje | Haulm senescence before maturity; documented. |

With S now genuinely source-limited, these failures are the price of E2. They are documented, not hidden, and no window or value
was changed to avoid them. The 113 figure is honest. Not a blocking regression.

## 5. Reserve

- Bounded: the free reserve is at most 0.30 x leaf DM when it is set (`resources_v2.cpp:291-301`). Over all 27 S series, reserve /
  standing DM is at most 0.30 (previous round 1.5-8.2). Reserve / live leaf DM reaches 0.48 only after picking removes leaves; the
  bound limits production, not stocks. That is acceptable.
- Conservation: `assimilated + seed0 = standing + harvested + removed + respired + reserve` to 2.7e-12 g on every day of every S run.
- Visible: v2 frames (`nonstructural_reserve_dry_g`, `total_dry_matter_g`, `seed_pool_dry_g`, `sink_satisfaction`), `metrics()`,
  `cs_sim_metrics_table` (two gDM columns) and the CLI CSV (three appended columns). Version 1 frames are unchanged.
- Scoring: consistent. Checks are scored on structural DM as first committed, and `value_incl_reserve` is reported separately
  (table 1c; two keys flip in opposite directions, so the total is unchanged).

## 6. Follow-up fixes F2-F7

| Item | State |
|---|---|
| F1 | Met by option (a) (section 2). |
| F2 | Done (section 4). |
| F3 | The three earlier errors are corrected: rx958 is not topped, T13dm counts the reserve, and the TPS cause no longer blames the HI ramp. **Two new errors were introduced (R1, R2).** |
| F4 | Moot: `harvest_index_target` and the storage ramp were removed. |
| F5 | Done: the report headline and the audit note lead with 113. |
| F6 | Done: `smoothness()` uses LAI >= 0.5 instead of d > 60 (`plausibility_lib.py:524-545`), as A1 states. |
| F7 | Done: `sympodium_azimuth_step_rad` [D] (potato; the code path is potato-only); hashes are from a clean tree. |

## 7. Hygiene

- v1 `daily-hashes-msvc.json` is unchanged against main, and its test passes. Every v2 path is gated on `model_version_ >= 2`.
- `core/models/yield/**`, `coupling/**`, `wofost/**`, `research/**` and `cli/src/cmd_yield.cpp` are unchanged against main.
- `model_profile.schema.json` merge: main's two WOFOST ids are kept with `"versions": [1]`, and the version enum is [1, 2]. This is
  correct. `config.cpp` reads `versions` for every profile; an unprofiled spec can only pick F/B/S (the run-spec variant enum),
  which have `[1, 2]`.
- The docs agree with the code and the JSON (counts, 42/5 transitions, A1), except the items in R1 and R2 and N2/N7 below.

## 8. Required before merge

**R1. The p247 attribution is wrong.** Text in `tests/plausibility/known_failures.py:61-62` (T5max) and `:70` (T11),
`docs/REBASELINE_2026-12.md:70` (mechanism 2) and `:85`, and `BASELINE_MODEL_AUDIT.md:14` ("TOMSIM's over-predicted canopy").

Heuvelink 1996 p247 says the LAI over-estimate "could be explained by a strong overestimation of SLA over the whole experimental
period (Fig. 7A)". The 6.8 vs 3.9 values are one treatment (fruit pruning, Exp 3). The map says the same: tomato-072 notes, "SLA is
a seasonal forcing function ... LAI predictions are therefore weak". The source does not say "LAI = leaf DW x SLA has no
canopy-level limit".

In S, the peak (2.76 m2 at d120, calypso) is reached while R = 0.66, not only in the sink-limited window d62-96. The drivers are the
TOMSIM unit sink (about 2.8 g d-1 at 20 C, comparable to TOMSIM's calibrated 2.8 g d-1, p191), the SLA of 334 cm2 g-1 set by the [E]
thresholds `sla_par_low/high_mj_m2_day`, and the RUE-LAI feedback. Rewrite as follows:

- state the S mechanism with the [E] SLA interpolation named;
- cite p247 only as "TOMSIM's own LAI was over-predicted, attributed by the author to SLA overestimation";
- optionally cite p191 ("storage of excess assimilates ... may lead to an over-estimate of vegetative sink strength").

**R2. The T14 multiplier is wrong.** `known_failures.py:90` says "combined multiplier 0.6 x 0.8 = 0.48". The code applies
`min(water, nitrogen)` = 0.6 (`core/src/sim/simulation.cpp:370`), and the check text itself says "multiplier 0.6". The ratio
0.28-0.30 is about half the multiplier, so the compounding is stronger than stated. Correct the number and the sentence.

## 9. Non-blocking (follow-ups)

- **N1. Seedling stall (T15 x 13, T3).** Needed before E4/G1, since an unprofiled versioned spec now selects v2 and the app will
  show a tomato S seedling frozen for 10-19 days. Following rule 6 (more complete solution, recorded [D]), add a declared seedling
  sink:
  - start each leaf's sink at initiation on the template's `leaf_initiation` clock rather than at appearance; or
  - add an [E] hypocotyl/root sink before leaf 1.

  Then re-run the probe and tags.
- **N2.** The T13dm text says "up to 17 g of free reserve"; calypso 16 C reaches 21.2 g (rx958 ends at 16.3 g). Give the range.
- **N3.** The potato tuber record cites eqn 3.1a for the sink, but the allocation is the generic proportional R rule, not LINTUL's
  f_tb = P_tb/(dW + P_tb) (Kooman p58 eqn 3.1d). State that in the note as [D].
- **N4.** The potato S leaf carbon is for 3 main stems (`axes_per_propagule` 3 [E]) but is drawn on one stem system, so the drawn
  leaves are about 3x the mapped area (display clamp 2x length). It is documented as [D]; mention it in the app notes.
- **N5.** Z5a passes at 150.04 against 150 and flips when the [E transfer] maize reserve bound is 0.2. Report it as an edge pass.
- **N6.** T14 (and the T15/T16 [D] rules) have no mapped evidence but are counted as "independent". Consider an "unsourced
  expectation" tag so that 113 counts only checks with literature evidence.
- **N7.** `REBASELINE_2026-12.md` §1 still says "main e1bbe64 merged in"; the branch now contains 0623d66/cd95461.
- **N8.** `cs_sim_metrics_table` and the CLI CSV gain columns for version 1 too (appended, gDM). Consumers that read by position
  are unaffected; mention it in the B-track changelog.
