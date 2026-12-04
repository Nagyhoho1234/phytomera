# Track A improvement plan: synthetic LiDAR dataset and sim-to-real (A4 follow-up, proposed A5)

Status: plan for coordinator and user review, 2026-12-04. Planner: Opus. Implementation: Sonnet work packages (Section 6).
Scope: why the v1 synthetic data does not improve real segmentation yet, what to change in the dataset, a mandatory
pre-debug protocol for every training run, a minimal experiment matrix, and work packages that fit the roadmap
(A4, new A5, gate G2). No code was changed for this plan. Read-only probes only: about 4 min of GPU and about 5 min of CPU
on the cached arrays in `data_ml/sim2real` and on three raw Pheno4D files.

Evidence sources (all read 2026-12-04):
- A4 code and results on this branch: `tools/ml/{common,prep,sim2real,make_report}.py`, `tools/ml/config_a4*.json`,
  `examples/dataset/sim2real/results_{tomato,maize}.{json,log}`, `out/run_all.sh`, `out/run_fteq.sh`, `out/train_*.out`.
- Caches: `E:/Paradicsom_fejlődés/data_ml/sim2real/{synthetic,pheno4d}_{tomato,maize}.npz`, `tomatowur_tomato.npz`.
- A3: `examples/dataset/report/{index.html,gap_summary.json}`; dataset doc `docs/DATASET.md`; config `examples/dataset/v1.json`.
- Scanner profiles `core/src/observe/profiles.cpp`; tomato leaf geometry `core/src/sim/geometry.cpp` (`tomato_foliage`).
- Pheno4D label semantics: literature map `literature/addendum/maps/P01.md` (p. 7 to 10) and the raw files
  `Tomato01/T01_0325_a.txt`, `Tomato05/T05_0315_a.txt`, `Maize01/M01_0325_a.txt` (train plants 1 and 5 inspected for
  label semantics only; no parameter was set from them).

Held-out rule (unchanged, binding): Pheno4D and TomatoWUR never tune the simulator or the scanner. In A4/A5, Pheno4D
plants 1 to 4 are segmenter training data (that is the experiment); plants 5 to 7 and all of TomatoWUR are test only.

---

## 1. Diagnosis: why synthetic data does not help yet

### 1.1 What the v1 results say (verified from the result JSON, 3 seeds each)

Tomato, Pheno4D test plants 5 to 7 (33 clouds x 4 subsets). Per-class IoU order: other (soil), stem, leaf.

| Arm | mIoU mean ± sd | other | stem | leaf | TomatoWUR plant-mIoU (stem, leaf) |
|---|---|---|---|---|---|
| trivial rule, no learning: soil if z ≤ 0.10, else leaf (probe) | 0.565 | 0.934 | 0.000 | 0.760 | n/a |
| synth_only (early days ≤ 22) | 0.614 ± 0.015 | 0.926 | 0.271 | 0.643 | 0.465 ± 0.018 |
| synth_all_days | 0.616 ± 0.019 | 0.926 | 0.280 | 0.641 | 0.387 |
| real_only n=1 plant | 0.839 ± 0.016 | 0.988 | 0.626 | 0.904 | 0.372 |
| real_only n=3 | 0.869 ± 0.011 | 0.994 | 0.691 | 0.923 | 0.385 |
| real_only n=4 | 0.868 ± 0.004 | 0.994 | 0.687 | 0.921 | 0.404 ± 0.027 |
| synth_ft n=1 / 3 / 4 (200 steps, lr 5e-4) | 0.762 / 0.781 / 0.779 | | 0.46 to 0.50 | 0.84 to 0.85 | 0.23 to 0.30 |
| synth_fteq n=1 / 3 (400 steps, lr 2e-3) | 0.839 ± 0.026 / 0.870 ± 0.005 | | 0.631 / 0.693 | 0.901 / 0.924 | 0.33 / 0.27 |

Readings:
- Synth-only beats a no-learning height rule by only 0.05 mIoU. Its stem IoU (0.27) is the failure. Leaf is mediocre (0.64).
- The short fine-tune (synth_ft) is worse than real-only at every n (paired per seed: about -0.08). The equal-budget
  fine-tune (fteq) equals real-only, because 400 steps at lr 2e-3 with a fresh OneCycle schedule simply retrains the
  network; the pretrain leaves no trace in-domain.
- **Positive signal, previously not reported:** on TomatoWUR (a different sensor and older, taller plants), synth_only
  beats real_only n=4 on plant-mIoU in all three seeds: paired differences +0.058, +0.052, +0.074 (mean +0.061, sd 0.011).
  The gain comes from leaf IoU (0.72 against 0.59). Pheno4D fine-tuning destroys it (synth_ft 0.23 to 0.30). This is an
  out-of-distribution robustness effect. It should become an explicit hypothesis of the revised matrix (Section 4).
- Maize: the task is binary soil vs plant. A single height threshold reaches **0.963 test mIoU** (threshold fitted on
  real train plants) and **0.950** with the threshold chosen on synthetic data. So the ~0.995 values are a near-trivial
  task, not leakage (leakage checks below are clean). Maize cannot discriminate between arms and is a control only.

### 1.2 Causes, ranked by evidence

