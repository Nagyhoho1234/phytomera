# Second independent review: CropSim model version 2.1 candidate after rework (N1 + N4)

Reviewer: independent scientific and code review, read-only (2026-12-04).
Branch `worktree-agent-ac995e32760b47df4`, code commit `c186ec6`, then `45cbe16` (candidate hashes) and `8f08595` (docs).
`git diff --stat c186ec6 HEAD` touches only the candidate hash file and `docs/REBASELINE_2026-12.md`. Main is now
`a2759ec`. It gained E5/C6b (WOFOST potato/maize coupled to the v2 architectures) after the first review. The merge base
is still `6b688ae`, and `git merge-tree` merges cleanly.

## Verdict: FAIL as one unit (do not promote the v2.1 goldens, do not regenerate the dataset)

The rework fixes what the first review blocked on. The root no longer self-feeds (root:shoot 0.13-0.15). Carbon now builds
leaf area, and the whole-plant seedling trajectory is plausible: it agrees with three corpus sources (below). N1 still puts all
of that growth into the **cotyledons**. The source rate (A2-006 p20) is a whole-seedling canopy rate that is carried
by true leaves. The cotyledons reach 17 cm2 at 20 C and **78 cm2 at 16 C**, against about 1-2 cm2 in the corpus. The
16 C case is not disclosed. N4 is adoptable on its own.

**Recommendation: adopt N4 only now; rework N1 once more (section 7).**

## What I ran (own Release build of HEAD = code of `c186ec6`, `out/review2/build`, MSVC 19.51, 4 threads)

