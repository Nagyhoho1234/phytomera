# W4 A2-008 kernel handoff

The bounded native experiment and opt-in JSON CLI implement the frozen [resolved contract](../science/W4_RESOLVED_CONTRACT.md) from `d1eb68aba66b94f934abe8a1cefc4667befb4c89`. The branch is `sp/w4-kernel` at `E:/cropsim_wt/sp-w4-kernel`, based on `2df666f`. The native API uses caller-owned inputs and the existing core module discovery. The CLI uses the existing command registry. Main simulation dynamics, ABI, schemas, profiles and Unity are outside this module's integration boundary.

The curve evaluates in logarithmic form. The kernel computes its interval increment through the log ratio and `expm1`, with algebraic cancellation of linear terms near the terminal age. This preserves a small increment when both reported endpoint masses round to the same value. Proportional allocations combine floating-point exponents to preserve representable results across wide dynamic ranges. Compensated summation retains small amounts in the pool and organ totals. A budget deficit due to roundoff is only zeroed within a roundoff bound. The kernel checks the realized structural change against the cost debit using the contract tolerance.

The command is `cropsim research-a2-008-internode <input.json>`. It always writes JSON on success and includes a `next_step` object with the closing state converted to opening inputs. Both schema and limitations are documented in the [usage guide](../science/W4_KERNEL_USAGE.md). The [checked-in example](../../examples/research/a2_008_internode_v1.json) applies the source-backed rank-6 curve. This is original code based on the resolved equations and conventions.

## Verification run in the developer worktree

The Windows PowerShell session used profiles off and the repo's developer shell, which sources process-local error dialog suppression. Configuration and Release compilation succeeded with warnings treated as errors. Build and dependency paths were isolated to this worktree except for read-only access to the existing vcpkg dependency directory. No install or deployment step ran.

```powershell
. ./scripts/devshell.ps1
cmake -S . -B out/build/msvc -G 'Ninja Multi-Config' -DCMAKE_C_COMPILER=cl -DCMAKE_CXX_COMPILER=cl -DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake -DVCPKG_TARGET_TRIPLET=x64-windows-static -DVCPKG_HOST_TRIPLET=x64-windows -DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed -DVCPKG_MANIFEST_INSTALL=OFF -DCROPSIM_BUILD_TESTS=ON -DCROPSIM_WERROR=ON
cmake --build out/build/msvc --config Release --target cropsim --parallel 8
./out/build/msvc/bin/Release/cropsim.exe research-a2-008-internode examples/research/a2_008_internode_v1.json
```

- The example returned age 240 °C d, potential increment 6.945197569413265 mg structural DM, allocation 10.070536475649234 mg CH₂O and reserve 9.929463524350766 mg CH₂O.
- Feeding `next_step` back with 18 °C and 12 mg CH₂O advanced age to 252.3 °C d and produced 74.03536056304861 mg structural DM with a reserve of 11.648727183579506 mg CH₂O.
- The developer smoke script passed the quadratic two-organ allocation, very small available supply against large demand, small residual reserve alongside large withdrawal, growth at the potential endpoint, invalid IDs/ranks/thermal endpoints and overflow. Invalid results were empty on stdout, with status 2 and a diagnostic on stderr.

Logs are in `E:/cropsim_wt/sp-w4-kernel/out/logs/`: `configure-msvc.log`, `build-msvc.log`, `rebuild-msvc.log`, `source-example.json`, `next-day.json`, `next-day-result.json`, and `edge-smoke.log`. `smoke.py` reproduces the developer edge checks against the worktree executable using the project Python environment. Independent tests and baseline comparator verification belong to the separate acceptance gate.

## Representability corrections after independent review

The initial build and smoke evidence above applies to `333cb8d`. Independent review identified two extreme finite inputs where rounding produced a false zero. The first uses a quadratic curve with opening age 2⁵⁴ °C d, end age 2⁵⁵ °C d, maximum 2⁵⁵ mg and a 1 °C d advance. The analytical increment is nearly 1 mg even though the closing age rounds back to the opening age. The second uses a 1 mg maximum, peak at 1023 °C d and end at 1024 °C d. Advancing from zero to 491 °C d produces about 7.0442 × 10⁻³²⁵ mg potential, which rounds to zero before the formation cost is applied.

The correction rejects a positive clock advance or structural gain that rounds back to the opening value, as well as a positive potential mass or increment that rounds to zero. The independent test owner holds the build slot and verifies the corrected commit and the regression cases.