| Rank | Cause | Evidence (probe numbers) | Effect on A4 |
|---|---|---|---|
| 1 | **Label semantics mismatch: tomato petiole and rachis.** Pheno4D labels the compound-leaf petiole and rachis as *stem* and only leaflet blades as leaf instances (leaf instances are leaflet scale, up to 41 per cloud). CropSim draws petiole and rachis as tubes under the leaf's organ id (`tomato_foliage`, geometry.cpp l. 284 to 290), so they are labelled *leaf*. | Raw Pheno4D T01 day 21: 93 % of stem points lie more than 4 mm from the lower-stem axis, radial median 24 mm on a 168 mm plant (p90 81 mm). T05: 75 %, median 9.8 mm. In normalised cache coordinates the stem radial median is 0.229 (real) against 0.023 (synthetic), a 10x difference. A trivial "stem = near the axis" rule gets stem IoU 0.08 on real. Note: map P01 line 36 reads the figure the other way ([?] from Fig. 5); the data contradict it, so the map note needs correcting. | Synth-only stem IoU 0.27. The pretrained network has learned "petiole = leaf", which fine-tuning must unlearn; with 200 steps it cannot (stem 0.46 to 0.50). This alone explains most of the fine-tune penalty. |
| 2 | **Geometry and stage: tomato too tall, leaves too big and too few in the matched window; S variant without leaves.** | A3 matched window: height 359 against 105 mm (3.4x), leaf length 150 against 33 mm. Cache: synthetic early days 10 to 22 have H 66 to 363 mm, real 22 to 163 mm. Normalised class geometry: synthetic stem extends above the leaves (stem z50 0.43, leaf z50 0.34), real leaves sit on top (stem 0.45, leaf 0.59). **S variant tomato has a leaf fraction of 0.002 at every early day** (0.003 to 0.066 to day 98): a third of the synthetic training set are leafless stems. | Shape priors learned from synthetic data are wrong for seedlings. The S third of the data teaches "everything is stem". Track E (E2 S v2, E3 elongation fixes, E4 re-baseline) addresses the plants; the dataset must be regenerated (E4). |
| 3 | **Effective density at the network input.** The 174x point-count gap matters less than it seems, because both domains are voxelised at 0.012 normalised units (1 unit = 1.2 plant heights) before 4096 points are drawn. What remains is the voxel occupancy. | Occupied voxels: synthetic tomato early median 2,060 to 2,284 (p10 about 750), Pheno4D tomato 17,800 to 37,000. **67 to 69 % of synthetic clouds have fewer than 4096 occupied voxels**, so `voxel_sample` draws with replacement and duplicates points. The k=16 neighbourhoods then contain zero-distance duplicates and span about twice the real extent. The v1 config coarsened the triangulation sweeps further (`profile_spacing_m` 0.010, `line_spacing_m` 0.008 against profile defaults 0.006/0.005), i.e. 8 to 10 mm stripes on 17 mm leaflets. | DGCNN edge features (neighbour minus centre) differ in scale and contain duplicate points, plus visible scan-line striping. This is a distribution shift at the feature level. |
| 4 | **Synthetic diversity and duplication.** | Splits are by biological seed (clean), but only **12 train seeds** exist. Scenarios `baseline` and `lowlight` give **byte-identical clouds** for F and B at every day (F and B do not respond to light). Unique clouds: tomato 2,800/3,600, maize 2,240/3,600. Early-train unique: tomato 672/864, maize 504/864. Each synthetic cloud was cached as a single 4096-point subset (K=1, real K=4), and 800 steps x 16 = 12,800 draws = about 15 passes over the same arrays. | Synthetic training loss 0.04 and synthetic-test mIoU 0.96: the network memorises a narrow synthetic distribution. |
| 5 | **Scanner profile mixing and scene content.** | Half the synthetic training clouds are the TLS profile (NN spacing 5.5 mm, soil fraction 0.76 after normalisation). Pheno4D is a triangulation scanner. The A3 report table also pools both profiles in its headline ratio. Synthetic soil is a smaller patch (soil radial median 0.31 against 0.58 normalised). There is no pot rim, and no support pole (TomatoWUR "other" is a pole at r ≈ 0.03, which the synthetic "other = flat soil" class cannot represent: TomatoWUR other-IoU ≈ 0.005 in every arm). | Wrong sensor half of the time. The soil class is easy anyway (IoU 0.93), but the TomatoWUR "other" class is unlearnable from v1 data. |
| 6 | **Fine-tune protocol.** | synth_ft: new optimiser, OneCycle to 5e-4 over 200 steps, class weights recomputed from the real set, BatchNorm statistics re-estimated from 1 to 4 plants. fteq: 400 steps at 2e-3 = the real-only recipe, which overwrites the pretrain. Neither mixes domains, so TomatoWUR robustness is lost (0.465 to 0.23 to 0.33). | The protocol cannot show a benefit even if the data were right. Secondary to causes 1 to 3, because a better protocol cannot fix wrong labels. |
| 7 | **Task saturation and metric choice.** | Real-only with one plant (11 labelled clouds) already reaches 0.84, and n=3 ≈ n=4 (0.869 against 0.868). The pooled 3-class mIoU includes soil (IoU 0.93 to 0.99), which compresses differences. | In-domain headroom for synthetic pretraining at ≥ 1 plant is small. The informative regimes are lower label budgets (1 to 3 clouds) and out-of-distribution (TomatoWUR). Primary metric should be plant-mIoU (stem, leaf). |

Checks that came out clean (so they are not causes):
- Synthetic split leakage: train/val/test seed sets disjoint (12/4/4 seeds) for both crops.
- Real split leakage: training plants {1..4} and test plants {5,6,7} disjoint for every n and seed (seed rotation stays inside 1 to 4).
- No synthetic cloud equals a real cloud. TomatoWUR never enters training.
- Maize 0.997: explained by triviality (height threshold 0.95 to 0.96), not by leakage. Pheno4D maize column 4 is the
  collar-method label (unexpanded leaves stay in "stem"), and column 5 is the leaf-tip method with no stem label (P01 p. 7, l. 38 to 39 of the map). A4 used column 4 binarised, which is legitimate but trivial. A collar-method 3-class maize task is possible but semantically unstable from day to day (labels change when a collar appears), so it is deferred.

