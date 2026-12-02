# Wave 0 SP-01 contract handoff

Worker branch `sp/w0-contracts`, isolated worktree `E:\cropsim_wt\sp-w0-contracts`. Started from clean `487d65e`. Candidate implementation commit `29f4a2afa18fbae6780d946a79b0ad485099fdc9`. Freeze and integration belong to the coordinator.

## Changed paths

- `data/schema/run_spec.schema.json` and `data/schema/model_profile.schema.json` define the explicit version gate, curated profiles, forcing, crop options, and provenance.
- `core/CMakeLists.txt` embeds both schemas. `core/src/sim/config.cpp`, `core/include/cropsim/sim/simulation.hpp`, and `core/src/sim/simulation.cpp` validate and resolve the opt-in shape, provide forcing preflight, and append the v1 resolved-input manifest. The daily stepping algorithm and state structures are untouched.
- `capi/src/cs_sim.cpp` validates the v1 budget before a context cap and runs target coverage preflight before an async job is enqueued. `cli/src/cmd_simulation.cpp` lets native validation report the field path for a malformed v1 template selector. The C ABI signatures and layouts are unchanged.
- `tools/py/cropsim_tools/run_spec.py` provides canonical JSON preview. `tools/py/tests/test_run_spec_contract.py`, `tests/cpp/sim/test_run_spec_contract.cpp`, and `tests/capi/single_plant_contract_abi.cpp` exercise the contract and edge cases.
- `tests/data/single_plant/contracts/` holds three run specs, expected resolved fields, one CSV, and a rejected proposed-event example. `docs/SINGLE_PLANT_CONTRACT_V1.md` records units, applicability, replay, and proposed event order.

## Decisions and limits

- Canonical v1 exchange uses UTF-8 JSON with integer tokens for versions, calendar/count fields, hash bytes, seed, and budget. Existing unversioned native paths and v2 bundles keep their prior handling. The common native loader continues to parse YAML, and the Python v1 preview is JSON-only.
- Named profiles describe the existing F/B/S implementations. A base profile and explicit base variant must agree. Legacy group overrides remain available, including the whole-plant S budget when any group selects S. Template-only options and future generic actions are excluded from executable v1 controls.
- Proposed event ordering is a design record in the contract document. No scheduler, new model, new coefficients, or source/archive execution is included. The contract fixtures are exploratory or syntactic; they introduce no claimed biological measurements or adoption of new source evidence.
- The native JSON Schema validator represents integer bounds as signed 64-bit. The native code checks seed and budget exactly as unsigned 64-bit values, separate from the schema library, and shares the budget logic with the ABI. Python retains the full schema bounds directly.
- CSV paths resolve from the process working directory, whereas the CLI rebases the template relative to the spec. V1 accepts embedded weather rows with optional matching hash and prefers them over a simultaneous CSV path. Python validates the supplied document. Native code resolves external files, crop and clock compatibility, forcing coverage, and the weather hash.
- Coverage reaches the requested horizon capped by an earlier fixed management stop. It conservatively requires coverage through that bound for an unresolved maturity endpoint. A caller can request a covered prefix or supply a full horizon. An already-terminal run requires no additional forcing.
- Known legacy findings from the baseline worker include stale embedded weather hashes and exact memory-budget replay behavior. V1 checks embedded weather hashes and has a separately verified budget input gate. Existing v2 replay/accounting limitations lie outside this contract implementation.

## Reproduction and logs

Run all PowerShell commands with profiles disabled. Use the isolated worktree as the process working directory. Dot-sourcing the repository helper initializes the compiler environment and suppresses native error dialogs per process. Configure uses the existing preinstalled packages as read-only and writes all build, installation, and log artifacts to the isolated worktree.

```powershell
. .\scripts\devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
cmake -S . -B .\out\build\msvc -G 'Ninja Multi-Config' '-DCMAKE_C_COMPILER=cl' '-DCMAKE_CXX_COMPILER=cl' '-DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake' '-DVCPKG_TARGET_TRIPLET=x64-windows-static' '-DVCPKG_HOST_TRIPLET=x64-windows' '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed' '-DVCPKG_MANIFEST_INSTALL=OFF'
cmake --build .\out\build\msvc --config Release --parallel 10
cmake --install .\out\build\msvc --config Release --prefix .\out\install\msvc\Release
ctest --test-dir .\out\build\msvc -C Release --output-on-failure
```

