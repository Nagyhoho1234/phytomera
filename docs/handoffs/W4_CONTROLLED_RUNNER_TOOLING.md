# W4 controlled experiment runner

The runner implements the `controlled-experiment-1` manifest and `controlled-run-receipt-1` used by the controlled case generator and reporting tools. The work is on `research/w4-controlled-runner` in `E:/cropsim_wt/w4-controlled-runner`. The native contract and staged dispatcher were checked by reading their sources. Verification used the synthetic subprocess under `controlled_tests/fixtures_b`. The host's executable acceptance and experiment execution are pending.

## Plan and run

Run these commands from the software repository with PowerShell profiles disabled. Use fresh output directories whose parent exists. LOD requires its matching REF input at the same depth in the generated case manifest, including when the runner selection lists only LOD.

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$inputRoot = 'E:/path/to/generated-cases'

& $python research/wave4/controlled_runner.py --input-root $inputRoot --out E:/path/to/new-plan --dry-run

# After the host accepts an executable and assigns a resource slot:
& $python research/wave4/controlled_runner.py --input-root $inputRoot --out E:/path/to/new-experiment `
  --exe $verifiedExecutable --exe-sha256 $verifiedSHA256 --source-revision $verifiedFullGitRevision `
  --compiler $exactNativeCompilerString
```

Add `--cases CTRLPLANT-LOD-D1S1 --depths 4` to limit the run to that cell with its REF preflight. Use the same selection and binary identity with `--resume` to continue an existing experiment. Include `--plan-cross` when planning a second compiler. For execution provide `--cross-exe`, `--cross-source-revision`, `--cross-compiler` and optionally `--cross-exe-sha256`. Supply the full source commit and exact native compiler string for both builds. A non-dry run exits 1 if any planned check is invalid or inconclusive. An invalid command, source identity, or experiment manifest exits 2.

The runner schedules the matched REF prefixes before the selected cells. It checks fruit 34's actual day-25 set, lineage, attachment, non-ripe state, structural stock and opening reserve. LOD validation requires matching day-0 through day-27 biology, then one day-28 export with the measured stock and proportional reserve. It verifies the post-thinning maintenance basis, exclusion from source and growth, and that the tombstone persists without reusing the slot. The runner schedules forward runs, repeats and checkpoint continuations and no-ops around day 0, fruit set, before and after the removal boundary, observed first ripening, and a horizon no-op. Every cell has a day-27 to day-80 split. D1S1 gets a plant-v1 input projected from the same treatment and depth, with exact comparisons over shared day diagnostics, snapshots and biology hashes. The optional second toolchain compares exact discrete fields and the prescribed continuous tolerance. Missing observed ripening is inconclusive for that restart boundary.

## Evidence custody

- The experiment retains the original input manifest, selected scenarios, exact runner source and all run artifacts. Each receipt records the native build and separately identifies the executable bytes, full source revision and compiler. The runner verifies the input file SHA-256 separately from the native parsed-case digest.
- For the native digest, the runner extracts the embedded scenario from the native pretty JSON and removes whitespace outside strings. This preserves the serializer's actual numeric and string tokens and key order. It also compares the decoded embedded case to the archived input with numeric types preserved.
- Artifacts are raw, directly retrievable files with size and SHA-256. The runner retains successful, failed and interrupted attempts without cleanup. Resume rehashes completed and prior-attempt artifacts and receipts, verifies the full input, code and build identity, and only reuses valid receipts. Buffered manifest updates publish atomically. An operating-system file lock serializes runners in each experiment root. Path checks reject traversal, aliases and hard-linked artifacts. A hard interruption between artifact creation and receipt publication can leave an orphan attempt directory, which the runner preserves and does not reuse.
- The raw-storage estimate reserves 64 MB, 600 MB or 2 GB for each planned depth-1, depth-4 or depth-5 command. It budgets these upper planning allowances even for short prefixes, whose sizes vary by trajectory. The estimate ignores compression and is intentionally conservative. Provision storage using the plan before execution. The runner checks free space before launching the serial recipe.
- The parser holds one native indent-2 record at a time and caps it at 256 MiB. Two records may coexist during paired trajectory comparison. Byte hashing uses bounded buffers. Use `iter_bundle(path, raw_fields=())` to stream `(field, index, value)`; `index` is zero-based for the `days`, `snapshots` and `daily_hashes` arrays and otherwise `None`. Small compact fixtures are supported with a separate 16 MiB limit. Native artifact limits and sustained throughput remain to be verified on actual fine bundles.

Runner validation covers process, identity, committed evidence and the named replay and treatment checks. Independent material, optical and reporting audits belong to the reporting tool. Same-build replay and plant parity have separate receipts, and cross-compiler coverage exists only when that recipe runs.

## Synthetic verification

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
& $python -m unittest discover -s research/wave4/controlled_tests -p test_runner.py -v
& $python -m ruff check research/wave4/controlled_runner.py research/wave4/controlled_tests/test_runner.py research/wave4/controlled_tests/fixtures_b/fake_cropsim.py --config tools/py/pyproject.toml
```

All 14 synthetic tests and Ruff checks passed. The tests exercise complete REF, SHA and LOD D1S1 recipes with applicable preflights, exact replay, no-ops, plant-v1 parity, a second fake compiler, raw artifact retrieval and resume. Faults exercise nonzero exit, timeout, interruption, missing and truncated bundles, wrong case/digest/horizon/build, missing or repeated export, failed preflight, replay divergence, tampering and Windows junction aliases. Synthetic runs are explicitly labeled in the experiment manifest and every receipt. The dry run on the generated 36-cell case manifest planned 669 commands with an estimated raw evidence budget of 594,072,000,000 bytes.
