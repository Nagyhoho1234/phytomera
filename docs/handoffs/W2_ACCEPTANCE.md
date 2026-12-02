# Wave 2 independent management and geometry acceptance

The acceptance branch is `sp/w2-acceptance` in `E:/cropsim_wt/sp-w2-acceptance`. The native test and shared reference fixture are in `f9f7ff36f1173f4dd4cbc4eef99ef383a1faa343`. The CLI checks are in `4aa52a654a8f4b339dc2cc1fbd4a9e508f81ea39`. The corrected combined test commit `0549879fdb3f8918bb895c746e44cac834d008e7` includes the management replay fix `47022528123f9dfec00decc71efed0f1038b79a5` and geometry tip `91447ad`. Production paths are owned by the feature branches.

## What the tests verify

- The seed-42 RX958 fixture provides an exploratory [D] reference for selecting eligible leaves, unopened trusses, fruit births and ripe fruit. Targets come from immutable reference frames. A fruit harvested after topping is found in a separate topped reference so earlier changes in organ births cannot shift the targeted identity. [Reference run specification](../../tests/data/single_plant/event_acceptance/rx958-reference.json)
- A partial opening prune removes one leaf and one cotyledon on a day when another leaf is born. Starting from the published opening graph and resolved parameters, the test independently calculates Beer–Lambert interception from remaining area and maintenance from remaining standing gDM. It compares with an otherwise identical closing prune and eventless control under explicit PAR, global radiation, and unequal water and nitrogen multipliers. Each day's standing, removed and harvested stocks are reconstructed from organ masses, and the S stock changes and cumulative ledger are checked in gDM.
- Across F, B and S, a ripe fruit is picked before its truss is removed. The subtree effect matches only still-attached stock, and later automatic harvest exports ripe fruit from the remaining plant. A separate same-day schedule checks that explicit harvest precedes automatic picking and each fruit contributes once. F/B retain procedural masses and zero resource fluxes. The S reference has genuinely resource-limited fruit. A pre-anthesis truss prune prevents descendants there while another opening truss bears fruit.
- Topping runs are split immediately before, on and after the top and the subsequent harvest. All replayed frames, daily hashes, the cursor, topping state, and final parameter records match a continuous run with embedded template and parameter data. Reordered declarations preserve the sorted plan. Same-day ancestor and target conflicts, repeated topping, duplicate event IDs, and a floating-point target ID are rejected. The codec rejects 12 independent mutations across schedule, history, organ flags, continuation, manifest and version. Empty and omitted schedules preserve full v1 trajectories across nine retained crop and variant combinations. [Independent CLI tests](../../tools/py/tests/test_management_acceptance.py)
- Native tests verify failed-day atomicity at the first fruit birth, when the candidate also resolves new parameters. Exact-budget reopen and two retries preserve the complete bundle. Raising only the execution budget after reopen commits both scheduled effects and the same new evidence as a continuous run. Invalid opening and late eligibility fail with the prior day committed and the same pending state on repeated attempts. Mesh reads at all four LODs expose the earlier triangles and organ classes for the picked fruit, cut leaf, truss and sibling, then exclude them at their respective committed boundaries. Those reads preserve the saved graph and subsequent continuation. [Independent C++ tests](../../tests/cpp/sim/test_management_acceptance.cpp)

## Before and after verification

The initial combined native build at `f9f7ff36f117`, with management `173289b`, passed 116/116 MSVC Release native cases. Against its immutable preview CLI, an earlier 64-case CLI and frozen baseline run returned 60 passes and four failures. Each failure was a successful resume of a deliberately corrupted bundle, with exit code 0 and a published output. The accepted mutations were a changed cumulative fresh harvest continuation, changed removed dry-matter metric, contradictory manifest plan order, and a downgrade to bundle v2 carrying management frame records after v3 metadata was stripped. The checked-in test matrix keeps ordinary rejection assertions.

The corrected runtime reports MSVC 19.51.36263.0 Release, ABI 0.1, clean Git provenance for `0549879fdb3f`. CTest passed 116/116, including the three independent native cases. The five Python suites passed 113/113 with zero skips, including all 32 independent acceptance cases, all 12 corruption cases and nine full v1/v2 parity runs. The frozen baseline matched all 1,572 daily hashes and retained the 27 named crop/parameter-set/variant combinations. Ruff passed for the new Python test file.

## Reproduction

Run from the acceptance worktree with PowerShell profiles disabled. The developer shell and the Python run apply process-scoped error-dialog suppression. The isolated build consumes the existing vcpkg prefix with installation disabled. The Python process imports the worktree package explicitly under the project venv. The owner C ABI test resolves the DLL from the installed executable directory.

```powershell
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_PYTHON = $script:PythonExe
cmake -S . -B ./out/build/msvc -G 'Ninja Multi-Config' '-DCMAKE_C_COMPILER=cl' '-DCMAKE_CXX_COMPILER=cl' '-DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake' '-DVCPKG_TARGET_TRIPLET=x64-windows-static' '-DVCPKG_HOST_TRIPLET=x64-windows' '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed' '-DVCPKG_MANIFEST_INSTALL=OFF' '-DCROPSIM_BUILD_TESTS=ON'
cmake --build ./out/build/msvc --config Release --parallel 10
cmake --install ./out/build/msvc --config Release --prefix ./out/install/combined-fixed
./out/install/combined-fixed/bin/cropsim.exe version --json
ctest --test-dir ./out/build/msvc -C Release --parallel 8 --output-on-failure --no-tests=error
. ./scripts/process_errors.ps1
$env:CROPSIM_NATIVE_EXE = Join-Path $env:CROPSIM_ROOT 'out/install/combined-fixed/bin/cropsim.exe'
& $script:PythonExe -I -X utf8 -c "import pathlib, sys, pytest; sys.path.insert(0, 'tools/py'); import cropsim_tools; assert pathlib.Path(cropsim_tools.__file__).resolve().is_relative_to(pathlib.Path('tools/py').resolve()); raise SystemExit(pytest.main(['tools/py/tests/test_management_acceptance.py', 'tools/py/tests/test_management_events.py', 'tools/py/tests/test_single_plant_baseline.py', 'tools/py/tests/test_single_plant_state.py', 'tools/py/tests/test_run_spec_contract.py', '-v']))"
& $script:PythonExe -I -m ruff check tools/py/tests/test_management_acceptance.py
```

Logs and JUnit results are under `E:/cropsim_wt/sp-w2-acceptance/out/logs/sp-w2-acceptance`. The `preview-` prefix retains the pre-fix failure. The `exact-` prefix holds the corrected build, runtime, native and CLI results. This acceptance run uses MSVC Release. The integrated compiler, sanitizer and application matrix is the coordinator's release gate.
