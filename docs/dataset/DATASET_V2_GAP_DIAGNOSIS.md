# Dataset v2 domain-gap and A5 preflight diagnosis, with the fix plan for the single regeneration

Status: diagnosis memo, 2026-12-04 (agent a58diag, Opus). Analysis only: no generator, scanner, model or harness code was
changed, and nothing was regenerated. Scope: why `cropsim-lidar-v2` (64,200 samples, config hash `bb44616516b2`) still fails
most D1 to D5 checks for the Pheno4D-matched scanner (`triangulation_pheno4d`, id `tri_matched`) and the A5 preflight, and
what to fix before the one planned regeneration after v2.2 is accepted.

Plan references: `docs/TRACK_A_IMPROVEMENT_PLAN.md` §2 (D1 to D9), §3.1 (preflight), §8 (pre-registered v2 pilot).
Check code: `tools/dataset/gap_metrics.py`, `tools/dataset/domain_gap.py`, `tools/ml/preflight.py`.

## 0. Bottom line

1. **Dataset v2 was generated with the v1 plant models.** `cli/src/cmd_dataset.cpp` (`run_series`, line 174) builds an
   unversioned run spec (`template`, `variant`, `seed`, `paramset`, `environment`). Without `run_spec_version`,
   `Simulation` keeps `model_version_ = 1` (`core/include/cropsim/sim/simulation.hpp:157`): the frozen baseline. It
   drops `phenology.simulation_v2` and never calls `advance_development_v2`. The Track E v2 plants (E4) that D2 depends on
   are therefore not in the dataset. Evidence: dataset sample `tomato_S_baseline_s1_d010_tri_matched` has ground-truth
   height 137 mm at 3 days since emergence (dse). A model-v1 run of the same seed gives 137.0 mm, and a model-v2 run gives
   10.0 mm. Tomato heights in v2 step by exactly 60 mm (60, 120, 180 ... 480 mm), the full `internode_length_m` 0.06 of
   `rx958_managed_reference`. They match v1 day for day (for example 65.1/121.6 mm in v1 and 65.2/121.1 mm in v2 at the
   same dse). The S leaf collapse in the preflight (§2.7) is the **v1** S model, not the v2/v2.2 S model.
2. With the plants unchanged, v2 differs from v1 only in scanner, scene, labels and sampling. Those changes fixed what they
   targeted: tomato D3 (density) and D4 (duplicates, seeds) pass, and tomato D5 passes for now. The rest of the D1 and D2
   failures are plant-model failures, or the S variant pooled with F/B.
3. **Regenerating with v2.2 as designed will not pass D1/D2. The failures flip side.** Mesh-level projections
   (§4, no scanner) put the model-v2 seedlings in the matched window at 10 to 12 mm (tomato F/B/S: cotyledons only, no
   drawn hypocotyl, first leaf after about 17 to 19 dse at 20 °C) and 25 to 42 mm (maize). Pheno4D medians are
   30 to 129 mm and 56 to 399 mm. Projected height ratios: tomato 0.19, maize 0.11 (v1 models: 3.76 and 0.62). v2.2
   leaves F/B bit-identical by design (its acceptance A5), so v2.2 alone does not fix this.
4. The maize regressions (D5 pass→fail; D1 radial sub-check pass→fail) are not real regressions of the plants. D5
   regressed because A5.3 made the soil disc scale with plant height (`ground_radius_h` 1.8, `ground_sweep_radius_h` 1.2).
   The v1 maize D1 "pass" was a pooling artefact (§3).
5. The maize preflight density failure is a property of the **real** data under the [D] normalisation (tall plant, small
   pot). It is not a scanner or N error. The gate should not hard-fail on a held-out domain. The mechanism for this
   already exists (`allow_sparse_density`) and needs a documented reason. N stays 4096 under §8.

## 1. Data, method, hold-out record

- Per-cloud records: `C:/cropsim_work/a54/synth_v2_bb44616516b2_64200.json` (v2), `synth_v2_67581e3991d9_10800.json`
  (v1, same metric code), `cache_real_v2.json` (Pheno4D, TomatoWUR aggregates computed in the logged A5.4 look). ML
  caches: `C:/cropsim_work/ml-cache-v2/*.npz` and `preflight/results_{tomato,maize}.preflight.json`.