### 1.3 Why the runs were slow and bugs showed late

Facts from the logs and timestamps:
- Wall clock 00:15 to 03:49 (3 h 34 min): tomato 76 min, maize 2 h 00 min plus a second invocation of 24 min to finish
  seed 2 (no config hash or exit reason logged, so the cause cannot be reconstructed), fteq tomato 34 min, fteq maize 33 min.
- The step time is 0.38 s (batch 16 x 4096 points, DGCNN k=16, bf16). It is GPU-bound: CPU augmentation takes 6 ms per batch.
- The fteq script retrained the 800-step synthetic pretrain for every seed and crop, because no checkpoint was saved
  (6 x 5.5 min = 33 min wasted).
- No pre-flight existed. Every finding in Section 1.2 (S leaf collapse, duplicates, nvox < 4096, petiole mismatch,
  maize triviality) is detectable in under 2 minutes on CPU from the caches, before any training.
- Throughput probe (this plan, idle RTX A2000): see Section 3.4. Mixed precision is already on (bf16 autocast);
  fp16 gives no gain (369 against 381 ms). Two concurrent training processes run at 1.14 s/step each, i.e. about 28 clouds/s combined against 42 for one process. **One GPU job at a time.**

---

## 2. Dataset improvements, ordered by expected value

Each item has a pre-registered acceptance check against A3-type metrics. Thresholds are [D] design decisions fixed
now, before any new measurement. A3 measurements against Pheno4D/TomatoWUR are taken once per dataset version and
written to a look log (`examples/dataset/report/holdout_looks.jsonl`: date, dataset hash, metrics computed). A failed check
leads to a fix justified from the literature, the sensor specification or a documented design rule. It never leads to a parameter fitted to the real data. Every new
check runs on scanner profiles **separately**, never pooled (fixes the A3 mixing).

| # | Improvement | Expected value | Acceptance check (A3 metric, threshold [D]) |
|---|---|---|---|
| D1 | **Organ label parity.** Emit petiole and rachis as their own part class (new `organ_class` 16 `petiole`, 17 `rachis`; leaflet blades stay 2 `leaf`). Keep the PLY layout unchanged. Per-target mapping tables in `tools/ml`: Pheno4D tomato {petiole, rachis, stem} → stem, {leaf, cotyledon} → leaf. TomatoWUR mapping verified from its own documentation (P02 map) and kept separate, including main stem vs side stem vs pole. Correct the P01 map note (l. 36) with the data evidence. | Highest. Directly targets the stem IoU (0.27) and the fine-tune penalty. | Normalised stem radial median, synthetic early tri vs Pheno4D: ratio within [0.5, 2] (now 0.10). Stem share of plant points (stem / (stem + leaf)): within [0.67, 1.5] of real (real 0.19, synthetic F/B 0.27 before the change). Unit test: a leaf organ with a petiole yields points of classes 16 and 17. |
| D2 | **Regenerate with Track E v2 plants (E4).** S v2 has a real source/sink budget; E3 adds gradual elongation and first-leaf lag. Drop or flag any variant whose leaf share collapses. | High. Fixes the shape prior (too tall, stem above leaves, leafless S). Required anyway for G2. | Matched window (days since emergence 1 to 21): synthetic/real height ratio in [0.67, 1.5] (now 3.4); per-variant leaf share of plant points > 0.10 at every matched day (S now 0.002); leaf length ratio reported (granularity caveat stays). Track E owns the plant fix; Track A only measures and reports. |
| D3 | **Matched scanner density, scale-aware.** For the Pheno4D-matched subset, use only the `triangulation_pheno4d` profile. Set sweep and line spacing from a sampling rule rather than from the real data: spacing ≤ 0.5 x the network voxel in metres, i.e. ≤ 0.5 x 0.012 x 1.2 x H = 0.0072 H (≈ 0.7 mm for a 100 mm seedling). Keep the [M] sensor parameters from P01 (stand-off, line length, noise). Use the existing uniform-thinning cap (`max_points`, raise to 2e5). | High. Removes duplicate-point neighbourhoods and scan-line striping at the network input. | Share of matched-profile clouds with fewer than 4096 occupied voxels at 0.012 normalised: ≤ 5 % (now 67 to 69 %). Median occupied voxels within [0.5, 2] of the Pheno4D median for the matched window. Normalised NN spacing ratio within [0.5, 2]. New A3 metric: "normalised voxel occupancy", reported next to the raw point count. |
| D4 | **Diversity and de-duplication.** Dense early window: every day from emergence to day 25 for tomato, to day 15 for maize (Pheno4D covers 21 and 13 days). Raise seeds from 20 to 60 (series cost is one plant run each). Replace `lowlight` for F/B by a scenario that changes their architecture, or keep it only for S and record it. De-duplicate by content hash in the cache. Cache K=4 subsets per synthetic cloud (as for real), or store the voxelised cloud and resample every step. | Medium to high. More unique plants, fewer memorised arrays. | Content-hash duplicate rate ≤ 1 % after de-duplication. ≥ 40 train seeds. Synthetic-val mIoU curve: no plateau above 0.95 before 30 % of the training budget (a memorisation flag). |
| D5 | **Scene realism: soil extent, pot rim, support pole.** Soil patch radius ≥ 1.5 x the crop radius used by `normalise`. Add an optional pot rim (Pheno4D plants grow in pots, P01). Add an optional vertical support pole labelled `other` (TomatoWUR scenes). Values are design decisions [D] or come from the dataset papers ([M] with page). | Medium for TomatoWUR (other-IoU now ≈ 0.005), low for Pheno4D (soil already 0.93). | Synthetic soil radial median within [0.67, 1.5] of real (now 0.31 against 0.58). In TomatoWUR-like scenes, the pole appears as class `other`. |
| D6 | **Scanner domain randomisation.** Per sample, draw spacing in [0.5, 2] x the matched value, range noise in [0.5, 2] x the [M] value, dropout and grazing-angle loss in their [E] ranges, view count 2 to 4, and arm pose error in [0.5, 2] x 45 µm. Draw ranges are [D] and recorded in the sample JSON. | Medium. A cheap hedge for sensor mismatch. Also needed for the TomatoWUR robustness claim. | Every sample records its drawn values. Synthetic-val mIoU drop vs the non-randomised set ≤ 0.02 (randomisation must not destroy learnability). No real-data metric is used to pick the ranges. |
| D7 | **Training-side augmentation** (in `tools/ml`, not the simulator): random voxel size in [0.8, 1.25] x 0.012 before sampling, random half-space occlusion (remove ≤ 20 % of points), small non-rigid bend of leaf points. | Low to medium. Bridges residual density and curvature gaps (the CropSim geometry has no leaf curvature). | Overfit-one-batch still passes (Section 3.2). Synthetic-val mIoU drop ≤ 0.02. |
| D8 | **Per-day trait distributions** (A3 extension). Report height, leaf count, leaf length and stem share per stage window, per variant and scanner, as distributions (p10/p50/p90 and the central-80 % overlap with real) rather than medians. | Reporting value (paper Fig. 9 v2). Shows which gap class remains. | The report page shows per-window overlap for each trait. No pass/fail threshold beyond D2. The figure regenerates from `gap_summary.json`. |
| D9 | **TLS profile kept, but separate.** TLS clouds stay in the published dataset for its other uses, but are excluded from Pheno4D-matched training and reported separately. | Low effort, removes a confound. | A3 tables have one row per profile. Training configs name their profile explicitly. |

