# Wave 1 SP-02 native state handoff

Branch `sp/w1-state`, isolated worktree `E:\cropsim_wt\sp-w1-state`. Started from `311b1512e1d24dd09154d96be648bd2fd84bb142` with frozen v1 run contracts and the Wave 0 baseline.

## Implementation

| Commit | Change |
|---|---|
| `06949dd6021279f89fa708e858f23d60f1d381f0` | Extracted clocks, organ initiation and potential growth, mass realization, and committed-day and v2 checkpoint storage. Staged continuation and parameter evidence per day until successful commit. |
| `7629237` | Rejects a stale supplied environment hash in legacy v2 bundles and accepts original embedded weather. |
| `eb97ee2` and `f16cd55` | Unifies logical per-day charges in live commit and decode. The normal empty initializer keeps its historical zero charge, and populated imported day-zero frames carry their charge. |
| `0b1111f` | Restores caller-selected Unicode literature after Visual Studio DevShell and supplies the project path when unset. |
| `09ceabd` | Restores validated first-resolved fallback values from existing parameter provenance. Explicit crop-template values go through the normal range and unit checks before accepting a matching cache entry. |
| `725c8f6f102d072dbae515681e3fdf7c5877547b` | Reads optional leaf-clock metadata safely while using the existing crop-specific development fallback. |

Owned changes are in `core/include/cropsim/sim/simulation.hpp`, `core/src/sim/{simulation,development,resources,state}.cpp`, `core/src/sim/simulation_detail.hpp`, `scripts/test.ps1`, `tests/cpp/sim/test_state_accounting.cpp`, and the two state documents. CMake picked up the new sources through the existing module glob. The C ABI, run-spec schemas, crop data, rendering, daily ordering, and successful day snapshots retain the existing definitions. No scientific parameters or event schedules were introduced.

The logical day-store charge uses the active build's native sizes and committed organ count, so it is independent of growth and decode container capacity. Canonical day zero stays outside the budget. Reload recomputes charges instead of using an old manifest's byte counter. State bytes can therefore differ across builds or migrations while day snapshots and continuation remain comparable. Missing historic `used_si_value` fields still load and resolve on use. A stored effective number with a known template parameter must agree with the effective template. [State ownership and codec notes](../SINGLE_PLANT_STATE.md)

## Commands and logs

The project venv and compiler shell were used with PowerShell profiles disabled. The DevShell process-error helper suppresses Windows dialogs and preserves command output and status. Configure and install explicitly used the isolated worktree. The existing vcpkg installation was consumed with manifest install disabled.

```powershell
Set-Location E:/cropsim_wt/sp-w1-state
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
cmake -S . -B ./out/build/msvc -G 'Ninja Multi-Config' '-DCMAKE_C_COMPILER=cl' '-DCMAKE_CXX_COMPILER=cl' '-DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake' '-DVCPKG_TARGET_TRIPLET=x64-windows-static' '-DVCPKG_HOST_TRIPLET=x64-windows' '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed' '-DVCPKG_MANIFEST_INSTALL=OFF'
cmake --build ./out/build/msvc --config Release --parallel 10
cmake --install ./out/build/msvc --config Release --prefix ./out/install/msvc/Release
./out/install/msvc/Release/bin/cropsim.exe version --json
ctest --test-dir ./out/build/msvc -C Release --parallel 8 --output-on-failure --no-tests=error
```

```powershell
. ./scripts/env.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_NATIVE_EXE = Join-Path $env:CROPSIM_ROOT 'out/install/msvc/Release/bin/cropsim.exe'
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_baseline.py', '-q', '--runxfail', '-k', 'test_v2_detects_weather or test_v2_reopens_checkpoint']))"
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_baseline.py', '-q', '-k', '(test_retained_named_set_and_variant and (rx958_managed_reference or bintje or modern_hybrid)) or test_saved_precontract_weather_bundle or test_resume_after_crop_specific_event']))"
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_run_spec_contract.py', '-q']))"
```

