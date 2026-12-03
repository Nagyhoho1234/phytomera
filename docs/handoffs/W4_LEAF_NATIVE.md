# W4 A2-008 leaf source native handoff

The pure C++ primitive and opt-in JSON CLI implement the [frozen leaf source contract](../science/W4_LEAF_SOURCE_CONTRACT.md) from `ff4c859` on branch `sp/w4-leaf-native`, based on `8071dde`. Both files use the existing automatic source discovery and CLI registration. C++ and the JSON command receive seven explicit inputs and report five numeric fields. The [usage guide](../science/W4_LEAF_SOURCE_USAGE.md) covers the field units, scientific scope and controlled-light example.

The kernel validates all inputs before taking physical zero paths. It evaluates the smaller root using the rationalized, scaled discriminant and exact convexity endpoint formulas. It keeps mantissa and exponent separate through the photon-limited rate, potential, reserve adjustment, interval integration and conversion. Each reported result is rounded at its own step, keeping a subnormal rate from prematurely quantizing an interval amount. A mantissa residual preserves rounding direction at a subnormal midpoint. An underflow to zero or overflow at a required positive value rejects the step.

The primitive reports gross CH₂O for the leaf or declared patch. Maintenance, optical inputs, feedback state, reserve and growth allocation remain with the caller. The contract's leaf-to-internode arithmetic is an acceptance test of the separate primitives, with a single maintenance debit between gross source and net growth-available input.

## Developer verification

The Windows PowerShell session used profiles off and the repo developer shell with process-local error dialog suppression. MSVC Release configuration and compilation succeeded with warnings treated as errors. Build paths are local to the worktree and the existing vcpkg dependencies were accessed with manifest installation disabled. No install or deployment step ran.

```powershell
. ./scripts/devshell.ps1
cmake -S . -B out/build/msvc -G 'Ninja Multi-Config' -DCMAKE_C_COMPILER=cl -DCMAKE_CXX_COMPILER=cl -DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake -DVCPKG_TARGET_TRIPLET=x64-windows-static -DVCPKG_HOST_TRIPLET=x64-windows -DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed -DVCPKG_MANIFEST_INSTALL=OFF -DCROPSIM_BUILD_TESTS=ON -DCROPSIM_WERROR=ON
cmake --build out/build/msvc --config Release --target cropsim --parallel 8
./out/build/msvc/bin/Release/cropsim.exe research-a2-008-leaf-source examples/research/a2_008_leaf_source_v1.json
```

- The controlled-light example returned approximately 5,852.576618135961 µmol CO₂ and 175.6640337295596 mg CH₂O.
- All five result fields passed across the 19 independently calculated fixture cases.
- Developer edge checks passed for an amount whose naive intermediate product overflows, representable subnormal amounts whose naive intermediate product rounds to zero, and a subnormal rate whose latent value produces a normal interval amount. The midpoint case verifies that `I=3 × denorm_min` and `alpha=nextafter(1/6,1)` produce a representable minimum-subnormal photon-limited rate.
- Invalid light response parameters, invalid JSON, overflow and unavoidable underflow returned exit status 2, empty stdout and a stderr diagnostic.

Evidence in `E:/cropsim_wt/sp-w4-leaf-native/out/logs/` includes `configure-msvc.log`, `build-msvc.log`, `rebuild-msvc.log`, `source-example.json` and `leaf-smoke.log`. `leaf-smoke.py` reproduces the developer checks against the worktree executable using the project Python environment. Independent acceptance and comparator verification run separately.

## Denominator correction from independent testing

The developer evidence above covers `7597cd7`. Independent testing found two further cases where the rounded denominator could hide a representable minimum-subnormal potential. With equal light-limited and saturation rates at the minimum subnormal, a positive convexity makes the exact response strictly greater than half that minimum. With zero convexity, a light-limited rate just above saturation also makes the response strictly greater than half. Both cases previously reported an underflow.

Commit `46e4592` retains the residual of the normalized rate ratio and computes the denominator as `1+r` minus the rationalized convexity correction. If the known positive curvature effect falls below the retained precision, its sign resolves an exact subnormal rounding midpoint. The correction leaves a true half-minimum tie at zero convexity subject to the contract's underflow rejection.

Independent testing observed one unit of rounding error for a positive result at a higher subnormal midpoint. With light-limited rate `3 × denorm_min`, saturation rate `15 × denorm_min`, and convexity `denorm_min`, the reported potential was `2 × denorm_min`. The exact potential is just above `2.5 × denorm_min` and rounds to `3 × denorm_min`. The interval amounts in this control remain normal because the calculation carries the scaled rate through integration. High review accepted this finite precision limit and kept the two required first-midpoint regression checks.

The corrected independent build `f073972` passed 135 native tests each under MSVC and clang Release, 15 targeted AddressSanitizer tests and 112 selected Python tests. The installed Release CLI at `E:/cropsim_wt/sp-w4-leaf-tests/out/install/msvc/Release/bin/cropsim.exe` reports a clean `f0739721c994` and reproduces the controlled-light example. The example output read back from that install is `out/logs/tested-install-example.json` in the developer worktree. [Independent verification and artifact hashes](W4_LEAF_TESTS.md) · [Native review](W4_LEAF_NATIVE_REVIEW.md)
