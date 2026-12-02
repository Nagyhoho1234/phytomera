# Wave 0 baseline handoff

Branch `sp/w0-baseline` in `E:/cropsim_wt/sp-w0-baseline` starts at `487d65e1468005b8fa5ae956f655f918930aa9b2`. The new tests exercised the runtime at that commit. The branch adds characterization tests, reference inputs, and documentation. No production files or build rules changed. Native and Python test discovery picked up both new test files.

## Deliverables

- Native checks for offline v2 reconstruction, transactional legacy forcing exhaustion, explicit temperature cycling, and coincident endpoint priority. [C++ tests](../../tests/cpp/sim/test_single_plant_baseline.cpp)
- CLI coverage for all retained crop and named-set combinations in F/B/S, nine complete frozen trajectories, maximum uint64 seed, legacy YAML and aliases, offline weather replay, and crop-specific resume boundaries. [Python tests](../../tools/py/tests/test_single_plant_baseline.py)
- Reference daily hashes from clean MSVC Release `487d65e14680`, an actual v2 day-10 checkpoint, a synthetic 18-day forcing series, and the capture script. The saved checkpoint's three source path strings point to missing paths to exercise relocation. [Fixture directory](../../tests/data/single_plant/baseline)
- Behavior, fixture inputs, and two reproduced defects. [Baseline reference](../SINGLE_PLANT_BASELINE.md)

## Commands and evidence

Log directory `E:/cropsim/out/logs/sp-w0-baseline`. Commands were run from PowerShell with profiles disabled. `env.ps1` and `devshell.ps1` source `process_errors.ps1` to suppress pop-up dialogs at process scope. The native slot was released after the isolated native suite passed.

Untouched main from `E:/cropsim`

```powershell
. ./scripts/process_errors.ps1
powershell -NoProfile -File ./scripts/build.ps1 -Preset msvc
powershell -NoProfile -File ./scripts/test.ps1 -Preset msvc -Jobs 8 -Python -DotNet
```

Both commands exited 0. The suite passed all 80 CTest cases, 196 Python tests, and 14 engine-free C# checks. The CLI's `version --json` reported clean MSVC Release `487d65e14680` with MSVC 19.51.36263.0. Logs `main-commit.txt`, `main-msvc-build.log`, and `main-msvc-test.log`.

Reference capture from the baseline worktree

```powershell
. E:/cropsim/scripts/env.ps1
$logDir = 'E:/cropsim/out/logs/sp-w0-baseline'
& $script:PythonExe -I -X utf8 tests/data/single_plant/baseline/capture_baseline.py E:/cropsim/out/install/msvc/Release/bin/cropsim.exe
& $script:PythonExe -I -X utf8 tests/data/single_plant/baseline/capture_baseline.py E:/cropsim/out/install/clang/Release/bin/cropsim.exe --output $logDir
```

Both captured all nine complete trajectories. The older clang-cl 23.1.7 executable reports `99b12337ec57` and clean Release. `git diff --stat 99b1233 487d65e` shows documentation only. All 1,572 hashes matched across the two executables. A new clang build was deferred to integrated verification. An MSVC capture into a scratch directory reproduced both checked-in JSON files byte for byte. The SHA-256 digests of the LF-encoded hash series and v2 checkpoint are `4ddbec23e7e84d5d8856a8537fc5d4944d01e0c491a769e22961e887b99705ee` and `8ca17b721275586ffa708ed5a9d47df3f0765ce54ddf53491288a324e2a44bbb`. Logs `capture-msvc.log`, `capture-msvc-normalized.log`, `capture-clang.log`, and `daily-hashes-clang-comparison.json`.

Isolated MSVC verification from the baseline worktree

```powershell
. E:/cropsim/scripts/devshell.ps1
$worktreeRoot = 'E:/cropsim_wt/sp-w0-baseline'
$logDir = 'E:/cropsim/out/logs/sp-w0-baseline'
$env:CROPSIM_ROOT = $worktreeRoot
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
cmake --preset msvc -S $worktreeRoot -B "$worktreeRoot/out/build/msvc"
cmake --build "$worktreeRoot/out/build/msvc" --config Release --parallel 8
ctest --test-dir "$worktreeRoot/out/build/msvc" -C Release --parallel 8 --output-on-failure --no-tests=error --output-junit (Join-Path $logDir 'isolated-msvc-ctest.xml')
cmake --install "$worktreeRoot/out/build/msvc" --config Release --prefix "$worktreeRoot/out/install/msvc/Release"
$env:CROPSIM_NATIVE_EXE = "$worktreeRoot/out/install/msvc/Release/bin/cropsim.exe"
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'E:/cropsim_wt/sp-w0-baseline/tools/py'); import cropsim_tools, pathlib; assert pathlib.Path(cropsim_tools.__file__).is_relative_to('E:/cropsim_wt/sp-w0-baseline/tools/py'); raise SystemExit(pytest.main(['tools/py/tests', '-q', '-rxXs']))"
```

