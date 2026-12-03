# Independent W4 direct-light geometry verification

The verification worktree built clean revision `56ad19894b24e9ba2d541818e0b7adf5f20cb1a4`. Production sources, build rules and crop data match source-owner candidate `892618bca0ef94506ca5740606131c2b0efa3f1c`. The optical contract was admitted at `ec2f784` and builds on the accepted prescribed W4 profile. [Signed admission](W4_PROFILE_ADMISSION.md)

Ten native controls exercise one-sided lamina area, beam-normal irradiance, cosine incidence, two-sided winding, opaque visibility, leaf deactivation and input bounds. The legacy scanner's distance cutoff is distinguished by a valid, distinct optical layer at a spacing of 2⁻³⁵ m. An independent planar test intersects three complete horizontal rectangles directly and checks their x/y ranges to predict visibility over 16 receivers for four ray directions. This checks indexed visibility without reproducing the production triangle-intersection implementation. [Frozen optical contract](../science/W4_LIGHT_GEOMETRY_CONTRACT.md)

The square-shadow test counts illuminated area of 0.6875 m² at depth 3 and 0.703125 m² at depth 5, against a true area of 0.7 m². An independent rational grid oracle gives these same fractions, 11/16 and 45/64. Patchwise and temporal shade each yield 548.9501054048738 mg CH₂O despite the homogeneous case's same 360,000 µmol photons and higher 601.4603180680847 mg CH₂O. Two concurrent 100-PPFD beams give 1,097.9002108097476 mg CH₂O on the one-square-metre receiver for one hour. All source expectations use the 75-digit Decimal reference. The native tomato controls sum physical facet areas directly and check that each physical triangle appears once on two committed source leaves. [Analytic fixtures](../../tests/data/single_plant/wave4/light_geometry/analytic-expected.json)

In the separate three-day ledger, the two laminae first shade the lower receiver, leaving zero gross and allowing dark reserve-supported growth. Opening deactivation removes the upper lamina as a receiver and occluder. Day two then yields 489.1024011862310 mg CH₂O gross, pays 200 mg maintenance and funds 2 mg of additional internode structure. Day three deactivates the final receiver and carries the 287.1024011862310 mg reserve with no gross or allocation. The final internode has 5 mg structural dry matter. The recorded optical rows reproduce all snapshots and daily ledgers in prescribed mode. An independently specified prescribed twin provides the same expected light and budget values. [Geometry fixture](../../tests/data/single_plant/wave4/light_geometry/stacked-three-day.json) [Prescribed twin](../../tests/data/single_plant/wave4/light_geometry/stacked-three-day-prescribed.json)

Independent review found exact and near-boundary errors in the first source candidates. Permanent controls now reject truly collinear triangles in both primitive roles, including a case sensitive to rounded edge subtraction. They require exact zero for a tangent beam and analytic relative accuracy for positive incidence on both sides. Additional cases separate the exact oblique blocker edge from its interior and exterior, retain a forward grazing blocker hit, and require an explicit range error or finite positive light when a normalized direction component would vanish. The compensated beam sum preserves 32,768 half-ULP contributions whether the bright beam appears first or last. Preliminary reproductions and superseded logs are kept in the verification directory.

The CLI controls test every restart cut with exact frame and hash equality, metadata, scene and row tampering, malformed geometry inputs, strict duplicate-key rejection and preservation of an accepted checkpoint after late optical overflow. The optical experiment supplies direct illumination in one fixed scene with declared opaque blockers. Exact published-run replay and cultivar-level validation require their separate evidence.

## Results

| Check | Passed | Elapsed |
| --- | ---: | ---: |
| MSVC 19.51.36263.0 Release CTest | 156 / 156 | 2.71 s |
| clang-cl 23.1.7 Release CTest | 156 / 156 | 2.80 s |
| MSVC 19.51.36263.0 AddressSanitizer Debug, focused CTest | 47 / 47 | 26.70 s |
| Full MSVC Release Python | 420 / 420 | 160.34 s |

