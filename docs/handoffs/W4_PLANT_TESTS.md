# Independent W4-37 determinate structural inventory verification

The W4-37 [frozen contract](../science/W4_FULL_PLANT_CONTRACT.md) and [independent admission](W4_FULL_PLANT_ADMISSION.md) define the `twiggy35-inventory-v1` controlled experiment. Its 80-day result describes modeled substrate and structural dry matter under declared aggregate lamina optics and leaf-only source. Fresh yield, empirical calibration and original publication-run reproduction require separate evidence.

## Independent controls

The [rational calendar oracle](../../tests/data/single_plant/w4_plant/calendar_oracle.py) computes every expected thermal age, birth, parent and fruit position with exact rational arithmetic. The fixture checks all 81 snapshots and every registered identity. Day zero has nine IDs, root structure of `148.715 / 9` mg, combined structure of 165.238888888889 mg and 0.0014382652851 m² intrinsic lamina. Main trusses appear on days 11, 14, 18, 23 and 30 and first-order terminal trusses on day 41. Day 80 has 121 IDs in total, comprising 25 leaves or cotyledons, 23 stems, 8 truss supports, 1 root and 64 fruit positions. Seventeen fruits are ripe. The first is ripe at the close of day 65 and can be harvested at the opening of day 66. [Expected calendar](../../tests/data/single_plant/w4_plant/calendar-80-expected.json)

Twelve 70-digit decimal potential values check the named beta curves against native increments. In the closed one-degree-day control, leaf, stem, support, fruit and root total 21.18 mg CH₂O in demand. The 10.59 mg opening reserve funds half of each request with a single debit, including 0.5 mg root structure. The paired live-source run tests chronological maintenance rates and two consecutive positive, allocation-limited days. Its discarded cold geometry probe supplies the exact binary64 patch areas required by prescribed replay. Each replay facet independently passes the analytical half-leaf SLA check. [Expected potentials](../../tests/data/single_plant/w4_plant/beta-expected.json) [Typed controls](../../tests/cpp/sim/test_w4_plant.cpp)

The native controls also check temperature thresholds, positive and dark optics, feedback from opening stock, intrinsic lamina incidence, mass headroom, five-day maintenance, stable topology, proportional opening reserve export, automatic light- and age-dependent shedding, and one-debit structural and carbohydrate closure daily and cumulatively. The CLI controls verify positive stock export through scheduled thinning and ripe harvest without reissuing a fruit position. Malformed input, tampered replay, early harvest, and a late maintenance overflow preserve a previously committed file. [CLI controls](../../tests/capi/w4_plant_cli.py)

The CTL run covers all 12 REF/SHA/LOD × D0S0/D0S1/D1S0/D1S1 rows and prespecified between-treatment effects. The initial integrated native test accessed `SHA_minus_REF` directly in the metric object. The test-only correction reads the already nested `between_treatment` group for each contrast. It leaves numbers and formulas intact. [CTL fixture](../../tests/data/single_plant/w4_ablation/method_control_v1.json)

Independent review found that the first implementation accepted four noncanonical typed states. Permanent regressions check a main cursor claiming unissued ranks, incorrect branch insertion, an invalid stem predecessor, an issued-rank gap, deletion of a registered leaf, and duplicate sibling positions. All use schedules with a valid pruning event to test that rejecting malformed openings leaves the supplied state unchanged. A valid counterpart prunes normally.


## Verification results

The integrated build reports clean commit `503500591124280a19e5a4fe34ea9bf4d273f5d0`. Production source, crop data, top-level build and scripts match `eacdaa2788df10fcd69fe3d8251fa84eaa64422b`. The verifier adds tests and registration. The installed binaries match the build artifacts byte for byte. The logs distinguish the earlier test fixture corrections and superseded production candidate from this complete run.

| Check | Passed | Elapsed |
| --- | ---: | ---: |
| MSVC 19.51.36263.0 Release CTest | 168 / 168 | 5.34 s |
| clang-cl 23.1.7 Release CTest | 168 / 168 | 6.66 s |
| MSVC AddressSanitizer Debug, focused CTest | 59 / 59 | 223.21 s |
| Full MSVC Release Python | 420 / 420 | 170.87 s |

Both Release builds used warnings as errors. The standard AddressSanitizer Debug build keeps legacy C4702 warnings visible without promoting them to errors. Each of the three native configurations passed 92,494 focused assertions in 44 plant, optical, prescribed-profile and standalone research cases and passed one ablation test with 4,870 assertions spanning the twelve CTL cases. The full 80-day AddressSanitizer CLI harness took 214.03 s. AddressSanitizer covered the three W4 CLI paths and the shared legacy tomato, TLS and reference BVH tests. It reported no findings. The Python suite had zero skips, exercised generated ABI agreement and passed all 34 legacy baseline checks, including 27 named crop/variant combinations and all 1,572 frozen hashes across nine trajectories.

