# Independent Research workflow checks

## Frozen catalog and native direct controls

All 36 combinations of REF/SHA/LOD, D0/D1, S0/S1 and depth 1/4/5 passed the pinned native parser at DAT 0. The catalog matches manifest SHA-256 `7d48a9734658b4cf4cd4964855f1c2c86a9e3ecc6510260120c195496ee7698e`. Every input matched the independently regenerated file byte for byte. All 36 results carried distinct native case digests, the pinned base identity, the expected 80-DAT forcing horizon and a matching embedded scenario. The children ran serially. Their maximum observed working set was 9,347,072 bytes and maximum sampled per-invocation output was 64,940 bytes. Total observed native execution time was 1.343 seconds. [DAT 0 verdict](<E:/cropsim_wt/unity-workflow-tests/out/workflow-catalog-dat0-r1/verdict.json>)

The verifier copied and hashed the accepted private CLI and adjacent DLL, then checked the producer declared in each bundle against the clean MSVC Release build `93eee1d7aa49cd5258d836703181a02275f51895`. The catalog verdict SHA-256 is `998fbfb5eb509e0abea164db53b992fabd4a2de571d5f6eac03d9a4ed999805f`. [Pinned runtime](W4_CONTROLLED_VERIFIED_RUNTIME.md)

The same native producer generated direct depth-1 DAT 2 and DAT 3 controls for both families. Resuming the real DAT 2 inputs produced the same bytes as each direct DAT 3 run and retained all three prefix state hashes. The whole-plant DAT 1 management control pruned attached leaf 7 and then leaf 6 with 25.2 mg structural dry matter exported per event. Its repeated-leaf counterpart failed with an invalid-or-duplicate-target diagnostic and no bundle. All eight fixture invocations matched their expected outcomes. Maximum observed native working set was 10,182,656 bytes and maximum sampled per-invocation output was 197,614 bytes. The fixture verdict SHA-256 is `310e51dff2e867d3c98fc149219243749f11bb4e27827882d31726b63b18606c`. [Fixture verdict and command lines](<E:/cropsim_wt/unity-workflow-tests/out/workflow-fixtures-r1/verdict.json>)

| Depth-1 native control | Plant SHA-256 | Controlled SHA-256 |
|---|---|---|
| Raw DAT 2 parent | `999d90a9578d5459be4b879977dd1dec4fdeda5c73039e6453dd9f294acd2e51` | `3939a98ebc1404f020f0fd5c9481b316c2b6e622d8b457b7be61a4c77dbc66af` |
| Gzip DAT 2 parent | `5096fdd56acf3d302580e132e4ef013625a3fc2c3a1982452837bf8d1e810ae7` | `6cfe30900a066dee9c76ef2c54c5642f5edb41d0f0e2d37bf78990587b2c02d8` |
| Direct and continued DAT 3 | `7ac66d1a5299b37d4d4bb054b4095377067a3bb80f6d60094b1c0628c01a08f8` | `1688cb362235f279ccf09d101a9a704dde4a73aaba2abe913219d84d32eee787` |

## Integrated managed verification

The clean detached tree `9d56d2d173323139a12e0133ccf8bb79e610ac88` built in Release with zero warnings and errors. The exact suite passed **91/91 checks with zero skips**. The project, Core sources and Research examples are byte-identical at Windows build candidate `ac736ccf26f5a07072162ec27d7672e0afff114c`. The latter changes an acceptance-probe diagnostic and two review handoffs. [Build log](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-9d56d2d/build.log>) · [Functional log](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-9d56d2d/functional.log>) · [Exact inputs](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-9d56d2d/inputs.json>)

The saved first-beam edit from 230 to 143.5 µmol photons m⁻² s⁻¹ matched the original DAT 0 biological hash and changed DAT 1. Its receipt and sidecar preserve the executed and source SHA-256 digests. A file changed after save failed the staged digest check. Management checks kept the prior close eligible after a same-DAT forcing edit and invalidated it after a prior-DAT edit. Native opening events preserved their order, tombstones and exported dry mass.

The real managed bridge produced exact direct DAT 3 output from plant and controlled DAT 2 parents in raw and gzip form. Reordering checkpoint object members preserved replay and archived the reordered parent bytes. Corrupt trailer, unsupported build and format, changed source, invalid target and size probes failed. Changing a skipped optical record left the display hashes intact and failed pinned native replay. Publication verified all three staged files, refused mutation under the file locks and removed a cancelled provisional result without publishing an empty `COMMITTED` marker.

