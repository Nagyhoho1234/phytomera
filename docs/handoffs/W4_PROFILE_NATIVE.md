# W4-25 prescribed profile implementation

The native coordinator, strict JSON adapter and typed dispatch through `cropsim run` implement the [accepted W4 profile contract](../science/W4_PROFILE_INTEGRATION_CONTRACT.md) from `bf7ee09` with the strict-deficit carry amendment `fe64e36`. The branch is `sp/w4-profile-native`, based on `9eab90b`. The native value API landed first at `b1a4016`. The [usage guide](../science/W4_PROFILE_USAGE.md) includes the runnable synthetic two-day case and checkpoint workflow.

Each day validates and orders the post-event patch census, applies feedback from opening reserve, integrates prescribed leaf source and subtracts paid maintenance once from gross. The internode kernel receives net input and opening reserve separately, allocates carbohydrate and advances structural state. The profile records the admitted strict-deficit reconciliation as a separate diagnostic and preserves kernel reserve at ties and surpluses. It checks daily and cumulative carbohydrate balances and independently sums patch gross and organ withdrawals/gains. Committed snapshots retain the closing clocks, structural masses and persistent active flags. The run adapter stages output in a same-directory file and commits only after a successful run and complete write.

The author order of the scenario embedded in a bundle keeps each provenance pointer attached to its input record. Kernel inputs, snapshots and diagnostics use canonical identity order. Resume compares stored snapshots, day records, closing state and any supplied daily hashes against a fresh replay before extending. The implementation uses existing CMake discovery and the existing CLI registration. Production profile defaults, C ABI, Unity, baseline scenarios and both admitted research primitives are outside this change.

## Developer verification

PowerShell was started with profiles disabled. The developer shell loads the toolchain and process-local Windows crash-dialog suppression. Configuration and Release compilation succeeded with warnings treated as errors. Builds and logs stayed in `E:/cropsim_wt/sp-w4-profile-native/out/`. The dependency directory was reused with manifest installation disabled. No install or deployment ran.

```powershell
. ./scripts/devshell.ps1
cmake -S . -B out/build/msvc -G 'Ninja Multi-Config' -DCMAKE_C_COMPILER=cl -DCMAKE_CXX_COMPILER=cl -DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake -DVCPKG_TARGET_TRIPLET=x64-windows-static -DVCPKG_HOST_TRIPLET=x64-windows -DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed -DVCPKG_MANIFEST_INSTALL=OFF -DCROPSIM_BUILD_TESTS=ON -DCROPSIM_WERROR=ON
cmake --build out/build/msvc --config Release --target cropsim --parallel 8
./out/build/msvc/bin/Release/cropsim.exe run examples/research/w4_profile_v1.json --days 2 --hash-every-day --out out/logs/w4-uninterrupted.json
```

- The example realized 3 mg structural dry matter on day one, with a zero committed reserve and a diagnostic roundoff of 2⁻⁵² mg CH₂O. After day-two deactivation, gross and allocation were zero and unpaid maintenance was 1 mg CH₂O.
- Splitting after day zero, one or two produced byte-identical complete bundles relative to the uninterrupted run, including daily hashes. Existing output replacement succeeded.
- Duplicate JSON members and a changed organ ID in stored history failed with status 2 and empty stdout. The previous output bundle was preserved.
- An exact demand tie carried 2⁻⁵² mg CH₂O with zero reconciliation. Tiny and huge capacity cases both returned the expected opening feedback of one half and carried their reserve.
- Ordinary versioned baseline run stdout matched byte for byte with the previously accepted leaf-test Release executable at day eight.

The developer evidence is in `out/logs/configure-msvc.log`, `build-msvc.log`, `rebuild-msvc.log`, `profile-smoke.log` and the example bundles. `out/logs/profile-smoke.py` reproduces the developer checks against the worktree executable using the project Python environment. W4-26 independently checks the exact candidate and historical comparators.

Independent review found that dividing reserve by capacity before checking the upper feedback threshold can round a positive photosynthesis fraction to zero. For opening reserve 3.9 mg CH₂O and capacity 3 mg CH₂O, the binary64 inputs give a positive fraction of about 4.93432 × 10⁻¹⁷ under exact arithmetic. The correction evaluates the two weighted reserve differences with compensated binary-scaled products. It also checks that a stored bundle has nonempty core version, Git hash, compiler and build type strings. Replay remains the acceptance check for numerical compatibility across builds. The developer build evidence above applies to `1380e6e`. The independent verifier owns the builds for these corrections.
