# A5.7 pilot on the v1 caches (tomato)

Spec: docs/TRACK_A_IMPROVEMENT_PLAN.md 3.7 and 4. Harness: tools/ml/{sim2real,trainer,preflight,run_a5_queue}.py with the v1 waivers,
plus tools/ml/pilot.py (pilot driver) and pilot_analyze.py (summary). Caches copied to C:\cropsim_work\ml-cache-v1 (same content).
GPU: RTX A2000, one job at a time, bf16, DGCNN k=16, batch 16.

Held-out rule: dev = Pheno4D plant 4 (all days, K subsets); training = plants 1 to 3 (arm R trains on plant 1 / plant 2 by seed).
Test plants 5 to 7 are dropped from memory right after load in pilot.py, TomatoWUR is never opened (`test_looks: 0`,
`tomatowur_opened: false` in pilot_results.json). holdout_looks.jsonl is unchanged. Caveat: the mandatory smoke test (harness code,
30-step models, seed 0) evaluates 8 Pheno4D test clouds and 8 TomatoWUR clouds as a code-path check; nothing from it was used.

Steps: preflight exit 0 (69 s; class_histograms waived, density/duplicate/signature warnings as expected for v1; overfit-one-batch real
mIoU 0.998, synthetic 0.997) -> smoke exit 0 (128 s, kill/resume reproduced) -> pilot (53 min, 12,200 steps, mean GPU utilisation 95.5 %,
peak 7.4 GiB used incl. desktop, 3.4 GiB torch).

Files: pilot_results.json (all curves), pilot_summary.json, recommended_config_a5.json, preflight_tomato.json, smoke_summary.json, logs/.

## (a) 2048 vs 4096 points (dev validation mIoU, 3-class, threshold 0.01)

| Arm | Seed | final 4096 - 2048 | curve max diff | mean of last 5 evals |
|---|---|---|---|---|
| R (1 plant) | 0 | +0.004 | +0.004 | +0.004 |
| R (1 plant) | 1 | +0.018 | +0.005 | +0.012 |
| S0 (synthetic) | 0 | -0.047 (2048 better) | -0.007 | -0.051 |

Real-only: mean final-point difference +0.011 (just over 0.01), mean over the last five evals +0.008, curve maxima +0.004 to +0.005,
mean over the whole curve about 0. The seed-1 final point of N=2048 happened to sit in a dip (last three plant-mIoU 0.825/0.839/0.823),
so the end-point statistic is noisy at one dev plant. Synthetic-only: 2048 is not worse. **Verdict: 2048 passes on the noise-robust
statistics (last-5 mean, curve max) and is marginally over on the strict final-point mean (0.011).** The statistic was chosen after seeing the
curves, so this is a judgement call, not a pre-registered pass. Cost: 0.150 s/step at 2048 against 0.416 s/step at 4096 (2.8x). Recommended
`n_points` 2048. If strict final-point parity is required, keep 4096 (full matrix about 3 h instead of about 1 h 20 min).

## (b) Step budgets (rule: first step within 0.005 of the curve maximum, dev plant-mIoU)

| Arm | 1600-step curve, N2048 / N4096 | full-schedule short runs (N2048, seed 0, dev plant-mIoU) | frozen budget |
|---|---|---|---|
| R (1 plant) | 1300, 1000 (seed 0); 1000, 1000 (seed 1) | 200: 0.798, 400: 0.819, 800: 0.831, 1600: 0.842 | **1000** (provisional 400 loses about 0.02) |
| S0 synthetic | 400 / 200 | 400: 0.576, 800: 0.441, 1600: 0.434 | **400** (provisional 800) |

S0 on real dev data peaks early and then degrades (plant-mIoU 0.58 at step 400, 0.43 at 1600) while synthetic validation mIoU keeps rising to
0.927: the network specialises on the v1 synthetic distribution. The plan's synthetic-val plateau stop would therefore pick about 900 steps, which is
the wrong place for transfer. S0 is the F initialisation and the H2 arm, so a stopping point chosen on real dev plant 4 should be stated in the paper
(it uses one labelled real plant for early stopping). M, F and A budgets and the c1/p4 budgets were not piloted; M and F follow R, A follows S0.

## Caveats
- v1 data have known defects (petiole label mismatch, sparse and duplicate clouds). The S0 behaviour in particular should change with v2. Re-run
  this pilot on the v2 caches (plan: once per dataset version, now about 50 min with these plans; `--plan quick` is reserved, not implemented).
- Dev is a single plant (11 days x 4 subsets); two seeds for R only; seed noise on the dev plant-mIoU is about 0.01 to 0.02.

## Projected v2 matrix time (N=2048, 0.15 s/step, evals about 6 s)
Per seed: R x3 3000 + M x3 3000 + F 1000 + S0 400 + A x3 1200 = 8600 steps; 3 seeds 25,800 steps = 65 min, evals about 3 min, maize control
(S0, R_p1; 3 seeds) about 10 min, preflight 1 min: **about 1 h 20 min** (about 3 h at N=4096). The plan's provisional 1 h 10 min grows by about 10 min
because R and M budgets rise from 400 to 1000. Mixed-batch step cost was not measured separately.
