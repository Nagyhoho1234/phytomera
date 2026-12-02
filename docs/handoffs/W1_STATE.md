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
