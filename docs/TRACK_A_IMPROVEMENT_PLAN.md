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

## 10. A5.7 log on dataset v3 (2026-12-04)

Dataset `C:\cropsim_work\dataset-v3` (manifest: main e91a91d + dataset-fixes 4df8009), caches `C:\cropsim_work\ml-cache-v3` (prep tools, built after the dataset manifest; tomato 26,657 and maize 21,240 synthetic clouds, scanners tls and tri_matched). The dataset still fails D1 to D3 and D5 (tomato D2 height ratio 0.31, D3 NN spacing 4.62; maize D1/D2/D3/D5), so every result below carries that caveat. Preflight (CPU checks, overfit-one-batch, throughput gate) passed for both crops with the only waiver `allow_sparse_density: ["pheno4d"]` (section 9, item 3).

**Pilot (section 3.7, section 8 criterion), tomato, dev = Pheno4D plant 4, test plants and TomatoWUR not opened (`test_looks: 0`).** 1600-step curves, R (plant 1) and S0, N = 2048 and 4096, seeds 0 and 1 for both arms (the pilot plan was extended from S0 seed 0 only to S0 seeds 0 and 1, because the section 8 criterion requires 2 seeds for both arms). Wall 68 min. Results in `C:\cropsim_work\a57_v3\pilot\pilot_summary.json`.

- N decision (section 8): mean over the last 5 evaluations, dev mIoU, N=4096 minus N=2048: R +0.004 / -0.004 (pass), S0 -0.051 (seed 0) / -0.009 (seed 1). S0 seed 0 exceeds 0.01, so the criterion fails: **N = 4096 is kept.**
- R budget: first step within 0.005 of the curve maximum on the dev plant (plant mIoU), N=4096: 1300 (seed 0) and 1000 (seed 1). Rule applied to two seeds [D, stated here when the numbers were read]: mean 1150 rounded up to the 100-step grid = **1200**. M and F inherit (section 8). Maize R(1 plant) inherits 1200 too (control arm, not piloted).
- S0 budget: first step within 0.005 of the maximum of the synthetic-validation curve, N=4096: 300 (seed 0), 400 (seed 1) (the synthetic-val curve at N=2048 seed 1 peaked at 1300, so the plateau is flat); frozen at **400** (larger of the two), with the plateau stop of the config kept. No real data entered S0 selection. Note: S0 dev mIoU on real plant 4 is low (0.23 to 0.36 at all N), i.e. synthetic-only transfer is weak on v3 too.
- Deviation: the A-v1, A-L and A-LD arms are not run. Their v1-plant caches (A5.5) do not exist, so H3 (the label/density/plant-model ablation) is not tested here.
- Report changes before the matrix: paired bootstrap now uses 2,000 resamples (was 1,000), the cluster is the cloud (4 subsets are summed into one plant-day cloud, 33 Pheno4D test clouds) and TomatoWUR pairs were added (44 plants); the per-subset matrices for TomatoWUR are now stored.
- Preflight ETA with the frozen budgets: tomato 209 min (3 seeds, deterministic), so `time_budget_min` is 240.
- Config: `tools/ml/config_a5_v3.json`, `deterministic: true`, 3 seeds, `synthetic_test_max_clouds` 512.
- **Held-out look deferred (coordinator decision, 2026-12-04, before any look).** Dataset v3 is interim: v2.3 (seedling geometry) will be regenerated as v4, and the single pre-registered held-out look is reserved for the final v4 training. This run therefore evaluates on synthetic test only (`holdout_eval: false`: the Pheno4D test plants and TomatoWUR are dropped from memory and no metric is computed on them; `holdout_looks.jsonl` is not appended). Report banner: "interim, dataset v3, no held-out look". Disclosure: the preflight throughput benchmark (`phase_bench`, both preflight runs before this decision) ran a forward pass of an untrained model over the held-out test arrays only to time evaluation; the output was discarded and no metric was computed or logged. The bench now times the synthetic test set instead when `holdout_eval` is false. Paired comparisons in this report are therefore on the synthetic test set (the H1 to H3 claims about Pheno4D and TomatoWUR are not tested here).
- **Correction (2026-12-04, after the adversarial review of c1337fa; the bullet above is kept verbatim for the record and is wrong in two points).** (1) It is not true that the only preflight exposure was a timing pass. `holdout_eval: false` cleared the evaluation aliases but not the real dictionaries passed to `run_cpu_checks`. Every v3 preflight therefore fitted the §3.1 item 7 height and height-radius rules on Pheno4D train plants 1 to 4, scored both on test plants 5 to 7 (540,672 sampled test-point observations each), and saved the scores together with density and height/normalisation summaries over all Pheno4D plants and all 44 TomatoWUR plants. This includes the queue preflight that gates the running matrix (14:06, code `c1337fa+27df2549`, config `886a6e73a8b9`, artifact `C:\cropsim_work\a57_v3\results_tomato.preflight.json`, SHA-256 `df3f6b4e739f…`). The 12:50 tomato and 12:51 maize preflights (code 881eeba) did the same, and their artifacts were overwritten. (2) "`holdout_looks.jsonl` is not appended" left this look unlogged. It is now logged and counted as look 10 (§11.1). No learned arm was scored on held-out data in v3: `results_tomato.json` holds synthetic-test scores only. Evidence that the scores were not used for tuning is in §11.1.
- Reuse on v4: pilot decision (N = 4096 stays; S0 dev-mIoU parity between 2048 and 4096 fails at -0.051), step budgets R/M/F 1200 and S0 400 (re-pilot on v4 data before freezing again), pilot wall 68 min, pilot throughput 0.15 s/step at N=2048 and 0.42 to 0.44 s/step at N=4096 (non-deterministic). Matrix timing is recorded below when finished.

## 11. Amendment after adversarial review (2026-12-04) [D]

Written before any v4 look, v4 pilot or v4 preflight, and before dataset v4 exists. Source: the Codex devil's-advocate review of commit c1337fa (`C:\cropsim_work\codex_review\review.md`, 15 findings). Branch `a5-harness-fix` implements the code. This section is the binding specification for that branch and for every v4 run. Where it conflicts with §3, §4.3, §8 or §10, this section wins. No value here was chosen from a held-out score. The v3 preflight artifact was read only to confirm what it contains (11.1). Planner: Opus. Under the standing rule, each open choice takes the more complete option.

### 11.1 Look record correction and complete ledger

**Definition.** A held-out look is any event that computes, saves or displays a statistic derived from Pheno4D test plants 5 to 7 (tomato or maize) or from any TomatoWUR cloud, or that opens one of their raw files, whatever the purpose. Rereading an aggregate that already exists is a *consultation*. Consultations are listed but not counted. Train plants 1 to 4 and dev plant 4 are not held out.