- A stratified PLY probe read 1,032 `tri_matched` clouds (6 per crop × variant × day) from `C:/cropsim_work/dataset-v2`:
  class counts including 16 to 19, normalisation axis against the true stem base, and scene draws.
- Single-plant runs and mesh exports used model v1 and model v2: tomato/maize × F/B/S × 16/20/24 °C × seeds 1 to 6,
  every dse in the window (3,672 meshes), with `out/install/msvc-ds/bin/cropsim.exe`. There was no dataset generation
  and no scanning.
- A counterfactual pot-limited soil test re-measured the 1,032 probe clouds with soil points restricted to the pot radius
  already drawn per sample (`pot_rim.radius_m`, the pre-existing [E] range 0.05 to 0.10 m).
- **Held-out use.** No real cloud file was opened. Real numbers come from the cached aggregates and the cached real
  `nvox`. One diagnostic comparison of synthetic projections against those aggregates is logged in
  `out/logs/a58diag_holdout_looks.jsonl`. No parameter was chosen from real data, and §5 lists none.
- Logs and scripts: `out/logs/a58diag_01` to `_11*.log`, `a58diag_{ply_probe,pot_cf,project}.py`,
  `a58diag_variant_checks.csv`. All ran on CPU with 40 workers and no GPU.

Day axis everywhere: synthetic day = dse + 1, and Pheno4D first scan = day 1. This alignment matches P01 p. 5 and 9
("measurement started shortly after seeing the first sprouts"), so it is a documented alignment [M], not a fit.

## 2. Per-check root causes (tri_matched; v1 values use the v1 `tri` scanner)

Ratios are synthetic/real medians over the matched window (tomato days 1 to 21, maize days 1 to 13). Variant-resolved
values come from `a58diag_variant_checks.csv`.

| Check | Crop | All | F | B | S | F+B | Threshold | Class of cause |
|---|---|---|---|---|---|---|---|---|
| D1 stem radial | tomato v2 | 0.32 | 0.58 | 0.58 | 0.07 | 0.58 | [0.5, 2] | S pooled with F/B; F/B "pass" is an axis artefact (2.1) |
| D1 stem share | tomato v2 | 2.45 | 1.31 | 1.38 | 10.5 | 1.35 | [0.67, 1.5] | S pooled |
| D2 height | tomato v2 | 3.97 | 3.87 | 4.11 | 3.97 | 3.96 | [0.67, 1.5] | plant model (v1 in dataset) |
| D2 min leaf share | tomato v2 | 0.003 | 0.069 | 0.063 | 0.003 | 0.066 | > 0.10 | S collapse; F/B fail only at day 3 |
| D1 stem radial | maize v2 | 4.71 | 7.26 | 7.38 | 0.78 | 7.31 | [0.5, 2] | plant model (axis artefact) |
| D1 stem share | maize v2 | 0.26 | 0.14 | 0.19 | 1.40 | 0.16 | [0.67, 1.5] | label semantics (collar method) |
| D2 min leaf share | maize v2 | 0.000 | 0.000 | 0.037 | 0.003 | 0.000 | > 0.10 | threshold: real day 1 is 0.000 too |
| D3 voxel ratio | maize v2 | 12.7 | 12.7 | 12.6 | 12.8 | 12.6 | [0.5, 2] | scene (soil ∝ H) |
| D3 NN ratio | maize v2 | 3.02 | 3.10 | 2.09 | 3.34 | 2.73 | [0.5, 2] | scanner cap + soil dominance |
| D5 soil radial | maize v2 | 3.19 | 2.87 | 2.28 | 4.58 | 2.49 | [0.67, 1.5] | scene (soil ∝ H) |

### 2.1 Tomato D1 (fail → fail)

- **Statistic.** Stem radial median 0.069 (S) and 0.123 (F/B) against 0.212 real. Stem share 0.995 (S) and 0.124 to 0.131
  (F/B) against 0.095 real. S is 40 % of the window clouds (4,560 of 11,520), and its leafless clouds put the pooled
  medians outside the range. **F+B alone pass both sub-checks (0.58, 1.35).**
