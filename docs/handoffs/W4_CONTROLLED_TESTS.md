# Independent controlled whole-plant native verification

The controlled v1 native gates exercise the named Twiggy Red structural plant under the frozen demand–source factorial `48fed7c` and independent admission `0e4f0bb`. This report covers software behavior, analytical oracles and the complete depth-one trajectories. The depth-four and depth-five cell and signed-contrast evidence belongs to the separate experiment. Fruit loads are structural dry-matter stocks in this model. [Frozen contract](../science/W4_CONTROLLED_COMPARISON_CONTRACT.md) · [Independent admission](W4_CONTROLLED_COMPARISON_ADMISSION.md)

## Typed equation and treatment controls

The oracle fixture evaluates the three-band SI energy sum and independently computes the cumulative beta formula with 70-digit decimal arithmetic. The REF opening receives 13.248 mol photons/m², corresponding to 2.578922552209827 MJ/m². At 0.0014382652851 m² opening lamina it intercepts 0.002371946310483783 MJ/plant, giving 21.94339735630895 mg CH₂O on S0. SHA gives half at this fixed opening. The pure seam checks exact zeros, positive tiny lamina and large-area saturation. The geometry path must also retain a positive incident energy of about 3.70997345472×10⁻²⁶ MJ/m² for a positive 2⁻¹⁰⁷⁴-hour pulse at 2¹⁰⁰⁰ PPFD, while its zero-foliage plant intercepts no energy. [Typed controls](../../tests/cpp/sim/test_w4_controlled.cpp) · [Independent numerical and digest oracle](../../tests/data/single_plant/w4_controlled/analytic-expected.json)

On day one D0 and D1 request 72.77200933738352 and 46.70708477468451 mg CH₂O. Every opening sink is checked against its own analytic beta endpoints. Root requests one ninth of the pre-funding vegetative request for the selected operator. The cold and warm-crossing controls distinguish D0 backlog from D1's expired increment, including an attached ripe fruit. Full and intermediate inhibition validate q exactly once on the selected nonlinear path, while Beer still uses its independently supplied incident dose. The prescribed replay carries the same opening patch rows plus that independent dose. A separate Beer day with no absorbed leaf light confirms actual optical observation still drives shedding with a positive selected gross. A successful buffered thinning checks a strictly positive reserve share, separately from structural export, in the plant budget.

At depth one all four prospective LOD pairs match their REF snapshots and numerical day diagnostics through close 27. The expected fruit sets on day 25 as ID 34 under support 18, main rank 6, slot 1, with zero birth stock and positive green stock by close 27. Opening 28 exports its actual stock and reserve share once. The removed ID persists as a tombstone without new demand or reissue. The D1S1 positive export matches 14.349531557212245 mg DM.

## Identity and normal CLI

The fixture fixes all 36 compact canonical SHA-256 values across the twelve case identities and three allowed depths. The CLI rejects inconsistent selectors, noncanonical forcing, forged provenance and altered stored prefixes without replacing a prior file. Normal release tests exercise all twelve depth-one cases through day 80, reruns, no-op resumes and restart from day 27 and representative cuts at days 25, 28, 65 and 80, plus D1S1 projection against the original W4-37 plant format on the same build. [CLI verification](W4_CONTROLLED_CLI_TESTS.md)

## Verification results

The integrated verifier built clean revision `93eee1d7aa49cd5258d836703181a02275f51895`. Production code, CLI, build inputs, crop data and examples are byte-identical to source `1ebefa5b59a7a69f8a863a74ece26a0d591f7b5e`. The integrated CTest additions are the typed controls and the seven-method CLI harness. The final source corrects the incident-dose tiny-interval preproduct and rejects a raw NUL within recognized W4 JSON input, including a complete valid document followed by NUL and junk. The negative control preserves a previous output file. Superseded logs are retained in the verification directory.

| Check | Passed | Elapsed |
| --- | ---: | ---: |
| MSVC 19.51.36263.0 Release CTest | 187 / 187 | 35.92 s |
| clang-cl 23.1.7 Release CTest | 187 / 187 | 33.54 s |
| MSVC AddressSanitizer Debug focused CTest | 56 / 56 | 29.43 s |
| Full MSVC Release Python | 432 / 432 | 200.12 s |

Both Release builds promoted warnings to errors. The sanitizer build kept legacy C4702 warnings visible and exercised native controlled, W4-37, fixed profile, optical and standalone leaf/internode tests. It also ran four selected controlled CLI identity/rejection/replay methods and one original plant CLI atomicity method. AddressSanitizer reported no findings. The direct typed gate passed 3,712 assertions across eight test cases on each toolchain. Python had zero skips and included generated ABI agreement, all 34 legacy baseline checks and 27 named crop/variant combinations, 1,572 frozen legacy hashes across nine trajectories and 12 package controls against their verified older install and ZIP.