| # | When (2026-12-04, local) | Event | What was exposed | Logged before this amendment |
|---|---|---|---|---|
| 1 | 00:15 to 03:49 | A4 v1 matrix, both crops | learned-arm scores on Pheno4D test and all of TomatoWUR | results JSON only |
| 2 | morning, before the plan | A4 planning probes (§1) | trivial-rule test scores, maize thresholds, raw file `T05_0315_a.txt`, eval timing on the 132 test subsets | plan §1, LABEL_PARITY §1 |
| 3 | 04:09 | A3/A5.4 gap report v1 (real statistics recomputed) | label-derived statistics, all 7 plants per crop and TomatoWUR | yes |
| 4 | 04:42 | gap report v1, second render | same | yes |
| 5 | 04:59 | A5.7 v1 pilot preflight and smoke (`a57pilot_out`) | trivial-rule test scores, real-domain summaries; 30-step smoke models on test clouds (§8) | no |
| 6 | 06:43 to 06:44 | A5.6 v2 preflights, tomato and maize (`ml-cache-v2/preflight`) | trivial-rule test scores, real-domain summaries | no |
| 7 | 06:51 | gap report v2 (`bb44616516b2`) | D1 to D5 against real statistics | only in the untracked `report_v2/holdout_looks.jsonl` |
| 8 | 11:51 | gap report, v3 candidate (`965484dd`) | D1 to D5 against real statistics | yes |
| 9 | 12:50 to 12:51 | A5.7 v3 preflights, tomato and maize (code 881eeba) | trivial-rule test scores, real-domain summaries, timing forward pass | no (only the timing pass was disclosed) |
| 10 | 14:06 | A5.7 v3 queue preflight, tomato (`holdout_eval: false`, code `c1337fa+27df2549`) | rules `height` and `height_radius` fitted on plants 1 to 4, scored on plants 5 to 7: plant-mIoU, mIoU, OA, per-class IoU, support 540,672 each; density and H/soil/z summaries for all Pheno4D plants and all 44 TomatoWUR plants | no (wrongly stated as not a look in §10) |

Consultations of existing aggregates: a58diag (08:10, `out/logs/a58diag_holdout_looks.jsonl`), hgap (`out/logs/hgap_holdout_looks.jsonl`), and the v3 candidate report. Not looks: the A5.1 label audit (plants 1 to 4), the pilots (dev plant 4, `test_looks: 0`), and the A5 shakedown, whose `pheno4d_*`/`tomatowur_*` files are synthetic stand-ins (hash `efa5981c5eeb` against the real `cc21e2817be2`; `ENGINEERING_SHAKEDOWN.json`).

**Total: 10 held-out look events, counting the v3 preflight.** One of them (event 1, A4 v1) scored learned models. The other nine exposed trivial rules, label-derived statistics or raw files. The canonical log listed three of them (events 3, 4 and 8). The others are now appended as a ledger entry. The v4 held-out evaluation (11.9) will be event 11. After it, the only permitted held-out evaluation is the external cohort (11.2).

**Evidence that event 10 was not used for tuning:**
1. *Order.* Every learned-arm setting was committed before the artifact existed. N, budgets, arms and seeds came from the pilot in 5d54b17 (14:01:17); `holdout_eval` came in c00956d (14:04:14); the time budget in c1337fa (14:05:50). The pilot used dev plant 4 and synthetic validation (`test_looks: 0`). The preflight header is 14:06:08 with config `886a6e73a8b9`. The queue started the matrix automatically on exit 0 at 14:07:17 (`out/logs/a57v3_queue.log`). The run header has the same config hash and code id. There is no commit on `a57-v3` after c1337fa.
2. *No new information.* The two fitted rules, their scores and the real-domain density and normalisation summaries in the 14:06 artifact are bit-identical to those saved by events 5 and 6. The planner checked this by JSON equality, printing only the equality flags. The real tomato cache hash `cc21e2817be2` is the same in all three. The rules depend only on the real caches, not on synthetic data or on any learned arm.
3. *No consumer.* No config field, harness path or plan decision reads `trivial_baselines`. The run log prints "(no held-out look)" for every arm. The reviewer reports no evidence of use.

### 11.2 Benchmark reuse, framing and independent confirmation

**Facts.** Pheno4D and TomatoWUR have been examined repeatedly (11.1). The H2 definition (§4.1) cites the v1 TomatoWUR result (+0.061). Test plant T05 was opened for label semantics. The gap reports and preflights summarised all plants. The soil-rule amendment (§9 item 2) cites real-versus-synthetic soil measurements, and the diagnoses read the all-plant aggregates when choosing which fixes to pursue. Independent literature support for each fix does not remove that influence. No test label entered a gradient update.

**Framing [D].** All v4 results on Pheno4D (tomato and maize) and TomatoWUR are reported as **"descriptive results on a previously examined benchmark"**. The phrase appears in Methods, in the caption of every table or figure that shows them, and in the report banner. The words "confirmatory", "independent test" and "held-out validation" are not used for them. The §4.3/11.6 statistics are still computed exactly as registered. Their intervals and p-values are described as conditional on this history.

**Untouched plants.** None. The tomato cache holds plants 1 to 7 × 11 labelled days (77 clouds), and maize holds 1 to 7 × 7 days (49). Plants 1 to 4 are training plants, and plants 5 to 7 were scored in events 1, 2, 5, 6, 9 and 10. All 44 TomatoWUR plants (the complete published set, P02 p. 8) were scored in event 1. Unlabelled Pheno4D scan days cannot score segmentation. Newly sequestered plants from these benchmarks are therefore impossible, and this project collects no real observations.

**Independent confirmation [D]: yes, through an external cohort.** Primary candidate: the HR3D tomato subset, laser scans by Conn et al. (2017) with stem/leaf labels from Li et al. (2022). The corpus records 312 tomato clouds scanned with a Faro Edge ScanArm HD, a triangulation arm scanner like Pheno4D's (maps P12 p. 7, P10 p. 8 to 9, P17 Table 3 p. 12). Availability, licence, plant identifiers and petiole/rachis semantics are [?].
1. A custodian agent with no development role acquires the data and records URL, licence and file SHA-256. It checks the schema from documentation and file headers only (column count and the set of label values). It computes no geometry, class share or density statistic. The data stay at a sequestered path. The preflight leakage check rejects any development config that references it.
2. Preprocessing equals the Pheno4D path (normalisation, voxel 0.012, N and subsets). Any cohort-specific step, such as a missing ground plane, is specified from documentation in a dated plan entry before scoring. The label mapping to stem/leaf is fixed from documentation the same way. If petiole and rachis are labelled leaf there (P12 notes that a compound leaf is one leaf instance), absolute levels are not comparable to Pheno4D. The paired contrasts remain the confirmatory quantity, and the mismatch is stated.
3. Confirmatory contrasts, on the frozen v4 checkpoints with no retraining or tuning: H1-ext, M(b) − R(b) for the three budgets, plant-mIoU, Holm (m = 3, α = 0.05); H2-ext, S0 − R(4 plants). The bootstrap cluster is the plant if the cohort has plant identifiers, otherwise the cloud, and the report says which. There is one evaluation invocation, logged as its own look after event 11.
4. If the cohort cannot be obtained or harmonised from documentation alone before the v4 evaluation, the paper states that no independent confirmation was made. A substitute cohort may be named only in a dated amendment before its data are opened. Maize is a control only and gets no external cohort.