- **The F/B radial pass is not real.** The stem's own radial median about its true base is 0.015 normalised units. The
  0.12 comes from the label-free normalisation axis (median xy of points above 0.15 H) sitting 0.11 normalised units off
  the stem (0.17 to 0.21 at dse 5 to 10). One to four large v1 leaves pull it to one side. In Pheno4D the stem class is
  dominated by petiole and rachis (89 to 93 % of stem points more than 4 mm from the stem axis, `LABEL_PARITY.md` §2).
  In synthetic F/B, petiole (16) and rachis (17) are only **5.9 % of stem-group points** (per-cloud median 14 %). The
  main stem dominates because the v1 internodes are 60 mm long at 5 mm radius.
- **Class:** sampling (S pooled with F/B) plus plant model (stem proportions, v1). The label parity of D1 (classes 16/17)
  is implemented and present: 0.10 M and 0.09 M points in the probe.

### 2.2 Tomato D2 (fail → fail)

- **Height.** v1-model F/B/S stems gain 60 mm per phytomer with no elongation phase. Medians are 60, 135, 305 and 484 mm
  at days 3, 7, 13 and 21, against 33, 43, 79 and 118 mm real. That is about 23 mm/day against about 4.3 mm/day, and
  the ratio grows from 1.8 to 4.1. The day alignment is not the cause (§1).
- **Leaf share.** S: 0.003 to 0.008 on every matched day. F/B: 0.063/0.069 at day 3 only (a 60 mm first internode with
  one small leaf), and 0.21 or more from day 4.
- **Class:** plant model. This is Track E, and it is in the dataset only because of §0.1.

### 2.3 Maize D1 (fail → fail; radial sub-check pass → fail)

- **Radial.** The synthetic stem lies 0.04 from its own base, against a real stem radial median of 0.051. The 0.37 to
  0.70 values at days 8 to 13 are again the axis offset (F: 0.18 to 0.68 normalised). The v1 maize model draws a single
  first leaf about 561 mm long, nearly horizontal, on a 134 mm first internode (mesh at sim day 19), and at most 1 to 3
  leaves in the window. Real maize upper points are dominated by the vertical pseudostem (whorl and sheaths), which
  anchors the axis on the stem.
- **Share.** Pheno4D maize column 4 is the collar method: "stem" includes unexpanded leaves and sheaths (`LABEL_PARITY.md`,
  P01 p. 7). The real stem share is 0.69. CropSim maize has no sheath geometry and no collar state, so its stem is the
  culm only: 0.06 to 0.19 for F/B.
- **Class:** plant model (missing pseudostem, v1 leaf sizes) and label semantics (collar). Neither is a scanner issue.

### 2.4 Maize D2 (fail → fail)

- Height passes in v2 (0.72). This is coincidental: in v1, an instant 134 mm internode plus the long leaf land near the
  real median.
- Leaf share fails on F at days 2 to 4 (coleoptile only, class 13 → group "other") and on S (0.003 to 0.04, v1 S
  collapse). **The real reference fails the same rule:** Pheno4D maize day 1 leaf share is 0.000 (collar labels make the
  whole seedling stem). The > 0.10 rule was written for the tomato S collapse and cannot be met for maize at emergence.
- **Class:** threshold or semantics for days 1 to 4, and plant model for S.

### 2.5 Maize D3 (fail → fail)

- **Voxel ratio.** The ratio is 12.7. Synthetic clouds have 27 to 30 k occupied voxels on every day, while real clouds
  fall from 26 k (day 1) to 1.5 k (days 12 to 13). Synthetic plant voxels are only about 2.1 k. The rest is soil: the
  `tri_matched` soil disc has radius max(0.12 m, 1.8 H), and the top-down soil sweep reaches 1.2 H, which fills the
  whole normalised crop disc (1 unit = 1.2 H). Real maize soil is a pot of fixed physical size. As H rises from 56 to
  399 mm, its normalised soil radial median falls from 0.58 to 0.09.
- **Sparse share.** The share passes (0.0) only because of the soil. **Real maize has 69 % of clouds under 4,096 voxels**
  (days 5 to 13: 86 to 100 %). The pre-registered "≤ 5 % sparse" and "voxel ratio in [0.5, 2]" therefore cannot both
  hold for maize: the threshold was set from tomato, where real is 0 %.
