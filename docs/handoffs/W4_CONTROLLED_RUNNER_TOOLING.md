# W4 controlled experiment runner

The runner implements the `controlled-experiment-1` manifest and `controlled-run-receipt-1` used by the controlled case generator and reporting tools. The work is on `research/w4-controlled-runner` in `E:/cropsim_wt/w4-controlled-runner`. The native contract and staged dispatcher were checked by reading their sources. Verification used the synthetic subprocess under `controlled_tests/fixtures_b`. The host's executable acceptance and experiment execution are pending.

## Plan and run

Run these commands from the software repository with PowerShell profiles disabled. Use fresh output directories whose parent exists. LOD requires its matching REF input at the same depth in the generated case manifest, including when the runner selection lists only LOD.

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$inputRoot = 'E:/path/to/generated-cases'

& $python research/wave4/controlled_runner.py --input-root $inputRoot --out E:/path/to/new-plan --dry-run

# Plan a matched fine-depth comparison for a selected case:
& $python research/wave4/controlled_runner.py --input-root $inputRoot --out E:/path/to/fine-plan `
  --cases CTRLPLANT-LOD-D1S1 --depths 4 5 --dry-run

# After the host accepts an executable and assigns a resource slot:
& $python research/wave4/controlled_runner.py --input-root $inputRoot --out E:/path/to/new-experiment `
  --exe $verifiedExecutable --exe-sha256 $verifiedSHA256 --source-revision $verifiedFullGitRevision `
  --compiler $exactNativeCompilerString
```

Omitting `--depths` selects depth 1 for software regression. Each local facet has 64 times fewer patches than at depth 4 and 256 times fewer than at depth 5 under the fixed four-way subdivision. The scientific plant density stays at 35 plants/m². Complete refinement requires depth 4 and depth 5 operands. Use `--depths 1 4 5` for the whole matrix or choose individual cases for staged fine runs in new roots. [Prior optical depth study](../science/W4_RELIABILITY_CONTROLS.md)

Use the same selection and binary identity with `--resume` to continue an existing experiment. Include `--plan-cross` when planning a second compiler. For execution provide `--cross-exe`, `--cross-source-revision`, `--cross-compiler` and optionally `--cross-exe-sha256`. Supply the full source commit and exact native compiler string for both builds. A non-dry run exits 1 if any planned check is invalid or inconclusive. An invalid command, source identity, or experiment manifest exits 2.

The runner schedules the matched REF prefixes before the selected cells. It checks fruit 34's actual day-25 set, lineage, attachment, non-ripe state, structural stock and opening reserve. LOD validation requires matching day-0 through day-27 biology, then one day-28 export with the measured stock and proportional reserve. It verifies the post-thinning maintenance basis, exclusion from source and growth, and that the tombstone persists without reusing the slot. The runner schedules forward runs, repeats and checkpoint continuations and no-ops around day 0, fruit set, before and after the removal boundary, observed first ripening, and a horizon no-op. Every cell has a day-27 to day-80 split. D1S1 gets a plant-v1 input projected from the same treatment and depth, with exact comparisons over shared day diagnostics, snapshots and biology hashes. The optional second toolchain compares exact discrete fields and the prescribed continuous tolerance. Missing observed ripening is inconclusive for that restart boundary.

For staged execution within one manifest, use `--pilot-first --max-disk-gb 10` in the dry plan, pilot invocation and resume. Select one depth with `--depths 1` or `--depths 4`, for example, and include all twelve canonical cases at that depth. The immutable `pilot` record identifies REF-D1S1 at the selected depth and the leading ordered run IDs, including its preflight and optional cross compiler. Add `--stop-after-pilot` on the first execution only. A successful pilot stop exits 0 and records `pilot_status=valid` and `stop_reason=pilot-complete`. The matrix remains inconclusive with unexecuted entries still planned. Audit the pilot independently, then resume with the same plan and build arguments, adding `--resume` and omitting `--stop-after-pilot`. Resume verifies and reuses the valid pilot receipts in place. A failed or incomplete pilot blocks execution of the other cells.

## Evidence custody

