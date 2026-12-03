# Independent A2-008 internode verification

The verification worktree `E:/cropsim_wt/sp-w4-kernel-tests` built clean commit `e11774122722051b62cbc13ef7687e8a666f8ca8`. Its production files match source candidate `9f31f82d51f6607bb9887fd98fcc47c363fc9fcf` byte for byte. The verification commit also includes the two independent test files. The contract is frozen at `d1eb68a` and source-derived implementation was admitted at `bdc04ed`. [Resolved contract](../science/W4_RESOLVED_CONTRACT.md)

## Independent checks

- Eight Catch2 cases use the closed-form quadratic special case, the independently generated Decimal Twiggy Red reference and direct geometry controls at 0, 1 and 100 mg. They check prescribed supply and reserve carryover, proportional allocations at unequal sink strengths, thermal crossing and maturation, loss of unmet potential, seedling headroom, both material balances and repeated identical outputs. Rank-5 and rank-6 geometry responds to realized structural mass. Equal thermal exposure telescopes to the same potential increment, while changing supply timing can alter realized mass. [Decimal reference](../../research/wave4/potential_reference.json)
- The numeric checks reject invalid bounds, duplicate IDs, all nonfinite inputs, overflow and rounded-away thermal, potential or structural changes. A quadratic at age `2^54` with a one degree-day advance would gain `1 - 2^-55` mg, but its closing age cannot represent the advance. Another quadratic, ending at age 2 with `Wmax = 2^106`, retains a 1 mg final increment even when both endpoint masses round together. Finite allocation controls cover ratios liable to intermediate overflow and underflow.
- The CLI suite checks JSON output and field units, exact uint32 IDs including both endpoints, repeated ranks, malformed input, usage and file errors, continuation across two days, provenance and scientific limits. A replay of identical input emits the same JSON. Rerunning from `next_step` only requires the next day's temperature and supply.

## Tested CLI

```powershell
& 'E:/cropsim_wt/sp-w4-kernel-tests/out/install/msvc/Release/bin/cropsim.exe' research-a2-008-internode 'E:/cropsim_wt/sp-w4-kernel-tests/examples/research/a2_008_internode_v1.json'
```

The installed MSVC 19.51.36263.0 Release CLI reports ABI `0.1`, CropSim `0.1.0`, clean source `e11774122722` and AddressSanitizer disabled. The checked-in example returned thermal age 240 °C d, 6.945197569413265 mg structural gain and 9.929463524350766 mg CH₂O in closing reserve. Output is saved as `installed-msvc-example.json` in the verification log directory.

| Installed binary | SHA-256 |
| --- | --- |
| `cropsim.exe` | `6ce51807f4f0ccd882be8d0a2aa005db56d56e96ec215635fb46d8cbc8697d04` |
| `cropsim_native.dll` | `0685939adba07596200711ac54b12dba5fdb926dadcbaba2c8349f67404baa2c` |

## Results

| Check | Passed | Elapsed |
| --- | ---: | ---: |
| MSVC 19.51.36263.0 Release CTest | 128 / 128 | 2.37 s |
| clang-cl 23.1.7 Release CTest | 128 / 128 | 2.90 s |
| MSVC 19.51.36263.0 AddressSanitizer Debug CTest | 126 / 126 | 293.90 s |
| Focused MSVC Release CLI Python | 28 / 28 | 1.60 s |
| Full MSVC Release Python | 378 / 378 | 185.09 s |

Each compiler configuration reported clean verifier commit `e11774122722` and passed all 693 assertions across eight research cases. The final CTest and pytest reports have no failures or skips. The ASan preset omits `capi.smoke_ctypes` and `cli.unicode_paths` at registration. Both ran in the two Release configurations. AddressSanitizer emitted no findings.

The first Release attempt exposed an ambiguous test-local name and a DLL path that pointed at an install before it existed. The final runner selects the built DLL during CTest and the installed DLL during Python. An extra `/WX` flag in the first ASan build promoted existing `C4702` warnings in the management and state tests. The ASan run uses the repository preset's warning policy. Both Release builds treat warnings as errors.