- **NN ratio.** The ratio is 3.0. The 2e5 uniform `max_points` cap thins about 4× (783 k returns before the cap in the
  inspected sample), soil is 70 % of the points, and `randomise_spacing_scale` [0.5, 2] puts half the draws above the D3
  ceiling of 0.5 voxel.
- **Class:** scene (main), scanner cap (NN) and threshold (sparse share for maize).

### 2.6 Maize D5 (pass → fail)

- The soil radial ratio went from 1.475 to 3.19. v1 used a soil disc of max(0.12 m, plant horizontal radius). That is a
  physical, H-independent extent, which is the right structure for potted plants. A5.3 (D5) changed it to scale with H.
  That rule was derived from v1 tomato (soil r50 0.31 against 0.58), and it breaks maize, whose real soil extent is
  pot-limited.
- **Class:** scene; the D5 fix itself caused this regression.

### 2.7 Preflight, tomato (exit 10, class 2 share in S)

The class-2 (leaf) share of the ML cache, pooled over training clouds with sim day ≤ 22, is reproduced exactly:

| group | leaf share, preflight mask | leaf share, dse window (day ≤ 21) |
|---|---|---|
| S / tls | 0.00008 | 0.00014 |
| S / tri_matched | 0.00173 | 0.00132 |
| F / tri_matched | 0.0828 | 0.1024 |
| B / tri_matched | 0.0831 | 0.1039 |
| real Pheno4D plants 1 to 4 | 0.28 to 0.33 | |

S by age (`a58diag_10_mlcache_shares.log`):
- tri_matched: 0.0176 at day 3 (cotyledons), then 0.0002 to 0.0012 for days 4 to 26.
- tls: 0 to 0.0007 on every day.
- Later sim days 35/42/56/70/98: 0.0005, 0.0011, 0.0026, 0.0054, 0.0097. The collapse persists to day 98.
- F/B tri_matched rises from 0.015 to 0.05 at days 3 to 4, to 0.15 at day 21.

This is the v1-model S. The mesh projection shows that model-v2 S already carries cotyledon area (leaf share 1.0 by area
until the first leaf, 0.73 at day 21). The other agent's seedling-stall work (v2.2) concerns model v2. **It reaches the
dataset only after fix F1.**

Two more harness defects were found in the same pass:
- **The early mask uses simulation day, not dse.** `synthetic_early_max_day` 22/20 covers dse + 1 = 2 to 17 for tomato
  (days 18 to 21 of the Pheno4D window are missing) and 2 to 16 for maize (beyond 13).
- **S0/M/F synthetic training includes the TLS clouds.** `Data.tr_early` in `sim2real.py` has no scanner filter, which
  contradicts D9.

Signature warnings: class 0 z-ratio 0.07 (flat synthetic soil against rough real soil and pot) and class 1 r-ratio 0.26
(same as D1).

### 2.8 Preflight, maize (exit 10, density)

| domain | share nvox < 4096 | < 2048 |
|---|---|---|
| Pheno4D maize (all 7 plants, cached) | 0.694 | 0.408 |
| synthetic early train (tls 0.356, tri_matched 0.000) | 0.178 | 0.060 |

By real day, the share under 4096 is 0 / 0 / 0.86 / 1.0 / 1.0 / 1.0 / 1.0 at days 1/3/5/7/9/12/13. Median voxels fall
from 26,237 to 1,503.

- **Criterion.** Plan §3.1.5 states the rule (fail above 50 %, warn above 20 %) without naming domains. Its stated
  purpose (§1.2 cause 3) is synthetic padding duplicates. `preflight.density_check` hard-fails any domain not in
  `allow_sparse_density`, including the held-out real domain, which no data fix can change. The v1 interim config used
  exactly this waiver (`["synthetic_train_early", "pheno4d"]`) with a documented note.
- **N = 4096.** N is not the cause. N = 2048 would put real maize at 0.408 (warn), but §8 allows N to change only through
  the pre-registered pilot criterion, never to pass a gate.