The Release CTest runs saved all 24 complete depth-one bundles from their actual case executions. The cross-toolchain comparison checked 2,007,332 finite continuous values at `1e-10 + 1e-10 × max(|x|, |y|)` and 1,670,956 discrete values exactly, including biological histories and ordered events. Every continuous value matched exactly in the comparison. All 972 of 972 daily biological hashes also matched exactly across the two toolchains. The complete comparison, paths to the retained cases and SHA-256 inventory of all 24 files are under the log directory. All 93 DLL export names and ordinals match the previous fruit build, including 45 CropSim `cs_` entries. The canonical install DLL remains at SHA-256 `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`.

## Verified example and binary identity

```powershell
Set-Location 'E:/cropsim_wt/sp-w4-controlled-tests'
$verified = 'E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin/cropsim.exe'
$scenario = 'examples/research/w4_controlled_v1.json'
& $verified run $scenario --days 1 --hash-every-day --out controlled-day-one.csrun
& $verified run $scenario --days 0 --hash-every-day --out controlled-day-zero.csrun
& $verified run controlled-day-zero.csrun --days 1 --hash-every-day --out controlled-day-one-resumed.csrun
```

The checked-in depth-four `CTRLPLANT-REF-D1S1` example and its resumed day-one bundle match byte for byte, SHA-256 `9bb583b38f8d3188fb431a716bb4309f86d9148a3a0e5d393b7845b6ba7c1a86`. The canonical scenario digest is `622180321775590d96c1e2e0726798a27707a0ea2a13005d5955ddae507c161c`. Selected nonlinear gross is 24.65589200719717 mg CH₂O and the hypothetical Beer diagnostic is 21.94339735630895 mg CH₂O.

| Verified Release binary | SHA-256 |
| --- | --- |
| `out/install/msvc/Release/bin/cropsim.exe` · MSVC 19.51.36263.0 | `7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508` |
| `out/install/msvc/Release/bin/cropsim_native.dll` · MSVC | `17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb` |
| `out/build/clang/bin/Release/cropsim.exe` · clang-cl 23.1.7 | `de28e00cc114cfc196b2e7700c226f900e2dfcd5344747861552369895012d88` |

The listed paths resolve under `E:/cropsim_wt/sp-w4-controlled-tests`. Both executables report clean build `93eee1d7aa49`. Their absolute paths and exact source revisions are recorded in `release-toolchain-receipts.json`.

## Reproduction

All commands ran with Windows PowerShell profiles disabled. `devshell.ps1` suppresses Windows failure dialogs in the process. The exact scripts, log counts, JUnit, case artifacts, example, digest checks and DLL exports are under `E:/cropsim_wt/sp-w4-controlled-tests/out/logs/w4-controlled-tests`. The build reads the existing dependency prefix at `E:/cropsim/out/vcpkg_installed` with manifest installation disabled. The verifier installs into its isolated worktree only.

```powershell
Set-Location 'E:/cropsim_wt/sp-w4-controlled-tests'
foreach ($variant in @('msvc','clang','msvc-asan','python')) {
  & powershell.exe -NoLogo -NoProfile -File out/logs/w4-controlled-tests/run-verification.ps1 $variant
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& powershell.exe -NoLogo -NoProfile -File out/logs/w4-controlled-tests/verify-install.ps1
. ./scripts/env.ps1
& $script:PythonExe -I out/logs/w4-controlled-tests/check-oracle.py
& $script:PythonExe -I out/logs/w4-controlled-tests/compare-toolchains.py
```

The native script configures Ninja Multi-Config with `CROPSIM_BUILD_TESTS=ON`, target `x64-windows-static`, host `x64-windows`, and the vcpkg toolchain at `E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake`. It calls `cmake --build <build> --config <config> --parallel 10` and `ctest --test-dir <build> -C <config> --parallel 8 --output-on-failure --no-tests=error`. The sanitizer variant enables `CROPSIM_ASAN`, builds `cropsim_tests cropsim` in Debug, and runs `-R '^unit\.(W4 controlled|W4 plant|W4 light geometry|W4 profile|A2-008)|^cli\.(w4_profile|w4_light_geometry|selftest|version_json)$'`. It runs the selected Python CLI methods directly after that CTest subset. All three builds run `[w4-controlled]` as a direct Catch check. The full compatibility command runs `pytest tools/py/tests -q -rs` with the isolated controlled CLI and DLL and explicit older package inputs.
