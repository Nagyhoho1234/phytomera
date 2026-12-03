# Independent A2-012 conditional fruit-transport verification

The numerical contract `342fcb6` and the independent normative admission `6cd4734` define a conditional boundary exchange with prescribed tissue and climate drivers. It tracks water in grams and retained carbohydrate-origin carbon in µmol C. This handoff concerns synthetic numerical verification of those inventories and named transfers. Empirical fruit growth, fresh mass, sugar partition and Brix require separate models and evidence. [Numerical contract](../science/W4_FRUIT_NUMERICAL_CONTRACT.md) · [Independent admission](W4_FRUIT_NUMERICAL_ADMISSION.md)

## Independent controls

Analytic point controls check independent hydraulic inlet directions, a capped advection rate of 0.0000085575 g sucrose per minute, rejected mass and the solvent-ratio correction. The passive-only control imports 7.824×10⁻¹⁰ g sucrose per minute. Its reversed gradient closes the route. One active sucrose equivalent yields one glucose and one fructose equivalent at six carbon atoms each. The independent Gaussian integral over the first 60 minutes at 21 °C is 0.9818592468859264 µmol sucrose equivalents. The analytic cap crossover is at absolute minute 18000.375. The constant-plus-Gaussian integrals give about 0.001026642722006 g accepted and 2.63383547750×10⁻⁷ g rejected over the 120-minute tracking window.

The day-integrated activity clocks are 24.00679329462531 h for `s2-sine21` and 27.46536452043561 h for `s2-sine25`. Independent Bessel-series arithmetic, four phase points, a late off-phase inventory start and a two-day reversal distinguish integrated anthesis history from a clock reset or instantaneous temperature product. The saturation vapour pressure at 24 °C is 2985.12706793756 Pa. Gaussian and Bessel values were cross-checked with Decimal series without solver code.

Two smooth event controls have feasible integer-minute endpoints. The lower-bound case reaches −0.00000667795 µmol C before recovery to 0.00017059416 µmol C at the final minute. The upper-bound case reaches 1.00003036353 g on the joint water-plus-carbon mass bound while closing below 1 g. Both have independently feasible paired controls. The tests also exercise both sides of discontinuous `F` changes, exact terminal depletion, isolated water zero followed by recovery, nominal one-ULP negative carbon and positive carbon hidden by rounding at full water capacity. The high temperature in the smooth probes is an intentionally synthetic forcing to make the interior excursion resolvable.

The mixed transport case changes forcing between samples and exercises all 15 emitted transfer channels and two inventories at maximum steps 1, 0.5 and 0.25 min with the admitted tolerance refinements. The verifier reconstructs each stock and every whole-window and daily balance from signed transfer terms. The frozen JSON example starts at minute 1439, crosses subminute pressure and respiration changes, and emits two partial-day balances. Its endpoint respiratory-water rate is read on the right, while only its prior rate contributes to the accumulated stock. [Typed controls](../../tests/cpp/research/test_a2_012_fruit_transport.cpp) · [Frozen request](../../tests/data/single_plant/w4_fruit_transport/partial-two-days.json) · [CLI checks](../../tests/capi/w4_fruit_transport_cli.py)

The CLI controls cover exact input byte digests, byte-stable rerun output, Unicode paths, duplicate keys at both root and nested objects, invalid UTF-8/JSON, ambiguous units and coverage, named-climate override rejection and rollback after validation, physical or output-path failures.

## Results

The integrated verifier built clean `8c81a5c2a50eada5bc9ebacfdcf5b9b4969303b9`. Its production source, C API, build inputs, crop data and examples are byte-identical to source candidate `8b62faffd7525b344a1b3bd03c4c06667e2c4492`. The first test build exposed a Catch expression that required parentheses. The verifier also decodes the deliberately invalid UTF-8 diagnostic with replacement so it can assert the process exit code and preserved destination. Those edits affected tests only. Independent review of the initial candidate found four physical violations that its rounded stock checks missed. They include a sub-ULP water return with no mass headroom, a carbon-dominated opening near the mass bound, combined respiratory charges crossing carbon zero, and maintenance after matched passive import and growth. The corrected candidate rejects all four and preserves the prior result file. A second review found a three-segment water return whose exact excess is 2⁻¹¹⁰ g, below what the first compensation could retain across all three scales. It also exposed a quarter-minute return below the minimum positive binary64 amount. The final candidate rejects all six violations and preserves existing output. The permanent controls cover both scales and accept exact touch and nearby feasible stocks.