Not proposed: tuning any simulator or scanner value to make Pheno4D statistics match. Matching is by stated rules (D3),
published sensor specifications (P01) and sourced plant models (Track E).

---

## 3. Training pre-debug protocol (mandatory before any run longer than 10 minutes)

The harness gets one entry point with phases. A long run is allowed only after `--preflight` exits 0 on the exact
config, cache hashes and code commit of that run. The preflight writes `preflight.json`, and the long run refuses to start if
the hashes differ.

### 3.1 Data and label sanity (CPU, ≤ 2 min; exit 10 on failure)

All of this was done by hand for this plan. It must be automated (`tools/ml/preflight.py`).
1. **Class histograms** per domain x crop x variant x scanner x day: fail if a class included in training has a share below 0.5 % in any included group (catches S leaf collapse). Report the IGNORE share per domain.
2. **Per-class geometric signature** (normalised z and radial p10/p50/p90) of synthetic train vs real train plants 1 to 4 only: warn on a p50 ratio outside [0.5, 2] (catches petiole mismatch: 0.023 vs 0.229).
3. **Leakage:** seed sets disjoint across synthetic splits; real train ∩ real test plants = ∅ for every (n, seed); no test-plant index or TomatoWUR array in any training mask; content hashes of training arrays disjoint from test arrays; assertion that the TomatoWUR cache is opened read-only in the eval path only.
4. **Duplicates:** content-hash duplicate rate per domain; fail above 5 % unless de-duplication is on.
5. **Density:** share of clouds with occupied voxels < N_POINTS; fail above 50 %, warn above 20 %.
6. **Normalisation:** H distribution per domain, share of points removed by the crop, soil radial extent.
7. **Trivial baselines:** height-threshold (and height + radius) rules fitted on real train plants. Write their test mIoU into the results JSON as the floor every learned arm is compared with (maize: 0.963; tomato: 0.565 to 0.584).

### 3.2 Overfit-one-batch (GPU, ≤ 1 min; exit 11)

One batch of 4 real training clouds, no augmentation, 150 steps at lr 2e-3. Required: training-batch mIoU ≥ 0.95 and
loss below 10 % of its initial value. Repeat with one synthetic batch. Catches label wiring, ignore-index and class-weight
bugs and model or shape errors.

### 3.3 Smoke mode (GPU, ≤ 3 min; exit 12)

`--smoke`: the full matrix code path with every arm at 30 steps, seed 0 only, 8 test clouds. It writes results JSON,
log, status file and the report page, then kills itself after the first arm and resumes. The resume must skip the
finished arm and reproduce the same JSON entries. Also run the statistics code (paired differences, bootstrap) on the smoke
output, so the report generator is tested before the real run.

### 3.4 Throughput benchmark and time budget (GPU, ≤ 1 min; exit 13 if over budget)

Measure 20 timed steps after 3 warm-up steps for the configured (model, N, batch). Measure eval time for the test sets. Then
`ETA = Σ_arms steps x s/step + n_evals x eval_s`. Print the ETA per phase. Refuse to start if the ETA exceeds
`time_budget_min` (config, default 90) unless `--allow-over-budget`. Refuse if another compute process is on the
GPU (nvidia-smi query), because concurrency was measured to slow each job about 3x.