The suite ran in 31.563 seconds. Managed peak working set was 310,120,448 bytes and peak private commit was 264,966,144 bytes. The 26 observed serial native children had peak working set of 10,309,632 bytes and peak private commit of 3,760,128 bytes. Sampled managed-test temporary file use peaked at 36,905,018 bytes. The functional log SHA-256 is `bdaf7faccd95e2dd9a7c504ccd41365303e7a3a161943eec23ba8018fb97a390`. [Resource observations](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-9d56d2d/observed-resources.json>)

Read-only import of the retained depth-4 `CTRLPLANT-LOD-D1S1` archive and its raw equivalent produced 164 exports. The independent Python readback matched the native horizon, metadata, units, daily state hashes, 81 daily rows, 5,350 organ rows and 204 ordered events for each form. The stored archive is 11,034,562 bytes and its decoded payload is 404,042,835 bytes. The projection verdict SHA-256 is `275110951fda1bf7ca001fd53fed5f121bfba7021ae6d3173d6f6e71ce0b98e0`. [Full projection verdict](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-9d56d2d/fine-exports/projection-verdict.json>) · [Prior archive custody](W4_RESEARCH_EXECUTION_ACCEPTANCE.md)

### Windows staging-space fix

The corrected tree `1247ec51aba5d494fb3dea093ca1b16bdce75673` passed **94/94 Release managed checks with zero skips, build errors or warnings**. Three checks exercised the Windows free-space provider on an existing Unicode staging directory, future paths and invalid paths. The test confirmed that an obstruction at the configured staging location returns unknown and preserves the blocking file. The Windows path calls `GetDiskFreeSpaceExW`, and the portable `DriveInfo` fallback is excluded from IL2CPP compilation. The original managed suite and both depth-4 import and export projections passed again. The regenerated projection verdict is byte-identical to the earlier verdict. [Exact inputs](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-1247ec5/inputs.json>) · [Build log](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-1247ec5/build.log>) · [Functional log](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-1247ec5/functional.log>) · [Projection verdict](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-1247ec5/fine-exports/projection-verdict.json>)

The repeat took 32.563 seconds. Managed peak working set was 309,075,968 bytes and peak private commit was 264,572,928 bytes. The 26 observed serial native children had peak working set of 10,305,536 bytes and peak private commit of 3,756,032 bytes. Sampled managed-test temporary file use peaked at 36,905,018 bytes. The functional log SHA-256 is `1e0719dd2c40009193b81b72e48bcc103b79dd9e365d2eeede65021b702798f3`. [Resource observations](<E:/cropsim_wt/unity-workflow-integrated-tests/out/managed-exact-1247ec5/observed-resources.json>)

## Reproduction

Use the exact verified private runtime directory and new isolated output directories. Each native command runs one child at a time. The adverse fixtures include a CRC alteration, an unsupported producer identity, a hidden optical diagnostic modification, a broken controlled forcing schedule and separate stored and decoded byte-limit probes.

```powershell
python -B scripts/verify_research_workflow.py catalog --catalog examples/research/controlled-catalog --runtime $verifiedRuntime --output $catalogEvidence
python -B scripts/verify_research_workflow.py fixtures --runtime $verifiedRuntime --output $workflowFixtures
python -B scripts/verify_research_workflow.py adverse --fixtures $workflowFixtures --stored-limit 536870912 --decoded-limit 536870912
$env:CROPSIM_RESEARCH_WORKFLOW_FIXTURES = $workflowFixtures
$env:CROPSIM_W4_CONTINUATION_FIXTURES = $workflowFixtures
$env:CROPSIM_RESEARCH_NATIVE_DIR = $verifiedRuntime
$env:CROPSIM_W4_EXECUTION_SEMANTIC_FIXTURE = $retainedControlledDat1
$env:CROPSIM_W4_DEPTH4_LOD_FIXTURE = $retainedDepth4Gzip
$env:CROPSIM_W4_DEPTH4_RAW_FIXTURE = $retainedDepth4Raw
$env:CROPSIM_W4_DEPTH4_ACCEPTANCE_EXPORTS = $fineExports
dotnet run --configuration Release --project tools/dotnet/CropSim.Core.Tests
python -B scripts/verify_research_execution.py projection --fixtures $retainedExecutionFixtures --exports $fineExports
python -B scripts/verify_research_workflow.py player --package $verifiedPlayerPackage --fixtures $workflowFixtures --output $playerEvidence
```

W4-67 supplies the exact-player journey, retained depth-4 continuation and resource measurements. The DAT 0 catalog checks and short continuation controls demonstrate runtime compatibility and custody under the named scenarios. Their scope is Research workflow verification.
