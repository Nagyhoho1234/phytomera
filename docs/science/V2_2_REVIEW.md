# CropSim v2.2 (tomato S seedling): independent review

Reviewer: independent (did not write the code). Date 2026-12-04. Branch `v22-seedling`, commits `0f99f17`, `942af94`, `c505b37`,
`f3351ce` on main `87967f9`. Checklist: `docs/science/V2_2_SEEDLING_DESIGN.md` section 5.5.

**Verdict: PASS with fixes.** The model change is faithful to the memo, deterministic and mass-conserving. F/B, maize and potato are
bit-identical. No value was tuned. The defects are in the test harness and the reporting. The most serious one is a pre-existing
harness bug: it makes the three new T8b strict xfails false and explains the "0.0960 vs 0.1002" puzzle. It is not model
non-determinism.

## 0. How this was checked

- Fresh detached worktrees at `f3351ce` (`C:\cropsim_work\v22rev`) and `942af94` (`C:\cropsim_work\v22rev_c2`). Release, `msvc`
  preset, `-j 4`, vcvars64, VCPKG_ROOT from VS 18. Process-scoped `SetErrorMode(0x8003)` (repo `scripts/process_errors.ps1`; Python
  drivers call it via ctypes). Logs: `C:\cropsim_work\v22rev\out\logs\v22rev_*.log|json`. The branch was not modified.
- ctest 267/267, including the 11 `[seedling-v22]` cases (`v22rev_ctest.log`). Template check: tomato 286, potato 309 and maize 260
  records, 0 errors, 0 warnings.
- pytest `tools/py` + `tests/plausibility`: 1 failed, 757 passed, 13 skipped, 66 xfailed, 0 XPASS. The single failure is the intended
  `test_model_version_2_golden_hashes[S-tomato-rx958_managed_reference]` (`v22rev_pytest.log`).
- Golden: I ran `capture_baseline_v2.py` twice. Both runs were byte-identical to each other and to the committed
  `daily-hashes-msvc-v2.2-candidate.json` (built from clean `c505b37`, `git_dirty` false; `f3351ce` has no core change). Against the
  promoted v2 file, tomato F/B, potato F/B/S and maize F/B/S are identical. Tomato S differs from day 0.
- Switch-off check: tomato S with `leaf_initiation_from_emergence` overridden to 0 reproduces all 212 promoted v2 daily hashes. The
  override is therefore an exact v2 proxy, and I used it for the v2 comparisons below.
- Plausibility suite: my result JSON equals the implementer's `v22_after_plaus.json` value for value (319/385).

## 1. Fidelity to the memo

| Item | Finding |
|---|---|
| Initiation clock | Faithful. 3 x FR(T, A) uses the de Koning ln-T law (tomato-056 p31 "leaf initiation = 3 x FR", p47 eqn 3.2.3, checked in the map) with its own truss number A = (I - 9)/3. It runs from emergence and is not gated. The law has no base temperature. Base 4 C (tomato-038 p5, checked) enters only through the 270 degCd count lag and the `initiation_tt` bookkeeping, as the memo intends. Merlice (thermal-time phyllochron clock) uses its own counted-leaf rate (`c505b37`), so its lag is also 270 degCd. Caveat: the ln-T law is valid for 17-27 C (tomato-056 map l.30), so the 16 C runs are extrapolation. This is pre-existing |
| TOMSIM tail | Faithful. Sink = 2.96/3 x Richards(s) (tomato-072 p190 eqn 5, a/b/c/d 0.138/4.34/0.278/1.31; p152-153 for 2.96; all checked in the map). It is evaluated on [s_init, 1) with s_init = -0.286 set at initiation. The stage advances at 1/P_fruit(T) (tomato-056 p57 Table 3.4.2: 71.9/62.0/56.2/48.6 d at 17/19/21/23 C, checked; the 59 d interpolation is correct) and is not reset at the count. The leaf:stem split is 7:3 and the stem part goes to the zero-length internode |
| Stage at the count | 0.019 (20 C), 0.047 (16 C), 0.020 (24 C) against the memo's 0 / +0.03 / -0.01. The +0.02 offset at 20 C is one day of stage, because the stage advances on the birth day. This is inside the A7 bound of +-0.05, but 16 C sits at 0.047. Recommend documenting the one-day bias (or skipping the birth-day increment). Not a blocker |
| Tuning | None found. The only new number (-0.286) follows from the stated formula. `cotyledon_expansion_days` 4 is the unchanged default. No benchmark window changed. No [C] value changed |
| Provenance | Every new record has a map id and physical page. I spot-checked tomato-038 p5/p11, tomato-056 p31/p47/p57, tomato-072 p25/p152-153/p190/p192 and tomato-048 p5 Table 4 against `literature/maps`, and all agree. A2-006 is cited only qualitatively and is correctly flagged "adoption check pending". Minor: the T8b xfail text calls the root rule "[E]", but it is [M] tomato-072 p238 |
| D4, D5, frame fields, bundle | Implemented. The D4 cap is limited to tomato S, so TPS stays bit-identical. Bundle round trip is tested |
| Memo risk F1 not acted on | The pre-registered signal "pair < 0.9 cm2 at 20 C -> fallback F1" fired: 0.883 cm2 at 20 C/PAR 6 (calypso, merlice) and 0.82 at PAR 3. It is neither disclosed nor answered. **Required: a recorded decision.** Either apply F1 (epigeal reserve feeds the cotyledon first; this changes the tomato-S hashes) or record a [D] reason for not applying it (3% below the lower end of an evidence brief whose adoption is still pending; 16 C 1.24 cm2 is inside) |