Measured on the idle RTX A2000 (this plan, `torch 2.11+cu128`, bf16):

| Variant | ms/step | clouds/s | peak GiB |
|---|---|---|---|
| DGCNN dynamic graph, B16, N4096 (current) | 381 | 42 | 3.4 |
| same, fp16 | 369 | 43 | 3.4 |
| dynamic, B16, N2048 | 137 | 117 | 1.3 |
| static graph (kNN from xyz reused in all 3 edge-convs), B16, N4096 | 242 | 66 | 2.5 |
| static graph, B32, N2048 | 196 | 163 | 2.1 |
| two concurrent processes, B16, N4096 | 1,140 each | 28 combined | 3.4 each |
| eval, 132 clouds at N4096 | 5.5 s total | | |

Decision rule [D]: adopt N=2048 (dynamic graph, unchanged model) if a parity pilot shows real-only n=1 plant-mIoU within
0.01 of N=4096 on a dev split (Section 3.7). Otherwise keep N=4096. The static graph is a fallback, and changes the model, so it would have to be reported.

### 3.5 Guards during the run (exit 20 divergence, 21 stall)

- NaN or Inf in loss or gradients: abort the arm immediately, save the last good checkpoint, exit 20.
- Loss above 2x its post-warm-up minimum for 50 consecutive steps: abort, exit 20.
- Gradient-norm log every 50 steps (clip at 5 stays).
- Stall: if no step completes in 120 s (I/O, driver), exit 21.
- Early stopping is not by test data. Step budgets are fixed from the pilot learning curve (3.7). A synthetic-val
  plateau check stops synthetic pretraining early if val mIoU has not improved by 0.002 in 300 steps.

### 3.6 Checkpoint, resume, caching

- Checkpoint (model, optimiser, scheduler, both RNG states, step) every 200 steps and at arm end to
  `data_ml/sim2real/ckpt/<run_hash>/<arm>_s<seed>.pt`. `run_hash` = hash(config subset, cache hashes, code commit).
- The synthetic pretrain is a named artifact keyed by its hash, and every fine-tune and mixed arm loads it. It is never retrained
  (saves the 33 min lost in fteq).
- Resume at step level from the last checkpoint and at arm level from the results JSON (keep the current keying).
- Caches: keep `prep.py` npz. Add the cache hash and sanity summary to a sidecar JSON. Load the training arrays to the GPU once (tomato
  early train is about 40 MB at N4096). Augmentation can move to the GPU, but the measured gain is under 2 %, so this is optional.
- Mixed precision: already bf16. Keep it, and keep the loss in fp32.

### 3.7 Pilot (once per dataset version, ≤ 10 min at N=2048)

One seed, dev split = Pheno4D plant 4 held out from training (plants 1 to 3 train). Test plants 5 to 7 are not touched. Arms:
real-only (1 plant) and synth-only, with the dev metric every 100 steps up to 1,600 steps, at N=2048 and N=4096 for real-only.
Fix each arm's step budget as the first step whose dev plant-mIoU is within 0.005 of the curve maximum. Record it in
the config, then freeze it. The v1 logs suggest plateaus near 200 steps (real) and 400 steps (synthetic), so the current
800/400 budgets are probably generous.

### 3.8 Fail-fast exit codes and log format

Exit codes: 0 ok; 10 data sanity; 11 overfit test; 12 smoke; 13 over budget or GPU busy; 14 hold-out violation
(test plant or TomatoWUR in a training mask); 20 divergence; 21 stall; 30 unexpected exception (traceback to the log).
Native error dialogs are suppressed (`SetErrorMode`, as in the probes). Everything goes to log files, never to pop-ups.

Logs: one JSON line per event in `<out>.jsonl`, with keys `ts, phase, arm, seed, step, steps, loss, lr, grad_norm,
s_per_step, eta_s, gpu_mem_gib`. There is a heartbeat at least every 30 s, and a status file `<out>.status.json` (phase, arm, % done,
ETA, last metric) is overwritten atomically, so the coordinator can watch it with Monitor without parsing free text. The
human-readable `.log` stays. The first line of every log has the config hash, cache hashes, git commit, torch and
CUDA versions and the GPU name.

### 3.9 Wall-clock before and after

| | Matrix | GPU wall clock |
|---|---|---|
| Before (actual, v1) | 2 crops x 3 seeds x 13 arm-runs, N4096, no preflight, pretrain retrained for fteq, one extra maize invocation | **3 h 34 min** (00:15 to 03:49); bugs visible only in final numbers |
| Same old matrix on the new harness | N2048 if parity holds, pretrain reused, no reruns: 25,200 steps x 0.137 s | ≈ 58 min (≈ 2 h 40 min at N4096) |
| **After: revised matrix (Section 4)** | Pre-flight 6 min + pilot 10 min + tomato 3 seeds (18,000 steps x 0.137 s) 41 min + evals 7 min + maize control 8 min | **≈ 1 h 10 min at N2048** (≈ 2 h 45 min if N4096 has to stay). Data and label bugs fail in the first 2 minutes. |

---

## 4. Revised experiment matrix (minimal)

### 4.1 Paper claim and hypotheses (pre-registered)

The paper (Section 2.4 and 3.1, Fig. 10, Discussion point 2) needs:
- H1 (in-domain, low label budget): mixed synthetic + real training beats real-only at the same steps on Pheno4D test plant-mIoU.
- H2 (out-of-distribution): synthetic data improves TomatoWUR plant-mIoU over Pheno4D-real-only, and mixed training keeps
  that gain (v1 evidence: +0.061 ± 0.011 for synth-only vs real n=4, 3/3 seeds).
