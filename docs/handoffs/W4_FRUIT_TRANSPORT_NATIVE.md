# W4-44 conditional fruit transport native handoff

The initial implementation candidate was `431e209795dbe31811e4a7caf8b435598d19c1db` on `sp/w4-fruit-native`. The corrected source `8b62faffd7525b344a1b3bd03c4c06667e2c4492` is now accepted and merged; see [final independent tests](W4_FRUIT_TRANSPORT_TESTS.md) and [high review](W4_FRUIT_TRANSPORT_REVIEW.md). The source-build details below preserve the initial development checkpoint and are superseded by that exact final verification. The native API and initial request shape were frozen at `74a445342da3492744dd21067c99f8919689a852`. This handoff records source-side checks for independent numerical verification of `a2-012/conditional-fruit-transport/1`. [Admission](W4_FRUIT_NUMERICAL_ADMISSION.md) · [Usage and ledger](../science/W4_FRUIT_TRANSPORT_USAGE.md)

## Implementation

- `evaluateFruitExchange` is a validated pure evaluator. It computes both hydraulic branches, evaporation, raw and capped advective sucrose, passive sucrose, active equivalents and species, and the prescribed transfers for respiratory water and carbon.
- `integrateConditionalFruit` uses compensated integration sums and Simpson step doubling in binary64. The absolute budget is apportioned by substep duration, and relative budgets apply in each separate transfer and stock channel. Temperature knots integrate the synthetic clock from anthesis. The named clocks use eight analytic Fourier harmonics and the mean of the prescribed Q10 function, with the first omitted integral coefficient below 1e-19 min. The prescribed sine branch derives vapour pressure from temperature at each exchange evaluation.
- One-sided forcing holds are split at every applicable knot and at every reported minute. Net-rate ranges constrain each in-segment stock and the fresh-mass margin, including between observations. Possible cap and hydraulic switches force subdivision, and uncertain stock minima trigger further refinement. Endpoint uncertainty is carried from the net-rate quadrature discrepancy. A detected crossing or an unresolved interval rejects the run. The signed mass comparison uses remaining mass headroom so a small positive carbon contribution still matters when water alone fills the prescribed mass.
- The independent ledger reconstructs stocks from the integrated component amounts. Water and retained carbohydrate-origin carbon remain separate conserved inventories. The active species amounts describe the same import as the sucrose-equivalent channel. Rejected sucrose is an external diagnostic. Daily balances split at anthesis-aligned day boundaries.
- The CLI reads strict UTF-8 JSON, hashes the exact file bytes with SHA-256, and stages the finished JSON before replacement. The registered command is isolated from the crop, profile, whole-plant and Unity entry points.

## Source build and checks

The source build used MSVC 19.51.36263.0 Release with warnings as errors and the existing dependency installation through vcpkg with manifest installation disabled. The development executable was built from the production file contents committed in the candidate. It embeds the then-current head `1272a0471bb0` because the source was committed after the developer build. Independent verification should build the committed candidate.

```powershell
. ./scripts/process_errors.ps1
. ./scripts/devshell.ps1
cmake -S . -B out/build/w4-fruit-msvc -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=cl -DCMAKE_CXX_COMPILER=cl -DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake -DVCPKG_MANIFEST_MODE=OFF -DVCPKG_TARGET_TRIPLET=x64-windows-static -DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed -DCROPSIM_WERROR=ON -DCROPSIM_BUILD_TESTS=ON
cmake --build out/build/w4-fruit-msvc --target cropsim --parallel 10
& $env:CROPSIM_PYTHON out/fruit_checks.py
& ./out/build/w4-fruit-msvc/bin/Release/cropsim.exe research fruit-transport --input examples/research/a2_012_fruit_transport_capped_v1.json --output out/fruit-capped-smoke.json
```

The developer binary SHA-256 is `1931e1416a86790b264cef4c41041e76c48335241fcaa54d6ad29c31cb48f844`. The source worktree at `E:/cropsim_wt/sp-w4-fruit-native` contains the untracked check script and smoke ledgers under `out/`. The source checks exercised the zero and evaporation fixtures, the 21/31 °C clock, both named sine climates and the 24 °C pressure result, the active error-function integral, the cap crossover and rejected import against analytic integrals, per-transfer refinement and repeatability, exact zero terminal depletion, a recovered subminute depletion, paired smooth interior carbon minima, the mass jump and strict JSON failure rollback. The source checks also reconstructed daily and whole-window closure from output and matched request hashes to the file bytes. Both bundled examples executed successfully.

The day-2 prescribed-profile and whole-plant example snapshots and daily biology hashes matched the accepted build `503500591124`, whose executable SHA-256 is `ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc`. [Prior accepted native build](W4_PLANT_TESTS.md)

Independent verification owns the candidate rebuild, separate analytic test suite, broad regression matrix and admission decision. The implementation and examples are conditional synthetic probes. Further biological claims remain governed by the admitted scope.