**Development data rule [D], effective now.** All future gap-driven development uses Pheno4D train plants 1 to 4 only, for both crops. This covers diagnoses, generator and scanner fixes, D1 to D5 checks, preflight signatures, density and normalisation summaries, development trivial baselines and pilots. The A5.4 real tables and `cache_real_*` aggregates are recomputed on plants 1 to 4. The existing all-plant aggregates (`gap_summary.json` v1 to v3, `cache_real_v2.json`) may not be consulted for new decisions. D1 to D5 thresholds are unchanged and are evaluated against the plants 1 to 4 reference. All-plant values are reported once, descriptively, in the held-out phase. TomatoWUR-specific checks, such as the D5 pole, use documentation (P02) and synthetic data only. Parameter values still come from literature, sensor specifications or [D] rules (§2, §9). A v4 dataset report that follows this rule is not a held-out look.

### 11.3 Class-share gate (finding 4)

- Groups: synthetic training split, crop × variant × scanner × day, each group separately, never pooled over days or variants. Classes: every class included in training (tomato other/stem/leaf, maize other/plant). Requirement: share ≥ 0.005 of the non-IGNORE points in the group. The preflight JSON stores per-group class counts, denominator, shares, cloud count and the list of violations. Any violation not covered by a pre-registered exception exits 10.
- The synthetic val/test splits and real plants 1 to 4 get the same table as report-only (warn). Held-out domains are not computed.
- **Exceptions.** An exception must be in a dated plan amendment written before the preflight that applies it. It names crop, variant, scanner, day range and class. It is justified by a literature source ([M], map id and page) that the organ is absent or below 0.5 % in a real plant at that stage, or by a documented label-definition rule. It may not cite Pheno4D or TomatoWUR statistics. It states whether the group stays in training (gate skipped for that class) or is excluded. The engineering `waive` key is forbidden in the confirmatory profile: a config with `confirmatory: true` and any `waive` exits 10. The §9 item 3 density rule for real domains stays as a pre-registered amendment.
- **F stem on days 8 to 19 (v3).** Not a justified exception. A tomato seedling has a hypocotyl (stem tissue) from emergence (`docs/science/HYPOCOTYL_SOURCES.md`, v2.3 final length 30 mm). The v3 zero is the model defect diagnosed in `HEIGHT_GAP_DIAGNOSIS.md` §0 (no drawn hypocotyl). v4 must pass without it. **Pre-registered v4 exceptions: none.**
- Ablation caches (A-v1, A-L, A-LD; 11.9) contain the v1 plant model, whose defects (such as the leafless v1 S variant) are the ablated factor. Their class-share tables are reported, and violations do not fail their preflight. Label wiring is still checked: the overfit test, and classes 16/17 present before mapping in the G-L and G-LD caches.
- v3 record: under the written rule, the v3 tomato training cache has 23 failing variant/day/class combinations (review count, not re-verified here) without an authorised waiver. This further qualifies the v3 interim results.

### 11.4 Synthetic validation selection and training mixture (finding 5)

- Selection: **all** eligible synthetic validation clouds (split val, `tri_matched`, early window, after de-duplication). Prep writes them as a manifest `val_selection.json` (sorted sample ids and SHA-256) before the pilot. Pilot, matrix and schedule check load it and refuse a mismatch. The cache-order prefix of 64 is abolished.
- Metric: the "balanced val plant-mIoU" is the plant-mIoU from pooled confusion per variant, averaged with equal weight over F, B and S. The report also gives per-variant and all-pooled values.
- Fallback, fixed now: if the preflight bench measures more than 60 s per validation pass, use a deterministic stratified subset of at least 384 clouds, equal per variant × 4-day dse bin, drawn round-robin over biological seeds, with tie-break seed 0. The subset is written to the same manifest.
- Training mixture: uniform sampling over eligible synthetic training clouds stays as registered. Reweighting would add an unpiloted degree of freedom. The preflight writes the realised mixture (share per variant × dse bin). The report publishes it with each arm's real and synthetic draw counts.

### 11.5 Pilot criterion, budget aggregation, schedule check (finding 6)

- **The pilot is re-run on v4: yes.** The data, the validation selection (11.4) and the criterion all changed. v3 budgets are not reused. This supersedes the budget part of the §10 "Reuse on v4" bullet.
- Design: tomato, dev = Pheno4D plant 4. R trains on plant 1; S0 trains on synthetic data. N ∈ {2048, 4096}, **seeds 0, 1, 2** for both arms (12 curves), 1,600 steps with an evaluation every 100 steps. Curves and selection state persist across resume (finding 10). Every curve must be complete and on the same step grid. A missing or truncated curve invalidates the pilot, which is re-run. It never counts as a pass.
- N criterion (replaces §8): adopt N = 2048 only if |mean of the last five evaluations at 4096 − the same at 2048| ≤ 0.01, unrounded, for every seed and both arms. The metric is dev plant-mIoU on plant 4 for R and S0. S0 must also pass on the balanced val plant-mIoU. Otherwise N = 4096. The analyzer's absolute last-five test is the authoritative output. Signed final-point values are not used.
- Budgets: for each seed, the first evaluation step whose metric is ≥ (curve maximum − 0.005) at the adopted N. **Arm budget = the maximum over the three seeds**, already on the 100-step grid. The same rule applies to both arms. R uses dev plant-mIoU. S0 uses the balanced val plant-mIoU, so no real data enters S0 selection. M and F inherit R; the A arms inherit S0.
- Schedule check: with the budgets frozen, train R(1 plant) and S0 at the adopted N on their real short schedule, seeds 0 to 2. Each seed passes if its final metric is ≥ (its pilot-curve maximum − 0.01). If any seed fails, the budget becomes min(2 × budget, 1600) and the check runs once more. If it fails again, the budget is 1600.
- In the matrix every arm runs exactly its frozen budget. The S0 plateau early stop of §3.5 is removed, and the plateau curve is logged as information only.
- v3 reconciliation: R 1200 used the mean of two seeds rounded up, and S0 400 used the larger of two. These rules were chosen after the curves were seen. They stand only for the interim v3 run, as a recorded deviation. The v3 N decision (keep 4096) was right under the corrected criterion. The saved machine flags were wrong.

### 11.6 Inference (findings 7 and 8)