- H3 (diagnosis): which gap class drives transfer. This is an ablation of label parity, scanner density and plant model on synth-only.

Primary metric: Pheno4D test **plant-mIoU** (stem, leaf). Secondary: 3-class mIoU and per-class IoU, TomatoWUR
plant-mIoU. Report the trivial-rule floor in every table.

### 4.2 Arms (tomato; 3 seeds each)

Label budgets b ∈ {1 cloud (one day of one training plant, rotated by seed), 1 plant (11 clouds), 4 plants (44 clouds)}. The n=3 arm is dropped (≈ n=4).
"Steps" are placeholders until the pilot fixes them.

| Arm | Data | Steps (provisional) | Needed for |
|---|---|---|---|
| T0 trivial rule | none (height/radius rule fitted on real train) | 0 | floor, all tables |
| R(b) x 3 | real only | 400 | H1 baseline |
| S0 | synthetic v2 only, matched tri profile, harmonised labels | 800 (pretrain artifact) | H2, H3, initialisation for F |
| M(b) x 3 | **mixed batches from step 0**: each batch 50 % synthetic, 50 % real (real oversampled), loss weights 1.0 real / 0.5 synthetic, class weights from the real set, one OneCycle schedule, same steps and seed as R(b) | 400 | H1 primary, H2 |
| F(1 plant) | S0 checkpoint → fine-tune with layer-wise LR (backbone 2e-4, head 1e-3), 10 % warm-up, BatchNorm frozen for the first 25 % of steps, steps equal to R | 400 | protocol ablation (reported once) |
| A-v1, A-L, A-LD x 1 each | synth-only on v1 plants with old labels (= the current baseline, rerun on the new harness), v1 plants + label parity (D1), v1 plants + label parity + matched density (D1 + D3) | 800 each | H3 ablation. A-LD vs S0 isolates the plant-model (Track E) effect. |

Per seed: 3 R + 3 M + 1 F + 1 S0 + 3 A = 11 trained arms, 6,000 steps. Three seeds give 18,000 steps.

Maize (control only, 3 seeds): T0, S0, R(1 plant). It is reported with the triviality caveat (height rule 0.963). No fine-tune or mixed arms.

Dropped from v1: synth_all_days (no in-domain value; stage-matching is handled by the dense early window), synth_ft
with the 200-step recipe, fteq (superseded by M and F), real_only n=3, all maize transfer arms beyond the control.

### 4.3 Statistics

- Each arm: mean ± sd over 3 seeds, per class and plant-mIoU.
- Paired comparisons M(b) vs R(b), S0 vs R(4 plants) on TomatoWUR, and A-v1 → A-L → A-LD → S0. Pair by seed (same init seed,
  same real plants and the same real-cloud order). Report the mean paired difference ± sd and the number of seeds with the same sign.
- 95 % confidence interval of each paired difference: cluster bootstrap over test clouds (33 Pheno4D test clouds or 44
  TomatoWUR plants; 2,000 resamples, pooled confusion recomputed per resample), pooled across the 3 seeds.
- Multiplicity: H1 is tested at 3 budgets with Holm correction. H2 and H3 are reported as estimates with CIs.
- A claim "synthetic helps" is made only where the CI excludes 0. Otherwise report the estimate and say "no detectable gain".
- With only three test plants, seed sd understates between-plant variation. The cluster bootstrap and a per-test-plant
  breakdown address this. A leave-plants-out rotation over all 7 plants is an optional extension (7x cost), not a default.

---

## 5. Roadmap placement

- **A4 (active → accept as "v1 baseline + diagnosis").** Deliverable: the existing results page extended with the trivial
  floor, per-class table, TomatoWUR paired result and this diagnosis. This is an honest negative in-domain result. The headline number for the paper
  moves to A5. Accept condition: page exists and states the v1 limits.
- **New A5 "Sim-to-real v2: label parity, matched scanner, v2 plants, pre-debugged matrix".** Justified because it
  depends on E4 (new plants) and changes dataset content and the training protocol. Depends on A4, E4. Accept: preflight and
  smoke pass in CI-like runs, dataset v2 passes the D1 to D5 checks (or failures are reported with their cause), the revised matrix
  runs end-to-end within its budget, and the report page carries the statistics of Section 4.3.
- **G2** = `cropsim dataset examples/dataset/v2.json` reproduces the published dataset, and the A3 v2 and A5 reports reproduce
  from one script each. The published dataset is v2. v1 stays archived and is described as superseded.
- **D2** Fig. 9 v2 and Fig. 10 consume A5 JSON. A5 publishes a stable results schema (WP-A5.7).

---

## 6. Work packages (Sonnet, one coordinator; non-overlapping owned paths)