- The experiment retains the original input manifest, selected scenarios, exact runner source and all run artifacts. Each receipt records the native build and separately identifies the executable bytes, full source revision and compiler. The runner verifies the input file SHA-256 separately from the native parsed-case digest.
- For the native digest, the runner extracts the embedded scenario from the native pretty JSON and removes whitespace outside strings. This preserves the serializer's actual numeric and string tokens and key order. It also compares the decoded embedded case to the archived input with numeric types preserved.
- New complete raw staging bundles are converted to content-addressed gzip objects at `archives/<raw_sha256>.csrun.gz`. The runner validates compressed and decompressed bytes before publishing the archive or reusing its contents. Each artifact records stored `sha256` and `size_bytes`, plus `compression`, `raw_sha256` and `raw_size_bytes`. Runs with identical raw content share the same archive and keep distinct receipts. This covers identical repeats, full continuations and no-ops. Restore a verified archive to a new file with `restore_bundle_archive(path, artifact, destination)`. The native checkpoint receives a temporary raw copy because the staged CLI reads uncompressed JSON. The runner removes its new raw staging bundle only after verified format conversion and removes its new checkpoint scratch copy after the child exits. Previous experiment roots and evidence are retained. Continue an old raw-format experiment with its original runner revision.
- Resume rehashes completed and prior-attempt artifacts and receipts, verifies the full input, code and build identity, and only reuses valid receipts. Buffered manifest updates publish atomically. An operating-system file lock serializes runners in each experiment root. Path checks reject traversal, aliases and hard-linked artifacts. A hard interruption between artifact creation and receipt publication can leave an orphan attempt directory, which the runner preserves and does not reuse.
- The parser holds one native indent-2 record at a time and caps it at 256 MiB. Two records may coexist during paired trajectory comparison. Byte hashing and archive conversion use bounded buffers. Use `iter_bundle(path, raw_fields=())` on raw or gzip files to stream `(field, index, value)`. The index is zero-based for the `days`, `snapshots` and `daily_hashes` arrays and otherwise `None`. Small compact fixtures are supported with a separate 16 MiB limit.

## Disk budget

The plan shows estimated distinct uncompressed input/output bundle bytes, retained compressed bytes and simultaneous working scratch separately. Trajectories and prefixes have variable sizes. The estimate uses historical full-bundle sizes rounded upward and a simple prefix fraction for planning. It assigns 5% of the estimated distinct raw bytes to gzip retention. This fraction is provisional. Seven independently compressed 1 MiB samples sampled across each historical nonfactorial depth-4 and depth-5 bundle yielded mean compressed fractions of 2.44% and 2.08%, with observed ranges of 1.90–3.67% and 1.43–3.63%. The controlled trajectories and archive throughput still need measurement. [Historical bundle provenance](W4_RELIABILITY_CONTROLS.md)

The depth-1 default plans 223 commands with about 0.17 GiB retained and 0.12 GiB scratch. Explicit depths 1, 4 and 5 plan 669 commands with about 7.02 GiB retained and 3.73 GiB scratch. At a horizon no-op the native process needs the raw checkpoint and new raw output together. The default `--max-disk-gb 10` is in GiB. Select smaller fine-depth subsets or specify a larger budget, such as `--max-disk-gb 16`, when the full plan requires it.

Initial execution checks the planned peak, user budget and free volume. Each launch reserves estimated scratch space and then monitors observed bytes in the attempt directory and available volume every 0.1 seconds with a 32 MiB native write safety margin. Disk stops preserve partial output and an inconclusive receipt. Compression and restoration explicitly limit their write sizes. A native write burst larger than the safety margin can cross the monitored threshold between samples. The budget check uses a watchdog with headroom. It relies on ordinary filesystem writes.

Receipts and manifests record `telemetry.sampled_peak_scratch_bytes`, `sampled_peak_total_bytes`, `sample_count` and `elapsed_seconds`. Scratch counts current attempt files, including a raw checkpoint and raw output at child completion and a raw output and gzip temporary at conversion. Total includes the rest of the experiment root at the sample. The sampled peaks can miss changes between checks. Receipt elapsed time covers the attempt, including storage conversion and validation. `process.elapsed_seconds` records only the child-process timer. In the manifest, `last_invocation_elapsed_seconds` measures the most recent invocation and `elapsed_seconds` accumulates measured execution invocations across resume. The manifest retains previous peak values. Final `retained_archive_bytes` and `retained_evidence_bytes` sum exact file lengths at rest. The latter excludes the mutable manifest and runner lock.

