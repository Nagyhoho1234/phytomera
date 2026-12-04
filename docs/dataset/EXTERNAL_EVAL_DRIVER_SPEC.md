# External-evaluation driver (HR3D, event 12): implementation spec

Status: spec for a Sonnet work package, 2026-12-04. Planner: Opus. Binding protocol: `docs/TRACK_A_IMPROVEMENT_PLAN.md` §12.5 (with §11.6, §11.8 and §12.4) and `EXTERNAL_COHORT_SEAL.md`. Where this spec and §12 disagree, §12 wins. Build it on the merged `a5-harness-fix` code, against `tools/ml/external_cohort.py` (72da56b).

**The implementer never opens the sealed cohort.** Every test uses synthetic fixtures under a temporary root, passed through the `_expected_*` and `root` parameters of `external_eval_session`. Any code path, test or manual command that touches `C:\cropsim_work\external_sealed\` is a protocol violation and must be reported.

## 1. Files and ownership

| File | Content |
|---|---|
| `tools/ml/frozen_eval.py` (new) | The shared core for events 11 and 12. It loads frozen checkpoints from the manifest, builds models with each arm's precision settings, runs voxel-once and sampled-point evaluation into per-cloud confusion matrices, applies the T0 rules and computes cell-paired statistics. It must be data-agnostic: it never opens files and receives arrays only. |
| `tools/ml/external_eval.py` (new) | The event-12 driver: CLI, pre-open checks, session handling, staging, outputs and logging. |
| `tools/ml/freeze_checkpoints.py` (new, prerequisite) | Writes `v4_frozen_checkpoints.json` from a validated matrix. Event 11 (`heldout_eval.py`, a sibling WP) uses the same file. |
| `tools/ml/tests/test_external_eval.py`, `tools/ml/tests/test_frozen_eval.py` | CPU tests, synthetic fixtures only. |
| `tools/ml/external_cohort.py` | Small additions only: `Session.load(..., with_voxel_once=True)` and the RNG constant for voxel-once. Do not change the frozen constants, the label map, the axis rule or the seal checks. |

`trainer.py` and `make_report.py` may receive a voxel-once evaluator and cell-paired bootstrap helpers if `frozen_eval.py` imports them. Existing behaviour and tests must stay unchanged.

## 2. CLI

```
python -I -X utf8 tools/ml/external_eval.py
  --checkpoints PATH        v4_frozen_checkpoints.json (required)
  --checkpoints-sha256 HEX  the value committed on main (required; mismatch -> exit 15)
  --config PATH             tools/ml/config_a5_v4.json (required; profile "final")
  --out DIR                 output root, e.g. C:/cropsim_work/a5_v4/external_hr3d (required)
  --operator NAME           agent or person running it (required; written to the look log)
  --look-log PATH           repo look log, default examples/dataset/report/holdout_looks.jsonl (also the sealed LOOK_LOG.jsonl, always)
  --event11-log PATH        default = --look-log; must contain a completed event-11 record (else exit 15)
  --device cuda:0           default cuda:0; "cpu" only with --dry-run
  --eval-bs INT             default 16; may be lowered on restart, and the value is recorded
  --restart-reason TEXT     resume an unfinished event 12 on the same checkpoints (logged, not a new look)
  --override-json PATH      {"reason", "authorised_by"}: second opening, counted as a look (§12.5 crash item 5 only)
  --dry-run                 every pre-open check, then exit 0 WITHOUT opening the session (no look)
  --force-gpu               not allowed with profile "final" (exit 15); exists only for fixture tests