- **Point estimate** for every contrast A − B: the per-seed paired difference Δ_s, each from that seed's pooled confusion over the evaluation set. The report gives every signed Δ_s, their mean and SD, and the counts of positive, negative and zero Δ_s (no majority-direction count). The seed-pooled-confusion difference is a labelled secondary estimate.
- **Bootstrap:** 2,000 resamples with a recorded RNG seed. Each resample draws one cluster sample, used for both arms and all seeds, recomputes each Δ_s from pooled confusion and averages them. Clusters:
  - Pheno4D test: (a) the registered cloud bootstrap (33 plant-day clouds, 4 subsets summed), interpreted as conditional on these three plants; (b) a two-stage plant bootstrap (plants with replacement, then clouds within each drawn plant), a sensitivity analysis only, because three clusters cannot support a population claim; (c) per-plant paired results for every contrast and seed; (d) leave-one-plant-out, giving three estimates.
  - TomatoWUR: the plant (= cloud), 44.
  - Synthetic test: the biological seed (11 in v3), not the cloud.
- **Holm:** the H1 family is the three M(b) − R(b) contrasts on Pheno4D plant-mIoU. Two-sided bootstrap p = min(1, 2 × min((k≤0 + 1)/(B + 1), (k≥0 + 1)/(B + 1))), from the registered cloud bootstrap, Holm step-down at α = 0.05. The report gives the adjusted p and 98.33 % (Bonferroni) intervals beside the 95 % intervals. H2 and H3 are estimates with 95 % intervals and no correction (§4.3).
- **Descriptive gain statement on Pheno4D:** only if Holm rejects, Δ_s has the same sign in all three seeds, and all three per-plant results and all three leave-one-plant-out estimates share that sign. Otherwise the report says "no consistent gain".
- The report gives per-class IoU mean ± SD per arm and the per-class paired differences. A report missing any expected row is marked PARTIAL and states no hypothesis result (11.9).

### 11.7 Numerics (finding 14)

- Strict determinism in pilot, schedule check, matrix and held-out evaluation: `torch.use_deterministic_algorithms(True)` without `warn_only`, `CUBLAS_WORKSPACE_CONFIG=:4096:8`, cuDNN deterministic with benchmark off, and seeded Python, NumPy and Torch. A missing deterministic kernel fails the run (exit 30). Preflight adds a check: two 50-step runs (one R, one S0 configuration) must give bit-identical losses and weights (exit 12). The measured cost is about +23 % step time (`A5_SHAKEDOWN.md`). Accepted.
- kNN distances and top-k run in FP32 with autocast disabled locally, in training and evaluation. The rest stays bf16 with the loss in fp32 (§3.6). Evaluation uses each arm's own precision settings. Unit test: indices equal a float64 reference on fixed inputs, except at exact ties. AMP and determinism settings are part of every artifact key (finding 9).

### 11.8 Metric conventions (finding 15)

- IoU_c = TP / (TP + FP + FN). It is undefined (stored as NaN, never 0) iff TP + FP + FN = 0. A class absent from ground truth but predicted has IoU 0 and is included. mIoU and plant-mIoU (stem, leaf) average the defined IoUs. Each per-class record stores ground-truth support, predicted count, union and a defined flag. This matters for per-cloud, per-plant, per-stratum and resampled values.
- **Primary estimand (unchanged, now named):** "sampled-point IoU", pooled over 4 fixed voxel-sampled subsets of N points per real cloud (drawn with replacement where occupied voxels < N). Every table says "sampled point observations".
- **Secondary estimand [D, complete option]:** "voxel-once IoU". Every occupied voxel at the 0.012 normalised voxel size is scored exactly once (disjoint batches of N, with the last batch padded by masked duplicates). It is reported for every arm and contrast on synthetic test and in the held-out phase. Its real-domain cache is built inside the held-out phase only. Raw-point IoU is not computed.

### 11.9 H3 on v4, single held-out phase, frozen expected matrix

**H3 is run on v4 [D].** Two ablation datasets are generated by the v4 generator with model version 1 forced (explicit versioned run spec). Seeds, splits, days, scene and labels are the same as v4 (with classes 16/17 emitted):
- G-L: v1 scanner spacing (`profile_spacing_m` 0.010, `line_spacing_m` 0.008, `examples/dataset/v1.json`);
- G-LD: the v4 matched scanner.

Arms: A-v1 = G-L with `petiole_as: leaf` (v1 label semantics); A-L = G-L with `petiole_as: stem`; A-LD = G-LD with `petiole_as: stem`; S0 = v4. The chain isolates labels (A-v1 → A-L), density (A-L → A-LD) and plant model (A-LD → S0), with the scene held at v4. A-v1 therefore differs from the historic v1 dataset in scene and seeds, by design. Each ablation cache gets its own split and leakage audit (finding 12) and the 11.3 report.

**Single held-out phase.** Pilot, matrix and schedule check cannot load held-out arrays: the held-out loader raises unless phase = `heldout_eval`. During development, preflight trivial baselines are fitted on plants 1 to 3 and scored on dev plant 4 and synthetic test. Real-domain summaries use plants 1 to 4. A regression test runs the actual queue sequence with the held-out loader patched to raise. After both crops' matrices are complete and pass the expected-matrix validation, one `heldout_eval` invocation loads the frozen checkpoints by expected-matrix key. It scores all arms and the T0 rules on Pheno4D test plants and TomatoWUR, and appends one look-log entry (event 11). Nobody reads partial held-out output. A crash may be resumed only on the same checkpoints, and the restart is logged. The external cohort follows as its own invocation (11.2).

**Frozen expected matrix (v4).** Seeds {0, 1, 2}. B_R and B_S come from the v4 pilot (11.5). Real budgets b ∈ {1 cloud, 1 plant, 4 plants}.

| Crop | Arm | Rows | Steps | Evaluated on |
|---|---|---|---|---|
| tomato | T0 `height`, `height_radius` (fit on plants 1 to 4) | 2, no seed | 0 | Pheno4D test, TomatoWUR, external (held-out phase) |
| tomato | R(b) | 9 | B_R | synthetic test, Pheno4D test, TomatoWUR, external |
| tomato | M(b), 50/50 batches, weights 1.0/0.5 | 9 | B_R | same |
| tomato | F(1 plant), parent S0 of the same seed | 3 | B_R | same |
| tomato | S0 | 3 | B_S | same |
| tomato | A-v1, A-L, A-LD | 9 | B_S | synthetic test (own and v4), Pheno4D test, TomatoWUR |
| maize | T0 (2 rules), S0, R(1 plant) | 2 + 3 + 3 | B_S, B_R | synthetic test, Pheno4D maize test |