The build and install exited 0 and all 84 native, ABI, and CLI CTest cases passed, including the four new cases. Logs `isolated-msvc-configure.log`, `isolated-msvc-build.log`, `isolated-msvc-ctest.log`, `isolated-msvc-ctest.xml`, and `isolated-msvc-install.log`. Windows PowerShell initially treated CMake's glob-refresh stderr as a terminating error while redirecting output. A repeat captured the compiler diagnostic for a missing Catch2 matcher include, which was corrected and rebuilt. Logs `isolated-msvc-build-shell-error.log` and `isolated-msvc-build-missing-matchers.log`.

The first isolated Python run used the built CLI before local installation and skipped the suite's installed-DLL check. The repeat used the installed isolated CLI and DLL and reported 228 passed and 2 expected failures with no skips. A targeted Python run with the older clang CLI reported 32 passed and the same 2 expected failures. A final MSVC check after making every frozen reference mandatory passed all nine selected trajectory cases. Logs `targeted-msvc-baseline-cli.log`, `isolated-msvc-python.log`, `isolated-msvc-python-installed.log`, `targeted-clang-baseline-cli.log`, and `isolated-msvc-frozen-series.log`.

## Defect reproduction

Run the same pytest command with the path `tools/py/tests/test_single_plant_baseline.py` and add `-k 'v2_detects_weather or v2_reopens_checkpoint'`. These probes produce strict expected failures for only the reproduced outcome. Remove each marker when its defect is corrected and rerun it in the integrated build.

- For embedded weather integrity, duplicate `weather-checkpoint-v2.json`, alter `run_spec.environment.daily_weather[14].temperature` from 19 to 35, leave `weather_hash` untouched, and run the bundle through day 15. The resulting frame uses 35 and the bundle retains the old hash. Versioned input validation should verify the embedded rows against the supplied hash.
- For day-store accounting, re-create the fixture from its source files and capture day 10. Set the resulting `manifest.state_bytes` as the fresh run spec's `memory_budget_bytes`. Capture the bounded run through day 10 and immediately reload it. On MSVC the bounded capture succeeds at 5,520 bytes and reload exits 4 with `bundle exceeds day-store memory budget`. A default-budget load reports 5,946 bytes for the same frames. Carry this probe into Wave 1 state and serialization work.

Detailed output is in `legacy-defects.log`. The compatibility cases compare saved and resumed biological state and selected provenance fields. Byte-accounting diagnostics currently differ after decoding. Unity, rendering and scientific calibration were outside this baseline exercise.

## Main merge verification

The baseline merged at `a599cbbe7df8b90fc5216e1261886668cec4836d`. The checkout used to run the merged tests was `f1dd37640ca1239fecbc712541946ff0998ce9b0`, which adds a ledger-only documentation update. `git merge-base --is-ancestor` confirmed ancestry. `git diff --quiet a599cbb -- tools/py tests data core cli capi` succeeded before and after the test. The existing CLI reported runtime commit `487d65e14680`, clean MSVC 19.51.36263.0 Release. No build was run for this check.

```powershell
Set-Location E:/cropsim
. ./scripts/env.ps1
$env:CROPSIM_ROOT = 'E:/cropsim'
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_NATIVE_EXE = 'E:/cropsim/out/install/msvc/Release/bin/cropsim.exe'
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'E:/cropsim/tools/py'); import cropsim_tools, pathlib; assert pathlib.Path(cropsim_tools.__file__).resolve().is_relative_to(pathlib.Path('E:/cropsim/tools/py').resolve()); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_baseline.py', '-q', '-rxXs']))"
```

The merged module reported 32 passed and the two documented expected failures in 44.59 seconds. The command exited 0 with no skips. Logs `merged-msvc-provenance.txt` and `merged-msvc-baseline-cli.log`.
