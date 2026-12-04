# Height gap of the v2 plants in the Pheno4D-matched window: diagnosis and literature-only fix (diagnosis fix 2)

Status: diagnosis memo, 2026-12-04 (agent hgap, Opus). Analysis only. No generator, scanner, model or harness code was
changed, and nothing was regenerated. Scope: why the model-v2 plants are too short in dataset v3
(`C:/cropsim_work/dataset-v3`, main e91a91d plus dataset fixes F1/F3/F4), and the fix for F2 ("seedling-window shape")
of `DATASET_V2_GAP_DIAGNOSIS.md`. Read with `DATASET_V3_CANDIDATE_REPORT.md`, `docs/TRACK_A_IMPROVEMENT_PLAN.md` §2 and §9,
`docs/science/V2_2_SEEDLING_DESIGN.md` and `V2_2_REVIEW.md`.

## 0. Bottom line

1. **The plant model causes the gap.** In the matched window (days since emergence, dse, 0 to 20 for tomato and 0 to 12
   for maize) the v2 plants have almost no vertical structure. Neither the scanner nor the day alignment causes it.
   - **Tomato.** Two cotyledons are fixed at z = 10 mm. There is no hypocotyl, and the shoot apex sits at soil level.
     F/B have no true leaf until the 270 degCd count. S has uncounted leaves, but they lie at z = 0, under the
     cotyledons. The drawn plant is 10 to 12 mm tall until dse 17 to 22.
   - **Maize.** The only upright organ is the 25 mm coleoptile. Leaves are born on a **collar** clock and start at 3 %
     of their length. They are drawn 12.4 degrees above horizontal, and there is no sheath or pseudostem. The drawn
     plant is 25 to 40 mm at dse 12.
2. **Scene objects inflated the observed ratio, not the plant.** The diagnosis predicted 0.19 and 0.11. Dataset v3
   reports 0.31 and 0.14. The D2 height is label-free (p99.9 z minus soil level), so it includes the 20 mm pot rim (in
   49 % of clouds) and the support pole (28 to 30 %), whose height is max(1.1 H, 50 mm). Measured on plant points
   only, the synthetic window median is 12.3 mm for tomato (ratio 0.19) and 31 mm for maize (ratio 0.12). The
   prediction was right.
3. **D2 fails while the literature checks pass because the checks never look at the window.**
   - The first T2 point is 440 degCd. The window ends at 240, 320 and 400 degCd at 16, 20 and 24 degC.
   - T2 is in-sample (lag, klen and tmlen come from tomato-038).
   - T2 reads `height_m`, which uses template end points rather than drawn geometry.
   - Maize has no height check before silking (Z4 is final height only).
4. **Tomato D3 NN (4.62) comes from the pot soil, not the plant.**
   - The pot-limited soil (F3) is 50 to 100 mm wide, while the plant is 12 mm tall.
   - Soil is 88 % of the points. The ray budget coarsens the spacing 2.5x, and the uniform 2e5 cap keeps 1/9 of the
     points.
   - F7 is the right fix only in its soil-first-cap form (projected ratio 1.5 to 1.7). Its spacing clamp does nothing
     here.
5. **The fixes are literature-backed, with one exception: no source in the corpus gives a greenhouse tomato hypocotyl
   length.** That value decides the tomato window median, so it must be acquired or pre-registered, never chosen from the
   projections below. Projected tomato D2 is 0.37 to 0.77 for a hypocotyl of 20 to 40 mm. Projected maize D2 is 0.2 to
   0.4, so maize probably still fails. The rest of the maize gap is plant age under unknown greenhouse conditions:
   P01 publishes no climate data, and literature cannot settle that.

## 1. Data, method, hold-out record