Trained arm-runs: 33 tomato + 6 maize = 39. Frozen contrasts:
- H1: M(b) − R(b), b = 3 budgets, Pheno4D plant-mIoU (Holm).
- H2: S0 − R(4 plants) and M(4 plants) − R(4 plants), TomatoWUR plant-mIoU.
- Protocol: F(1 plant) − R(1 plant).
- H3: A-L − A-v1, A-LD − A-L, S0 − A-LD, Pheno4D plant-mIoU (TomatoWUR secondary).
- External cohort: H1-ext and H2-ext (11.2).
- Every arm against T0 as the floor. Secondary metrics: 3-class mIoU and per-class IoU.

A final report validates every row against the run hash, dataset hash, code id and evaluation-set hash. Missing or mismatched rows mark it PARTIAL with no hypothesis statements.

### 11.10 Other findings: blockers for the v4 held-out phase

These must be fixed and tested on `a5-harness-fix` before event 11.
- Finding 2: run, crop, dataset, evaluation-set and per-row identity validated before any skip. Mismatches are rejected, and output directories are separated by run hash.
- Finding 9: artifacts keyed on the files actually opened, the training code digest, AMP and determinism settings. Gap statistics are bound to input and metric-code digests. The hash memo is no longer keyed on path, size and mtime alone.
- Finding 10: plateau/selection state, pilot curves, the actual stop step and the stop reason persist in checkpoints. A regression test compares interrupted and uninterrupted selection outcomes.
- Finding 11: real draws for paired arms are precomputed independently of augmentation, so R and M see the same real-cloud sequence. The report discloses real and synthetic exposure and the dev labels used. The seed rotation of label selections stays as registered and is described: seed dispersion mixes initialisation, plant identity and stage.
- Finding 12: the canonical real split from `labels.py` is enforced, every arm's actual cache is audited, and source series/mesh identities are compared across all three synthetic splits before point sampling.
- Finding 13: stand-in status propagates into every result row and forces the report label. A partially assessed gate (D5 with `not_assessed` pole) gets a distinct status, not `pass`.

### 11.11 Status of v3

The v3 matrix now running continues as an interim engineering run on synthetic test. It is not evidence for H1, H2 or H3, and it has no learned-arm held-out scores. It is further qualified by the 11.3 gate violations, an F-only S0 validation prefix, post hoc budget aggregation, warn-only determinism and bf16 kNN. Its numbers may be cited only as engineering history.

## 12. v4 final pre-registration (2026-12-04) [D]

Written before dataset v4 exists, before any v4 cache, preflight, pilot or matrix, and before event 11. Planner: Opus, documents only. No held-out or sealed file was opened. The only data read were code, docs, the two Codex reviews (`C:\cropsim_work\codex_review\review.md`, `C:\cropsim_work\codex_review_dataset\review.md`), the harness worktree `a5-harness-fix` (72da56b), the dataset worktree `dataset-fix2` (62cc0bf) and `EXTERNAL_COHORT_SEAL.md` with the P22 cross-check (8206c37). Every choice below takes the more complete option under the standing rule. Where §12 conflicts with §3, §4, §8, §10, §11 or with `EXTERNAL_COHORT_SEAL.md` §5, **§12 wins**. The seal record's identity, licence, label map, pre-open checks and axis rules stay as they are. Driver spec: `docs/dataset/EXTERNAL_EVAL_DRIVER_SPEC.md`.