Both Release builds used warnings as errors. All three native configurations passed 17,049 focused assertions in 34 optical, prescribed-profile and standalone research cases. The new CLI harness contributes one CTest entry with four test methods. The targeted AddressSanitizer run also included the prescribed CLI, legacy tomato geometry, TLS and reference BVH cases. AddressSanitizer reported no findings. Python had zero skips and included generated ABI agreement, 34 baseline checks, both standalone research commands and all 27 retained named crop and variant combinations. All 1,572 frozen legacy hashes matched across nine historical trajectories.

Day-50 tomato PLY mesh and LiDAR PLY files matched the previous accepted build byte for byte for F, B and S, with 12, 11 and 8 scan returns respectively. The independently prescribed stack also matched its prior accepted run in scenario, all snapshots, day ledgers, closing state and hashes. The comparison scripts, logs, JUnit and artifacts are under `E:/cropsim_wt/sp-w4-light-tests/out/logs/w4-light-tests`. The native slot was released after the matrix.

## Verified example and binary identity

```powershell
$verified = 'E:/cropsim_wt/sp-w4-light-tests/out/install/msvc/Release/bin/cropsim.exe'
$example = 'E:/cropsim_wt/sp-w4-light-tests/examples/research/w4_light_geometry_v1.json'
$resolved = 'E:/cropsim_wt/sp-w4-light-tests/out/logs/w4-light-tests/example-prescribed-input.json'
& $verified run $example --days 2 --hash-every-day --out w4-light-whole.csrun
& $verified run $example --days 1 --hash-every-day --out w4-light-prefix.csrun
& $verified run w4-light-prefix.csrun --days 2 --hash-every-day --out w4-light-resumed.csrun
& $verified run $resolved --days 2 --hash-every-day --out w4-light-prescribed.csrun
```

The checked-in geometry example produced 0.5402667600000002 mg CH₂O gross on day one and 1.0805335200000004 mg on day two. Every restart cut produced the same bundle bytes as the uninterrupted run, SHA-256 `e90a2daff09cf6101b5d9553016429eee3f2fb5e18e4438c8bc8a640caa18702`. Prescribed replay derived from the resolved rows reproduced all snapshots, daily ledgers and state hashes. The verification log directory contains the three example formats and the exact replay script.

The installed CLI reports MSVC 19.51.36263.0 Release, ABI `0.1`, CropSim `0.1.0`, and clean source `56ad19894b24`. The prior accepted build and this candidate have the same names and ordinals for all 93 DLL exports, including 45 CropSim `cs_` entries. The canonical MSVC DLL hash remained `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`.

| Installed binary | SHA-256 |
| --- | --- |
| `cropsim.exe` | `5431fdf425804251bccd8e1bc7f418ac7688c10b248edac34f079fe8182323ca` |
| `cropsim_native.dll` | `3f7e65467123426df3e4a64d2b199943136942d73cf6f0def09800773bb1722c` |

## Reproduction

Use PowerShell with profiles disabled. `devshell.ps1` loads the tools and suppresses Windows failure dialogs in the process. Build and install directories are isolated. Manifest installation is disabled and the builds read existing dependencies from the shared vcpkg prefix.

```powershell
Set-Location E:/cropsim_wt/sp-w4-light-tests
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$logs = Join-Path $env:CROPSIM_ROOT 'out/logs/w4-light-tests'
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
  $testArgs = if ($target.Asan -eq 'ON') { @('-R','^unit\.(W4 light geometry|W4 profile|A2-008|Tomato |TLS |Reference BVH|Analytic triangle target)|^cli\.w4_(light_geometry|profile)$') } else { @() }
  if ($target.Asan -eq 'OFF') {
    $env:CROPSIM_NATIVE_DLL = Join-Path $env:CROPSIM_ROOT "out/build/$($target.Name)/bin/$($target.Config)/cropsim_native.dll"
  }
  ctest --test-dir $build -C $target.Config --parallel 8 --output-on-failure --no-tests=error --output-junit (Join-Path $logs "$prefix-ctest.xml") @testArgs
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  & "$build/bin/$($target.Config)/cropsim_tests.exe" '[w4-light],[w4-profile],[a2-008-leaf-source],[a2-008-internode]'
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
& $script:PythonExe -I -X utf8 -c "import sys,pytest; sys.path.insert(0,'tools/py'); raise SystemExit(pytest.main(['tools/py/tests','-q','-rs','--junitxml=out/logs/w4-light-tests/python-full.xml']))"
```