| Step | Data (synthetic or model only) | Log |
|---|---|---|
| Synthetic cloud probe | 13,816 `tri_matched` samples in the window (JSON); 462 PLYs, stratified 6 per crop × variant × dse. D2 height, plant-only height and height without scene classes, all from `gap_metrics` definitions | `out/logs/hgap_01_synth*` |
| NN analysis | 270 tomato probe clouds through `gap_metrics.cloud_record`, against budget factor, point cap and spacing draw | `hgap_03_nn.log`, `hgap_04_nn_cf.log` |
| Model runs | tomato rx958 and maize modern_hybrid, F/B/S, 16/20/24 degC, PAR 6. Drawn top (leaf a + (b − a) × growth), `height_m`, stem top | `hgap_02_runs.*`, `hgap_05_t2.log`, `hgap_08_z4.log` |
| Projections | tomato: post-processed v2 frames (B, S; seeds 1 to 3; plus S at PAR 3). Maize: analytic toy from mapped values. Planning estimates, not model runs of the fix | `hgap_06_project.log`, `hgap_07_maize.log` |

- All runs used 6 to 8 CPU workers and no GPU, with process-scoped `SetErrorMode`.
- **Hold-out use.** No real cloud file was opened and no real statistic was recomputed. The analysis used only aggregates
  already in the reports:
  - the D2 ratios from v3;
  - the real medians 63.9 mm (tomato) and 253.6 mm (maize), and the real tomato NN median 5.9e-4, from the
    `gap_summary.json` real tables;
  - the per-day tomato medians quoted in `DATASET_V2_GAP_DIAGNOSIS.md` §2.2.

  This use is logged in `out/logs/hgap_holdout_looks.jsonl`. No parameter in §6 was taken from them.
- Day alignment as before: synthetic day = dse + 1, and Pheno4D day 1 = first sprouts (P01 p5, p9).

## 2. Where the gap comes from (question 1)

### 2.1 Tomato: model geometry in the window

Drawn top, mm (seed 1). Leaf numbers are counted leaves; numbers in brackets are S organs that exist but are not yet
counted:

| dse | B 16 degC | B 20 degC | B 24 degC | S 20 degC |
|---|---|---|---|---|
| 0 to 12 | 10 | 10 | 10 | 10 (0 to 5 uncounted) |
| 15 | 10 | 10 | 10 | 10 (6) |
| 18 | 10 | 10 | 17 (2 leaves) | 10 (7) |
| 20 | 10 | 10 (1 leaf) | 37 (3) | 19 (1 + 7) |
| 25 | 10 | 50 (3) | 136 (5) | 60 |

These are the causes in the code, in order of weight:

1. **No hypocotyl** (`development_v2.cpp` emergence block, l. 400 to 410).
   - The cotyledons are appended with parent 0 at z = 0.01 m. Elongation never moves them: only organs with parent > 0
     are translated (l. 390).
   - The main axis starts at `axis_base` = (0, 0, 0), so the first internode grows from the soil, below the
     cotyledonary node.
   - A tomato seedling is epigeal: the hypocotyl lifts the cotyledons (`tomato.yaml` `germination` note, BBCH, L).
     Phytomer 1 is "hypocotyl + two cotyledons" (tomato-044 p8, Fig. 5 caption).