Day-50 tomato PLY mesh and LiDAR PLY bytes match the prior accepted optical build for F, B and S, with 12, 11 and 8 scan returns. The existing fixed geometry and prescribed three-day runs match that build across all snapshots, day ledgers, terminal state and hashes. All 93 DLL export names and ordinals remain identical, including 45 CropSim `cs_` entries. The canonical existing DLL SHA-256 stays `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`.

## Verified example and binary identity

```powershell
$verified = 'E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release/bin/cropsim.exe'
$example = 'E:/cropsim_wt/sp-w4-plant-tests/examples/research/w4_plant_v1.json'
$prescribed = 'E:/cropsim_wt/sp-w4-plant-tests/out/logs/w4-plant-tests/example-prescribed-input.json'
& $verified run $example --days 80 --hash-every-day --out plant-whole.csrun
& $verified run $example --days 25 --hash-every-day --out plant-prefix.csrun
& $verified run plant-prefix.csrun --days 80 --hash-every-day --out plant-resumed.csrun
& $verified run $prescribed --days 80 --hash-every-day --out plant-prescribed.csrun
```

All four checked cuts at days 0, 25, 64 and 80 reproduce the uninterrupted bytes, SHA-256 `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857`. Reusing the 80 sets of opening absorbed rows in prescribed mode reproduces the full biological state, daily diagnostics and hashes. `hit_resolution_m` applies to the geometric provider. At day 80 the run carries 12,243.137195697127 mg standing structural dry matter, including 8,815.089626660485 mg fruit structural dry matter. It has 109 attached organs and zero closing reserve. Cumulative gross is 20,073.391151222488 mg CH₂O, with 2,909.217060252844 mg paid maintenance and 17,164.174090969642 mg allocated. Natural shedding exported 326.51760694946984 mg leaf structure. The topology correction preserves these valid-run results and all serialized biological fields.

| Isolated MSVC Release binary | SHA-256 |
| --- | --- |
| `cropsim.exe` | `ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc` |
| `cropsim_native.dll` | `e50a90a58e2f80f6dabd22d84514c81dffd106ac7025d1881b7d7001bdb66ae4` |

## Reproduction

All commands ran with PowerShell profiles disabled. `devshell.ps1` provides process-local error dialog suppression. Build artifacts and installation are isolated, and vcpkg manifest installation is disabled. The repository and binary hashes in this handoff identify the tested programs. Exact scripts, logs, JUnit, binary identity, comparison output, fixture bundles and checked-in example outputs are under `E:/cropsim_wt/sp-w4-plant-tests/out/logs/w4-plant-tests`.

```powershell
Set-Location E:/cropsim_wt/sp-w4-plant-tests
foreach ($variant in @('msvc','clang','msvc-asan','python')) {
  & powershell.exe -NoLogo -NoProfile -File out/logs/w4-plant-tests/run-verification.ps1 $variant
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& powershell.exe -NoLogo -NoProfile -File out/logs/w4-plant-tests/verify-install.ps1
```

The build script configures Ninja Multi-Config via `cmake -S . -B out/build/<variant>`, enables `CROPSIM_BUILD_TESTS`, uses `cl` or `clang-cl` for both compilers, and shares `E:/cropsim/out/vcpkg_installed` read-only under `E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake`, target `x64-windows-static`, host `x64-windows`, and `VCPKG_MANIFEST_INSTALL=OFF`. It builds with `cmake --build <build> --config <config> --parallel 10` and runs `ctest --test-dir <build> -C <config> --parallel 8 --output-on-failure --no-tests=error`. The AddressSanitizer Debug build enables `CROPSIM_ASAN`, builds targets `cropsim_tests cropsim`, and uses `-R '^unit\.(W4 ablation|W4 plant|W4 light geometry|W4 profile|A2-008|Tomato |TLS |Reference BVH|Analytic triangle target)|^cli\.w4_(plant|light_geometry|profile)$'`. The focused Catch invocations use `[w4-plant],[w4-light],[w4-profile],[a2-008-leaf-source],[a2-008-internode]` and `[w4-ablation]`. Python runs `pytest tools/py/tests -q -rs` with the isolated CLI and DLL selected explicitly and the local Python package confirmed.
