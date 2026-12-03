# W4-37 determinate structural inventory implementation

The staged `sp/w4-plant-native` branch began at `b60c8fc`. It implements the [admitted contract](../science/W4_FULL_PLANT_CONTRACT.md) from `40e1094` and the [independent admission](W4_FULL_PLANT_ADMISSION.md) from `73b339f`. The typed seam landed first at `7f2f5b4`, followed by the graph and ledger at `5435eab`. The implementation branch then merged `c46c8d2` to acquire the accepted optics and its independent verification. The [usage guide](../science/W4_PLANT_USAGE.md) covers the 80-day controlled example, checkpointing and prescribed crossover.

The plant owns append-only organ identities, main and branch rank cursors, issued fruit positions, thermal ages, structural stocks and a separate substrate reserve. Opening management and closing natural shedding are two batches. Each debits reserve once using the removed share of standing structure and records a per-ID export. Removed organs retain their identity and exported structural mass with zero standing stock. Truss fruit slots persist.

The day builds one opening optical scene from realized stem poses and intrinsic one-sided lamina area after management. It integrates each patch once through the accepted leaf source, pays maintenance from gross and uses a shared proportional pool for all eligible organs. Common beta and pool functions were extracted privately from the admitted standalone internode implementation. The root requests one ninth of shoot vegetative potential gain, excluding reproductive support and fruit. The strict-deficit diagnostic precedes closing shedding. The day and complete accepted prefix check carbohydrate balances, structural classes and per-organ cumulative structure. Resuming verifies the stored state, ledger and optional hashes against native replay. Both typed W4 run families use the existing atomic output writer.

## Developer verification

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