2. **The leaf count is used as leaf birth, and the counted leaf is too small for its own definition.**
   - F/B create leaf n and its internode only when the 270 degCd-lagged counter passes n (l. 132 to 136, 419 to 423).
     At 20 degC that is dse 17.
   - The leaf starts at growth f = 0.03 (l. 632). Rank 1 is 0.3 × 0.35 m (the [C] rank ramp), so leaf 1 is drawn about
     3 mm long at its count.
   - The mapped count rule says a leaf is counted once it is at least 5 cm long (tomato-038 p6, "leaves counted from
     >= 5 cm"; p11 Fig. 6A). The model contradicts the definition it was calibrated on.
   - v2.2 moved the birth to initiation for S only (D1 of the v2.2 memo), but kept elongation from the count (D6).
     S leaves therefore exist (6 to 10 in the window; leaf 1 is 34 mm long at dse 15). Their internodes have zero
     length, so they sit at z = 0 under the cotyledons. Their tips rise 0.22 × the drawn length and stay below 10 mm.
     S gains nothing in height.
3. **Leaf posture.** Every blade chord rises 0.22 × its length, 12.4 degrees (l. 317, [E]). The mapped petiole angles of
   young tomato plants are 33 to 54 degrees above horizontal (tomato-044 p5 Fig. 1B: upper petiole-stem angle 36 to 57
   degrees; tomato-013 p63 Fig. 2: 49 to 55.5 degrees). This matters only once leaves exist.
4. **Internode timing is not the cause in this window.**
   - Elongation from the count (logistic, klen 0.02 and tmlen 116 from tomato-038 p8) reproduces T2 at 440 degCd or
     later.
   - tomato-038 starts phytomers at emergence on its own phyllochron, but its visible internodes start at about
     210 degCd (Fig. 6, 9.0 internodes at 560 and 38.9 degCd per internode).
   - Starting the v2 logistic at initiation with a uniform maxlen would give about 0.7 m at 440 degCd, against 13 cm
     observed. That path is wrong, so internode timing stays as is.

### 2.2 Maize: model geometry in the window

| dse (20 degC) | 0 | 4 | 8 | 12 |
|---|---|---|---|---|
| counted leaves (= created organs) | 0 | 1 | 1 | 2 |
| drawn top, mm | 25 | 25 | 25 | 26 |
| `height_m` (template end points), mm | 25 | 29 | 31 | 49 |
| longest drawn blade, mm | 0 | 4 | 41 | 82 |

At 24 degC the drawn top is 40 mm at dse 12. At 16 degC it is 25 mm.

- **Collar clock used as leaf birth.**
  - The template's appearance clock is the maize-017 bilinear phyllochron (57.9 / 30.9 degCd, base 8).
  - maize-017 counts **collars**: "V-stages count visible leaf collars... tip-based counts run 2.5 to 5.5 stages
    ahead" (map l. 60, 69; p2).
  - The model creates the leaf at its collar time and then expands the blade from 3 % over 144 degCd. At its collar,
    a real leaf is already fully expanded, and 2.5 to 5.5 younger tips are already visible.
  - Mapped tip-appearance laws: maize-018 p7 Table 3a gives 45.5 to 55.5 degCd per tip from emergence (base 8), and
    maize-048 p2 Eq. [1] gives 0.317 tips/d at 20 degC. The model's appearance rate is 0.207/d.
- **No sheath or pseudostem.**
  - Every blade starts at its node. Nodes up to rank 6 are compressed: 0.15 × 0.13 m, logistic, so the stem is 11 mm
    at dse 12.
  - The real blade starts at the collar on top of its sheath. Mapped sheath lengths: 7 to 9 cm at rank 2 (maize-060 p5
    Fig. 3) and 17.2 to 19.5 cm at rank 6 (maize-061 p4 Fig. 1c).
  - The template lists the sheath as a leaf part (`leaves.parts`, Ritchie-Hanway), but v2 draws none.
- **Posture.** Blades are drawn at 12.4 degrees. The mapped maize architecture rule keeps the **three most recently
  appeared leaves vertical** and interpolates older ones towards the mature inclination (maize-037 p5 to 6; mean
  inclination 52 to 63 degrees, p14 Table III).
- **Height definition.** Pheno4D maize height includes the leaf canopy: the label-free p99.9 includes the tips. Under
  the collar labels, the stem class includes the sheaths and unexpanded leaves (P01 p7). CropSim draws neither sheaths
  nor erect young blades. Sheaths and the pseudostem therefore count towards real height but are absent from the
  synthetic plant.

### 2.3 Age mapping and scenario temperature

- **Alignment.** dse + 1 against "first sprouts" (P01 p5, p9) is a documented [M] alignment. In the model, emergence
  is cotyledon (or coleoptile) appearance, so the alignment holds to within 1 to 2 days. It is not the cause.
- **Thermal time.**
  - At constant 16, 20 and 24 degC, the tomato window spans 0 to 240, 0 to 320 and 0 to 400 degCd (base 4).
  - The 16 degC third never reaches the 270 degCd count inside the window, so with the current geometry it is
    structurally pre-leaf.
  - P01 reports no greenhouse climate (p14, "no genotype, nutrient or climate metadata"). Comparing the scenario with
    the Pheno4D greenhouse is therefore not possible from literature. The only data on it are the held-out clouds
    themselves, which may not be used.
  - D2 pools the scenarios, so part of any remaining gap is unidentifiable age. This matters most for maize (§6.3).

### 2.4 The D2 metric on synthetic clouds (scene contamination)

| tomato window, probe clouds | median H, mm |
|---|---|
| no rim, no pole | 12.3 |
| rim only | 20.1 |
| pole present | 50.1 |
| D2 metric, all | 20.1 |
| plant points only | 12.3 |

- `normalise` takes H from all points. The rim wall is 20 mm (`profiles.cpp` l. 77). The pole height is
  max(1.1 H, 0.05 m) (`scanner.cpp` l. 883), so the pole is taller than any plant by construction.
- F4c moved classes 18/19 to the scene group for the leaf share, but the height still contains them.
- Maize: 31 mm plant-only against 37 mm D2.
- A real pot rim may also enter the real H. That cannot be checked without opening the held-out data (§6.4).
- **Ground-truth label defect (not a D2 cause).** `cmd_dataset.cpp:236` writes `plant_height_m` from template end
  points of all organs. Tomato S samples carry 23 to 63 mm at dse 3 to 17 while the drawn plant is 11 mm. B carries
  40 mm at dse 19 against 19 mm drawn. `state.cpp:73` already excludes the undrawn tip for uncounted leaves only.

## 3. Classification (question 2)

| Share of the gap | Class | Evidence |
|---|---|---|
| Main, both crops | **Plant model, geometry semantics.** Missing tomato hypocotyl; birth taken from a count event (tomato ≥ 5 cm count, maize collar); counted tomato leaf 3 mm against its 5 cm definition; maize sheaths missing; leaf posture 12.4 degrees | §2.1, §2.2 |
| Tomato 0.19 → 0.31, maize 0.12 → 0.14 | **Metric and scene.** Label-free H picks up the pot rim and the 1.1 H pole | §2.4 |
| Residual, mostly maize | **Scenario and age.** 16 degC third; Pheno4D climate not published | §2.3, §6.3 |

There is no scanner error and no day-alignment error. A height-definition mismatch exists twice:
- in the D2 metric (scene objects);
- in the model itself (`height_m` and the dataset ground truth use undrawn template end points).

Neither one causes the shortness: the drawn plant really is 10 to 30 mm tall.

## 4. Literature checks against D2 (question 3)

| Check | Value (model v2, rx958 / modern_hybrid) | Window | Why it passes while D2 fails |
|---|---|---|---|
| T2@440 B/S | 13.4 cm (drawn 9.0, stem 8.7) | 5 to 30 | Outside the D2 window (window ends at 240 to 400 degCd). In-sample: the 270 lag, klen and tmlen come from the same tomato-038 source. Reads `height_m` (template end points) |
| T2@560 / @1035 | 31.2 / 106.5 cm | 12 to 55 / 70 to 160 | as above |
| Z4 maize | 2.16 m (F 2.18) | 1.2 to 3.2 | Final height only. Z2a checks leaf 1 to 4 **area**, not timing or posture. Maize has no seedling height check |

The suite therefore never constrains 0 to 400 degCd. The corpus already holds independent early-height evidence that
the suite does not use. None of it is Pheno4D or TomatoWUR. These are candidates for pre-registered seedling checks
(§7):

- **tomato-011 p5** (Dieleman 2019): 9 or 14 cm at 3 to 4 leaves (DW 0.07 or 0.19 g). The model at 3 to 4 counted
  leaves (20 degC, dse 25 to 27) is 5 to 8 cm drawn. **It fails low already.**
- **tomato-060 p3 Table 1:** stem 15.7 to 21.3 cm at 5.0 to 5.3 leaves, 21 d after germination (hot plug raising).
- **P14 p7** (Conn et al. scans, m82D, 22 degC chamber): 64 mm at D20 (ambient).
- **maize-037 p14 Table III:** canopy height 0.09 m at leaf stage 4 and 0.20 m at stage 8 (synthetic stand; the height
  definition needs a check against the page).

## 5. Tomato D3 NN spacing (question 4)

Dataset v3, tomato `tri_matched`, probe medians (`hgap_03`, `hgap_04`):

- Soil is 88 % of the points.
- Returns before the cap: 1.7 to 1.8 M. The uniform `max_points` 2e5 keeps about 1/9 (`returns/cap` 9.1).
- Ray-budget coarsening factor: 2.46. The `voxel_fraction` rule makes the spacing proportional to H (12 mm), while the
  pot soil sweep covers 50 to 100 mm. The sweep is about 5 normalisation units wide, and most of it falls outside the
  unit crop disc and is discarded.
- The `spacing_scale` draw has no effect: binned 0.5 to 1 / 1 to 1.5 / 1.5 to 2 gives nn 0.0027 / 0.0029 / 0.0023.
  Whenever the budget binds, it re-coarsens the spacing.
- **Cause.** F3 (pot soil) combined with the tiny plant. In v2 the v1-model plants were 60 to 480 mm and the soil disc
  scaled with H, so D3 passed.
- With taller plants alone (probe bin H 30 to 60 mm): budget factor 1.0, cap thinning 5.7, ratio about 3.6. The
  plant fix alone does not pass D3.

| Counterfactual (scaling estimate, ±30 %) | NN ratio |
|---|---|
| as generated | 4.47 (reported 4.62) |
| uniform cap removed | 1.46 |
| **soil-first stratified cap at 2e5** | **1.65** |
| soil-first cap and no budget coarsening | 0.59 (edge of the 0.5 floor) |

**Is F7 the right fix? Partly.**
- The soil-first (class-stratified) cap is the lever. Keep it, together with the existing [D] rule, and remove the
  "or `max_points` 5e5" option: a uniform cap at 5e5 still thins 3.5x while soil dominates.
- The spacing clamp (≤ 0.5 voxel) is unnecessary for tomato. Keep it only as the D3/D6 consistency rule.
- Do not also exclude soil from the ray budget. Combined with the cap, that projects to about 0.6, at the lower bound.
  Once H2 makes the plants taller, the budget stops binding anyway (factor 1.0 at H ≥ 30 mm).

## 6. Fixes (question 5), ranked

Conventions. "Re-baseline" means F/B/S daily hashes change, so a v2.3 candidate golden, an independent review, the
plausibility suite and the `probe_calibration.py` re-run are required. Every H1 to H5 change breaks v2.2 acceptance A5
(F/B bit-identical), so it needs a Track E decision. All D effects are projections (§1), not results.

### 6.1 Tomato

**H1 Hypocotyl** (decisive for the tomato window median)
- *Files and parameters.*
  - `development_v2.cpp` emergence block: create a class-1 stem organ (hypocotyl) from z = 0 to L_h(t). Put the
    cotyledons and the shoot apex (`axis_base`) at its top, so later internodes start there.
  - `geometry.cpp`: no change (stems are tubes).
  - `tomato.yaml` `simulation_v2`: new `hypocotyl_length_m` and `hypocotyl_elongation_degC_day`.
- *Provenance.* No greenhouse tomato hypocotyl length exists in either PARAMETER_TABLE or the addendum.
  - **Acquire through the NOW suite:**
    - tomato-044 Supplementary Table S3 (hypocotyl and internode lengths), Kalaitzoglou 2019,
      https://doi.org/10.3389/fpls.2019.00322;
    - tomato-038 Supplementary Table S1 (organ and architecture parameters), Smoleňová 2025,
      https://doi.org/10.1093/insilicoplants/diaf022.
  - Structure [M]: tomato-044 p8 (phytomer 1 = hypocotyl + cotyledons); epigeal germination (BBCH, template L).
  - Not adoptable: tomato-077 p9 (in vitro, low light, 3.5 to 38 mm). It is an etiolated upper bound only.
  - Elongation duration [E]: the existing cotyledon expansion window, 64 degCd, until a source is acquired.
  - S carbon: geometry only, with its mass booked in the seed-fed cotyledon phytomer [D]. A 30 mm × 1.25 mm tube at
    1 g cm-3 would be a 7 mg DM sink against a 3 mg seed, so it must not become a structural sink.
- *Effect.* D2 plant-only ratio 0.16 → 0.31 / 0.47 / 0.63 for L_h = 20 / 30 / 40 mm. The window median is essentially
  L_h.
  - D1 stem share rises: the hypocotyl adds stem points while the leaf area is smallest. D1 radial falls: the
    hypocotyl lies on the axis. Net D1 probably still fails without F6.
  - D2 leaf share stays above 0.1.
  - D3 NN 4.6 → about 3.6 (taller plant). D5 about 1.2 to 1.4, pass.
- *Plausibility risk.* T2@440 13.4 → about 16 to 17 cm, T2@560 about 34 cm, both inside their windows. T3/T15: none
  if the hypocotyl stays geometry only.
- *Re-baseline.* Yes: tomato F/B/S.

**H2 Count-consistent seedling geometry**
- *Files.* `development_v2.cpp` (`make_node`, initiation block l. 144 to 171, 353 to 367, expansion l. 628 to 633);
  `state.cpp:73` to 77; `cmd_dataset.cpp:236`.
- *Changes and provenance.*
  - (a) Extend the v2.2 initiation (uncounted leaves, zero-length internodes) to F/B as geometry. [D]; same records
    as v2.2 (tomato-056 p31/p47, tomato-038 p11).
  - (b) Uncounted organs start at the cotyledonary node (top of H1), not at z = 0. [D, botanical topology]
  - (c) Drawn leaf length at the count is at least 5 cm, anchoring F/B pre-count growth: exponential in thermal time
    from initiation to 5 cm at the count. [M count rule tomato-038 p6/p11; D shape] The v2.2 S carbon-built leaf 1
    (34 mm at 208 degCd after initiation) is consistent with this and serves as a check.
  - (d) Expanding leaves: chord elevation from the mapped petiole angle, 33 to 54 degrees above horizontal.
    Expanded leaves keep 0.22 (12.4 degrees). [M angle, tomato-044 p5 Fig. 1B and tomato-013 p63 Fig. 2; D
    application to the chord: the rachis curves down, tomato-044 p4]
  - (e) `height_m` and dataset `plant_height_m` from drawn geometry; stem length reported separately. tomato-038's
    height is stem length (map §8). [D]
- *Effect.* On top of H1, with scene: 0.31 → 0.37 (L_h 20), 0.47 → 0.61 (30), 0.63 → 0.77 (40). Without H1: 0.31,
  no change, because early leaves stay below the cotyledons.
  - D4 duplicates fall: F/B clouds differ by seed before the count.
  - D1 share falls slightly: more leaf.
- *Plausibility risk.*
  - T4b/T4c B ([C]) may move if pre-count F/B leaves are exported as area. Report them, do not refit.
  - With (e), T2@440 becomes 9.0 cm + L_h, still in its window.
  - T1 is unchanged (the count is unchanged).
- *Re-baseline.* Yes: tomato F/B/S. Re-run the probe.

### 6.2 Maize (one bundle; the parts need each other)

**H3 Tip-appearance birth, count on the collar clock** (the v2.2 tomato pattern)
- *Files and parameters.* `development_v2.cpp` maize clock branch (l. 89 to 96) and `make_node`. `maize.yaml`
  `simulation_v2`: `leaf_tip_phyllochron_degC_day`, `leaf_extension_degC_day`.
- *Provenance.*
  - Tip clock: maize-018 p7 Table 3a, 45.5 to 55.5 degCd per tip from emergence, base 8 [M]. The mapped midpoint
    50 degCd is [D], chosen because it uses the template's base and clock.
  - maize-048 p2 Eq. [1] (cabinet, 0.317/d at 20 degC) as a pre-registered sensitivity.
  - Blade at full length at its collar. Extension 130 degCd: maize-061 p6 Fig. 2, rank 6, 250 to 380 degCd, L?.
  - Count unchanged: maize-017 p2, collars.
  - Tips at emergence [?]: not mapped. Keep 0 unless a source is acquired (Abendroth et al. 2011 is cited by
    maize-017 p2).
- *Plausibility risk.* Z1 (collar count) unchanged. Z2a to Z2c and Z3 unchanged (the same blades, only earlier).
- *Re-baseline.* Yes: maize F/B/S.

**H4 Posture**
- *Files.* `development_v2.cpp` (maize leaf end point; replaces the [E] 0.22 for maize); `geometry.cpp` blade.
- *Provenance.* maize-037 p5 to 6: the three most recent leaves are vertical and older ones interpolate to the mature
  inclination; p14 Table III: mean 52 to 63 degrees [M rule, L values]. maize-040 p4: 10 to 22 degrees from vertical at
  the ear (mature check).
- *Plausibility risk.* Z4 rises slightly; the top leaves are short at tasseling; 2.16 m against a ceiling of 3.2.
  Low risk.
- *Re-baseline.* Yes.

**H5 Sheath / pseudostem**
- *Files.* `development_v2.cpp`; `geometry.cpp`; new organ class "sheath" mapped to the stem group in
  `gap_metrics.STEM_CLASSES` and `labels.py`.
- *Provenance.*
  - Length by rank: maize-060 p5 Fig. 3 (rank 2: 7 to 9 cm; peak 20 to 23 at ranks 7 to 9); maize-061 p4 Fig. 1c
    (rank 6: 17.2 to 19.5); maize-040 p4 Fig. 1B (ranks 6 to 18). [M, L?]
  - Rank 1 [?]: extrapolation [E] or acquisition.
  - Sheath after blade: maize-045 p1 (4.1 phyllochrons); maize-003 p9 (sheath 0.6 final at internode onset). [M]
  - Collar semantics: P01 p7 (sheaths count as stem). [M]
  - S: sheath mass inside leaf DM [D], so partitioning does not change. maize-008 p5/p6 gives a sheath share for later.
- *Effect, bundle H3 to H5.*
  - D2 plant-only 0.12 → 0.21 (maize-018 tip law) to 0.36 (maize-048), with scene 0.21 to 0.39. With 1 tip at
    emergence ([?], not adoptable): 0.59.
  - D1 share rises (sheaths count as stem), and the radial axis artefact falls (vertical leaves near the axis).
  - D3 voxel ratio and D5 fall as H rises 2 to 4x, against the fixed pot: D5 3.44 → about 1.5 to 2.5. Both are likely
    still marginal.
- *Plausibility risk.* Z4 as in H4. Z5/Z6 unchanged if sheath mass stays inside leaf DM.
- *Re-baseline.* Yes.

### 6.3 Dataset, metric and scanner (Track A; no model re-baseline)

| # | Fix | Provenance | Effect |
|---|---|---|---|
| H6a | F9: pole out of `tri_matched`. Its height max(1.1 H, 50 mm) always exceeds the plant | [D], P02 p9 | removes the 50 mm floor in 28 % of clouds and the +10 % H bias |
| H6b | `cmd_dataset.cpp:236`: ground-truth `plant_height_m` from drawn geometry | [D] | fixes the label defect of §2.4 |
| H6c | Pre-registered **diagnostics**, next to the unchanged D2: plant-only (label-based) height in both domains, and D2 per scenario (16/20/24) | [D]; P01 p7 labels | separates plant shape from scene and from age. No threshold changes |
| H7 | F7 revised: soil-first stratified cap at 2e5. Optional: keep the spacing clamp for D3/D6 consistency | [D] | tomato D3 NN 4.6 → 1.5 to 1.7. Maize NN 5.6 → about 2 |

Not proposed:
- moving the scenario temperature towards a warmer greenhouse to pass D2;
- any change to the tip-at-emergence intercept or the hypocotyl value made after these tables;
- any threshold change.

A literature greenhouse-raising scenario could be added later. Its temperature would have to come from a cited
raising protocol and be fixed before a look, and D2 would then be reported per scenario.

### 6.4 Projected D1 to D5 (Pheno4D-matched profile)

| Scenario | Tomato D1 | D2 | D3 | D4 | D5 | Maize D1 | D2 | D3 | D4 | D5 |
|---|---|---|---|---|---|---|---|---|---|---|
| v3 now | F | F (0.31) | F (NN 4.6) | P | P | F | F (0.14) | F | P | F |
| + H6/H7 only | F | F (about 0.16 to 0.19) | P likely (NN about 1.6) | P | P | F | F | F (voxel) | P | F |
| + H1 to H5, H6, H7 | F (share up, radial down; needs F6) | 0.37 to 0.77, **pass only if the acquired L_h is ≳ 35 mm** | P likely | P | P | F share unless F8; radial improves | F likely (0.2 to 0.4) | F sparse by design; voxel and NN near bounds | P | edge |

## 7. Leakage controls

1. **Values.** Every value comes from a map row listed in §6 or is [E]/[D] with a written rule. Two quantities are not
   mapped: the tomato hypocotyl length and the maize tips at emergence. They come from acquisition (the NOW suite,
   rule 1) or from an [E] rule recorded before any new look. They may not be read off §6 or the logged aggregates.
   The projections show sensitivity. They are not targets.
2. **Validation.** Track E validates against new pre-registered literature checks, written before implementation,
   with windows [D] and never against D2:
   - T2s: tomato height at 3 to 4 leaves (tomato-011 p5) and at 5 leaves (tomato-060 p3);
   - Z-early: visible tips against thermal time (maize-018 p7);
   - stage-4/8 height (maize-037 p14).

   These sources are independent of Pheno4D and TomatoWUR.
3. **Looks.** One A5.4 look on the regenerated dataset, logged. No iteration of H1 to H5 against D2. A failed D2 is
   reported with its cause (§2.3).
4. **This memo.** It opened no held-out file and recomputed no real statistic. The aggregate use is logged in
   `out/logs/hgap_holdout_looks.jsonl`.

## 8. Recommended sequence

1. Now (Track A, no model dependency): H6 and H7.
2. Acquire tomato-044 S3 and tomato-038 S1 through the NOW suite. Write the seedling checks T2s and Z-early before
   implementation.
3. Track E decision on breaking v2.2 A5. Then H1 and H2 (tomato) and H3 to H5 (maize) as v2.3, with an independent
   review and re-baseline.
4. Regenerate once and take one look.

Sources (map id, physical page): tomato-038 p6, p8, p11 (Fig. 6A); tomato-044 p4, p5 (Fig. 1B), p8 (Fig. 5);
tomato-013 p63 (Fig. 2); tomato-011 p5; tomato-060 p3 (Table 1); tomato-056 p31, p47; tomato-077 p9; P14 p7;
P01 p5 to 7, p9, p14; P02 p9; maize-017 p2; maize-018 p7 (Table 3a); maize-048 p2 (Eq. [1]); maize-061 p4
(Fig. 1c), p6 (Fig. 2); maize-060 p5 (Fig. 3); maize-040 p4; maize-037 p5 to 6, p14 (Table III); maize-045 p1;
maize-003 p9; maize-008 p5 to 6.