Logs and JUnit reports are in `E:/cropsim_wt/sp-w4-kernel-tests/out/logs/w4-kernel-tests`. The main MSVC installation's DLL SHA-256 stayed `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`. The native build slot was released after the matrix.

## Reproduction

Use PowerShell with profiles disabled. `devshell.ps1` loads the compiler environment and applies process-local Windows crash dialog suppression. Build directories and the MSVC Python install are under this verification worktree. The shared vcpkg prefix supplies existing dependencies with manifest installation disabled.

```powershell
Set-Location E:/cropsim_wt/sp-w4-kernel-tests
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$logs = Join-Path $env:CROPSIM_ROOT 'out/logs/w4-kernel-tests'
New-Item -ItemType Directory -Force $logs | Out-Null
$targets = @(
  @{ Name='msvc'; Config='Release'; Compiler='cl'; Asan='OFF'; Werror='ON' },
  @{ Name='clang'; Config='Release'; Compiler='clang-cl'; Asan='OFF'; Werror='ON' },
  @{ Name='msvc-asan'; Config='Debug'; Compiler='cl'; Asan='ON'; Werror='OFF' }
)
foreach ($target in $targets) {
  $build = "./out/build/$($target.Name)"
  $prefix = "$($target.Name)-$($target.Config.ToLowerInvariant())"
  cmake -S . -B $build -G 'Ninja Multi-Config' "-DCMAKE_C_COMPILER=$($target.Compiler)" "-DCMAKE_CXX_COMPILER=$($target.Compiler)" '-DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake' '-DVCPKG_TARGET_TRIPLET=x64-windows-static' '-DVCPKG_HOST_TRIPLET=x64-windows' '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed' '-DVCPKG_MANIFEST_INSTALL=OFF' '-DCROPSIM_BUILD_TESTS=ON' "-DCROPSIM_WERROR=$($target.Werror)" "-DCROPSIM_ASAN=$($target.Asan)"
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  cmake --build $build --config $target.Config --parallel 10
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  $env:CROPSIM_NATIVE_DLL = Join-Path $env:CROPSIM_ROOT "out/build/$($target.Name)/bin/$($target.Config)/cropsim_native.dll"
  ctest --test-dir $build -C $target.Config --parallel 8 --output-on-failure --no-tests=error --output-junit (Join-Path $logs "$prefix-ctest.xml")
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  & "$build/bin/$($target.Config)/cropsim_tests.exe" '[a2-008-internode]'
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  & "$build/bin/$($target.Config)/cropsim.exe" version --json
}
```

```powershell
$install = Join-Path $env:CROPSIM_ROOT 'out/install/msvc/Release'
cmake --install ./out/build/msvc --config Release --prefix $install
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_NATIVE_EXE = Join-Path $install 'bin/cropsim.exe'
$env:CROPSIM_NATIVE_DLL = Join-Path $install 'bin/cropsim_native.dll'
$env:CROPSIM_CLI = $env:CROPSIM_NATIVE_EXE
& $script:PythonExe -I -X utf8 -c "import sys,pytest; sys.path.insert(0,'tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_research_internode_cli.py','-q','-rs','--junitxml=out/logs/w4-kernel-tests/python-research-cli.xml']))"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $script:PythonExe -I -X utf8 -c "import os,pathlib,sys,pytest; sys.path.insert(0,'tools/py'); import cropsim_tools; assert pathlib.Path(cropsim_tools.__file__).resolve().is_relative_to(pathlib.Path('tools/py').resolve()); assert pathlib.Path(os.environ['CROPSIM_LITERATURE']).is_dir(); assert pathlib.Path(os.environ['CROPSIM_NATIVE_DLL']).is_file(); raise SystemExit(pytest.main(['tools/py/tests','-q','-rs','--junitxml=out/logs/w4-kernel-tests/python-full.xml']))"
```

The full Python run uses the installed DLL at the location the generated ABI check looks up. It also checks the real literature corpus, the 27 retained named crop and variant combinations, and all 1,572 frozen legacy daily hashes across nine trajectories. The unit and source oracles establish the experiment's arithmetic and resource accounting. Empirical geometry, whole-plant source-run equivalence and use as an integrated cultivar profile require separate evidence and admission.