## 2. Seedling plausibility

Calypso S, PAR 6, structural DM interpolated exactly as T3 does (`v22rev_seedling.log`):

| | 440 degCd | 690 | 1035 |
|---|---|---|---|
| 20 C v2.2 | 0.80 g | 10.2 g | 63.4 g |
| 16 C v2.2 | 2.03 g | 17.5 g | 93.8 g |
| 16 C / 20 C, v2.2 | 2.5x | 1.7x | 1.5x |
| 16 C / 20 C, **v2 (switch off)** | 2.4x | 6.0x | 1.8x |
| Merlice (tomato-038 p11) | 0.9 | 14.8 | 60.5 |

The REBASELINE figures (0.89/13.27/74.9 and 2.51/21.45/112.6 g) are `total_dry_matter_g` (including the free reserve) at the day
rounded up. They are not the T3 quantity. Report the T3 metric, or label the figures.

**Mechanism of the 16 C excess: a temperature-response artefact inherited from v2. v2.2 did not create it.** The seedling's per-day
relative growth rate is almost temperature-independent: 0.178 d-1 at 16 C against 0.203 d-1 at 20 C, from 3 mg to the 440 degCd DM.
440 degCd takes 36.7 d at 16 C but 27.5 d at 20 C, so the cool plant gets 9 more days of exponential growth per unit thermal time.
The causes:

1. The source has no temperature term. The net RUE is temperature-independent and there is no maintenance respiration (see the
   T13dm xfail).
2. The TOMSIM sink per day depends only on stage. Its clock clamps at P_fruit(17 C) = 71.9 d below 17 C, so the 16 C sink per day
   equals the 17 C sink.
3. The initiation law is extrapolated below 17 C.

A control at equal light per degCd (16 C at PAR 4.5) is still 2.0x the 20 C plant at 440 degCd. Light-days are therefore not the
whole cause. The PAR-dependent SLA confounds this control.

The literature points the other way on magnitude. tomato-048 p3 Table 2 gives a seedling leaf-area relative growth of 0.06-0.11 d-1
at 14/14 C against 0.16-0.18 at 22/22 C. That is a strong per-day temperature effect and roughly equal growth per degCd (base 4).
The model's 16/20 per-day ratio is 0.88, so the cool seedling is too large per degCd. A mapped lead for later work is the TOMGRO
temperature factor on node initiation and sink strength (tomato-072 p216 eqn 2). It is not for v2.2.

This is not a v2.2 blocker: T3 is scored at 20 C only, and the same mechanism already sits in the T13dm xfail. It must be disclosed
in REBASELINE section 10.

**Mass balance across the pre-visible pool.** It closes. In 21 full-season runs (calypso and merlice at 16/20/24 C x PAR 3/6, all
five paramsets at 20 C, and the switch-off runs), the closure identity and the organ-sum = `dry_biomass_g` both hold to a relative
error of 0.0. The uncounted pool is small: at most 8-9 leaves, 0.004-0.009 m2 and 0.11-0.26 g. At most 6-8 uncounted leaves are left
over at the season end after the counter stops (<= 0.005 m2). Nothing is lost through the D4 cap.

**Drawn versus exported area.** They are equal (relative error 0) for every tomato S leaf and cotyledon on every day of the same 21
season runs. In v2 the clamp gave up to 0.89 relative error. The largest drawn blade is 0.61 m (0.72 m at 16 C), against 0.61 m in v2
and 0.36 m in B. Single leaves reach 0.15-0.20 m2, as in v2 (T5max family).

