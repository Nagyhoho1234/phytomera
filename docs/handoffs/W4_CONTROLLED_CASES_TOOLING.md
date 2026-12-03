# W4 controlled case generation

The generator implements the twelve admitted REF, SHA and LOD cases at optical depths 1, 4 and 5. The default yields 36 complete 80-day inputs. The scientific case ID is shared across its three depths. [Scientific contract](../science/W4_CONTROLLED_COMPARISON_CONTRACT.md) · [Tooling interface](../../research/wave4/CONTROLLED_TOOLING_INTERFACE.md)

## Generate the inputs

From the repository root in PowerShell with profiles disabled:

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$caseRoot = 'out/w4-controlled-inputs'
& $python research/wave4/controlled_cases.py --base examples/research/w4_plant_v1.json --out $caseRoot
```

Use `--cases CTRLPLANT-REF-D1S1 CTRLPLANT-LOD-D1S1 --depths 4 5` to select a subset. The output root must be new. Selection order does not affect output bytes. Each input is `<case_id>/depth-<depth>.json` relative to `manifest.json`. The generator creates files exclusively and writes the manifest after the complete set of requested inputs. If an I/O failure leaves an incomplete output directory, choose a new root for retry.

The generator checks the original base file's raw SHA-256 against `4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083` before it parses the file or creates output. The manifest records base revision `b8fa660`, selectors, depth and the SHA-256 of each input's exact stored bytes. The scenario records the five [D] provenance overrides and retains the base's `/initial` and `/parameter_set` entries. The old `/days` entry remains traceable through the pinned base. Temperatures, fluxes, directions and interval hours retain their floating JSON types. Day, organ ID, profile version and depth use integer JSON types.

## Verify the native digest when the executable is available

Use the later host-identified verified CropSim executable and a fresh path for the day-zero bundle. Verify every generated case/depth in this way or apply the equivalent identity check to each actual run's raw embedded scenario.

```powershell
$caseInput = Join-Path $caseRoot 'CTRLPLANT-REF-D1S1/depth-4.json'
$dayZero = 'out/w4-verified-ref-d1s1-depth4-day0.csrun'
& $verifiedExe run $caseInput --days 0 --hash-every-day --out $dayZero
if ($LASTEXITCODE -ne 0) { throw 'Controlled day-zero run failed' }
& $python research/wave4/controlled_cases.py verify-native --input $caseInput --bundle $dayZero
```

The check compares the embedded scenario to the original input with strict JSON type and floating-value equality. It recomputes the native case SHA-256 from the serializer's emitted UTF-8 bytes for the embedded scenario, removing only JSON whitespace outside strings. This preserves the serializer's number spellings, string escaping and key order. The input file SHA-256 in the manifest identifies the stored input bytes. The day-zero verifier checks case identity, declared ancestry, hash policy and serializer metadata. It relies on the host's executable provenance and covers scenario identity only. Treatment delivery, biological hashes, replay, accounting and successful completion require their own evidence.

## Verification

```powershell
& $python -B -m unittest research/wave4/controlled_tests/test_cases.py -v
& $python -m ruff check research/wave4/controlled_cases.py research/wave4/controlled_tests/test_cases.py --config tools/py/pyproject.toml
```

Seven tests passed, including independent checks of all fields for all 36 inputs, all 80 forcing days, ancestry, deterministic bytes, invalid selections, base tampering and pre-existing destinations. The CLI smoke generated all 36 inputs, and the depth-4 REF-D1S1 input matched the staged example as a parsed JSON document with numeric types preserved. The identity tests used synthetic serialization and bundle fixtures, including numeric type and signed-zero negatives. Ruff passed. Checks against a host-verified native executable remain pending.

## Runner cross-review

The staged `w4_controlled_io.cpp` writes each daily biology hash as the `hash128` result, an array of 16 unsigned bytes. The staged `w4_plant.hpp` and `w4_plant_io.cpp` define and write patch `child_path` as a single unsigned integer. The review identified the multiline hash-array requirement and verified the corrected streamed parser on a native-shaped synthetic fixture. It retained the hash bytes and scalar patch path, recovered the raw embedded scenario digest, and rejected truncation, trailing data and an invalid array delimiter.

The synthetic CLI smoke used the actual generated manifest and selected LOD-D1S1 at depth 4. It exposed a parity validation defect where the plant-v1 projection omitted the controlled case ID and the runner rejected the scheduled fruit-34 export. The corrected runner identifies the planned removal from the input forcing and the runner regression suite exercises this projection. The repeated CLI smoke validated all 20 synthetic receipts, including the matched REF DAT-27 preflight and plant-v1 parity. Explicit resume retained every receipt path and created no attempt history. A Windows dry run rejected an existing output junction and preserved its target file.

From the integrated worktree, point `$caseRoot` to the generated case directory:

```powershell
& $python -B -m unittest research/wave4/controlled_tests/test_runner.py -v
& $python -B research/wave4/controlled_runner.py --input-root $caseRoot --out out/w4-cross-review-plan --cases CTRLPLANT-LOD-D1S1 --depths 4 --dry-run
$runArgs = @('--input-root', $caseRoot, '--out', 'out/w4-cross-review-synthetic',
    '--cases', 'CTRLPLANT-LOD-D1S1', '--depths', '4',
    '--exe', 'research/wave4/controlled_tests/fixtures_b/fake_cropsim.py',
    '--source-revision', '123456789abc0000000000000000000000000000',
    '--compiler', 'msvc fake', '--synthetic')
& $python -B research/wave4/controlled_runner.py @runArgs
& $python -B research/wave4/controlled_runner.py @runArgs --resume
```

All 13 runner tests passed independently, including process failures, preflight and replay faults, tampered receipts and artifacts, and safe destination checks. The full-plan API check on the generated manifest scheduled 12 REF preflights first, 36 direct runs, 36 repeats, 36 DAT-27 to DAT-80 continuations, nine matched plant-v1 comparisons and 36 optional cross-compiler runs, plus the other boundary checkpoints and resumes.

## Lossless archive and disk-budget cross-review

The revised runner defaults to depth 1 and a 10 GiB budget. An independent CLI dry plan against all 36 generated inputs scheduled 223 depth-1 runs, with 0.17 GiB provisional gzip storage and 0.12 GiB temporary scratch. An explicit `--depths 4 5` dry plan scheduled 446 runs, estimated 6.85 GiB provisional gzip storage and 3.73 GiB temporary scratch, and reported that the default budget would block execution. Both commands produced plans without an executable.

The synthetic LOD CLI execution and resume above were repeated with runner file SHA-256 `522ae32c33f3846a9cddfe504c1d4cd8f01cfbc90d9c6d2e66524792c4c37643`. All 20 receipts verified, with 12 unique gzip archives. The review independently decompressed each archive and matched both SHA-256 digests and byte lengths to its receipt. The unique archives occupied 64,196 bytes and expanded to 1,574,082 bytes. The direct, repeat, DAT-27-to-80 continuation and horizon no-op shared one archive. Resume retained all receipt paths and digests. It rejected appended bytes in a disposable copy of the experiment. No raw bundle or restore scratch remained in the valid experiment root.

The first low-budget Windows test retained about 21 MB against a 4 MiB test budget. The revised watchdog measures current file sizes and reaps a spawned child when storage monitoring itself fails. All 20 runner tests then passed independently, including both watchdog regressions and budget-limited resume. Python gzip and restore writes enforce their byte limits directly. The native output path still uses periodic monitoring and a safety margin while the executable writes a raw bundle, so a sufficiently large native write between polls can exceed the remaining allowance. Native compression ratios and budget behavior remain pending verification.