| Check | Passed | Elapsed |
| --- | ---: | ---: |
| MSVC 19.51.36263.0 Release CTest | 178 / 178 | 4.86 s |
| clang-cl 23.1.7 Release CTest | 178 / 178 | 5.21 s |
| MSVC AddressSanitizer Debug focused CTest | 27 / 27 | 16.30 s |
| Full MSVC Release Python | 432 / 432 | 195.12 s |

Both Release builds promoted warnings to errors. The sanitizer configuration kept legacy warnings visible and exercised the new research CLI and standalone shared paths. Each native configuration passed 86,380 focused assertions across nine typed cases. The fruit CLI CTest entry runs six integration methods. AddressSanitizer reported no findings. Python exercised generated ABI agreement, all 34 legacy baseline checks, the 27 named crop/variant combinations, and the 1,572 frozen legacy hashes across nine trajectories. It also ran the previously accepted 12 packaging controls against their corresponding archive and native binaries. The Python suite had zero skips.

All 93 DLL export names and ordinals match the previous accepted build, including 45 CropSim `cs_` entries. The canonical install DLL remains at SHA-256 `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`.

## Verified examples

```powershell
Set-Location 'E:/cropsim_wt/sp-w4-fruit-tests'
$verified = 'E:/cropsim_wt/sp-w4-fruit-tests/out/install/msvc/Release/bin/cropsim.exe'
& $verified research fruit-transport --input examples/research/a2_012_fruit_transport_v1.json --output fruit-evaporation-ledger.json
& $verified research fruit-transport --input examples/research/a2_012_fruit_transport_capped_v1.json --output fruit-capped-ledger.json
```

The evaporation example closes with 0.7998848000000001 g water and 100 µmol C after evaporating 0.0001152 g. Its ledger SHA-256 is `98d9d15b9e82f1612ce9c85912f81f71418c1492184cae16d9618e1b63110d99`. The capped example closes with 0.8166725612000001 g water and 122.58375096263111 µmol C in ledger `aa19bfbb9a1ccfbacb9e3ec45d3ab6ac02eb544061b915070b7bfc6cb7656b5f`. Both examples record the exact input hashes and all 61 integer-minute samples.

| Isolated MSVC Release binary | SHA-256 |
| --- | --- |
| `cropsim.exe` | `ebd5184b00e30de814e3d314db515cd7d4e0ae413c874eba8ab62e4030b33c1a` |
| `cropsim_native.dll` | `c73e5a4fe64809b377f3ca76c0a646c3cbe136acc341dfe4ee5db86bb1a15541` |

## Reproduction

All commands ran with Windows PowerShell profiles disabled. `devshell.ps1` suppresses Windows failure dialogs in the process. The build uses an isolated install, an existing read-only vcpkg prefix at `E:/cropsim/out/vcpkg_installed`, and `VCPKG_MANIFEST_INSTALL=OFF`. The exact scripts, JUnit, exported names and ordinals, digests and example ledgers are under `E:/cropsim_wt/sp-w4-fruit-tests/out/logs/w4-fruit-transport-tests`.

```powershell
Set-Location 'E:/cropsim_wt/sp-w4-fruit-tests'
foreach ($variant in @('msvc','clang','msvc-asan','python')) {
  & powershell.exe -NoLogo -NoProfile -File out/logs/w4-fruit-transport-tests/run-verification.ps1 $variant
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
& powershell.exe -NoLogo -NoProfile -File out/logs/w4-fruit-transport-tests/verify-install.ps1
```

The native script configures Ninja Multi-Config, `CROPSIM_BUILD_TESTS=ON`, target `x64-windows-static`, host `x64-windows`, and the vcpkg toolchain at `E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake`. It calls `cmake --build <build> --config <config> --parallel 10` and `ctest --test-dir <build> -C <config> --parallel 8 --output-on-failure --no-tests=error`. The sanitizer variant enables `CROPSIM_ASAN`, builds `cropsim_tests cropsim` in Debug, and runs `-R '^unit\.(A2-012|A2-008)|^cli\.(w4_fruit_transport|selftest|version_json)$'`. It also runs `[a2-012-fruit]` directly in each configuration. Python is invoked as `pytest tools/py/tests -q -rs` with the isolated fruit CLI and DLL and explicit older package inputs.
