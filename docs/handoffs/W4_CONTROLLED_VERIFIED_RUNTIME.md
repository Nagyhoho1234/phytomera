# Verified controlled native runtime: host handoff

W4-46 is accepted and integrated at main `f853d0eeeba86d38e85f785faa34387517b000fa`. The production source is `1ebefa5b59a7a69f8a863a74ece26a0d591f7b5e`; the exact independently built and tested tree is `93eee1d7aa49cd5258d836703181a02275f51895`. Main production, tests, build inputs, crop data and examples match that tested tree. The following executables are the verified isolated builds; their embedded build identity remains the tested revision, not the later main merge.

[Independent verification](W4_CONTROLLED_TESTS.md) · [HIGH acceptance](W4_CONTROLLED_NATIVE_REVIEW.md) · [Usage](../science/W4_CONTROLLED_USAGE.md) · [Frozen experiment](../science/W4_CONTROLLED_COMPARISON_CONTRACT.md)

## Exact executable identities

| Field | MSVC | clang-cl |
|---|---|---|
| Executable | `E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin/cropsim.exe` | `E:/cropsim_wt/sp-w4-controlled-tests/out/build/clang/bin/Release/cropsim.exe` |
| SHA-256 | `7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508` | `de28e00cc114cfc196b2e7700c226f900e2dfcd5344747861552369895012d88` |
| Exact compiler string | `msvc 19.51.36263.0` | `clang-cl 23.1.7` |
| Full build revision for runner receipts | `93eee1d7aa49cd5258d836703181a02275f51895` | `93eee1d7aa49cd5258d836703181a02275f51895` |
| Reported short revision | `93eee1d7aa49` | `93eee1d7aa49` |
| Build | clean Release | clean Release |

The MSVC native DLL alongside the executable has SHA-256 `17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb`. Preserve these installations. The canonical shared install and the previously delivered portable research ZIP are older artifacts and must not be substituted for this runtime.

Machine-readable receipts are at `E:/cropsim_wt/sp-w4-controlled-tests/out/logs/w4-controlled-tests/release-toolchain-receipts.json`. The same directory contains final logs, JUnit, the cross-toolchain comparison and the SHA inventory of all 24 full depth-1 bundles. Verify hashes before launching experiments.

## What passed

- 187/187 MSVC Release and 187/187 clang Release CTest checks.
- 56/56 selected AddressSanitizer checks plus four controlled and one existing plant CLI methods, with no findings.
- 432/432 Python tests, zero skips; 1,572 historical hashes and 93 DLL exports preserved.
- 3,712 independent typed assertions per native configuration; all seven normal-CLI methods.
- Every one of the twelve depth-1 cases completed 80 days, with accounting, matched thinning preflight, exact repeat and restart checks. MSVC and clang matched all 972 daily biological hashes and all compared numerical and discrete trajectory values.
- All 36 case/depth identities were checked. Depths 4 and 5 also passed short compatibility controls. The main depth-4 reference example reproduced the verifier's direct/resumed day-1 bundle SHA-256 `9bb583b38f8d3188fb431a716bb4309f86d9148a3a0e5d393b7845b6ba7c1a86`.

The tiny-duration incident-dose and raw-NUL input findings are corrected and covered by permanent tests. W4-44 fruit transport is also integrated and remains independently accepted.

## Continue the separate experiment tooling assignment

The native prerequisite is cleared. The host native build/verification slot is released for **one serial controlled-case process** using the pinned executables above. Continue the existing isolated controlled-tooling assignment without editing native source or main. Preserve its current user-agreed storage budget, compression and deduplication policy. Start with its declared depth-1 exploration plan; inspect the dry-run storage/command plan before execution and retain complete retrievable evidence. No unbounded all-depth expansion follows from this handoff.

For the runner's `--source-revision` and `--cross-source-revision`, use the full **tested build revision** from the table. The separate production-source commit documents source lineage but does not replace the executable's build identity. Use the exact compiler strings and hashes shown above. Obtain the other runner flags from the external coordinator's current interface and README; that branch may still be receiving its own storage-policy changes.

The retained native-test trajectories are compatibility evidence. Their existence does not substitute for the experiment runner's validated manifests, independent reporting, or its full source/demand contrast tables. Reuse an existing artifact only if the evidence workflow explicitly validates its case, build, complete horizon and custody; otherwise execute the planned receipt.

The original depth-4/5 acceptance thresholds remain fixed. Missing finer operands stay inconclusive; coarse runs support exploration and regression only. Full quantitative refinement, empirical validation, exact published-run reproduction and Unity promotion remain separate gates. No parameter fitting or changed density is authorized to force a desired comparison result.

Return the final tooling commit, execution manifest, report paths, disk use, case coverage and unresolved classifications to the host for review and integration. The host still owns shared roadmap updates and acceptance of W4-47 results.
