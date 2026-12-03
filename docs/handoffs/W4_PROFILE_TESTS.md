# Independent prescribed W4 profile verification

The verification worktree built clean revision `cdb483d684320899419530f23427e4c3c80f768c`. Production source, build rules and crop data match source-owner candidate `29e0d448b542c34d0ebb04de05962f4563bf851b`. The admitted profile contract is `bf7ee09` with the strict-deficit carry amendment `fe64e36`. [Profile contract](../science/W4_PROFILE_INTEGRATION_CONTRACT.md)

## Independent controls

Nine native profile cases use explicit synthetic fixtures and the analytic one-patch conversion and quadratic internode controls. The heterogeneous fixture supplies distinct patch intensities in separated intervals, checks a time split at identical light, and supplies two equal carbohydrate demands with different conversion costs. The tests verify opening-state feedback at both thresholds and at extreme binary64 capacities. They check maintenance independently from reserve-supported growth, source deactivation, invariant descriptors, geometry read from realized structure, thermal crossing and zero demand in the cold. The ledger checks reconcile daily gross, maintenance, net input and withdrawals, with independent sums of patch gross, organ debits and structural gains.

The full two-day fixture preserves the admitted inputs. The strict deficit leaves an observable 2⁻⁵² mg CH₂O roundoff diagnostic on day one and carries zero stock, making day two's dark interval representable. Separate controls preserve the 2⁻⁵² mg remainder when demand ties rounded supply and 2⁻⁵¹ mg when supply is strictly higher. Two equal sinks with available stock of five minimum-subnormal units leave one unit after allocating four. That remainder exceeds the relative reconciliation limit and stays in reserve. The guard cases also exercise zero availability, actual lost structural gain, cumulative overflow and precision loss in a positive stock or counter.

The CLI harness checks every restart cut, exact canonical snapshots and hashes, altered records and hashes, strict input typing and duplicate members, unsupported versions, legacy relative-template resolution, and atomic replacement. A late overflow preserves an existing checkpoint byte for byte, and a failed replacement removes staging output. The tests use Unicode input and output paths. The two grids and their arithmetic expectations live in `tests/data/single_plant/w4_profile/`.

## Results

| Check | Passed | Elapsed |
| --- | ---: | ---: |
| MSVC 19.51.36263.0 Release CTest | 145 / 145 | 3.57 s |
| clang-cl 23.1.7 Release CTest | 145 / 145 | 3.50 s |
| MSVC 19.51.36263.0 AddressSanitizer Debug, profile, research and CLI | 25 / 25 | 7.73 s |
| Full MSVC Release Python | 420 / 420 | 172.12 s |

Both Release builds used warnings as errors. All three native configurations passed 1,463 focused assertions in nine profile and fifteen research cases. The CLI harness contributes one CTest entry with seven test methods and includes the shared legacy run path in the targeted ASan run. AddressSanitizer produced no findings. Python had zero skips and exercised generated ABI agreement, 34 baseline checks, both standalone research commands and all 27 retained named crop and variant combinations. All 1,572 frozen legacy hashes matched across nine historical trajectories.

Numeric fixture values use the contract tolerances. The positive closing age can print as `3.999999999999999` for an ideal four degree-days. Uninterrupted and resumed canonical output on the same build compares exactly. Configures, builds, CLI results, JUnit and `dumpbin` output are under `E:/cropsim_wt/sp-w4-profile-tests/out/logs/w4-profile-tests`. The native build slot was released after the matrix.

## Verified example and binary identity

```powershell
$verified = 'E:/cropsim_wt/sp-w4-profile-tests/out/install/msvc/Release/bin/cropsim.exe'
$scenario = 'E:/cropsim_wt/sp-w4-profile-tests/examples/research/w4_profile_v1.json'
& $verified run $scenario --days 2 --hash-every-day --out w4-whole.csrun
& $verified run $scenario --days 1 --hash-every-day --out w4-prefix.csrun
& $verified run w4-prefix.csrun --days 2 --hash-every-day --out w4-resumed.csrun
```

The checked-in example integrates 1.0805335200000001 mg CH₂O of gross leaf source on day one and allocates 3 mg CH₂O to the internode. After day two the leaf is inactive, the internode contains 3 mg structural dry matter and reserve is zero. Day-two unpaid maintenance is 1 mg CH₂O. Every split after day zero, one or two produced the same bundle bytes as the uninterrupted run, SHA-256 `ff702da0e96e7f6e73daab4b3216dd586eda4bb7d4c575a47edcab30a4eeaa03`.

The installed CLI reports MSVC 19.51.36263.0 Release, ABI `0.1`, CropSim `0.1.0`, and clean source `cdb483d68432`. `dumpbin /exports` confirmed identical names and ordinals for all 93 DLL exports, including 45 CropSim `cs_` C ABI exports and 48 LASzip exports. The main MSVC installation's DLL still hashes to `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`.

| Installed binary | SHA-256 |
| --- | --- |
| `cropsim.exe` | `96e57236c445a3e2f8c9ff33042b9446dbc12f56bea051a089abb83ed50cce23` |
| `cropsim_native.dll` | `f0095d81743c0a63622976d19138d59ed4976ad1c61514e80817588f2aa822ef` |

## Reproduction

Use PowerShell with profiles disabled. `devshell.ps1` loads the tools and sets process-local error dialog suppression. Build directories and install paths are isolated. Manifest installation is disabled and vcpkg uses the existing shared dependency prefix.

```powershell
Set-Location E:/cropsim_wt/sp-w4-profile-tests
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$logs = Join-Path $env:CROPSIM_ROOT 'out/logs/w4-profile-tests'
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
  $buildArgs = if ($target.Asan -eq 'ON') { @('--target','cropsim_tests','cropsim') } else { @() }
  cmake --build $build --config $target.Config --parallel 10 @buildArgs
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  $testArgs = if ($target.Asan -eq 'ON') { @('-R','^unit\.(W4 profile|A2-008)|^cli\.w4_profile$') } else { @() }
  if ($target.Asan -eq 'OFF') {
    $env:CROPSIM_NATIVE_DLL = Join-Path $env:CROPSIM_ROOT "out/build/$($target.Name)/bin/$($target.Config)/cropsim_native.dll"
  }
  ctest --test-dir $build -C $target.Config --parallel 8 --output-on-failure --no-tests=error --output-junit (Join-Path $logs "$prefix-ctest.xml") @testArgs
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  & "$build/bin/$($target.Config)/cropsim_tests.exe" '[w4-profile],[a2-008-leaf-source],[a2-008-internode]'
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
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
& $script:PythonExe -I -X utf8 -c "import sys,pytest; sys.path.insert(0,'tools/py'); raise SystemExit(pytest.main(['tools/py/tests','-q','-rs','--junitxml=out/logs/w4-profile-tests/python-full.xml']))"
```

The synthetic accounting tests establish a prescribed leaf-to-internode stock and flux experiment. Whole-plant reproduction, canopy optics, cultivar calibration, integration into production profiles and biological validation require their separate evidence and admission.