- **Scanner density.** Scanner density is not the cause: the failing domain is the real one, and the synthetic share
  passes. Real maize is sparse because of the [D] normalisation (unit 1.2 H, voxel 0.012): at H = 380 mm a voxel is
  5.5 mm, and a thin maize plant in a small pot occupies about 1.5 k voxels.
- **Verdict.** The gate applies a synthetic-defect check to a held-out domain. The threshold is not wrong; its scope is
  undocumented. The same padding affects every arm equally on real maize, which is a control crop only (§4.2).

## 3. Were the maize v1 passes real?

- **D1, tri: no.** The v1 look log (2026-12-04T03:09) records maize/triangulation_pheno4d D1 = **fail**: stem share
  0.23. Only the radial sub-check passed (1.546), and that was pooling. F 5.86, B 5.91 and S 0.49 all fail separately, and
  the pooled median fell between them. In v1 the window had 6 sparse days with S at a third of the clouds. v2 has dense
  days 2 to 13, where F/B at days 8 to 13 (axis offset 0.4 to 0.7) dominate, and S at 26 %. So the pooled median moved
  onto the failing F/B value. The plant model is the same in both.
- **D1, TLS.** Maize D1 passed on TLS in both v1 and v2 (radial 0.55 → 0.91, share 1.40 → 1.35). TLS is not the matched
  profile (D9).
- **D5, tri: structurally right, numerically marginal.** The v1 soil disc max(0.12 m, plant radius) is a physical extent,
  like a pot. But it passed by 0.025 under the 1.5 bound, its size was set by the v1 maize leaf span, and the same rule
  failed tomato (0.42).
- **What regressed.** The A5.3 rule that scales soil with H (D5 and D3 voxel counts) and the window composition (D1
  radial). The maize plants did not change.

## 4. Projected effect of the planned regeneration if nothing else changes

Mesh-level, from model v2 runs (v2.2 changes S only; F/B are identical by its acceptance A5):

| | tomato v1 model (in v2 data) | tomato model v2 | maize v1 model | maize model v2 | real median |
|---|---|---|---|---|---|
| matched-window height (mesh, mm) | 240 | 12 | 158 | 29 | 64 / 254 |
| height ratio | 3.76 | **0.19** | 0.62 | **0.11** | |
| leaf + cotyledon share of plant area | F/B 0.13 → 0.96, S 0.02 | 1.0 (cotyledons only) until about day 19, then 0.73 to 0.88 | F/B 0 → 0.67 | 0 → 0.50 | |
| stem drawn | 60 mm internodes | none above ground (cotyledons at 10 to 12 mm) | 134 mm internode | 3 to 8 mm internodes | |

Expected result of "v2.2 + F1 only":
- **Tomato.** D2 height fails low (about 0.19). D1 stem share fails low (about 0 visible stem, F/B and S, until about
  dse 17 to 19). D2 leaf share passes. The preflight class histogram passes. D3 and D5 likely pass, because tiny plants
  let the soil fill the normalised disc (soil r50 about 0.71, ratio about 1.43, at the edge).
- **Maize.** D2 height fails (about 0.11). D5 fails (soil fills the disc: about 4.7). D3 voxel ratio fails.
- **Projected D1 to D5 status: tomato F/F/P/P/P; maize F/F/F/P/F** (the same pattern as now). Net: no gain over the
  current dataset on D1/D2. One regeneration would be spent.

## 5. Fix plan (ranked), apply before the single regeneration

Allowed: "yes" means the fix uses literature, a sensor or dataset-paper specification or a documented design rule, and
no real-data value. Pheno4D/TomatoWUR aggregates may only be measured once per dataset version through the
pre-registered D1 to D5 metrics. They are never targets.