Runner validation covers process, identity, committed evidence and the named replay and treatment checks. Independent material, optical and reporting audits belong to the reporting tool. Same-build replay and plant parity have separate receipts, and cross-compiler coverage exists only when that recipe runs.

## Synthetic verification

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
& $python -m unittest discover -s research/wave4/controlled_tests -p test_runner.py -v
& $python -m ruff check research/wave4/controlled_runner.py research/wave4/controlled_tests/test_runner.py research/wave4/controlled_tests/fixtures_b/fake_cropsim.py --config tools/py/pyproject.toml
```

All 23 synthetic tests and Ruff checks passed. The tests exercise complete REF, SHA and LOD D1S1 recipes with applicable preflights, exact replay, no-ops, plant-v1 parity, a second fake compiler, lossless compressed retrieval, deduplication and resume. They also check the pilot stop and reuse, pilot failure gating, and telemetry across invocations. Faults exercise nonzero exit, timeout, interruption, missing and truncated bundles, wrong case/digest/horizon/build, missing or repeated export, failed preflight, replay divergence, archive corruption, insufficient budget, monitor failure and Windows junction aliases. Synthetic runs are explicitly labeled in the experiment manifest and every receipt. The independent canonical-input LOD smoke produced 20 synthetic receipts and 12 distinct gzip archives. It independently verified 64,196 stored archive bytes against 1,574,082 unique raw bytes, then reused every receipt on resume.

## Parallel depth-4 case execution

The supervisor in `research/wave4/parallel_execution/parallel_cases.py` starts the eleven depth-4 cells outside the separately retained REF-D1S1 pilot. Each subprocess uses the same pinned runner and verified primary and cross-compiler executables. It passes both executable hashes, the full tested revision and compiler strings through to each serial per-case recipe. The supervisor creates a fresh `parallel-cases` child of the existing depth-4 artifact root and refuses an existing path.

```powershell
& $python research/wave4/parallel_execution/parallel_cases.py `
  --artifact-root $depth4Root --input-root $inputRoot --runner $frozenRunner `
  --exe $verifiedExecutable --exe-sha256 $verifiedSHA256 --source-revision $verifiedFullGitRevision `
  --compiler $exactNativeCompilerString `
  --cross-exe $verifiedCrossExecutable --cross-exe-sha256 $verifiedCrossSHA256 `
  --cross-source-revision $verifiedFullGitRevision --cross-compiler $exactCrossCompilerString `
  --max-parallel 10
```

The supervisor keeps at most ten case runners active and uses 1.5 GiB per case with a shared monitored 10 GiB budget. Select `--max-parallel 9` when the separately supervised pilot still uses a slot. The supervisor samples the entire depth-4 artifact root, including the pilot, at 0.1-second polling intervals and stops its worker trees at the 512 MiB headroom threshold. The disk monitor is sampled and write bursts can cross the threshold between checks. Workers belong to a Windows Job Object, or independent POSIX process groups. Completed receipts and partial files stay in place if the monitor stops a case. `parallel-cases/supervisor.json` records case manifest paths, status, per-case wall times, observed high-water storage and optional sampled host CPU utilization from the installed `psutil`. The latter measures system-wide CPU use. The pilot has separate process custody.

Per-case manifests remain original runner evidence. Their LOD recipes include matching REF preflights, so collecting this evidence requires validating repeated REF receipts before associating them with the same case identity. The supervisor neither merges nor changes receipts.

```powershell
& $python -m unittest discover -s research/wave4/parallel_execution -p test_parallel_cases.py -v
```

Three synthetic supervisor checks passed. They exercised eleven disjoint roots under a concurrency cap, existing-path protection, and a forced disk stop that preserved partial files and stopped the worker's descendant.