| WP | Content | Owned paths | Depends on | Can start | Size |
|---|---|---|---|---|---|
| **A5.0 Harness and preflight** | Split `sim2real.py` into a trainer module and a driver. Add `preflight.py` (3.1), overfit test (3.2), `--smoke` with kill-and-resume test (3.3), throughput and ETA gate (3.4), guards (3.5), checkpoints and pretrain artifact (3.6), exit codes and JSONL/status logging (3.8), mixed-batch and layer-wise-LR fine-tune arms (4.2). Unit tests on tiny arrays (CPU) under `tools/ml/tests/`. | `tools/ml/sim2real.py`, `tools/ml/trainer.py`, `tools/ml/preflight.py`, `tools/ml/tests/**`, `tools/ml/config_a5*.json` | none | now | 1 to 1.5 days |
| **A5.1 Label audit and mapping v2** | Machine-checked label semantics: Pheno4D tomato petiole/rachis (evidence of 1.2, train plants only), Pheno4D maize columns 4/5, TomatoWUR classes from its own documentation (P02). Mapping tables per target with the new CropSim part classes 16/17. Hold-out assertion helpers. Correct the P01 map note (literature owner signs off). | `tools/ml/common.py`, `tools/ml/labels.py`, `docs/dataset/LABEL_PARITY.md` | none | now, parallel to A5.0 | 0.5 day |
| **A5.2 Part labels in scan output** | Petiole and rachis part classes 16/17 in PLY and sample JSON, D1. Needs one hook in `core/src/sim/geometry.cpp` (`tomato_foliage` tube calls) to tag the triangles. Coordinate with the Track E owner and land after the E merge. Update `docs/DATASET.md` class list and the validator. | `core/observe/**`, `cli/dataset*`, `tools/dataset/validate_dataset.py`, the one geometry hook (reviewed by Track E) | Track E merge landed | after E merge | 0.5 to 1 day |
| **A5.3 Scanner and scene realism** | D3 scale-aware triangulation spacing rule, D5 soil extent, pot rim and pole, D6 randomisation with recorded draws, D9 profile separation. New `examples/dataset/v2.json` with the dense early window, 60 seeds and the de-duplicated scenario set (D4). Smoke config and timing of generation. | `core/observe/**`, `examples/dataset/v2.json`, `examples/dataset/smoke*.json` | A5.2 (same paths, same agent, sequential) | after A5.2 | 1 to 1.5 days |
| **A5.4 A3 metrics v2** | Normalised voxel occupancy, per-class geometric signatures, duplicate rate, per-variant class shares, per-profile tables, stage-window trait distributions (D8), hold-out look log, pass/fail of the D1 to D5 thresholds in `gap_summary.json`. | `tools/dataset/domain_gap.py`, `examples/dataset/report/**` | none (runs on v1 now, v2 later) | now, parallel | 1 day |
| **A5.5 Interim ablation datasets on v1 plants** | Generate v1-L (label parity) and v1-LD (label parity + matched density) caches for the H3 ablation, before E4. | `data_synthetic/cropsim-lidar-v1-L*`, `data_ml/sim2real/` caches | A5.2, A5.3, A5.0 (prep) | after A5.3 | 0.5 day (mostly CPU) |
| **A5.6 Dataset v2** | Run `cropsim dataset examples/dataset/v2.json` with E4 plants, validator, A5.4 report (one look), caches. | `data_synthetic/cropsim-lidar-v2/`, `data_ml/sim2real/` | E4, A5.3, A5.4 | after E4 | 0.5 day |
| **A5.7 Pilot, matrix, report** | Preflight → pilot (3.7) → freeze steps → full matrix (4.2) as one queued GPU job. `make_report.py` with paired statistics and cluster bootstrap. Stable results schema for `paper/figures/gen_sim2real.py`. A4 page update with the v1 diagnosis (can run earlier, on v1 results). | `tools/ml/make_report.py`, `examples/dataset/sim2real/**`, `examples/dataset/sim2real_v2/**` | A5.0, A5.1, A5.6 (A5.5 for H3) | v1 page now; matrix after A5.6 | 0.5 day plus about 1.2 h GPU |

Parallelism: A5.0, A5.1 and A5.4 start now in parallel (disjoint files: `sim2real/trainer/preflight` vs
`common/labels` vs `tools/dataset`). A5.2 → A5.3 → A5.5 is one agent, sequential, starting when the Track E merge has
landed. A5.6 and A5.7 wait for E4. GPU: one job at a time across tracks. Coordinators queue through a single runner
script that checks for other GPU compute processes before starting. Native builds follow the plan rule (≤ 4 compile threads).

Pre-E4 value: the v1 interim ablation (A-v1, A-L, A-LD) can run as soon as A5.0 and A5.5 are done. It tells us, before the
v2 plants arrive, how much of the gap is labels and density versus plant geometry.

---

## 7. Risks and honest reporting

| Risk | Likelihood | Mitigation |
|---|---|---|
| Synthetic still gives no in-domain gain at ≥ 1 plant: real-only n=1 is already 0.84 and n=3 ≈ n=4 | high | Pre-register the 1-cloud budget and the out-of-distribution hypothesis H2. Report a null in-domain result as such. |
| E4 slips, so v2 plants are late | medium | Harness, labels, scanner and the v1 ablation proceed. The headline waits; no v1 headline is published. |
| Label semantics stay uncertain (Pheno4D rachis boundary; TomatoWUR side stem) | medium | Mapping documented with evidence; sensitivity arm "petiole → leaf" reported if the evidence is mixed. |
| Hidden test-set tuning by repeated looks | medium | Look log, frozen configs, test plants only in eval code (assertion exit 14), step budgets from the dev split. |
| Matched density makes clouds large (2e5 points x 3,600+ samples) | medium | Uniform thinning cap. Voxelised caches are what training reads. Measure generation time in the A5.3 smoke. |
| N2048 parity fails | low to medium | Keep N4096 (≈ 2 h 45 min). Still bounded, and fail-fast means no wasted hours. |
| Shared GPU busy | medium | Busy check in preflight (exit 13), single queue. |
| Mixed training adds a design degree of freedom (ratio, weights) | medium | Ratio 50/50 and weight 0.5 are fixed [D] now. No sweep on test data. At most one sensitivity variant on the dev split. |