| # | Fix (file, parameter) | Fixes | Provenance needed | Allowed |
|---|---|---|---|---|
| **F1** (blocker) | `cli/src/cmd_dataset.cpp` `run_series`: build a versioned run spec (`run_spec_version: 1`, plus `model_profile` from a new per-crop key in `examples/dataset/v2.json`, default: current version ≥ 2 of the variant's profile). Write `model_profile` and `model_version` into every sample JSON and the manifest. `tools/dataset/validate_dataset.py`: fail if `dataset_version ≥ 2` and `model_version < 2`. Smoke test: tomato S seed 1 dse 3 height ≠ 137 mm. | the plant-model premise of D1/D2 (E4 plants actually used); preflight S collapse | [D] plan D2 ("regenerate with Track E v2 plants") | yes |
| **F2** (decisive, Track E) | Seedling-window geometry, F/B/S: (a) tomato hypocotyl drawn as class 1 and elongating; (b) visible leaf growth before the 270 °Cd count for F/B as well (extend the v2.2 initiation and uncounted-organ geometry to F/B, or a geometry-only equivalent; this conflicts with v2.2 acceptance A5 "F/B bit-identical", so it is a Track E decision); (c) maize pseudostem (sheath and whorl) and leaf elongation by rank. Files: `core/src/sim/development_v2.cpp`, `core/src/sim/geometry.cpp`, `data/crops/{tomato,maize}/*.yaml`. | D2 height (both crops), D1 tomato composition and maize radial axis, maize D3/D5 via plant size | Literature [M]/[E] only. The corpus has no tomato hypocotyl-length row, so acquire one or mark [E]. Maize candidates: maize-061 (sheath length by rank), Ritchie-Hanway V-stages, template `leaves.parts`. **Do not use** the P01 Fig. 13 soft ranges (P01 map l. 152): they are Pheno4D figures, i.e. held out. Verify with Track E literature benchmarks, never with the D2 metric. | yes, if sourced independently; repeated D2 looks while tuning would be fitting |
| **F3** | Pot-limited soil for the Pheno4D-matched profile: soil disc radius = a per-sample pot radius from the existing [E] `pot_rim_radius_m` [0.05, 0.10] (independent of H), the rim at the soil edge with the existing probability, and the soil sweep limited to the pot. `examples/dataset/v2.json` `tri_matched`: drop `ground_radius_h`/`ground_sweep_radius_h`, add e.g. `soil_extent: "pot"`; `core/src/observe/scanner.cpp` (scene block l. 831 to 845), `profiles.cpp`. Amend plan D5's generator rule "soil ≥ 1.5 × crop radius" with the reason: it was derived from v1 tomato, and Pheno4D scenes are potted (P01 p. 6, p. 15). The acceptance thresholds do not change. TLS stays as it is. | maize D5 (projected 3.27 → 1.02 with current plants), maize D3 voxel ratio (12.6 → 3.1; final value depends on F2), synthetic voxel soil share 0.87 to 0.95 against real 0.59 to 0.65 (plant under-represented about 3× at the network input) | [D] design rule plus the pre-existing [E] pot range. The range must not be re-chosen after seeing real soil statistics. | yes. Note: with v1-model tomato heights the pot fix drops tomato D5 to 0.27 (fail), so F3 only passes for tomato together with F2. |
| **F4** (harness and caches, no regeneration) | (a) `tools/ml/prep.py`: store `dse` (ground_truth.days_since_emergence) and `scanner`, and mask early by dse: tomato ≤ 20, maize ≤ 12, matching P01's 21- and 13-day periods (p. 5, 9). New config key `synthetic_early_max_dse`. (b) `sim2real.py` `Data`: synthetic arms use `tri_matched` only (D9). (c) `gap_metrics.group_from_synthetic`: classes 18 (pole) and 19 (pot rim) go to group 0 (scene), as its docstring defines. They currently count as plant "other" and dilute the leaf share (tomato F/B 0.85 → 0.73, maize F 0.76 → 0.54). `tools/ml/labels.py`: 18/19 map to other (0) instead of ignore (4 to 5 % ignored points in `tri_matched`), with documentation P01 p. 6 (pot in clouds) and P02 p. 9 (pole = other in common3). | preflight early-window coverage and profile mixing; D2 leaf-share metric bias | [D], [M] from dataset documentation | yes; metric implementation brought in line with the stated definition, recorded before the next look |
| **F5** (gate scope) | `config_a5_v2.json`: `allow_sparse_density: ["pheno4d"]`, with a dated amendment in plan §3.1.5: the density hard-fail applies to synthetic training domains, and real domains are reported as warn because they are held out and cannot be altered. Thresholds 0.20/0.50 and N = 4096 (§8) stay unchanged. Report maize D3 sparse share as fail with cause (real 69 %). | maize preflight exit 10 | [D] scope clarification; precedent `config_a5_v1.json` | yes, with the documented reason written before the next preflight run; changing N to pass is not allowed |
| **F6** | Tomato petiole and rachis proportions in `geometry.cpp` `tomato_foliage` (petiole radius = organ radius × √growth, rachis 0.55×) and their lengths against tomato-013 (petiole and rachis by rank). Check after F2 with a synthetic-only diagnostic: petiole + rachis share of stem points (now 5.9 %). | D1 tomato radial without the axis artefact | literature (tomato-013) | yes |
| **F7** | `tri_matched`: class-stratified thinning cap (thin soil first) or `max_points` 5e5. Clamp the randomised spacing to ≤ 0.5 voxel, so D6 draws do not break the D3 ceiling (an internal inconsistency between D3 and D6). | maize D3 NN (projected 2.4 to 2.5 after F3, needs < 2) | [D] | yes; low training value (the network voxelises at 0.012) |
| **F8** (optional) | Maize collar-state label: emit a per-leaf "collar visible" flag and a `pheno4d_maize_collar` mapping (unexpanded leaves and sheaths → stem) in `labels.py`. Needs F2(c). | maize D1 share; maize D2 leaf share at days 1 to 4 | P01 p. 7 (collar method) | yes; otherwise report as fail with cause (the maize task is binary and D1 does not affect it) |
| **F9** | Move the support pole out of the Pheno4D-matched profile (`pole_probability` 0.3 in `tri_matched`) into a separate TomatoWUR-like scene entry. A pole raises the normalisation H by 8 % and enters the axis estimate. Pheno4D scenes have no pole. | minor bias in all normalised metrics | [D], P02 p. 9 | yes |

Not proposed: any change of a D1 to D5 threshold; fitting the pot radius, spacing or plant sizes to Pheno4D statistics;
changing N outside the §8 pilot.

## 6. Expected outcome after the fixes (Pheno4D-matched profile)

| Scenario | Tomato D1 | D2 | D3 | D4 | D5 | Maize D1 | D2 | D3 | D4 | D5 | Preflight |
|---|---|---|---|---|---|---|---|---|---|---|---|
| now (v2 data) | F | F | P | P | P | F | F | F | P | F | tomato F (S), maize F (density) |
| v2.2 + F1 only | F (no stem) | F (0.19) | P | P | P (about 1.43) | F | F (0.11) | F | P | F | tomato P, maize F |
| F1 + F3 to F5 + F7 + F9, no F2 | F | F | P | P | P | F | F | F | P | F | both P |
| all, including F2 and F6 (heights in range) | P likely | P | P (risk: sparse share once soil is pot-limited; F/B projected 1.2 %, S up to 19 % with v1 shapes) | P | P | F share (semantics) unless F8 | F leaf share days 1 to 4 (real fails too) unless F8 | F sparse share by design (real 69 %); voxel and NN near the bounds | P | P | both P |

Only F2 moves the tomato headline checks (D1, D2). Without F2, the regeneration buys the model-version correction and the
preflight pass. D1/D2 would then fail on the other side and should be reported with this cause, as the A5 acceptance
allows. The maize D1 share, the maize D2 leaf share on days 1 to 4 and the maize D3 sparse share are not attainable under
Pheno4D maize semantics and density. They should be reported as failures with cause (maize is a control crop), without
changing the criteria.

Recommended sequence:
1. Land F1, F4, F5 and F9 now (no plant-model dependency).
2. Land F3 and F7 in the scanner work package.
3. Ask Track E for an explicit decision on F2 (and on extending v2.2 to F/B) before the regeneration date.
4. Regenerate once.
5. Take one A5.4 look.

## 7. Hold-out and pre-registration notes

- No criterion is changed. F3 amends a generator design rule. F5 documents the scope of a run gate and uses the existing
  waiver mechanism. Both reasons are written here, before the next look.
- The projections in §4 and §5 used cached real aggregates once, for diagnosis. That use is logged. The pot range and all
  proposed sources predate it or are independent of it.
- Track E must validate F2 against literature benchmarks. Repeated checks of synthetic height against the Pheno4D window
  would be fitting to held-out data.
