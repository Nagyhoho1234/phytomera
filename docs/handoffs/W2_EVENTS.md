# Wave 2 SP-03 native management handoff

Branch `sp/w2-events`, worktree `E:\cropsim_wt\sp-w2-events`, based on clean `9e479dc2b019992645cf91efbbb46ee28e71fd3f`. The v2 event contract and exploratory day-43 tomato fixture were shared with the editor owner before native execution was built. [Event contract](../SINGLE_PLANT_EVENTS.md)

| Commit | Implementation |
|---|---|
| `173289bcb51b492e201c1e883b39c601a1283342` | Adds v2 shape and schedule validation, ordered tomato topping/pruning/harvest, mass-ledger accounting and a v3 continuation codec. Keeps the existing forcing and daily state transaction. |
| `47022528123f9dfec00decc71efed0f1038b79a5` | Checks v3 history against executed graph states, final counters, per-day organ stocks and S closure, rejects management-history downgrades, and verifies CLI/C ABI portable replay. |

Production changes are in `core/include/cropsim/sim/simulation.hpp`, `core/src/sim/{config,development,management,resources,simulation,state}.cpp`, `core/CMakeLists.txt`, `data/schema/run_spec_v2.schema.json`, and `tools/py/cropsim_tools/run_spec.py`. The `cli/src/cmd_simulation.cpp` and `capi/src/cs_sim.cpp` changes recognize the v3 bundle through existing entry points. Tests are `tests/cpp/sim/test_management_events.cpp`, the unsupported-version value update in `tests/cpp/sim/test_run_spec_contract.cpp`, `tools/py/tests/test_management_events.py`, and `tests/data/single_plant/events/rx958-top-and-prune.json`. The v1 schema, parameters, geometry, ABI signatures, and Unity code were kept outside this branch's changes.

V2 starts from the same crop models and forcing as v1. Scheduled management is limited to tomato. Primary-shoot topping arrests future node initiation and exports zero mass. Existing trusses continue initiation and ripening. Pruning keeps organ identities and applies to live leaves, cotyledons, or inflorescence subtrees. Harvest transfers an attached ripe fruit to the existing export pools. The source and maintenance calculations see post-prune opening tissue. The draft owns both phases, per-day event history, parameter evidence, continuation and cursor until committed. These actions introduce no extra model or source coefficient.

The initial preview passed the ordinary schedule and compatibility checks. Review at that revision found that a corrupt v3 continuation could inject fresh harvest, a frame could report a false removed stock, an advertised plan could disagree with the executed plan, and a coordinated downgrade could lose topping state. The follow-up validates the graph and ledger independently of the duplicated report fields. It compares final continuation totals and the schedule and cursor with committed evidence, and requires exact integer day and ID tags on management records. Genuine historical run-2 fixtures remain readable.

## Reproduction

Use the isolated worktree and PowerShell with profiles disabled. Scripts set process-scoped crash dialog suppression. Configure references the installed main vcpkg prefix with manifest installation disabled. Every output directory belongs to this worktree.

```powershell
Set-Location E:/cropsim_wt/sp-w2-events
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
cmake -S . -B ./out/build/msvc -G 'Ninja Multi-Config' '-DCMAKE_C_COMPILER=cl' '-DCMAKE_CXX_COMPILER=cl' '-DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake' '-DVCPKG_TARGET_TRIPLET=x64-windows-static' '-DVCPKG_HOST_TRIPLET=x64-windows' '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed' '-DVCPKG_MANIFEST_INSTALL=OFF'
cmake --build ./out/build/msvc --config Release --parallel 10
ctest --test-dir ./out/build/msvc -C Release --parallel 8 --output-on-failure --no-tests=error
cmake --install ./out/build/msvc --config Release --prefix ./out/install/preview-4702252
./out/install/preview-4702252/bin/cropsim.exe version --json
```

```powershell
. ./scripts/env.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_NATIVE_EXE = Join-Path $env:CROPSIM_ROOT 'out/install/preview-4702252/bin/cropsim.exe'
& $script:PythonExe -I -X utf8 -c "import pathlib, sys, pytest; sys.path.insert(0, 'tools/py'); import cropsim_tools; assert pathlib.Path(cropsim_tools.__file__).resolve().is_relative_to((pathlib.Path.cwd() / 'tools/py').resolve()); tests = ['tools/py/tests/test_run_spec_contract.py','tools/py/tests/test_management_events.py','tools/py/tests/test_single_plant_baseline.py']; selection = 'test_run_spec_contract or test_management_events or (test_retained_named_set_and_variant and (rx958_managed_reference or bintje or modern_hybrid)) or test_v2_detects_weather or test_v2_reopens_checkpoint or test_saved_precontract_weather_bundle'; raise SystemExit(pytest.main(tests + ['-v', '-k', selection, '--junitxml=out/logs/sp-w2-events/reviewed-python.xml']))"
& $script:PythonExe -I -X utf8 -m ruff check tools/py/cropsim_tools/run_spec.py tools/py/tests/test_management_events.py
```

Logs are under `E:\cropsim_wt\sp-w2-events\out\logs\sp-w2-events\`. The initial `candidate-*` logs record 14 focused native cases, all 108 native cases, 36 v1/event Python checks and 45 baseline/state checks against the immutable `preview-173289b` binary. The baseline run matched all nine F/B/S trajectories and 1,572 frozen day hashes. The preview path remains available to compare before/after behavior.

The corrected runtime reported clean `47022528123f`, MSVC 19.51.36263.0 Release, ABI 0.1. All 108 CTest cases passed, including original-order and descendant conflicts, starting stock effects, existing truss ripening after topping, separated harvest/removal, failure rollback, resume and corruption regressions. All 48 selected Python checks passed with no skips, including CLI and C ABI v3 replay, both legacy defect regressions, offline historical replay, and all 1,572 frozen hashes. Ruff and `git diff --check` passed. The `reviewed-*` files record the build, installed provenance, CTest and focused Python results.

The editor and independent verification owners can use the immutable corrected artifact at `E:\cropsim_wt\sp-w2-events\out\install\preview-4702252\bin\`. Neither the main build nor the earlier immutable preview was overwritten. Combined geometry, editor and independent acceptance belong to the separate integrated gate.