```

There are no other flags. In particular, there is no axis, subset, arm-filter or metric choice: all of those are frozen.

## 3. Phases and order

**Phase A: pre-open checks.** These involve no sealed access and no look. Any failure exits **15**, and the sealed look log is untouched.
1. Suppress native error dialogs (`trainer.suppress_error_dialogs()`). Enable `faulthandler` to the log file. Run under `-I`.
2. The git working tree of `tools/ml/` is clean, and the code id equals the manifest's `eval_code_id` if one is recorded. Record the commit and the code digest.
3. The checkpoint manifest's SHA-256 equals `--checkpoints-sha256`. The manifest lists exactly the tomato rows of `expected_matrix_v4.json`: all of §12.6 except maize, with rows in `diverged` status allowed and carried as "not estimable". Every checkpoint file exists, and its SHA-256 matches. Each checkpoint's step equals its frozen budget, and its `stop_reason` is `budget`.
4. The config has `profile: "final"` and strict determinism. `refuse_sealed_config(config)` passes, because the config must not name the sealed path; the path is only the module constant.
5. The event-11 record exists with `kind: completed` and the same manifest SHA. Without it, exit 15 (§12.6 S7: event 12 follows event 11).
6. The GPU is free (`trainer.gpu_busy`), or exit 13. At least 5 GB of free disk space under `--out`.
7. `--out/<manifest sha12>/` either does not exist (a fresh run) or holds a `staging/identity.json` that equals the current identity (checkpoint SHA, code id, preprocessing digest, eval-bs history), and `--restart-reason` is given. Any other state exits 15.
8. The preprocessing digest is the SHA-256 of the source of `external_cohort.preprocess_cloud`, `common.normalise`, `common.voxel_sample`, `frozen_eval.voxel_partition` and the constants. It is recorded.

**Phase B: open.** `with external_eval_session(phase="external_eval", profile="final", checkpoint_keys=[manifest sha, *row keys], operator, code_commit, output_path=--out, look_logs=[--look-log], restart_reason, override)`. The session verifies the seal, writes the look-log entry and checks every file's SHA-256 and schema. A `SealedCohortViolation` or `NonHarmonisable` exits **14** or **10**. The session logs `aborted`, and the driver writes `outcome.json` with `"result": "no independent confirmation"` and the error (no metric).

**Phase C: load.** Call `sess.load(axis="+y")` and `sess.load(axis="+z")`, holding both in memory (sampled-point arrays). For voxel-once, store per cloud the voxel representatives and labels, the batch partition (`default_rng([10000 + index, 2])`) and the counts removed by the crop per class. Record per cloud: plant_id, condition, scan_day, the day stratum (D00–D10, D11–D20, D21–D34), the voxel count, the points kept and removed per class, and the mixed-label voxel share. These data statistics are written only to the final outputs.

**Phase D: score.**
- For each row in manifest order, and for each axis in (+y, +z):
  - load the checkpoint with its own AMP and determinism settings and FP32 kNN;
  - build per-cloud confusion matrices (3 × 3, rows = truth, cols = prediction) for voxel-once and sampled-point (K = 4 summed);
  - write `staging/cm_<row key slug>_<axis>.npz` atomically, with an identity header (row key, checkpoint SHA, code id, preprocessing digest, axis, estimand, eval-bs).
- On restart, an existing staging file is reused only if its header matches. Otherwise it is recomputed.
- T0 rows: apply the frozen fitted parameters from the manifest, with no refit, to the same per-cloud arrays.
- Progress lines carry the row key, axis, clouds done and ETA. They **never** carry a metric, IoU or loss value.

**Phase E: statistics** (from staging only, in memory):
- per run: pooled metrics, per plant, per condition, per day stratum, per condition × stratum;
- contrasts and success flags per §12.5;
- bootstrap: plant cluster (17), B = 2,000, seed 20261204, one shared draw per resample for all rows, cells and strata;
- Holm (m = 3) on H1-ext;
- leave-one-condition-out (5) and leave-one-plant-out (17);
- the 3 × 3 cell tables with selection and init means;
- the +z tables computed identically and labelled "sensitivity".

**Phase F: write outputs** atomically: write a temporary file, then rename. `outcome.json` is written last. The session then logs `completed`.

## 4. Outputs (`--out/<manifest sha12>/`)

| File | Content |
|---|---|
| `external_cloud_cm.npz` | Every row × axis × estimand per-cloud confusion matrix, plus the cloud metadata arrays. This is the only data needed to recompute any statistic without reopening (§12.5 crash item 5). No points, predictions or labels |
| `external_results.json` | Schema `cropsim-external-eval-1`, described below |
| `external_report.md` and `.html` | Banner "independent external cohort (HR3D tomato), single pre-registered look, event 12". The citation line (Conn et al. 2017a,b; Li et al. 2022 PSegNet and PlantNet; Du et al. 2026). The disclosure of the apical-leaflet/bud label difference beside every table. The headline table and the success-criteria table with each wording outcome. Sensitivity tables follow |
| `outcome.json` | `{"result": "completed" or "no independent confirmation", "h1_ext": {b: wording}, "h2_ext": wording, "paper_level_h1": wording or "needs event 11", "error"}` |
| `external_eval.log`, `.jsonl`, `.status.json` | Logging, see §5 |
| `staging/` | Identity file and per-row confusion files. Archived unread after a failed evaluation |

`external_results.json` keys:
- `meta`: cohort id, invocation id, operator, UTC start and end, code commit and digest, preprocessing digest, manifest SHA, config hash, torch/CUDA/GPU, N, voxel size, axes, restarts with reasons and eval-bs.
- `clouds`: index, plant_id, condition, scan_day, stratum, voxels, kept and removed per class, mixed-label voxel share.
- `runs[row_key][axis][estimand]`: pooled `metrics()` output (11.8 conventions: NaN for undefined, plus support, predicted and union counts), `per_plant`, `per_condition`, `per_stratum` and `per_condition_stratum`.
- `contrasts[name]`: the list of cells; Δ_c, the cell table, selection and init means, SD, sign counts, point estimate, 95 % (and 98.33 % for H1) CI, p, Holm-adjusted p, the 5 leave-one-condition-out and 17 leave-one-plant-out values, per-plant Δ, success flags per criterion and the wording.
- `label_difference_note`: the bud/apical-leaflet text from §12.5.
- `not_computed`: `["instance metrics (P12/P22 conflict)", "raw-point IoU"]`.

`make_report.py` may import `external_results.json` for the paper tables, but it never re-runs statistics from the sealed data.

## 5. Logging

- **Log files:** `external_eval.log` (human-readable), `external_eval.jsonl` (one event per line: `ts, phase, row, axis, clouds_done, clouds_total, eta_s, gpu_mem_gib`) and `external_eval.status.json`, overwritten atomically (`phase, row, pct, eta_s, state`). A heartbeat is written at least every 30 s, and the stall watchdog is 120 s (exit 21).
- **First log line:** config hash, manifest SHA, code commit and digest, preprocessing digest, torch/CUDA versions, GPU name.
- **No metric values** may appear in any log or status file. A unit test greps the logs of a fixture run for `iou|miou|loss|acc` values.
- **Look-log records** come from `external_eval_session` (`open`, `verified`, `restart`, `aborted`, `completed`) in the sealed `LOOK_LOG.jsonl` and in `--look-log`. The driver adds one record of `kind: "outputs"` with the output SHA-256 and `statistics_exposed: "all registered (§12.5)"` after Phase F.
- stderr goes to the log. There are no pop-ups (CLAUDE.md rule 8).

## 6. Exit codes

0 ok; 10 non-harmonisable or schema failure; 13 GPU busy; 14 seal or guard violation; **15 pre-open precondition failed (no look)**; 20 a forward pass produced NaN (the row is marked `eval_failed`, and the run continues; the contrast becomes "not estimable"); 21 stall; 30 unexpected exception (traceback in the log; resumable with `--restart-reason`).

## 7. Tests (CPU, synthetic fixtures, no sealed path)

1. **Fixture cohort.** Build a temporary root with 6 plants × 3 days, written with the real file format, the real `SEAL_MANIFEST.json`/`SHA256SUMS.txt` layout and `_expected_*` overrides. Use tiny checkpoints from 2-step trainings and a fixture manifest with R/M cells (2 × 2) and S0.
2. **Pre-open checks:**
   - each Phase A failure exits 15 and leaves the sealed look log untouched;
   - `--dry-run` never calls `external_eval_session` (patched to raise).
3. **Gating:** missing event-11 completion → 15; a manifest SHA mismatch → 15; a checkpoint byte change → 15.
4. **Seal and schema:** a content change → 14 with `outcome.json` "no independent confirmation"; sem = 2 → 10.
5. **Voxel-once:**
   - every voxel is scored exactly once;
   - each batch has N distinct voxels when nv ≥ N;
   - the masked padding is excluded from the confusion;
   - the result is deterministic given the seed;
   - it equals sampled-point when nv = N.
6. **Axis:** a y-up fixture is upright under +y. The +z outputs are labelled sensitivity.
7. **Statistics:**
   - the cell-paired bootstrap shares one draw across rows;
   - the Holm values match a hand computation;
   - the success flags follow each §12.5 table row (constructed positive, negative, mixed-sign and equivalence cases);
   - leave-one-condition-out uses the 5 conditions;
   - all statistics recomputed from `external_cloud_cm.npz` alone are identical.
8. **Crash and resume:**
   - kill after k rows; restart with `--restart-reason`;
   - the staging files are reused only with matching identity;
   - the final JSON is bit-identical to an uninterrupted run;
   - a third restart (beyond 2) is refused;
   - a restart without the reason is refused.
9. **Second opening:** after `completed`, a re-invocation is refused (exit 14). With `--override-json` it is logged as `override_reopen` and counted.
10. **No metric in logs** (§5).
11. **Guard:** `refuse_sealed_config` rejects a config that names the sealed path. No test file contains the literal production root, except the constant checks already in `test_external_cohort.py`.

## 8. Run recipe (coordinator, after event 11)

The step runs in the same queued job as event 11 (§12.5). The queue runs `--dry-run` first, then the real invocation. Any non-zero exit from the real invocation is reported to the coordinator with the log tail, which contains no metrics. The coordinator applies §12.5 "Crash midway" and does not improvise. Nobody opens `staging/` or partial outputs. The results are read only after `outcome.json` exists.