```powershell
. .\scripts\env.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_NATIVE_EXE = Join-Path $env:CROPSIM_ROOT 'out/install/msvc/Release/bin/cropsim.exe'
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'tools/py'); raise SystemExit(pytest.main(['tools/py/tests','-q']))"
& $script:PythonExe -I -X utf8 -m ruff check tools/py/cropsim_tools/run_spec.py tools/py/tests/test_run_spec_contract.py
```

## Exact revision results

The commands above ran against clean runtime commit `29f4a2afa18fbae6780d946a79b0ad485099fdc9`. All final commands exited 0.

| Check | Result | Log under `E:\cropsim_wt\sp-w0-contracts\out\logs\` |
|---|---|---|
| MSVC configure, build, install | Success with MSVC 19.51.36263.0, local CLI and DLL installed | `w0-contracts-msvc-configure.log`, `w0-contracts-msvc-build.log`, `w0-contracts-msvc-install.log` |
| Installed binary provenance | Clean `29f4a2afa18f`, Release, ABI 0.1 | `w0-contracts-version.json` |
| Full native unit, ABI, CLI suite | 88 passed, including 8 v1 cases and the existing suite | `w0-contracts-msvc-full.log` |
| Full Python with explicit isolated installed CLI and local installed DLL | 220 passed, no skips, 44.06 s | `w0-contracts-python-full.log` |
| Ruff on both changed Python files | All checks passed | `w0-contracts-ruff.log` |
| Installed CLI run of the reduced-DM daily-weather fixture | Terminal day 3, resolved profile `reduced-dm/1` | `w0-contracts-cli-run.json`, bundle at `out/contract-run.json` |

The positive CLI command was `out/install/msvc/Release/bin/cropsim.exe run tests/data/single_plant/contracts/rx958-reduced-weather.json --days 3 --out out/contract-run.json`. The Python suite exercised native evidence and generated ABI agreement with the installed artifacts, including malformed-template path reporting. `git diff --check` passed. The baseline fixtures are maintained by the independent baseline worker and are verified with this contract after integration.

## Merged Wave 0 verification

The integrated verification checkout was clean `main` at `d2a8c24e03aabc906cd2dcadc561b2d4f4939829` before and after the suite. The installed CLI reported clean Git revision `d2a8c24e03aa`, MSVC 19.51.36263.0 Release, ABI 0.1. The build, installed artifact checks, and combined test script exited 0.

```powershell
Set-Location E:/cropsim
. ./scripts/env.ps1
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
powershell -NoProfile -File ./scripts/build.ps1 -Preset msvc -Config Release
./out/install/msvc/Release/bin/cropsim.exe version --json
powershell -NoProfile -File ./scripts/test.ps1 -Preset msvc -Config Release -Jobs 8 -Python -DotNet
```

- Native suite passed 92 tests, including the candidate contract, baseline compatibility, ABI, and CLI cases.
- Full Python passed 246 tests and reproduced the two strict expected failures. All nine frozen F/B/S trajectories matched their 1,572 daily reference hashes. The 27 named crop, parameter-set, and variant combinations passed. The only six skips were the external parameter-table checks.
- All 14 engine-free C# functional checks passed.
- Legacy v2 still accepts edited embedded weather with a stale hash and may refuse to reopen a checkpoint saved at its exact memory budget. The strict probes reproduced both defects. V1 weather integrity is covered by the passing contract tests.

The configured literature path existed before loading Visual Studio DevShell and did not resolve afterward. Restoring it after DevShell and explicitly selecting the installed main CLI and main Python package let all six skipped checks pass. The combined Python evidence is 252 passes and two expected failures.

```powershell
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = 'E:\cropsim'
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_NATIVE_EXE = 'E:\cropsim\out\install\msvc\Release\bin\cropsim.exe'
& $script:PythonExe -I -X utf8 -c "import pathlib, sys, pytest; sys.path.insert(0, 'E:/cropsim/tools/py'); import cropsim_tools; assert pathlib.Path(cropsim_tools.__file__).resolve().is_relative_to(pathlib.Path('E:/cropsim/tools/py').resolve()); raise SystemExit(pytest.main(['tools/py/tests/test_paramtable.py', '-q']))"
```

Logs under `E:\cropsim\out\logs\sp-w0-integrated\` include `msvc-release-build.log`, `msvc-release-version.json`, `msvc-release-test.log`, `msvc-release-ctest.xml`, `frozen-case-inventory.log`, `literature-environment.log`, and `msvc-release-paramtable-recheck.log`. This gate used MSVC Release and engine-free C# tests. Broader compiler, sanitizer, and Unity matrices remain later verification.