Event numbering: **event 11** is the descriptive Pheno4D/TomatoWUR held-out evaluation. **Event 12** is the HR3D external evaluation (the seal's "event after 11").

### 12.1 Mixed-return and class-disagreement points

Facts (dataset-fix2). PLY `flags` (uint8): bit0 = range-mixed return. The sub-ray ranges differed by more than the gap, so the point lies at their mean range. Bit1 = class disagreement: at least one footprint sub-ray hit a different **raw organ class** from the labelled centre ray. Bit1 is computed on raw classes, so it fires on stem–petiole (1/16), petiole–rachis (16/17), leaf–cotyledon (2/11) and soil–rim (0/19) contacts, all of which map to one target class. Ignoring every bit1 point would remove valid stem supervision at exactly the junctions D1 was built to fix. `prep.py` on a5-harness-fix offers `keep | ignore_mixed | ignore_disagree | ignore_any`, applied to raw flags.

**Decision, synthetic training [D]:**
1. **Inputs keep every point.** Flagged points are never removed from the network input, because real clouds contain mixed pixels too, and removing them would create a new distribution shift.
2. **Loss: a target-aware ignore.** A point is IGNORE in the loss iff bit1 is set **and** `lut[alt_class] ≠ lut[organ_class]` under the arm's target LUT and petiole policy. Bit0-only points (same target class at two depths) keep their label at weight 1. Down-weighting is rejected because no source gives a weight, and any weight would be an unpiloted degree of freedom.
3. **v4 generation prerequisite (dataset-fix2):** add a PLY property `ushort alt_class`. It holds the most frequent sub-ray raw class that differs from the centre class, or 65535 if there is none, with ties broken to the lowest class id. Round-trip it in LAZ and the validator. Extend prep with policy `ignore_disagree_target` (the rule above), record it in the cache and the cache hash, and add a unit test with stem/petiole and leaf/soil fixtures. **Fallback, fixed now:** if v4 is generated without `alt_class`, the main policy is `keep`, and the sensitivity arm (item 4) uses raw `ignore_disagree`. The report states which branch was used.
4. **Sensitivity arm S0-keep** (3 inits, budget B_S): S0 on a cache built with `keep`. The contrast S0 − S0-keep is reported descriptively on all evaluation sets. M arms use the main policy for their synthetic half.
5. The preflight reports the flagged share (bit0, bit1, target-aware ignore) per crop × variant × dse × target class. This is report-only. The 11.3 class gate is computed after the policy, on non-IGNORE points.

**Decision, evaluation [D]:**
- **Real data (Pheno4D, TomatoWUR, HR3D):** every labelled point is scored as annotated. Real clouds carry no flags, and the annotator label is the ground truth. TomatoWUR 255 stays IGNORE as before. Nothing is excluded for ambiguity.
- **Synthetic val/test:** the headline uses the training target definition, with target-aware-disagreement points ignored. The secondary score covers all points with their centre-ray labels, so both are reported. S0 budget selection (11.5) uses the headline definition.

### 12.2 Repeated plant states across splits

Facts: splits are by biological seed, but deterministic early seedlings give identical plant states across seeds. Every retained cloud carries `aliases` with `state_hash_128` and `visible_mesh_hash_256` (dataset-fix2), and the manifest lists `shared_states` by both hashes. The harness separates a repeated-state stratum by state hash only (`preflight.repeated_state_mask`).

**Decision [D]:**
- **Repeated-state cloud.** A val or test cloud is repeated-state if **any** of its aliases has a `state_hash_128` **or** a `visible_mesh_hash_256` that occurs in **any** alias of **any** training-split sample. This covers all days, all scanners and the whole cache, not only the early `tri_matched` mask. A test cloud is also repeated-state if a hash it carries occurs in the validation split, because validation drives selection.
- **Novel-plant sets.** Novel validation = val clouds with neither hash in train. Novel test = test clouds with neither hash in train or val. Repeated-state clouds are never deleted. They form the repeated-state stratum and are reported beside the novel set (count, metric and per variant × dse coverage).
- **Headline:** the **novel-plant** stratum, for synthetic test and for all synthetic validation used in selection (S0 budget, schedule check, pilot S0 curves). Its bootstrap cluster is the biological seed (11.6). Synthetic test is not a hypothesis endpoint. It is reported as an engineering diagnostic.
- **Thin cells.** If a variant has fewer than 30 novel validation clouds in the early window, it is excluded from the balanced val plant-mIoU (11.4) and listed. If fewer than two variants remain, the balanced metric uses all validation clouds, and the deviation is reported. Variant × dse cells with no novel cloud are reported as "no novel plant exists (identical seedlings)". They are not failures.
- Training data are not pruned. Repeated states in training are legitimate examples, and the mixture weights (12.3) already handle aliases. Each ablation cache (G-L, G-LD) gets its own strata from its own hashes.
- **Real data:** the split is by plant (canonical `labels.py`) and every HR3D plant is novel by construction, so the real headline is unaffected.

### 12.3 Training mixture over variant × scenario × stage

Facts: storage dedup keeps the first byte-identical cloud in config order, and the cells it absorbed become `aliases` of the retained sample. Under uniform sampling over stored clouds (the §11.4 rule), config order would set the mixture. In v3, early-window B was almost entirely absorbed into F, leaving 420 B rows and none at dse 1 to 15.

**Decision [D], amends §11.4 "uniform over eligible clouds":** use **hierarchical equal weights over the expected grid**, with aliases restoring the cells they serve.
- **Grid:** variant {F, B, S} × the scenarios of that variant (F, B: baseline, warm, cool; S: also lowlight) × dse {0..20} tomato, {0..12} maize × training seeds. Scanner `tri_matched` only (D9).
- **Mass:** each variant gets 1/3. Within a variant, each scenario gets an equal share. Within a scenario, each dse day gets an equal share. Within a cell, each training seed's observation gets an equal share. A stored cloud's sampling probability is the **sum of the masses of all its aliases** (alias cells come from the alias's own variant, scenario and dse). The K = 4 subsets of a cloud split its mass equally.
- **Empty cells** (skipped or failed days in the inventory) pass their mass to the other days of the same variant × scenario. These cells are listed.
- **Reasons:** equal mass per variant is an equal prior over the three plant-model hypotheses. Equal mass per scenario and per day keeps any real-data statistic out of the weights; the Pheno4D day distribution may not be used. With aliases summed, the result does not depend on config order or on dedup. This is not reweighting on outcomes: the weights are fixed now, before any v4 data.
- **Implementation:** a `syn_weights` vector stored in the cache sidecar with its SHA-256, part of the run hash. `_draw` and `MixedSampler` draw synthetic rows with these probabilities from the seeded synthetic RNG. Real draws are unchanged (`RealDrawPlan`). The same rule applies to the pilot, schedule check, S0, S0-keep, M, F (via S0) and to the A arms over their own caches.
- **Reported:** the realised draw counts per cell, the Kish effective sample size, the class shares under the weights, and the per-variant share of synthetic draws. The 50/50 real/synthetic batch split and the 1.0/0.5 loss weights of M stay unchanged.

### 12.4 Open items from the training review

**Finding 11: initialisation crossed with fixed label selections [D: full crossing].** In v3 the seed rotated the initialisation, the labelled plant and the stage together, so seed dispersion mixed three sources.
- Label selection ℓ ∈ {0, 1, 2} is the current `select_real_train` rotation, frozen. For c1 it gives plants 1, 2, 3 at relative day indices 0, 3, 6. For p1 it gives plants 1, 2, 3. For p4 there is a single selection (plants 1 to 4).
- Init seed i ∈ {0, 1, 2} drives the weights, augmentation, the synthetic stream and the `RealDrawPlan` seed.
- R(c1), R(p1), M(c1) and M(p1) run all 9 (ℓ, i) cells. R(p4) and M(p4) run 3 cells (i only). F(p1) runs the diagonal ℓ = i, 3 cells, with parent S0 of init i. Paired arms share ℓ, i and the draw plan.
- **Estimate per budget:** Δ̄_b = mean over cells of Δ_c, where Δ_c = metric(M_c) − metric(R_c), each computed from its own pooled confusion. The report gives every Δ_c as a 3 × 3 table, the row means (per selection), the column means (per init), the SD and the sign counts, plus a descriptive two-way decomposition (selection vs init share of variance).
- The gain conditions in 11.6 and 12.5 replace "Δ_s same sign in all three seeds" with **"all three selection means and all three init means have the same sign"**. For p4 this becomes "all three inits".
- **Cost bound:** see 12.6 ETA rule.

**Finding 15: headline estimand [D: voxel-once].** This amends §11.8 and seal §5. The headline for every real evaluation (Pheno4D, TomatoWUR, HR3D) is **voxel-once plant-mIoU**: every occupied voxel at 0.012 normalised units is scored exactly once.
- **Algorithm:** the same representative point per voxel as `voxel_sample`. Then a random permutation of the voxels. With nv < N voxels: one batch of all voxels, padded with masked duplicates, which is the training input distribution. With nv ≥ N: m = ⌈nv/N⌉ disjoint batches of near-equal size, each padded to N with **distinct** masked voxels from the rest of the cloud. Every batch is then a random N-subset of distinct voxels, like training, and every voxel is scored once.
- **RNG:** `default_rng([10000 + index, 2])` for HR3D. For Pheno4D and TomatoWUR, the same form with their cache indices.
- **Secondary:** sampled-point IoU (K = 4 fixed subsets), kept for continuity with v1 to v3.
- **Reason:** sampled-point IoU over-counts padded voxels in sparse clouds and scores only 4N of up to about 37k voxels in dense ones. Voxel-once is the full-cloud quantity at the network's own resolution. It was already a required secondary in §11.8, so the switch adds no new computation.
- **Unchanged:** the pilot dev metric (plant 4) and synthetic selection stay sampled-point (selection rules, not claims), and raw-point IoU is not computed.
- Points removed by the `normalise` crop are not scored. Their count per class per cloud is reported. Voxel labels come from the representative point, and the share of voxels whose points carry mixed labels is reported for real data.

### 12.5 HR3D external evaluation (event 12), complete protocol

Identity, licence, label map (sem 0 → stem, 1 → leaf, anything else aborts), seal hashes and pre-open checks: `EXTERNAL_COHORT_SEAL.md` §1 to §5, unchanged. Mechanics: driver spec.

**Checkpoints.** After both matrices pass validation, `freeze_checkpoints` writes `v4_frozen_checkpoints.json`. It lists every expected-matrix row key (12.6), the checkpoint path and SHA-256, step = frozen budget, `stop_reason` = budget, AMP, determinism, N, code id, run hash, dataset and cache hashes, plus the fitted T0 parameters (plants 1 to 4). Its SHA-256 is committed on main before event 11. Events 11 and 12 both load only this manifest. Any hash mismatch refuses the run before the seal opens.
- **Evaluated on HR3D:** all tomato rows. These are T0 `height` and `height_radius` (Pheno4D-fitted, applied unchanged); R and M at all budgets and cells; F(p1); S0; S0-keep; and A-v1, A-L, A-LD. The A arms are descriptive only, which extends seal §5.
- The Pheno4D-trained R and M arms are scored on HR3D like the rest. Maize: none. No retraining, fine-tuning, calibration, threshold or test-time adaptation.

**Preprocessing (frozen).**
- Read `x y z sem ins`. Ignore `ins`.
- Up axis **+y primary**: (x, y, z) → (z, x, y). **Native +z is a sensitivity analysis only** and is reported in its own table.
- Lengths in mm with no rescale. `normalise(has_soil=False)`, voxel 0.012, the adopted v4 N, sampled-point K = 4 with `default_rng(10000 + index)`, voxel-once per 12.4.
- No cloud is excluded. Each arm's own precision settings, strict determinism, FP32 kNN.

**Metrics.**
- **Headline:** voxel-once plant-mIoU (stem, leaf), pooled confusion over all 312 clouds per run.
- **Secondary:** sampled-point plant-mIoU; 3-class mIoU ("other" has no ground truth; a predicted "other" counts as an error; 11.8 conventions); per-class IoU with support and predicted counts; the share of points predicted "other".
- **Strata:**
  - per plant (17 values per arm);
  - per condition (5);
  - per scan-day stratum D00–D10, D11–D20, D21–D34. D00 is 11 days after planting. Emergence dates are [?], so no dse mapping is claimed, and D21–D34 lies beyond the synthetic training window.
  - per condition × day stratum, as a descriptive table.
- **Not computed:** instance metrics. P12 (whole compound leaf) and P22 (single leaflet) disagree on HR3D instances. The model is semantic, and `ins` is ignored.

**Known label difference, disclosed.** P22 labels tiny apical leaflets and buds as **stem**. CropSim labels every emitted leaflet blade as leaf (class 2) from initiation, and flowers and inflorescences (4, 14) are IGNORE in training. Arms trained with synthetic labels (S0, M, F, A) are therefore expected to call HR3D apices "leaf" more often. That lowers their stem IoU relative to arms trained only on Pheno4D labels, whose apex convention is [?]. The bias works **against** the H1-ext and H2-ext gain directions, so it makes a positive finding conservative and a negative one ambiguous. No remapping, apex exclusion or geometric correction is applied, and the report states the difference beside every HR3D table.

**Inference.**
- **Bootstrap:** plant clusters (17), 2,000 resamples, RNG seed 20261204. One shared draw per resample for all arms, cells and strata. Each resample recomputes every run's pooled confusion, then Δ_c, then the cell means. Two-sided p per the §11.6 formula. 95 % intervals everywhere, and 98.33 % intervals for the H1 family.
- **Leave-out estimates:** leave-one-condition-out (5) and leave-one-plant-out (17).
- **Per plant:** paired differences for every contrast.

**Contrasts.**
- **H1-ext (confirmatory family, Holm m = 3, α = 0.05):** M(b) − R(b), b ∈ {c1, p1, p4}, cell-paired (12.4).
- **H2-ext (confirmatory, single test, α = 0.05, no correction):** S0 − R(p4), paired by init.
- **Descriptive:**
  - M(p4) − R(p4) as the H2 companion (it is also in the H1 family);
  - S0 − R(c1) and S0 − R(p1);
  - F(p1) − R(p1) on the diagonal;
  - the H3 chain A-L − A-v1, A-LD − A-L, S0 − A-LD;
  - S0 − S0-keep;
  - every arm against T0;
  - the Pheno4D-minus-HR3D level per arm (the transfer drop; absolute levels are comparable at L?).

**Success criteria [D].**

| Claim | Supported on HR3D iff | Wording otherwise |
|---|---|---|
| H1-ext at budget b | Holm-adjusted p < 0.05; Δ̄_b > 0; all 3 selection means and all 3 init means > 0 (p4: all 3 inits); all 5 leave-one-condition-out estimates > 0 | if Holm does not reject, or any sign condition fails: "no consistent gain at b". If Holm rejects with Δ̄_b < 0 and every sign condition is negative: "mixing reduced transfer at b". If the 95 % CI lies inside ±0.02: "no difference larger than 0.02 plant-mIoU at b" |
| H2-ext | 95 % CI of S0 − R(p4) excludes 0 on the positive side; all 3 init Δ > 0; all 5 leave-one-condition-out estimates > 0 | "no consistent out-of-distribution gain of synthetic-only training over Pheno4D-only training" (or the reverse statement under the mirrored conditions) |
| Paper-level "independent confirmation of H1" | H1-ext supported at ≥ 1 budget, **and** the event-11 descriptive Pheno4D gain statement (11.6, with 12.4 sign rule) holds at the same b | "the descriptive Pheno4D gain was not confirmed on the independent cohort" |

The smallest effect of interest, 0.02 plant-mIoU [D], is used only for the equivalence wording. A supported claim with Δ̄ < 0.02 is described as "small". Sensitivity results (+z axis, sampled-point, per stratum) are reported, cannot rescue a failed criterion, and are not required for a supported one. A disagreement between the +y and +z results is stated.

**One look.**
- **Single invocation.** Event 12 runs **in the same queued job directly after event 11 completes**, so no human decision falls between them. Nothing from event 11 can change any event-12 input, because the checkpoint manifest is frozen before event 11.
- **No metric before completion.** Logs carry progress only, with no metric values. Statistics are written once, atomically, after every run is scored. Nobody reads the staging directory.
- **After event 12,** HR3D has the same status as Pheno4D: a previously examined benchmark. No later dataset or model version may be called independently confirmed on it.

**Crash midway.**
1. Failure before the seal opens (preconditions, checkpoint hashes, GPU busy): not a look. Fix and re-invoke.
2. Seal or schema failure (SHA mismatch, sem ∉ {0, 1}, `NonHarmonisable`): abort. The paper states that no independent confirmation was made. No substitute cohort without a dated amendment written before its data are opened (§11.2 item 4).
3. Infrastructure failure after opening (OOM, driver, power, stall): resume with `restart_reason` on the same checkpoint manifest, logged and not counted as a new look. Per-checkpoint confusion files already in staging are reused only if their identity record (checkpoint SHA, code id, preprocessing digest) matches. Evaluation batch size may be lowered and is recorded. At most **2 restarts within 7 days**. After that the evaluation is declared failed, staging is archived unread, and the paper states no independent confirmation.
4. Code defect found after opening and before completion: a fix is allowed only if it does not touch preprocessing, the forward pass or the metric definitions. A reviewer agent with no development role must certify that, a unit test on synthetic fixtures must show the defect, and the fix is committed before the restart. All staging is then recomputed. Any fix that touches estimands ends the evaluation as item 3's failure.
5. Defect found **after** completion: statistics-only errors are corrected from the saved per-cloud confusion matrices without reopening, with both versions reported. A defect in preprocessing or the forward pass needs a logged `override` reopen. It counts as a second look, both results are reported, and the second is labelled "re-run after correction".

### 12.6 Frozen expected v4 matrix and run order

Inherited unchanged: 11.3 (class gate, no exceptions), 11.5 (pilot design, N criterion, budget and schedule check, seeds 0 to 2), 11.6 (inference, with 12.4's sign rule), 11.7 (strict determinism, FP32 kNN), 11.9 (H3 generation of G-L/G-LD, single held-out phase) and 11.10 (blockers). Petiole policy `stem` for all arms except A-v1 (`leaf`). Flag policy per 12.1. Mixture per 12.3. Real seeds and selections per 12.4. Row key format: `<crop>/<arm>/<budget>/l<ℓ>/i<i>`, with `-` where a dimension does not apply.

| Crop | Arm | Cache | Cells | Rows | Steps |
|---|---|---|---|---|---|
| tomato | T0 `height`, `height_radius` (fit plants 1 to 4) | real | none | 2 | 0 |
| tomato | R(c1), R(p1) | real | ℓ × i, 3 × 3 each | 18 | B_R |
| tomato | R(p4) | real | i | 3 | B_R |
| tomato | M(c1), M(p1) | real + v4 main | ℓ × i | 18 | B_R |
| tomato | M(p4) | real + v4 main | i | 3 | B_R |
| tomato | F(p1), parent S0 of init i | real + S0 | ℓ = i | 3 | B_R |
| tomato | S0 | v4 main (`ignore_disagree_target`) | i | 3 | B_S |
| tomato | S0-keep | v4 `keep` | i | 3 | B_S |
| tomato | A-v1 / A-L / A-LD | G-L leaf / G-L stem / G-LD stem | i | 9 | B_S |
| maize | T0 (2 rules) | real | none | 2 | 0 |
| maize | S0 | v4 main | i | 3 | B_S |
| maize | R(p1) | real | ℓ = i | 3 | B_R |

Trained arm-runs: **60 tomato (R 21, M 21, F 3, S0 3, S0-keep 3, A 9) + 6 maize = 66**, plus 4 T0 rows, **70 rows** in all. Evaluation sets per row: synthetic test (novel and repeated strata; the A arms on their own and v4 caches), then event 11 (Pheno4D test plants 5 to 7; TomatoWUR for tomato), then event 12 (HR3D, tomato only). Frozen contrasts: 12.5 and §11.9, with H2 on TomatoWUR = S0 − R(p4) and M(p4) − R(p4), plus S0 − S0-keep.

**Run order.**
1. **Prerequisites (code, no data):**
   - merge a5-harness-fix and dataset-fix2;
   - `alt_class` and the target-aware flag policy (12.1);
   - 12.2 strata using both hashes over aliases;
   - 12.3 weights;
   - the 12.4 crossing and cell statistics;
   - voxel-once evaluation;
   - `freeze_checkpoints`;
   - the event-11 `heldout_eval` driver;
   - the event-12 external driver (spec file);
   - the gap-tool `guard_path` wiring.

   All CPU tests pass, plus the queue regression test with held-out and sealed loaders patched to raise.
2. **Dataset v4** with the release-grade validator; ablation datasets G-L and G-LD; the v4 gap report on plants 1 to 4 (not a look).
3. **Caches:** v4 main, v4 `keep`, G-L (stem and leaf), G-LD, and real plants. Frozen validation selection.
4. Preflight per crop.
5. **Pilot** (11.5) and **schedule check**. Commit `config_a5_v4.json` with N, B_R, B_S, and `expected_matrix_v4.json` listing all 70 rows. ETA gate.
6. **Matrix:** tomato, then maize, one GPU job at a time.
7. **Validation:** matrix validation and synthetic-test report, then `freeze_checkpoints` with the manifest SHA committed.
8. **Event 11**, then **event 12** in the same queued job.
9. Final report: the expected-matrix check, then the wording rules of 11.2 and 12.5.

**Stopping rules.**
- **S1.** Validator failure or an 11.3 class-gate violation (exit 10) stops the sequence. The fix comes from literature or a documented rule, then regeneration. Thresholds are never relaxed. A D1 to D5 failure does not stop; it is reported with its cause.
- **S2.** Preflight non-zero stops the sequence until the cause is fixed. A sealed or held-out reference is exit 14 and is investigated as a possible look.
- **S3.** An invalid pilot (missing, truncated or misaligned curve) is re-run once. A second invalid pilot stops the sequence for code diagnosis.
- **S4. ETA gate:** tomato `time_budget_min` 900 and maize 120. If tomato exceeds it, the p1 crossing is reduced to the diagonal (R(p1), M(p1): 3 rows each; c1 stays crossed). That rule is fixed now and recorded in the expected matrix. If it still exceeds the budget, stop and write a dated amendment. The budget is not an outcome, so no look is involved.
- **S5.** Exit 20 (divergence) is deterministic. The row is recorded as `diverged`, with no hyperparameter change and no rerun. Contrasts using the row are "not estimable", and the family is reported PARTIAL. Exits 21 and 30 and infrastructure faults resume from checkpoint. A code fix changes the code digest, and so the run hash. The whole matrix then reruns under the new hash, and the old results are archived and not mixed in.
- **S6.** No matrix step or arm is stopped, added or changed because of a synthetic-test or log value. There is no futility or success stopping.
- **S7.** Event 11 starts only when every row is present (or `diverged` under S5) and the checkpoint manifest is committed. A crash in event 11 follows the §11.9 restart rule. An unrecoverable event 11 does not cancel event 12.
- **S8.** Event 12 follows 12.5. After it, Track A has **no further held-out or external evaluation of v4**. Later work on Pheno4D, TomatoWUR or HR3D is development on previously examined data and is labelled so.

**Compute estimate (from v3 timings, not a commitment):** 0.53 s/step at N = 4096 under strict determinism (0.43 × 1.23). With B_R ≈ 1,200 and B_S ≈ 400, tomato is about 9 h of training (45 runs at B_R, 15 at B_S) plus about 1 h of evaluation, and maize about 0.5 h. Events 11 and 12 take under 1 h together. The pilot is about 1.5 h, with 12 curves.
