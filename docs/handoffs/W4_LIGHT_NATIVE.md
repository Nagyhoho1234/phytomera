# W4-28 native direct-light geometry

Branch `sp/w4-light-native` starts at accepted prescribed-profile checkpoint `c73ad7f`. The [optical contract](../science/W4_LIGHT_GEOMETRY_CONTRACT.md) was frozen at `ec2f784`. The typed light interface landed first at `8405354`. The new example and [usage guide](../science/W4_LIGHT_USAGE.md) exercise a fixed two-day direct-light scene through normal `cropsim run`.

The optical provider validates declared faces, computes one-sided area and subdivides each facet into equal-area patches. Per-patch visibility excludes the receiving base facet and tests other active laminae and explicit fixed blockers. The optical query uses the contract's scene-relative resolution. The indexed lookup shares the native scanner's bounding-volume subdivision and triangle intersection with separate range, determinant and edge policies. Tomato source geometry uses the display builder's LOD 0 poses, width normalization and lamina triangles before float quantization and display winding duplication.

The profile resolves a day's rows after applying its existing opening deactivation rules. It passes those rows to the same nonlinear leaf calculation and substrate coordinator as the prescribed mode. The bundle preserves the original optical inputs and provenance, maps leaf and patch identities to facets and children, and holds canonical resolved PAR in the daily diagnostics. Replays compare that mapping as well as the existing snapshots, diagnostics and optional hashes.

## Final acceptance

W4-28 native source `892618bca0ef94506ca5740606131c2b0efa3f1c` was accepted in `6868a2f` on independent build `56ad19894b24e9ba2d541818e0b7adf5f20cb1a4`. Its production and test inputs match integrated checkpoint `c46c8d2e300e97b75e4f5ed4f955a6c57e0083f5`. The final verification covers the corrected collinearity, exact and near tangency, blocker edges and grazing rays, unrepresentable beam directions, and compensated beam sums. [Independent tests](W4_LIGHT_TESTS.md) · [Final native review](W4_LIGHT_NATIVE_REVIEW.md)

| Verification | Result |
|---|---|
| MSVC Release, clang-cl Release, targeted MSVC ASan | 156/156, 156/156 and 47/47, with no AddressSanitizer findings |
| Focused geometry, profile and kernel checks | 17,049 assertions in 34 cases in each native configuration |
| Full Python | 420/420, zero skips |
| Baseline and compatibility | 1,572 legacy daily hashes and all 93 DLL exports matched. Legacy tomato F, B and S mesh and scanner PLY files were byte-identical. Prescribed v1 matched its accepted reference. |
| Optical replay | All checkpoint cuts produced the uninterrupted bundle bytes. Prescribed replay of the resolved rows gave identical snapshots, daily diagnostics, closing state and biological hashes. |

The accepted isolated CLI is `E:/cropsim_wt/sp-w4-light-tests/out/install/msvc/Release/bin/cropsim.exe`, SHA-256 `5431fdf425804251bccd8e1bc7f418ac7688c10b248edac34f079fe8182323ca`. Its DLL SHA-256 is `3f7e65467123426df3e4a64d2b199943136942d73cf6f0def09800773bb1722c`. Read the [verified run and resume guide](../science/W4_LIGHT_USAGE.md) for the current CLI workflow.

## Historical developer verification

The PowerShell session ran with profiles disabled. The repo's developer shell applied process-local crash-dialog suppression. The isolated Release CLI built with MSVC and warnings as errors using the existing vcpkg prefix in read-only manifest mode. Build, scene and scratch logs are local to this worktree. No install or deployment ran.

```powershell
. ./scripts/devshell.ps1
cmake -S . -B out/build/msvc -G 'Ninja Multi-Config' -DCMAKE_C_COMPILER=cl -DCMAKE_CXX_COMPILER=cl -DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake -DVCPKG_TARGET_TRIPLET=x64-windows-static -DVCPKG_HOST_TRIPLET=x64-windows -DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed -DVCPKG_MANIFEST_INSTALL=OFF -DCROPSIM_BUILD_TESTS=ON -DCROPSIM_WERROR=ON
cmake --build out/build/msvc --config Release --target cropsim --parallel 8
./out/build/msvc/bin/Release/cropsim.exe run examples/research/w4_light_geometry_v1.json --hash-every-day --out out/logs/geometry-whole.json
```

- In the two-day example, the active leaf that remains in the scene has four bright patches initially and eight after the upper leaf deactivates. Gross carbohydrate is approximately 0.54026676 and 1.08053352 mg CH₂O, and total internode allocation is 0.59026676 and 1.03053352 mg CH₂O respectively.
- Checkpoint cuts after days zero, one and two gave byte-identical complete optical runs with hashes. Feeding the computed absorbed PAR into the corresponding prescribed scenario produced identical state, diagnostics and biological hashes.
- The rectangular blocker left 0.6875 and 0.703125 m² illuminated at depths 3 and 5. Duplicate faces and a modified stored patch mapping failed with status 2 while preserving existing output.
- The accepted prescribed example reproduced its prior snapshots, diagnostics and hashes. The native day-106 legacy mesh and scanner PLY output matched the accepted build byte for byte.

The logs are in `E:/cropsim_wt/sp-w4-light-native/out/logs/`, including `configure-msvc.log`, `build-msvc.log`, `light-smoke.log` and the complete geometry and prescribed bundles and legacy regression outputs. `light-smoke.py` reproduces the developer checks against the worktree executable using the project Python environment. Independent visibility and native verification belong to the separate W4-28 acceptance pass.

## Historical optical predicate correction

Independent review of `5dfbaa2` found false positive area on collinear vertices, nonzero illumination on an exact oblique tangent, and leakage at an oblique blocker edge. The correction retains the high and residual terms of coordinate differences on a power-of-two scale through cross products. It evaluates near-cancelled normal projections against the scaled beam before converting to unit incidence. The optical query uses a signed ray-plane distance followed by projected edge checks at scene-length resolution. A lost nonzero direction component raises a range error before commit. The shared scanner traversal retains its original triangle and distance policies.

The incremental MSVC Release build with warnings as errors succeeded. The developer checks reproduced exact area and tangent classification, positive irradiation for the adjacent binary64 beam direction on each side, opaque edge hits at four blocker thicknesses, and a grazing blocker with a resolvable forward hit distance. An extreme finite direction with a component outside the normalized range was rejected with status 2 and preserved the previous output. The original smoke passed again, including byte-identical legacy mesh and scanner output. Evidence is in `out/logs/predicates-build-msvc.log`, `predicate-smoke.py`, `predicate-smoke.log` and `light-smoke.log`.

The follow-up accuracy changes use the expanded normal projection whenever cancellation could exceed the numerical tolerance. The simultaneous-beam sum retains its compensation when a larger contribution changes the sum's scale. Independent verification checks near-tangent positive flux and the sum of one unit beam with 32,768 half-ULP beams in either order. The developer build evidence above applies to the predicate correction. The final acceptance section records the independent build of the complete follow-up revision.