| Check | Result |
|---|---|
| ctest, branch | 248 / 248 pass |
| ctest, **merged tree** (main `a2759ec` + branch, `git merge-tree` -> `git archive` -> `out/review2/merged`) | 256 / 256 pass |
| Hash recapture, branch build | identical to `daily-hashes-msvc-v2.1-candidate.json` in all 9 series (`git_dirty` false) |
| Hash recapture, **merged-tree build** | identical to the candidate file in all 9 series (main's E5/C6b do not touch these runs) |
| Against promoted v2 | tomato F/B, maize F/B/S bit-identical; tomato S differs from day 8, potato F/B/S from day 15 |
| Promoted goldens | `daily-hashes-msvc-v2.json` and the v1 file untouched (`git diff main HEAD` empty for both) |
| Template check | tomato 284 (E 84), potato 309 (E 95), maize 260 records; 0 errors, 0 warnings |
| Plausibility v2 (my build) | 326 / 385; identical per check (value and pass) to the implementer's `n1b_final_v2.json` |
| Plausibility v1 | 144 / 385, identical per check to main |
| pytest (`tools/py/tests` + `tests`, my build) | 774 passed, 20 skipped, 59 xfailed (none XPASS), 4 failed: exactly `test_model_version_2_golden_hashes` for tomato S and potato F/B/S (expected until promotion). Matches the implementer's claim |
| Seedling probe (`out/review2/probe.py`, override `/phenology/simulation/seedling_leaf_area_relative_growth_rate_per_day`) | 14 runs: rate 0 / 0.196 / 0.22 / 0.242; 16, 20 and 24 C; PAR 3 and 6 |

## 1. Physiological plausibility of N1

**Whole plant: now plausible.** Calypso S, 20 C, PAR 6:

| Quantity | v2 (rate 0) | v2.1 (0.22) | Corpus |
|---|---|---|---|
| Plant DM at 440 / 690 / 1035 degCd | 0.05 / 1.6 / 44 g | 0.67-0.74 / 9.4-10.4 / 62 g | Merlice 0.9 / 14.8 / 60.5 g (tomato-038 p11, L?) |
| Leaf + cotyledon DM, day 30 (23 d after emergence) | 11 mg | 161 mg (total 239 mg) | 234 mg leaf DM at 30 d after sowing, 16 C minimum (tomato-053) |
| Live leaf area 12 d after emergence (day 19) | 1.05 cm2 | 5.3 cm2 | A2-006 p20 fits at 12 d: 10.8 (MT) to 45 (LR) cm2 |

The total seedling is not too big. If anything, it is still at the low end of A2-006. This is the main scientific gain of the
rework.

**Organ assignment: not plausible.** The sink lands on the cotyledons only. Leaf 1 appears at 270 degCd (tomato-038 p11,
L?), so all pre-leaf growth becomes cotyledon:

| Run | Day before leaf 1 | Cotyledon area | Cotyledon DM | Display `growth` (length x) |
|---|---|---|---|---|
| 20 C, PAR 6 | 25 | 17.4 cm2 | 52 mg | 2.00 (clamped) |
| 20 C, rate 0.242 | 25 | 22.4 cm2 | 67 mg | 2.00 (clamped) |
| **16 C, PAR 6** | **35** | **78.0 cm2** | **234 mg** | 2.00 (clamped) |
| 24 C, PAR 6 | 21 | 9.8 cm2 | 29 mg | 1.58 |
| 20 C, PAR 3 | 25 | 14.7 cm2 | 37 mg | 1.94 |
| v2 (rate 0), 20 C | 25 | 1.1 cm2 | 3.2 mg | 0.52 |

- Corpus cotyledon size: A2-006 p20 starts its fits at cotyledon unfolding with 0.91 (MT) and 2.17 (LR) cm2 of projected
  area. The template draws two cotyledons of 2.5 x 1.2 cm (about 3.9 cm2 of full blade area). No corpus source supports a
  tomato cotyledon pair of 10-80 cm2. I found no mapped cotyledon area or mass in either PARAMETER_TABLE.
- **The source is misrepresented.** In A2-006 (p4, Fig. 2; p20 sec. 3.5) the canopy area grows from 0.9-2.2 to 16-73 cm2
  over the 14 d from cotyledon unfolding to **3-5 true leaves**. The rate is carried mostly by true leaves. The tomato.yaml note
  quotes the endpoints correctly, but applying the rate to cotyledons alone gives cotyledons a growth capacity they do not have.
- The underlying conflict is the first-leaf lag. A2-006 seedlings have 3-5 true leaves after about 14 d at 26/20 C (about
  270 degCd at base 4). By that thermal time the model has none. The rework hides this conflict in the cotyledons. It does
  not resolve it.
- **Temperature artefact (undisclosed).** The rate is per day, but the period it acts over is a thermal-time lag. At 16 C the
  lag lasts 26 d after emergence instead of 19, so the cotyledons compound for 7 more days and reach 78 cm2. A2-006 was
  measured at 26/20 C. Real seedling RGR falls in the cold, so the rate should scale with thermal time.
- **Drawing and area disagree.** The display clamp (`growth` <= 2, area x4) lets the drawn cotyledons show about 7.8 cm2,
  while the leaf-area metric carries 17.4 cm2 (20 C) or 78 cm2 (16 C). A regenerated dataset or LiDAR export would contain
  seedlings whose drawn organs and exported area disagree by 2-10x.
- **Discretisation (minor).** The sink is applied as x1.22 per day, so the realised continuous rate is ln 1.22 = 0.199 d-1
  (cotyledon DM 4.8 -> 15.8 -> 52.1 mg over 6-day steps). The A2-006 exponents are continuous rates. The note's
  "grows at up to 0.22 d-1" is therefore about 10% high. Either use exp(0.22)-1 per day or say so.
- At PAR 3 the seedling is still almost sink-limited (sink satisfaction 0.93-1.0 before leaf 1). A2-006 grew at about
  10 000 lux for 14 h, a low light level, so this is not unreasonable. It does mean the early phase barely responds to light
  or stress, and that drives the T12dm and T14 gains (section 4).

## 2. Is [E] honest, and was the value tuned?

- **[E] is the correct label. It should not be [M].** A2-006 has no parameter rows (evidence brief only, adoption check
  pending). The quantity is projected canopy area of imaged seedlings, the value is applied to dry mass, and (section 1) the
  organs and conditions differ. The citation (A2-006 p20, both fits, both cultivars) is accurate; I checked the physical page.
- **No sign of tuning.** The value and the code are in one commit (`c186ec6`, 06:02), so git alone cannot prove the order.
  The logs show one build (05:56:53), one plausibility run (05:57:38), then the commit, with no runs at other values. The
  stronger evidence is the sensitivity probe across the whole source range 0.196-0.242:
  - T3@440 stays between 0.58 and 0.85 g (window 0.3-3).
  - T3@690 stays between 10.0 and 10.6 g (window 5-45).
  - T4b S stays between 0.38 and 0.39 m2 and T4c S between 18.8 and 19.4 g (both fail).
  No pass/fail outcome depends on where the value sits inside the source range, so the midpoint was not chosen to pass a
  benchmark. It is not [C].

## 3. New failures and the calibrated count

- **T4b/T4c S (calibrated, 42 -> 32 / 54): a real consequence, not a bug. The known_failures text is accurate.** The
  anthesis day does not change (calypso day 57 = 800 degCd, merlice day 55 = 768 degCd, with and without the sink). At that
  day the leaf area is 3.5x larger (0.111 -> 0.388 m2) and the plant DM 3.5x (5.5 -> 19.2 g).
  - The underlying issue is a conflict between two benchmark sources, not the calibrated delay itself. Table 3 of tomato-072
    (p25) describes transplants raised at low light: 1.42-8.21 g ("usually 4-8 g"), 35-70 d from sowing. The merlice data
    (tomato-038, LED + CO2) show 14.8 g at 690 degCd and 19.8 g of leaf DM alone at 800 degCd.
  - At 768-800 degCd, the model's 18-19 g sits between the two. In this environment the model cannot pass T3 (in-sample)
    and T4 (calibrated) together. Neither check is independent evidence, so this is an expected trade-off.
  - The implementer was right not to refit `anthesis_delay_days`. Its note in tomato.yaml (line 252) still says "12 d was
    chosen ... because the benchmarks then pass". That is no longer true under v2.1 and has to be updated if N1 is ever
    adopted.
- **T8b S x3 (independent, 0.1004 against 0.10): an edge flip. Its reason text is imprecise.** The root share at first
  anthesis is identical with and without the sink (0.1296 on day 57). The seedling sink adds only about 0.27 g of root by day
  40. The +0.008 arises after the first harvest from the larger vegetative crop (root 24.8 -> 26.2 g on day 130), not from
  "the seedling leaf sink" directly. Both v2 (0.092) and v2.1 (0.100) are already 1.5-2.5 times the literature root share of
  4-6% (tomato-072 p115/p134, tomato-056 p16), so the flip is not a meaningful change.

## 4. Reporting

- The headline order is fixed. REBASELINE section 9 leads with literature-backed independent checks, 109 -> 113 / 140, then
  105 / 132 without C1, and the table shows before -> after for every category, including the rejected first candidate.
  I reproduced every number.
- **Omission: all of the literature-backed gain is T12dm.** T12dm (10 checks) goes from 2 to 9 passes and T8b loses 3. The
  candidate's own known_failures entry says T12dm "should be redefined and pre-registered before it is used as a
  pass/fail" for seed-started plants. **Excluding T12dm, the literature-backed independent count falls from 107 to 104 / 130.**
  The T12dm and T14 gains come from the near light- and stress-insensitive seedling sink (section 1). The headline should
  state both points.
- Disclosed: 17 cm2 cotyledons at 20 C, "probably too large" at day 40, the calibrated drop and the T4/T8b causes.
  Not disclosed: the 16 C case (78 cm2), the draw/area mismatch, and the per-day rate applied over a thermal-time lag.
- The first review's corrections are applied: tomato-029, known_failures line 23, A2-006 cited, root via the mapped 0.15
  share, [D] record with the alternative considered.
- Hash file label: `capture_baseline_v2.py` writes `"status": "approved 2026-12-04 ..."` into the **candidate** file. It
  should read "candidate, not adopted" until promotion.

## 5. N4 documentation (sound; first-review items addressed)

- The [D] record for stem count vs structural DM is in the note of `potato_stem_base_radius_m` (potato.yaml:351-355), and
  REBASELINE section 9 has the 1/3/5-stem table.
- The disclosed side effects are complete: P1 height 0.743 -> 0.719 m, 3 inflorescences, `leaf_count` per stem system (38
  vs 114 drawn), the 14 cm drawn F/B blade below the 20-30 cm range, F peak +1.3%, and S identical.
- The development_v2.cpp header is qualified for the new random keys.
- Minor items:
  - The [D] decision sits inside an [E] record's note, not in its own record.
  - The 1/sqrt(axes) rule and the 1-5 clamp stay hard-coded. This is disclosed.
  - The table values differ by 0.1 g between potato.yaml (15.5 / 30.0 / 44.5) and REBASELINE (15.4 / 29.9 / 44.4).
- Main's C6b couples WOFOST potato to the v2 B architecture with per-leaf caps (`kLeafAreaCapRatio` 4 x the template
  area). Under N4 the total cap capacity is unchanged (3 stems x 1/3 blade area), and the merged tree passes all 256 ctest
  cases, including `test_field_coupling`.

