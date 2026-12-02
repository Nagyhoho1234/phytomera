# Single-plant runtime baseline

The legacy regression baseline uses the native Release CLI built from `487d65e14680`. The tests cover unversioned run specifications and standalone `cropsim-run-2` bundles. Their observations describe the simulator at this checkpoint and do not establish agronomic accuracy.

## Retained runs

| Crop | Named parameter sets exercised in F, B and S | Frozen series |
| --- | --- | --- |
| Tomato | `rx958_managed_reference`, `calypso`, `counter`, `merlice`, `determinate_reference`, `calypso_long_cycle` | `rx958_managed_reference`, days 0–211 |
| Potato | `bintje`, `tps_reference` | `bintje`, days 0–160 |
| Maize | `modern_hybrid` | `modern_hybrid`, days 0–150 |

The endpoint values in the table are the outcomes of these managed reference inputs. All nine frozen series use the maximum unsigned 64-bit seed, `18446744073709551615`. The fixture holds 1,572 hashes, including day zero and each selected run's terminal frame. Each entry is the 16 bytes emitted by `--hash-every-day` in their original order, encoded as lowercase hexadecimal. It covers the full daily snapshot, which includes organ identities and values, lifecycle events, and the snapshot's provenance-bearing lifecycle definition. Wave 0 compared every entry with clang-cl 23.1.7 at `99b12337ec57`. The source diff from that build to `487d65e14680` contains documentation only and all corresponding entries matched.

## Legacy run specifications

- The CLI accepts JSON and YAML, a direct specification or a `run_spec` wrapper with `last_day`, and the `template_path` alias. Relative `template` paths are relative to the specification file. The legacy alias is tested with an absolute path.
- An empty `paramset` selects the template default. Explicit named sets and YAML paths load. Crop options apply after the named set and JSON Pointer overrides apply after crop options. A runtime management field such as `first_harvest_day` can then override the corresponding lifecycle value.
- The `environment` field accepts an object or a document path, and numeric entries accept evidence records with `v`. Extra legacy environment and management fields are retained in the saved specification and ignored by the current simulation. An inner `days` entry is accepted and has no effect on the run length. The CLI `--days` option supports partial runs.
- Per-organ `variants` compose with the base F/B/S variant. Any S group activates the reduced whole-plant dry-matter budget. Maximum unsigned 64-bit seeds survive YAML loading, JSON capture and standalone replay.

## Daily forcing, endpoints and replay

`weather-checkpoint-v2.json` was saved on day 10 of the mixed-variant tomato case using the synthetic [weather series](../tests/data/single_plant/baseline/weather.csv). The case uses base B, F for leaves and S for fruit. The three external path strings were replaced with missing relative paths after capture. The archived bundle retains its resolved template, parsed weather, original hash, immutable daily snapshots and continuation fields. It resumes through the configured management stop on day 18. Tests compare all frames, hashes, continuation values and provenance fields with a continuous run that reads the real source files. Additional save/reload runs split after tomato harvest, potato tuber initiation and maize silking/kernel set.

When a legacy multi-day request runs past a daily weather or temperature schedule, the available prefix stays committed. The first missing day fails consistently without mutating its predecessor. Daily temperature arrays cycle only with `repeat_daily_temperature: true`. On a day when selected physiological maturity, management termination and safety all coincide, the existing stop reason is physiological maturity and its end event records `plant_terminated: false`. Management takes precedence over safety when they coincide before maturity. An earlier safety limit retains its own stop reason.

## Reproduced v2 issues

| Case | Expected behavior | Observed on the baseline |
| --- | --- | --- |
| Edited embedded weather with a stale hash | Report that the embedded rows do not match the stored weather hash. | Changing day 15 from 19 °C to 35 °C in the saved checkpoint's `run_spec.environment.daily_weather[14].temperature` changes continuation while the returned `weather_hash` stays identical. |
| Reopen a checkpoint saved at its exact memory limit | Reopen the successfully saved day range with identical history and continuation. | The day-10 run reports `state_bytes=5520` and saves successfully at that budget on MSVC. A reload under the default budget reports `5946` bytes. Reloading the exact-budget checkpoint exits 4 with `bundle exceeds day-store memory budget`. |

The two defect probes in [test_single_plant_baseline.py](../tools/py/tests/test_single_plant_baseline.py) use strict expected failures, limited to each reproduced outcome. An unrelated error still fails the test. A fix turns the corresponding probe into an unexpected pass until its expected-failure marker is removed. Successful history and continuation comparisons omit `manifest.state_bytes` because current loading reconstructs memory accounting from the decoded store.

## Verification

From a PowerShell session started with `-NoProfile`, point `CROPSIM_NATIVE_EXE` at the intended CropSim CLI. For a separate worktree, set `CROPSIM_ROOT` to that worktree, start Python from the project venv in isolated mode, and explicitly prepend the worktree's `tools/py` to `sys.path` to select its package. The [Wave 0 handoff](handoffs/W0_BASELINE.md) records the exact commands and logs. Standalone probes are selected with `-k 'v2_detects_weather or v2_reopens_checkpoint'`.

The fixture capture script only accepts the documented clean Release builds. To reproduce the reference into a scratch directory with the pre-contract binary, run `capture_baseline.py` using that binary and pass `--output <scratch-directory>`. Preserve the reference fixtures when testing later changes. A hash mismatch points to the first changed day and requires review of the snapshot change before adopting a new baseline. [Capture script](../tests/data/single_plant/baseline/capture_baseline.py)
