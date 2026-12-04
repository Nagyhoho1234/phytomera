# A5 pipeline engineering shakedown (2026-12-04)

**Engineering shakedown, v1-model data, not a result.** Data: `C:\cropsim_work\ml-cache-v2` synthetic caches (built with v1 plant
models by mistake, see `DATASET_V2_GAP_DIAGNOSIS.md`). Pheno4D and TomatoWUR were not opened: `tools/ml/shakedown_data.py` builds
stand-ins from synthetic *val* clouds (one stand-in plant = one synthetic seed and variant). All metrics in the outputs are
synthetic-on-synthetic and meaningless scientifically. Outputs: `C:\cropsim_work\a5_shakedown\`, logs `out/logs/a5shake_*`.
Preflight: `class_histograms` waived via the existing `waive` config key (recorded as waived in the preflight JSON); criteria unchanged.

## Measured (RTX A2000 12 GB, bf16 AMP, batch 16, N 4096, k 16, one GPU job at a time)

| item | value |
|---|---|
| train step, non-deterministic | 0.386 s (41 clouds/s), peak torch memory 3.4 GiB (4.6 GiB fp32) |
| train step, `deterministic: true` | 0.475 s median (+23 %) |
| sampler (numpy draw + augment) | 10 ms per batch, 2.5 % of a step: the loop is GPU bound, loader workers/pinning would gain nothing |
| GPU utilisation during the full run | mean 91 % (sampled every 2 s, dips = model/data load, eval, preflight); 99-100 % inside steps |
| eval bs 16 | 19 ms/cloud, 4.6 GiB; bs 64 is slower (75 ms/cloud) and peaks at 10 GiB, keep 16 |
| full-budget seed 0, tomato (12 arm-runs, 6000 steps) | about 52 min incl. evals (one deliberate kill + resume inside) |
| full-budget seed 0, maize (3 arm-runs, 1200 steps) | about 10 min |
| projected full A5.7 matrix, 3 seeds, deterministic | tomato about 2.6 h + maize about 0.5 h = about 3.1 h |
| projected, non-deterministic | about 2.5 h |

## Bugs found and fixed
1. Training was not reproducible: two identical seeded runs diverged from step about 50 (final plant-mIoU differs about 1e-3).
   Cause: `nll_loss2d` (3-D logits) has no deterministic CUDA kernel. `weighted_loss` now uses flattened logits (same value, tested),
   and config key `deterministic: true` (`trainer.set_determinism`) makes runs bitwise identical (verified: weight diff 0.0).
2. `make_report.py` silently wrote an empty report for A5 results (only A4 experiment names were known), and `python -I` could not
   import `trainer`. Added an A5 table with paired cluster-bootstrap differences, a banner option and a hard failure on empty input.
3. Logs were hard-named `a50_*`: config key `log_prefix` (shakedown uses `a5shake`).
4. Synthetic-test evaluation of every arm used all 2992 clouds (about 60 s per arm-run, about 37 min of the full matrix): optional
   `synthetic_test_max_clouds` (default off, deterministic subset).
5. Queue runner returned exit 4294967295 for a killed child: now mapped to 30.

## Verified working
Preflight (CPU checks, overfit-one-batch, throughput gate), smoke with kill and mid-arm resume (256 s, over its 180 s budget
because of data loading), queue runner end to end for both crops, step-level resume after a deliberate kill of the own process,
arm-level skip of finished arms, pretrain-artifact reuse, plateau code path, paired bootstrap, report.
Note: `code_id` includes git HEAD, so committing between preflight and run invalidates the preflight (exit 10).

6. The CPU test suite spawned `sim2real.py` subprocesses with default torch threads: on a busy host (about 44 other workers) one
   preflight test hung for 900 s and the suite took 8 to 31 min. `run_cli` now sets `OMP_NUM_THREADS=MKL_NUM_THREADS=2`: 52 tests pass in 65 s.
