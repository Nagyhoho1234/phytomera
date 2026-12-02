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

The two strict Wave 0 defect probes for stale embedded weather and exact-budget v2 reload are still marked as expected failures. The genuine saved legacy weather artifact still tests successful offline resume. After the native correction is available, verify the new C++ tests, activate both legacy defect probes as ordinary assertions, and rerun them and the frozen baseline against the corrected binary. [Wave 0 defect reproductions](W0_BASELINE.md)
