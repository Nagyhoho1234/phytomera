# W4-83 · Derived fruit native solver

The C++ solver advances the opt-in `derived-fruit/1` research experiment. The typed interface accepts per-fruit inventories, parameters and prescribed exchange, and returns a trace or a typed failure. JSON validation and artifact publication sit at the CLI boundary. [Native interface](../../core/include/cropsim/research/derived_fruit.hpp) · [Frozen Python evidence](W4_DERIVED_FRUIT_REFERENCE_VERIFICATION.md)

The native advancement follows the W4-81 material and event laws with analytical updates on each forcing and donor branch. The solver certifies the location of hexose and water contacts against exact or enclosed values, preserves exact coincident markers, and carries distinct mathematical instants in row order when their reported binary64 minutes coincide. Reaction modes use the declared donor and separate the requested, realized and unmet maintenance and construction demand. Cumulative accepted sucrose, phloem and xylem solvent, evaporation, hydrolysis, construction, respiration and gas transfers derive from the same analytic branch extents. The trace's dry mass, fresh mass and carbon derive from the four inventory states. [Material basis](W4_DERIVED_FRUIT_MATERIAL_CONTRACT.md) · [Rate and event laws](W4_DERIVED_FRUIT_BOUNDARY_CONTRACT.md)

The private numerical helper preserves exact rational values for dyadic inputs, authored decimal constants and rational events. Other values use directed enclosures. The advancement uses an exact number or a certificate for every required sign and event order. It reads no output samples until the state and transaction advancement is complete. A failed trial carries the prior accepted checkpoint and a diagnostic interval. A certified nonzero stock or transfer that would be rounded to zero can cause a numerical failure within the nominal input envelope. This includes the deliberately underflowing late-failure fixture. [Numerical verification contract](W4_DERIVED_FRUIT_NUMERICAL_CONTRACT.md)

## Verified private builds

The tested source is `9fb08061e506f8506f208c44fc0509448b5a5e40`. That revision identifies the compiled source. The build, dependency and executable hashes are in the native verification manifest. Both Release builds passed 209 registered checks, and the Debug AddressSanitizer build passed 22 targeted checks. All three builds produced byte-identical results for the 18 authored nominal requests. The installed CLI on PATH was preserved. [Native verification](W4_DERIVED_FRUIT_NATIVE_VERIFICATION.md) · [Build and evidence manifest](../../examples/research/derived_fruit/native_evidence/manifest.json)

| Private build | Executable on the verification host |
| --- | --- |
| MSVC Release | `E:/cropsim_wt/derived-fruit-native-candidate/out/build/ci-msvc/bin/Release/cropsim.exe` |
| clang-cl Release | `E:/cropsim_wt/derived-fruit-native-candidate/out/build/ci-clang/bin/Release/cropsim.exe` |
| MSVC Debug with AddressSanitizer | `E:/cropsim_wt/derived-fruit-native-candidate/out/build/msvc-asan/bin/Debug/cropsim.exe` |

From the repository root, run the MSVC Release example below. The destination is a unique file in TEMP. Use an existing physical directory for the output and the Visual Studio x64 developer PowerShell if you select the AddressSanitizer build. [Commands for all three builds and the reference](../../examples/research/derived_fruit/README.md)

```powershell
$fruitExe = 'E:/cropsim_wt/derived-fruit-native-candidate/out/build/ci-msvc/bin/Release/cropsim.exe'
$fruitInput = Join-Path (Get-Location).Path 'examples/research/derived_fruit/fixtures/coupled_refill.json'
$fruitOutput = Join-Path $env:TEMP ("derived-fruit-native-$([Guid]::NewGuid().ToString('N')).json")
& $fruitExe derived-fruit --input $fruitInput --output $fruitOutput
if ($LASTEXITCODE -eq 0) { $fruitOutput }
```

The numerical checks cover the declared inventories and authored scenarios, including output-grid independence, coincident and same-reported-minute events, and preservation of the accepted checkpoint on late failure. Cultivar inference, empirical validation, A2-012 reconstruction, BIO promotion, and adoption in default or Unity workflows remain outside the verified scope. [Reference verification](W4_DERIVED_FRUIT_REFERENCE_VERIFICATION.md) · [Final report](../../examples/research/derived_fruit/report/index.html) · [Handoff](../handoffs/W4_DERIVED_FRUIT.md)
