# Independent A2-008 leaf gross-source verification

The verification worktree built clean commit `f0739721c9944bf0e1026df1828357894dc1626f`. Production sources, build rules and data match corrected source candidate `46e4592adcff4aef5011b128b7de862d8035a0f4`. The underlying leaf contract and Decimal oracle were frozen at `ff4c859`.

The tests exercise the frozen leaf-source contract, including all five outputs for each of the 19 independent Decimal cases. They also check the low-light slope, saturation, inhibition, dark and zero-area/time controls, unit conversion, additive equal-light patches and nonlinear response under heterogeneous light. Extreme controls include overflowing intermediates with finite results, positive outputs that round away and subnormal rates that become normal amounts after area scaling. The unit-conversion controls require independent rounding of micromoles of CO₂, mg CO₂ and mg CH₂O. [Resolved leaf contract](../science/W4_LEAF_SOURCE_CONTRACT.md) [Decimal fixture](../../research/wave4/leaf_source_reference.json)

The native test composes the leaf and the accepted internode kernel through a test-only adapter. A gross 1.08053352 mg CH₂O pays 0.08053352 mg maintenance, leaving 1 mg net input. The internode kernel adds the separate 2 mg opening reserve and uses 3 mg CH₂O to gain 3 mg structural dry matter, with zero closing reserve within the balance tolerance. Five floor controls cover fully paid maintenance, exact exhaustion, shortfall, opening reserve in the dark and no requested maintenance. Whole-plant reproduction, optical forcing, cultivar calibration and empirical validation require separate evidence and admission. [Internode contract](../science/W4_RESOLVED_CONTRACT.md)

## Results

| Check | Passed | Elapsed |
| --- | ---: | ---: |
| MSVC 19.51.36263.0 Release CTest | 135 / 135 | 2.26 s |
| clang-cl 23.1.7 Release CTest | 135 / 135 | 2.99 s |
| MSVC 19.51.36263.0 AddressSanitizer Debug, leaf and internode | 15 / 15 | 0.34 s |
| Selected MSVC Release Python | 112 / 112 | 54.23 s |

Each compiler configuration passed all 1,036 assertions across seven leaf and eight internode cases. Both Release builds used warnings as errors. The targeted AddressSanitizer run used the same warning policy as the repository ASan preset and produced no findings. The Python selection had zero skips. It ran 42 leaf CLI cases, 28 internode CLI cases, 34 baseline cases, and eight generated ABI cases. The baseline includes all 27 retained named crop and variant combinations and all 1,572 frozen legacy daily hashes. The independent Python reproduction script separately verified the 19 cases against its 420-digit Decimal equation, plus 2,001 monotonic samples, five floor controls, 34 invalid inputs and four range failures.

The initial source `7597cd7` passed 135 preliminary MSVC checks. Additional probes identified falsely rejected results when the hyperbola denominator rounded at a subnormal midpoint. The final candidate passes the added alpha, convexity and harmonic midpoint regressions, including a true zero-rounding tie. An exploratory asymmetric case with light-limited rate three times the smallest positive double, saturation fifteen times that minimum, and convexity equal to the minimum reports two times the minimum as its potential. The mathematical nearest result is three times the minimum, one subnormal step higher. Its interval amount remains normal and agrees within the normal-value tolerance. The experiment preserves representable positive results and the contract's normal-value accuracy.

The JUnit reports and command logs are in `E:/cropsim_wt/sp-w4-leaf-tests/out/logs/w4-leaf-tests`. The canonical MSVC DLL hash remained `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`. The native build slot was released after the matrix.

## Tested CLI

```powershell
& 'E:/cropsim_wt/sp-w4-leaf-tests/out/install/msvc/Release/bin/cropsim.exe' research-a2-008-leaf-source 'E:/cropsim_wt/sp-w4-leaf-tests/examples/research/a2_008_leaf_source_v1.json'
```

The installed CLI reports MSVC 19.51.36263.0 Release, ABI `0.1`, CropSim `0.1.0`, and clean source `f0739721c994`. The checked-in example returned 10.160723295374932 µmol CO₂ m⁻² s⁻¹ for both rates, 5,852.576618135961 µmol CO₂, 257.57189696416367 mg CO₂ and 175.66403372955963 mg CH₂O. Its complete JSON is `installed-msvc-example.json` in the verification log directory.

| Verified binary | SHA-256 |
| --- | --- |
| Installed MSVC Release `cropsim.exe` | `162552fcf25b2c898c05a126a83beae928b2e22f04989b0d05fb3d2aeb373275` |
| Installed MSVC Release `cropsim_native.dll` | `81e3854b9248d3b03aee3aa6760ff51c943e7cf4f3c6d1d7bc171bf160784653` |
| MSVC ASan Debug `cropsim_tests.exe` | `60c7c398698603323e077b7810b2b1ccfaf16b76ab6697e7a153bed66ee193e8` |

## Reproduction

Use PowerShell with profiles disabled. `devshell.ps1` loads the compiler environment and suppresses crash dialogs for this process and its children. Each build directory and the Python runtime install sit under `E:/cropsim_wt/sp-w4-leaf-tests`. Manifest installation is disabled and the builds read existing dependencies from the shared vcpkg prefix.

```powershell
Set-Location E:/cropsim_wt/sp-w4-leaf-tests
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$logs = Join-Path $env:CROPSIM_ROOT 'out/logs/w4-leaf-tests'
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
  $buildArgs = if ($target.Asan -eq 'ON') { @('--target','cropsim_tests') } else { @() }
  cmake --build $build --config $target.Config --parallel 10 @buildArgs
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  $testArgs = if ($target.Asan -eq 'ON') { @('-R','^unit\.A2-008') } else { @() }
  if ($target.Asan -eq 'OFF') {
    $env:CROPSIM_NATIVE_DLL = Join-Path $env:CROPSIM_ROOT "out/build/$($target.Name)/bin/$($target.Config)/cropsim_native.dll"
  }
  ctest --test-dir $build -C $target.Config --parallel 8 --output-on-failure --no-tests=error --output-junit (Join-Path $logs "$prefix-ctest.xml") @testArgs
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  & "$build/bin/$($target.Config)/cropsim_tests.exe" '[a2-008-leaf-source],[a2-008-internode]'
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
& $script:PythonExe -I -X utf8 -c "import sys,pytest; sys.path.insert(0,'tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_research_leaf_source_cli.py','tools/py/tests/test_research_internode_cli.py','tools/py/tests/test_single_plant_baseline.py','tools/py/tests/test_native_generated.py','-q','-rs','--junitxml=out/logs/w4-leaf-tests/python-selected.xml']))"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $script:PythonExe -I -X utf8 research/wave4/leaf_source_reproduction.py
```
