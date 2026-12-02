# Wave 1 independent state tests

Branch `sp/w1-tests` at `E:/cropsim_wt/sp-w1-tests` starts from `311b151`, the Wave 0 freeze record. The test inputs use the v1 run contract introduced by `29f4a2`. The pre-fix probes ran against the existing clean main CLI and DLL built from `d2a8c24e03aa` with MSVC 19.51.36263.0 Release. No production changes or native builds were made in this first test commit.

## Independent checks

- The Python tests check unique persistent IDs, stable parent/type/birth records, parent existence and acyclicity, retained identities after export, and the tomato fruit, potato tuber, and maize kernel parent anchors. They sum per-organ dry stocks from retained live, harvested, and removed records and verify both daily changes and cumulative dry-matter closure against the independently exported fluxes. [Python tests](../../tools/py/tests/test_single_plant_state.py)
- The same harness takes repeated file checkpoints just before, on, and after the first actual tomato harvest, potato tuber initiation, or maize silking/kernel set. It also checks the last preterminal frame and a terminal replay, with missing external template and parameter paths. It compares all stored frames, daily hashes, selected provenance fields, and continuation against continuous runs. The cases end by management termination, numerical safety, and selected physiological maturity respectively. [Versioned run fixtures](../../tests/data/single_plant/state)
- Native checks use the public `Simulation` API. A v1 schedule refusal must retain the full bundle so a covered retry matches an uninterrupted run. A memory refusal immediately before tuber initiation must retain frames, byte accounting, parameter provenance, and continuation on repeated attempts. That saved checkpoint must open under the original exact budget and refuse the next step. Reopening with only the execution budget raised must cross the event once and match the uninterrupted run. A late parameter error must leave the same event pending across retries. A native CPU mesh and scan of a committed day must preserve both history and future simulation. [C++ tests](../../tests/cpp/sim/test_single_plant_state.cpp)

## Pre-fix evidence

Logs are in `E:/cropsim/out/logs/sp-w1-tests`. The Python run used an explicit worktree package path and the project venv. The environment helper sets process-scoped error-dialog suppression.

```powershell
Set-Location E:/cropsim_wt/sp-w1-tests
. E:/cropsim/scripts/env.ps1
$env:CROPSIM_ROOT = 'E:/cropsim_wt/sp-w1-tests'
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_NATIVE_EXE = 'E:/cropsim/out/install/msvc/Release/bin/cropsim.exe'
& $env:CROPSIM_NATIVE_EXE version --json
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'E:/cropsim_wt/sp-w1-tests/tools/py'); import cropsim_tools, pathlib; assert pathlib.Path(cropsim_tools.__file__).is_relative_to('E:/cropsim_wt/sp-w1-tests/tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_state.py', '-q']))"
```

The Python checks passed 9/9 in 15.04 seconds. A first collection attempt exposed incorrectly unpacked fixture parameters and was corrected before this result. Logs `wave0-runtime.json`, `wave0-state-python.log`, and `wave0-state-python-collection.log`.

The native library was probed through `cropsim_tools.native_abi` and the existing MSVC Release DLL. The checked-in C++ tests exercise the cases through the equivalent public C++ calls and retain the known-failing assertions.

| Probe on the existing runtime | Observed result | Evidence |
| --- | --- | --- |
| Advance the unbounded Bintje fixture until `tuber_initiation`, then create a fresh handle at the advertised day-34 budget of 87,553 bytes. Run through day 34 and request day 35. | `cs_sim_run_to` returned out-of-memory code 10. The prior frame and charged bytes stayed identical. Nine newly accessed resource and tuber parameters appeared in `used_parameters` after the failed request. | `wave0-memory-provenance-probe.log` |
| Override `/phenology/simulation/fruit_radius_m` with `{"v":-1,"unit":"m","conf":"D"}` and run the same fixture through day 34. Call `cs_sim_run_to` twice for day 35 on the same handle. | The first attempt returned validation code 3. The second returned success and committed day 35 without the tuber-initiation event. | `wave0-late-validation-probe.log` |
| Capture the tomato fixture to day 48, then run `cropsim scan` for day 42 with positions `[1.8,0,1.3]` and `[0,-1.8,1.3]`, target `[0,0,0.4]`, 60° FOV and 3° angular steps. | The CLI LOD2 scan produced 20 plant-labelled returns. The new native test uses the same scanner on an interpolated LOD1 mesh and independently asserts plant returns and unchanged history. | `wave0-scan-fixture-probe.log` |

The two Wave 0 probes for stale embedded weather and exact-budget v2 reload were strict expected failures at the pre-fix checkpoint. The genuine saved legacy weather artifact remained the reference for successful offline resume. [Wave 0 defect reproductions](W0_BASELINE.md)

## Independent combined verification

The coordinator combined native state tip `725c8f6f102d072dbae515681e3fdf7c5877547b` with independent probe commit `f1a5762c80b3b1de7056a69a386230cb5d0ed118` at `25777ffdf501c2ba5ce0254967ff1a3d5ed4d602`. All combined verification ran in `E:/cropsim_wt/sp-w1-verification` on branch `sp/w1-verification`. The additional fallback and archived-budget regressions are in test-only commit `b3916380b485c9dcfab81e0dfcf1b9522d7e83fa`. Both were run against the older `d2a8c24e03aa` CLI before building the corrected runtime. The resumed maize lateral root differed from the uninterrupted day-14 root, and the original day-10 legacy checkpoint failed to reopen at its advertised 5,520-byte budget. Both probes passed against the corrected runtime. The version and outcomes are recorded in `differential-wave0-version.json`, `differential-wave0.log`, and `differential-wave1.log` under `E:/cropsim/out/logs/sp-w1-verification`.