What the paper reports if synthetic data still does not help in-domain:
- The v1 numbers (synth-only 0.61 vs real-only 0.84 to 0.87 mIoU), next to the trivial floor (0.565). Synthetic-only transfer is weak.
- The identified causes, with the H3 ablation sizes: label semantics (petiole and rachis), plant shape in the seedling window, input density. Each
  is stated as measured, not assumed.
- Any TomatoWUR robustness gain with its CI, and that Pheno4D-only fine-tuning removes it.
- Maize as a control with its near-trivial height-threshold result (0.96). It is not evidence of transfer.
- A plain sentence: "With harmonised labels and matched density, synthetic pretraining or mixing did not improve
  in-domain segmentation over real-only training with ≥ 1 labelled plant." The dataset's value is then stated as
  label-complete organ geometry for robustness, stage coverage beyond public data, and methods development, not as a substitute for real labels.
- Synthetic data is never presented as measured. Pheno4D and TomatoWUR are stated as held out from all simulator and scanner settings.

## 8. Coordinator decision after the v1 pilot (2026-12-04) [D]

The v1 pilot (`examples/dataset/sim2real_v2/pilot_v1/`) found 2048 vs 4096 points borderline. On final-point validation mIoU the gap is +0.011, above the 0.01 threshold. It passes only on summary statistics that were chosen after the curves were seen.
Decision:
- **Default stays N = 4096.** The full matrix takes about 3 h of GPU time, which is acceptable.
- **Pre-registered v2 pilot criterion:** written here before any v2 pilot is run. N = 2048 is adopted only if, on the v2 caches, the mean over the last 5 validation evaluations differs by ≤ 0.01 from N = 4096 in each of 2 seeds, for both the R and the S0 arm.
- **Step budgets:** re-pilot on the v2 caches and freeze them before the matrix.
  - R arms: use the first step within 0.005 of the curve maximum on the dev plant (training plant 4). The v1 value was 1000.
  - S0 (synthetic-only): stop on the synthetic-validation plateau, so no real data enters synthetic-only model selection. The v1 value was about 900.
  - M, F and A arms inherit from R or S0 as in §4.2 unless they are piloted.
- The smoke code-path check that reads test clouds with 30-step models stays, because it is a code-path check only. Its outputs are never used or reported.

## 9. Pre-registration amendment 2026-12-04 (before the v2.2 candidate look) [D]

Written before any new look at real data. Source: `docs/dataset/DATASET_V2_GAP_DIAGNOSIS.md` (agent a58diag, 2026-12-04). No D1 to D5 threshold changes, no N change, no value is taken from Pheno4D or TomatoWUR statistics. The one look at the candidate dataset (`dataset-v22c`) goes in `examples/dataset/report/holdout_looks.jsonl`.

1. **Model version (F1).** Dataset version 2 must be generated by model version 2 plants. The v2 data (`bb44616516b2`) used the frozen v1 models because `cropsim dataset` built an unversioned run spec. The command now builds a versioned spec; the model version is recorded in the sample JSON, the manifest and the card, and a version-1 sample fails the validator and a ctest. Reason: D2 and D1 were defined for "Track E v2 plants" (D2 above).
2. **Soil rule change (F3), amends D5's generator rule "soil patch radius >= 1.5 x the crop radius".** For the Pheno4D-matched profile (`tri_matched`) the soil is now pot-limited: radius = a per-sample pot radius drawn from the existing [E] range `pot_rim_radius_m` [0.05, 0.10] m (set before this diagnosis, not re-chosen), independent of plant height, with the top-down sweep limited to the pot and the rim at the soil edge (present with the unchanged probability 0.5). Reason: the 1.5 x rule was derived from v1 tomato (soil r50 0.31 against 0.58) and made the soil disc scale with plant height, which breaks every potted crop (maize D5 pass to fail, soil share of points 0.87 to 0.95 against 0.59 to 0.65 real); Pheno4D scenes are potted (P01 p6, p15). The D5 acceptance threshold (ratio in [0.67, 1.5]) is unchanged. TLS profile unchanged. New parameter `soil_extent` [D].
3. **Density gate waiver (F5).** `allow_sparse_density: ["pheno4d"]` in `tools/ml/config_a5_v2.json`. The preflight density rule (fail above 50 % of clouds under 4096 voxels, warn above 20 %) exists to catch synthetic padding duplicates (section 1.2 cause 3); applied to the held-out real domain it hard-fails a property of the real data that no data fix can change (real maize: 69 % under 4096 voxels under the [D] normalisation). Real domains are reported as warn; synthetic domains keep the hard rule; thresholds 0.20/0.50 and N = 4096 (section 8) are unchanged. The maize D3 sparse share is reported as fail with this cause.
4. **Harness (F4).** (a) the early window is by days since emergence (`synthetic_early_max_dse`: tomato 20, maize 12, i.e. Pheno4D days 21 and 13, P01 p5 and p9), not simulation day; (b) synthetic arms train on `tri_matched` only (`synthetic_scanners`, D9); (c) the D2 leaf-share metric and the label maps put classes 18 (pole) and 19 (pot rim) in the scene group / `other` (they were counted as plant "other" and diluted the leaf share and were ignored in training), as `gap_metrics` already documented. These are corrections of metric implementation to the stated definitions.
5. **Not applied now.** F2 (seedling-window geometry, hypocotyl, maize pseudostem) needs a Track E decision and independent literature sources; F6, F7, F8, F9 are not needed for this candidate. The candidate is therefore expected to still fail D2 height and D1 stem share on the low side (diagnosis section 4) and is reported with that cause.
