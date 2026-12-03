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

## Reproduction

Use the exact verified private runtime directory and new isolated output directories. Each native command runs one child at a time. The adverse fixtures include a CRC alteration, an unsupported producer identity, a hidden optical diagnostic modification, a broken controlled forcing schedule and separate stored and decoded byte-limit probes.

```powershell
python -B scripts/verify_research_workflow.py catalog --catalog examples/research/controlled-catalog --runtime $verifiedRuntime --output $catalogEvidence
python -B scripts/verify_research_workflow.py fixtures --runtime $verifiedRuntime --output $workflowFixtures
python -B scripts/verify_research_workflow.py adverse --fixtures $workflowFixtures --stored-limit 536870912 --decoded-limit 536870912
$env:CROPSIM_RESEARCH_WORKFLOW_FIXTURES = $workflowFixtures
dotnet run --configuration Release --project tools/dotnet/CropSim.Core.Tests
python -B scripts/verify_research_workflow.py player --package $verifiedPlayerPackage --fixtures $workflowFixtures --output $playerEvidence
```

W4-67 supplies the exact-player journey, retained depth-4 continuation and resource measurements. The DAT 0 catalog checks and short continuation controls demonstrate runtime compatibility and custody under the named scenarios. Their scope is Research workflow verification.