The MSVC compiler reported 19.51.36263.0. The CLI reports a clean Release runtime at `b3916380b485`, whose native source is identical to the combined `25777ff`. CMake used the installed dependency prefix in read-only mode. The configure warning that `VCPKG_MANIFEST_FEATURES` was unused is expected with manifest installation disabled. The isolated native build and all 101 CTest cases passed, including all four independent C++ tests. Logs `built-source.txt`, `verified-runtime.json`, `msvc-configure.log`, `msvc-build.log`, `msvc-ctest.log`, and `msvc-ctest.xml`.

```powershell
Set-Location E:/cropsim_wt/sp-w1-verification
. E:/cropsim/scripts/devshell.ps1
$worktreeRoot = 'E:/cropsim_wt/sp-w1-verification'
$logDir = 'E:/cropsim/out/logs/sp-w1-verification'
$env:CROPSIM_ROOT = $worktreeRoot
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$buildDir = "$worktreeRoot/out/build/msvc"
cmake --preset msvc -S $worktreeRoot -B $buildDir '-DVCPKG_MANIFEST_INSTALL=OFF' '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed'
cmake --build $buildDir --config Release --parallel 8
ctest --test-dir $buildDir -C Release --parallel 8 --output-on-failure --no-tests=error --output-junit (Join-Path $logDir 'msvc-ctest.xml')
$env:CROPSIM_NATIVE_EXE = "$buildDir/bin/Release/cropsim.exe"
& $env:CROPSIM_NATIVE_EXE version --json
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'E:/cropsim_wt/sp-w1-verification/tools/py'); import cropsim_tools, pathlib; assert pathlib.Path(cropsim_tools.__file__).is_relative_to('E:/cropsim_wt/sp-w1-verification/tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_baseline.py', '-q', '--runxfail', '-k', 'v2_detects_weather or v2_reopens_checkpoint']))"
```

Both legacy defect probes passed with `--runxfail` before removing their markers. Test-only commit `bdc8b5fa0be7672ababc95b3cfe1cf19694e441a` removed the two markers and their exception helper. The C++ tests and native binaries were unchanged by that cleanup. Log `legacy-probes-runxfail.log`.

```powershell
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'E:/cropsim_wt/sp-w1-verification/tools/py'); import cropsim_tools, pathlib; assert pathlib.Path(cropsim_tools.__file__).is_relative_to('E:/cropsim_wt/sp-w1-verification/tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_state.py', 'tools/py/tests/test_single_plant_baseline.py', '-q', '-rxXs']))"
```

At Python source commit `bdc8b5f`, both modules passed all 45 tests with no skips or expected failures in 57.21 seconds. The run covered the genuine legacy archive's offline continuation and exact-budget reopen, stale-weather rejection, newly written exact-budget reopen, the maize fallback-cache replay, all 27 retained named crop/variant cases, and all 1,572 frozen full-snapshot hashes. Logs `python-source.txt` and `python-state-baseline-final.log`.

## Release and ASan Debug checkpoint-budget parity

The legacy archive was written on MSVC Release and records a historical charge of 5,520 bytes. The budget test now opens the unmodified archive and compares its retained history with a fresh frame-equivalent run. It uses the fresh run's charge to test the exact bound and rejection one byte below it. The historical bound is tested separately against the active build's measured charge. Both binaries below report clean runtime `966b96bfcb1d`. The test uses CLI subprocesses with process-scoped crash-dialog suppression.

| Existing CLI | Fresh charge and exact-limit result | One byte short | Historical 5,520-byte limit | Targeted pytest |
| --- | --- | --- | --- | --- |
| MSVC Release | 5,344 bytes, reopens with identical history | Rejected with the bundle memory-budget diagnostic | Reopens with identical history | 1 passed in 0.33 s |
| MSVC ASan Debug | 5,712 bytes, reopens with identical history | Rejected with the bundle memory-budget diagnostic | Rejected with the bundle memory-budget diagnostic | 1 passed in 12.28 s |

```powershell
Set-Location E:/cropsim_wt/sp-w1-verification
. E:/cropsim/scripts/devshell.ps1
$env:CROPSIM_ROOT = 'E:/cropsim_wt/sp-w1-verification'
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$test = 'tools/py/tests/test_single_plant_state.py::test_genuine_legacy_checkpoint_reopens_at_its_original_advertised_budget'
foreach ($cli in @('E:/cropsim/out/install/msvc/Release/bin/cropsim.exe', 'E:/cropsim/out/build/msvc-asan/bin/Debug/cropsim.exe')) {
    $env:CROPSIM_NATIVE_EXE = $cli
    $artifacts = Join-Path $env:CROPSIM_ROOT ('out/budget-parity-' + [guid]::NewGuid().ToString('N'))
    & $cli version --json
    & $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'E:/cropsim_wt/sp-w1-verification/tools/py'); import cropsim_tools, pathlib; assert pathlib.Path(cropsim_tools.__file__).is_relative_to('E:/cropsim_wt/sp-w1-verification/tools/py'); raise SystemExit(pytest.main(sys.argv[1:]))" $test -q --basetemp $artifacts
}
```

CLI provenance, measured charges, and exit results are in `E:/cropsim/out/logs/sp-w1-verification/budget-parity-msvc-release*` and `E:/cropsim/out/logs/sp-w1-verification/budget-parity-msvc-asan-debug*`.