## 6. Hygiene: pass

The candidate hashes come from the clean commit `c186ec6` (`git_hash` c186ec676659, `git_dirty` false). They reproduce on
my branch build and on the merged tree. The promoted goldens are untouched, the template check passes, and ctest passes on
both trees. Plausibility v2 and v1 reproduce per check. The only pytest failures are the expected promoted-golden hash tests.

## 7. Recommendation

1. **Adopt N4 only.** Revert or omit the N1 hunk in resources_v2.cpp and the tomato.yaml record. Recapture the v2.1 hashes
   on the merged tree, where only potato F/B/S should change. Then promote them with their own REBASELINE entry, fix the
   hash-file status label, and regenerate the dataset for potato.
2. **Rework N1 a third time.** Keep the [E] rate, its citation and the mapped 0.15 root share, and change three things:
   - (a) **Cap the cotyledons** at a cotyledon final size ([E]; the corpus gives about 1-2 cm2 projected at unfolding,
     A2-006 p20, and the template blade is 3.9 cm2).
   - (b) **Route the rest to true leaves.** Either create leaf organs at initiation on the `leaf_initiation` clock and count
     them as leaves once they pass the visibility threshold of tomato-038, or add a mass-conserving pre-visible apical leaf
     pool [D] whose DM and area pass to leaves 1..n at appearance and count for interception. Also re-check the 270 degCd
     first-leaf lag against A2-006 (3-5 true leaves in about 270 degCd) and tomato-060 (largest leaf 12.8-15.3 cm at 21 d).
   - (c) **Express the rate per thermal time.** 0.22 d-1 at A2-006's 26/20 C is about 0.011 (degCd)-1 at base 4. This is
     close to the cross-crop LINTUL juvenile 0.012 (degCd)-1 (potato-033 p40). Apply the continuous rate as exp(r)-1 per step.
   Then re-run the probe at 16, 20 and 24 C. Report cotyledon area, true-leaf count and area, and drawn vs exported area,
   and give the literature-backed count with and without T12dm. Update the [C] note of `anthesis_delay_days`.
3. Do not regenerate the tomato dataset until N1 passes review.