**New side effect (should fix, not blocking): `height_m`.** Uncounted leaves carry the full template blade end point (z rise 0.22 x
template length), even though they are drawn at growth 0.03-0.25. Height is the maximum organ end point z, so S height now differs
from B before the count. At day 20 it is 0.050 m against a mesh z-max of 0.011 m. T2@440 S changes from 13.4 to 16.4 cm (B and v2:
13.4). It still passes, but A4/A6 do not cover height. Exclude uncounted leaves from `height_m` (or use the drawn end point), or
disclose it.

## 3. Calibrated 42 -> 32 and `anthesis_delay_days`

- **Anthesis is identical.** A4 passes for 5 paramsets x 16/20/24 C at PAR 6. I also checked the nominal scenario of all 5 paramsets
  and 16/20/24 C at PAR 3 (`v22rev_anthesis_identity.log`). Leaf count, truss initiation nodes, flowering threshold, anthesis and
  first-harvest days are all equal to the switch-off v2 run.
- **The 10 lost calibrated passes are exactly T4b S x 5 and T4c S x 5.** These are calibrated by base id (`CALIBRATED`). T4b is
  0.391-0.431 m2 against <= 0.25 (v2: 0.075-0.111). T4c is 19.4-21.4 g against <= 16 (v2: 3.7-5.5). The cause is a 3.7x heavier,
  leafier plant on an unchanged anthesis day. No timing moved.
- The probe-driven key change moved T5min-rx958-S into calibrated (correct per the probe). **Error:** it dropped T5min-merlice-S,
  which both the implementer's and my probe output list under `anthesis_delay_25`. CALIBRATED_KEYS was therefore edited by hand,
  against memo 4.3(2). Add the key.
- **Probe (`v22rev_delay_probe.log`, information only):** anthesis cannot move before day 55. With a delay of <= 10 d, calypso
  reaches anthesis on day 55 (T4b 0.342 m2, T4c 16.95 g). Merlice is on day 55 whatever the delay. No delay value therefore makes
  T4b/T4c S pass. A refit would be both forbidden and ineffective.
- **Decision:** the 12 d value is **not invalidated**. Its only effect is timing. Timing is unchanged, T4a still passes (14-15
  leaves) and T4b/T4c fail for reasons the delay cannot reach. Its [C] justification, however, now rests on T4a only. The rewritten
  note ("retained, not refitted") is honest. Keep it for v2.2.
- Before the value is cited as evidence-backed, re-derive it from mapped timing only and pre-register it:
  - inputs: leaves above the truss-1 node at anthesis (tomato-072 p25 Table 3) x 3·FR phyllochron (tomato-056 p31/p47), plus the
    days-to-anthesis check;
  - that change touches F/B/S, so it is its own re-baseline, not part of v2.2.
- The memo's pre-registered timing line (57 d from sowing) is printed only as corpus text. State it as a result. It is inside
  tomato-028 (57-62 d) and tomato-072 (35-70 d) but about 6-11 d late against tomato-060 (39.0-44.4 d from germination).

## 4. T8b: not real (harness bug)

`plausibility_lib.py` lines 409-417 reference `root_share` as a free name: `root_at_anthesis` and the T8b `lambda p=p: root_share(...)`
do not bind it. The name is rebound on every paramset iteration, so at call time all of them use the **last** definition (merlice).
T8a and T8b for rx958, calypso, calypso_long_cycle and counter are therefore Merlice's root share evaluated at their own anthesis or
harvest day. The bug is pre-existing on main.

| T8b S | harness (bug) | correct binding v2.2 | v2 (switch off) |
|---|---|---|---|
| rx958 / calypso / calypso_long | 0.1002 (fail) | 0.0920 / 0.0926 / 0.0926 (pass) | 0.0865 / 0.0870 / 0.0870 |
| counter / merlice | 0.0934 | 0.0967 / 0.0934 | 0.0889 / 0.0846 |

The three new strict xfails encode the bug, and their text ("larger seedling ... slightly larger root, edge failure by 0.0002") is
false. Once the binding is fixed they turn into strict XPASS failures. Required: bind `root_share=root_share` in both places (patched
copy in `out/plaus_fixed/`, 2-line diff) and delete the T8b entries. T8a moves by at most 0.002 and still passes.

## 5. Determinism

**Not non-determinism.** The T8b checks for the calypso family read the Merlice series (section 4). `c505b37` changed only Merlice,
whose initiation now follows the phyllochron clock. So the check value moved from 0.0960 to 0.1002 while the calypso runs stayed
identical. Reproduced on my builds:

- the `942af94` build gives merlice-series 0.09597 and own calypso value 0.09264;
- the `f3351ce` build gives 0.10022 and 0.09264 (`v22rev_t8b_*.log`).

Each was run twice with identical output. Two golden captures are byte-identical, and so are two independent plausibility runs
(mine and the implementer's). The cause is a deterministic cross-paramset read in the harness: a correctness bug, not a determinism
violation.

## 6. Counts (reproduced; definitions as in REBASELINE section 10)

| | v2 | v2.2 as reported | v2.2, harness fixed | + T5min-merlice-S key |
|---|---|---|---|---|
| literature-backed independent, with T12dm | 109/140 | 109/140 | **112/140** | 111/139 |
| same, without T12dm | 107/130 | 104/130 | **107/130** | 106/129 |
| independent (all) | 120/181 | 143/181 | 146/181 | 145/180 |
| in-sample | 134/150 | 144/150 | 144/150 | 144/150 |
| calibrated | 42/54 | 32/54 | 32/54 | 33/55 |
| all | 296/385 | 319/385 | 322/385 | 322/385 |

v2 under the fixed harness is unchanged: all v2 own T8a/T8b values pass. v2.2 therefore loses no literature-backed check. It gains
T12dm@end x 3, T15 x 13, T3@440/690 x 10, T14 x 5 and T16-nominal x 5. It loses T4b/T4c S x 10 (calibrated).

## 7. Hygiene and REBASELINE section 10 honesty

These must be corrected before promotion:

1. The T8b paragraph, the "disclosure" paragraph and the counts: use section 6. The 0.0960/0.1002 shift is explained in section 5.
2. **The dataset leaf-share paragraph is wrong.** `cli/src/cmd_dataset.cpp:174` builds an unversioned run spec, so the dataset runs
   **model version 1** for every variant. The dataset-v2 tomato S sample at dse 23 has 10 leaves, 0.677 m height and 3 cm2 of leaf,
   which is v1 behaviour. v2.2 cannot change the dataset.
   - Measured with the v2.2 build on a 472-sample smoke run of `examples/dataset/v2.json` (B/S, baseline+cool, 2 seeds;
     `v22rev_dataset.log`): tomato S leaf+cotyledon share of all points is 0.0032 (baseline) and 0.0076 (cool), against B 0.205.
     This is the same as dataset-v2 (0.0028).
   - **Answer to the preflight question:** no. With the current generator the S leaf share stays at about 0.003, below the
     `MIN_CLASS_SHARE` 0.005 of `tools/ml/preflight.py`, whatever happens to v2.2.
   - If the generator selects model version 2, the mesh proxy says S v2.2 leaf-class share of aboveground mesh area is 0.91-1.0 on
     days 8-32 (B 0.76-1.0, whose scan share is 0.16-0.26; `v22rev_mesh_leafshare.log`). The share should then clear 0.005 by more
     than 10x at group level. The earliest dse days may stay near the threshold.
   - Required separately: make the dataset select the model version explicitly. The cause was never the seedling stall, because even
     v2 S meshes are 52-100% leaf.
3. Seedling DM figures: use the T3 metric, or label them "incl. reserve, day rounded up". "Zero-assimilation days 2 (16 C)" counts
   the emergence day and the day-113 management event. Inside the seedling window it is 0 in every run.
4. Stale xfail text:
   - T4b merlice is 0.39 m2, not 0.34;
   - T4c range is 19.4-21.4 g, not 17.0;
   - T5max is 2.67-2.81;
   - T13dm is 1.62-1.84;
   - T12dm@d120 is 0.34-0.36.
5. Disclose the 16 C mechanism (section 2), the F1 trigger (section 1) and the `height_m` shift (section 2).

## 8. Required fixes, blockers, promotion

- **Blockers in the model:** none.
- **Required before promotion:**
  - (a) harness binding fix and removal of the T8b xfails;
  - (b) CALIBRATED_KEYS regenerated from the probe output (add T5min-merlice-S);
  - (c) the REBASELINE section 10 corrections in section 7, including the dataset statement;
  - (d) a recorded F1 decision.
- **Should fix:** the `height_m` treatment of uncounted leaves, and documenting the one-day stage bias.
- **Golden:** the tomato S candidate is reproducible and correct. Fixes (a)-(c) do not change it. It can be promoted as-is after
  those fixes, provided (d) is recorded as "F1 not applied". If F1 is adopted, recapture the candidate and promote that instead.