Logs are under `E:\cropsim_wt\sp-w1-state\out\logs\sp-w1-state\`. The extraction build identified clean MSVC Release `06949dd60212` and passed 92 CTest cases. The full baseline Python module passed 32 cases, including all 1,572 frozen day hashes, and reproduced the two known defects as strict expected failures. See `extraction-version.json`, `extraction-ctest.log`, and `extraction-baseline.log`.

The reviewed build identified clean MSVC Release `725c8f6f102d` with ABI 0.1. All 97 CTest cases passed, including historical and canonical-day-zero replay, populated day-zero budget refusal, maize fallback continuity, tampered cache refusal, and omitted optional clock fields. Both legacy defect probes passed with their existing Wave 0 markers disabled only for those two probes. See `reviewed-version.json`, `reviewed-ctest.log`, `reviewed-ctest.xml`, and `reviewed-legacy-defects.log`.

The same installed executable passed 13 selected baseline cases, including all nine frozen trajectories and all 1,572 hashes, one portable historical v2 case, and three crop-specific resume boundaries. The v1 Python module passed all 24 cases. Both commands exited 0 with no skips. See `reviewed-baseline-targeted.log` and `reviewed-v1-python.log`. `git diff --check` passed.

The test-runner environment check parsed `scripts/test.ps1` and executed its exact capture and restore assignments around a real DevShell setup. The selected custom Unicode addendum path stopped resolving at DevShell import, then resolved after restoring the captured value. With the variable unset, the assignments selected the project literature directory. See `test-runner-path.log`.

Independent W1 regression tests and their removal of Wave 0 expected-failure markers live on the separate testing branch. Coordinator-created integration verification combines the two branches. C# and broader compiler, sanitizer, and Unity matrices are outside these isolated owner checks.

## Integrated compiler and sanitizer run

The native state and independent tests were merged on clean main at `966b96bfcb1dc626b7bd386089eb9988399b8973`. All three installed binaries identified this exact clean revision and ABI 0.1. The checks used PowerShell with profiles disabled and process-scoped crash dialog suppression. The editor released its read-only MSVC DLL dependency before that DLL was rebuilt.

```powershell
Set-Location E:/cropsim
. ./scripts/env.ps1
powershell -NoProfile -File ./scripts/build.ps1 -Preset clang -Config Release
powershell -NoProfile -File ./scripts/test.ps1 -Preset clang -Config Release -Jobs 8
powershell -NoProfile -File ./scripts/build.ps1 -Preset msvc-asan -Config Debug
powershell -NoProfile -File ./scripts/test.ps1 -Preset msvc-asan -Config Debug -Jobs 8
powershell -NoProfile -File ./scripts/build.ps1 -Preset msvc -Config Release
powershell -NoProfile -File ./scripts/test.ps1 -Preset msvc -Config Release -Jobs 8 -Python
```

| Configuration | Result at `966b96b` |
|---|---|
| clang-cl 23.1.7 Release | 101/101 CTest passed. The installed CLI separately matched all 1,572 daily hashes across nine F/B/S trajectories. |
| MSVC 19.51.36263.0 AddressSanitizer Debug | 98/99 CTest passed. The historical-budget test failed at its artificially imposed Release charge. The failure was a normal budget exception. |
| MSVC 19.51.36263.0 Release | 100/101 CTest passed. The scanner read after successful job wait returned `CS_E_BUSY`. All 265 Python checks passed with no skips or expected failures. |

The genuine pre-contract weather checkpoint at its configured budget reopened under both Release and Debug with identical frames and continuation. Its recorded historical live charge is 5,520 bytes. The current charge is 5,344 bytes on Release and 5,712 bytes on ASan Debug. An isolated layout probe reported Release `sizeof(Day)=248`, `sizeof(Organ)=176` and Debug 272 and 184. The test only correction `f2fe3428e7928a331882601c87b6937e603fa68a` asserts the charge from the fixture's ten charged days, sixteen organ records, and 48 encoded event bytes. It checks the original bundle, the current exact budget, one byte below the current budget, and the historical recorded charge under the active layout.

The scanner worker originally published terminal status while holding its scanner lock. The simulation worker had the same ordering for its own lock. The writers also notified the condition variable without using the mutex that guards waiter setup. In `ca027df92daecaac7846e2b32a6ddb39d86b711c`, both workers compute the result under the target lock and release that lock before publishing final progress, error, and status under the job mutex. The regression checks immediate observation after both wait and terminal-status polling for scanner and simulation jobs. The original MSVC CTest captured the race. A focused Python probe against the same installed binary ran 2,048 scanner and 2,048 simulation reads without a standalone recurrence.

Original matrix logs live under `E:\cropsim\out\logs\sp-w1-integrated\`. Each toolchain has build, installed version, CTest transcript, and CTest XML logs, with separate Python XML for MSVC. `clang-release-frozen.log` records the nine exact cases. `asan-exact-budget-diagnosis.log` and `state-layout-probe.log` give the measured layout and replay results. `msvc-release-async-race-before.log` records the focused pre-fix probe.

Both corrections were built and installed in `sp/w1-state`. The two isolated CLIs reported clean `ca027df92dae`. Seven focused tests passed on MSVC Release and seven on MSVC ASan Debug. These covered the historical checkpoint budget, immediate wait and status reads, scanner leases, asynchronous simulation, cancellation during context destruction, propagated job errors, and v1 ABI preflight. The Release immediate-read regression also passed 20 consecutive executions, each with 64 scanner jobs and 64 simulation jobs. Logs are under `E:\cropsim_wt\sp-w1-state\out\logs\sp-w1-state\matrix-fix\`.

The isolated builds used the prior explicit CMake source and vcpkg arguments with local build and install directories. The Debug build set `-DCROPSIM_ASAN=ON`. The targeted commands used the two installed configurations and the following filter.

```powershell
$filter = 'SP02 historical v2 checkpoint|Terminal asynchronous jobs release|Scanner ABI returns|Asynchronous simulation finishes|Context destruction cancels|Async job errors|V1 ABI validates'
ctest --test-dir ./out/build/msvc -C Release --parallel 4 --output-on-failure --no-tests=error -R $filter
ctest --test-dir ./out/build/msvc-asan -C Debug --parallel 4 --output-on-failure --no-tests=error -R $filter
ctest --test-dir ./out/build/msvc -C Release --output-on-failure --no-tests=error -R 'Terminal asynchronous jobs release their target before readers' --repeat until-fail:20
```

## Corrected Wave 1 integrated gate

The final native matrix was rebuilt on clean main at `171e71d9386717d40899e70a3ef221aa75f48a3d`. All installed CLI manifests identify this revision as clean, with ABI 0.1. The ordinary MSVC Release DLL was installed and verified before the editor used it read-only. Its SHA-256 is `820c88c8ce0c7c2f3fbe459f77f3b6716f45ce69d6af84e609d812a976e3a8e0`. Clang Release and ASan Debug used separate build and install directories.

```powershell
Set-Location E:/cropsim
. ./scripts/env.ps1
powershell -NoProfile -File ./scripts/build.ps1 -Preset msvc -Config Release
powershell -NoProfile -File ./scripts/test.ps1 -Preset msvc -Config Release -Jobs 8
powershell -NoProfile -File ./scripts/build.ps1 -Preset clang -Config Release
powershell -NoProfile -File ./scripts/test.ps1 -Preset clang -Config Release -Jobs 8
powershell -NoProfile -File ./scripts/build.ps1 -Preset msvc-asan -Config Debug
powershell -NoProfile -File ./scripts/test.ps1 -Preset msvc-asan -Config Debug -Jobs 8
```

The installed-binary Python check selected the generated ABI tests, all independent state tests, the nine frozen trajectories, the two legacy defect probes, and offline legacy bundle replay. It used the project venv in isolated mode, the main Python package, and the final MSVC Release CLI and DLL.

```powershell
. ./scripts/env.ps1
$env:CROPSIM_ROOT = 'E:\cropsim'
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_NATIVE_EXE = 'E:\cropsim\out\install\msvc\Release\bin\cropsim.exe'
& $script:PythonExe -I -X utf8 -c "import pathlib, sys, pytest; sys.path.insert(0, 'E:/cropsim/tools/py'); import cropsim_tools; assert pathlib.Path(cropsim_tools.__file__).resolve().is_relative_to(pathlib.Path('E:/cropsim/tools/py').resolve()); tests = ['tools/py/tests/test_native_generated.py', 'tools/py/tests/test_single_plant_state.py', 'tools/py/tests/test_single_plant_baseline.py']; selection = 'test_native_generated or test_single_plant_state or (test_retained_named_set_and_variant and (rx958_managed_reference or bintje or modern_hybrid)) or test_v2_detects_weather or test_v2_reopens_checkpoint or test_saved_precontract_weather_bundle'; raise SystemExit(pytest.main(tests + ['-v', '-k', selection, '--junitxml=out/logs/sp-w1-final/msvc-release-python-targeted.xml']))"
```

| Check on `171e71d` | Result |
|---|---|
| MSVC 19.51.36263.0 Release CTest | 102 passed |
| clang-cl 23.1.7 Release CTest | 102 passed |
| MSVC 19.51.36263.0 AddressSanitizer Debug CTest | 100 passed |
| Installed MSVC Release Python target selection | 31 passed with no skips, including all 1,572 frozen day hashes |

Every command exited 0 and the main checkout remained clean at the tested revision. The previously failing scanner read and historical-budget tests passed on every native configuration. The ASan configuration omits the two Python-driven CTest entries through its existing registration guard. The separate 265-test full Python result applies to `966b96b`. The table above records the targeted installed-binary results at the corrected merge.

Logs under `E:\cropsim\out\logs\sp-w1-final\` contain the three build and CTest transcripts, installed CLI provenance JSON, and CTest XML. Python selection and results appear in `msvc-release-python-targeted.log` and its XML. The installed Release DLL hash is in `msvc-release-dll-sha256.txt`.
