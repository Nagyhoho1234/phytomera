# W4-37 determinate structural inventory implementation

The staged `sp/w4-plant-native` branch began at `b60c8fc`. It implements the [admitted contract](../science/W4_FULL_PLANT_CONTRACT.md) from `40e1094` and the [independent admission](W4_FULL_PLANT_ADMISSION.md) from `73b339f`. The typed seam landed first at `7f2f5b4`, followed by the graph and ledger at `5435eab`. The implementation branch then merged `c46c8d2` to acquire the accepted optics and its independent verification. The [usage guide](../science/W4_PLANT_USAGE.md) covers the 80-day controlled example, checkpointing and prescribed crossover.

The plant owns append-only organ identities, main and branch rank cursors, issued fruit positions, thermal ages, structural stocks and a separate substrate reserve. Opening management and closing natural shedding are two batches. Each debits reserve once using the removed share of standing structure and records a per-ID export. Removed organs retain their identity and exported structural mass with zero standing stock. Truss fruit slots persist.

The day builds one opening optical scene from realized stem poses and intrinsic one-sided lamina area after management. It integrates each patch once through the accepted leaf source, pays maintenance from gross and uses a shared proportional pool for all eligible organs. Common beta and pool functions were extracted privately from the admitted standalone internode implementation. The root requests one ninth of shoot vegetative potential gain, excluding reproductive support and fruit. The strict-deficit diagnostic precedes closing shedding. The day and complete accepted prefix check carbohydrate balances, structural classes and per-organ cumulative structure. Resuming verifies the stored state, ledger and optional hashes against native replay. Both typed W4 run families use the existing atomic output writer.

## Final acceptance

The accepted W4-37 source is `eacdaa2788df10fcd69fe3d8251fa84eaa64422b`, independently tested at `503500591124280a19e5a4fe34ea9bf4d273f5d0`. Production source, crop data and build definitions match between the source and verifier revisions. The independent acceptance is `802ee91594a3fbb14787a2d653c6aa8127d4c36a`, integrated on main at `819999c8962cb6469f49abc65545c1bfcb90f2eb` after source and tests. The corrected typed boundary rejects inconsistent issued ranks, attachments, predecessors and sibling positions before an opening event can commit. [Independent matrix](W4_PLANT_TESTS.md) · [Final native review](W4_PLANT_NATIVE_REVIEW.md)

| Verification | Result |
|---|---|
| MSVC Release and clang-cl Release | 168/168 in each compiler, with warnings as errors |
| Targeted MSVC AddressSanitizer Debug | 59/59, no sanitizer findings |
| Full Python | 420/420, zero skips |
| Focused W4 and standalone checks | 92,494 assertions in 44 cases per native configuration |
| W4-38 software-control matrix | All 12 CTL cases passed, 4,870 assertions per native configuration |
| Baseline and compatibility | All 1,572 frozen legacy daily hashes and 93 DLL export names and ordinals matched. Tomato F, B and S legacy mesh and scanner PLY bytes matched. Both fixed W4 light modes retained their biological state, daily diagnostics and hashes. |
| Full-plant replay | Complete and resumed bundles matched at cuts 0, 25, 64 and 80. The prescribed replay reproduced all daily ledgers, canonical snapshots and biological hashes. |

The verified isolated MSVC Release CLI is `E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release/bin/cropsim.exe`, SHA-256 `ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc`. The installed DLL SHA-256 is `e50a90a58e2f80f6dabd22d84514c81dffd106ac7025d1881b7d7001bdb66ae4`. The controlled 80-day bundle SHA-256 is `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857`. The [usage guide](../science/W4_PLANT_USAGE.md) uses these verified inputs and executable. Biological comparison qualification and exact published-run reproduction remain separate gates.

## Historical developer verification

PowerShell ran with profiles disabled and the repository developer shell applied process-local crash-dialog suppression. The isolated worktree compiled MSVC Release with warnings as errors using the existing vcpkg prefix and manifest installation disabled. No install or deployment ran.

```powershell
. ./scripts/devshell.ps1
cmake -S . -B out/build/msvc -G 'Ninja Multi-Config' -DCMAKE_C_COMPILER=cl -DCMAKE_CXX_COMPILER=cl -DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake -DVCPKG_TARGET_TRIPLET=x64-windows-static -DVCPKG_HOST_TRIPLET=x64-windows -DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed -DVCPKG_MANIFEST_INSTALL=OFF -DCROPSIM_BUILD_TESTS=ON -DCROPSIM_WERROR=ON
cmake --build out/build/msvc --config Release --target cropsim_core --parallel 8
cmake --build out/build/msvc --config Release --target cropsim --parallel 8
./out/build/msvc/bin/Release/cropsim.exe run examples/research/w4_plant_v1.json --hash-every-day --out out/logs/plant-whole.json
```

- The 80-day run issued 121 identities, including 64 fruit positions and 17 ripe fruits. Main trusses appeared on days 11, 14, 18, 23 and 30 and the three branch terminal trusses on day 41. The first ripe event occurred on day 65.
- Checkpoints at days zero, 41, 65 and 80 reproduced the full bundle byte for byte. Copying all 80 opening optical rows into the corresponding prescribed scenario reproduced the snapshots, diagnostics and biological hashes exactly. Independent daily sums reconciled leaf substrate, organ allocation and reserve exports.
- Opening thinning removed the first fruit at day 26 without recycling its slot. Harvest of the first ripe fruit succeeded at day 66. A day-65 harvest and changed stored growth-rate history failed before altering a pre-existing output file.
- The standalone internode output, the prior fixed prescribed and geometry-resolved examples, and ordinary day-eight production stdout matched the accepted build. The fixed examples matched outside build identification.

Worktree evidence is under `out/logs/`, including `configure-msvc.log`, `build-core-msvc.log`, `build-msvc.log`, `rebuild-msvc.log` and `plant-smoke.log`. `plant-smoke.py` reproduces the developer example, crossover, removal, replay and compatibility checks. The independent verifier owns the separate exact candidate matrix and full historical hashes. This experiment supplies a leaf-only source with equivalent laminae and a complete represented structural inventory. Whole-plant optical calibration, predictive fresh yield and biological comparison have separate evidence gates.

## Historical typed graph integrity correction

High review of `d78157a` found that a typed caller could present a cursor or parent link inconsistent with the issued graph. The corrected step checks the contiguous rank inventory and each stem predecessor and branch insertion at both boundaries. Non-stem organs inherit the parent axis and rank and must occupy their declared leaf, support or fruit positions. Issued slots remain in the graph even when their organs have zero standing mass. Cumulative ledger entries must be finite and nonnegative. Root-only typed controls retain their root and an empty source census.

The MSVC Release rebuild and the developer typed smoke passed. Nine malformed states, including the four reported cases, a missing foliage slot, a duplicate slot, two invalid inherited identities and a negative ledger entry, failed before committing the scheduled prune. A valid prune and an empty-source root-only step passed. The full 80-day smoke also passed again with the same bundle bytes and previous accepted outputs. See `out/logs/topology-build-msvc.log`, `topology-smoke-build.log`, `topology-smoke.log` and `plant-smoke.log`.
