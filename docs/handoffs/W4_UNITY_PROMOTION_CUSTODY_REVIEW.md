# Independent custody review of the W4 Research workflow

The verified rollback remains the Windows x64 IL2CPP player built at `a18507a98aaed163f0991468e80b6fc3db7d20dc`. New release acceptance is open. This review began from integration revision `9d9db67` with production baseline `0a547c6`. The catalog and native reference results below were read independently from disk. They qualify the inputs and expected results for the application tests.

## Frozen catalog and native reference trajectories

All 36 catalog inputs matched the original campaign inputs byte for byte. I checked the Cartesian product of REF/SHA/LOD, D0/D1, S0/S1 and depths 1, 4 and 5, plus each file digest in the catalog manifest. The archived comparison roots are `w4-depth1-execution-20261203/inputs`, `w4-depth4-execution-20261203/inputs` and `w4-depth5-native-ram-20261203/inputs` under the controlled tooling worktree's `out` directory. Catalog manifest SHA-256 is `7d48a9734658b4cf4cd4964855f1c2c86a9e3ecc6510260120c195496ee7698e`.

I reopened the 36 DAT 0 native outputs, checked their full input scenarios, case IDs, depths, distinct canonical case digests, pinned native revision, transplant snapshot, daily hash count, empty daily records, output lengths and digests against the execution receipts. I also rehashed the executable and adjacent private DLL used by the fixture generator. The verdict SHA-256 is `998fbfb5eb509e0abea164db53b992fabd4a2de571d5f6eac03d9a4ed999805f`. [Native DAT 0 ledger](<E:/cropsim_wt/unity-workflow-tests/out/workflow-catalog-dat0-r1/verdict.json>)

For both small DAT 2 inputs, I decompressed the gzip independently and compared its complete payload to the raw checkpoint. I compared the pinned native DAT 2 → 3 result byte for byte with the uninterrupted DAT 3 file. Every supplied DAT 0–2 state hash and snapshot, both daily records, the complete embedded scenario and implementation matched the corresponding direct-run prefix. [Fixture ledger](<E:/cropsim_wt/unity-workflow-tests/out/workflow-fixtures-r1/verdict.json>)

| Family | DAT 2 raw bytes and SHA-256 | DAT 2 gzip bytes and SHA-256 | DAT 3 result bytes and SHA-256 |
|---|---|---|---|
| Plant | 147,434 · `999d90a9578d5459be4b879977dd1dec4fdeda5c73039e6453dd9f294acd2e51` | 10,027 · `5096fdd56acf3d302580e132e4ef013625a3fc2c3a1982452837bf8d1e810ae7` | 193,785 · `7ac66d1a5299b37d4d4bb054b4095377067a3bb80f6d60094b1c0628c01a08f8` |
| Controlled | 150,941 · `3939a98ebc1404f020f0fd5c9481b316c2b6e622d8b457b7be61a4c77dbc66af` | 11,101 · `6cfe30900a066dee9c76ef2c54c5642f5edb41d0f0e2d37bf78990587b2c02d8` | 197,614 · `1688cb362235f279ccf09d101a9a704dde4a73aaba2abe913219d84d32eee787` |

## Retained fine checkpoint

I rehashed the accepted depth-4 aggregate manifest, followed its original receipt paths and artifact roots for CTRLPLANT-LOD-D1S1, and streamed the original DAT 27 parent and DAT 80 direct and continuation archives through independent gzip and SHA-256 readback. The campaign manifest SHA-256 is `bf618ea9a4f02ff33a414ac09cdf4e65d1a06efe5960b57acd95cd5f8126ac43`. The three source receipt digests matched the manifest, and the DAT 27 day, snapshot and state-hash digest vectors matched the direct trajectory through its corresponding boundary. Case SHA-256 is `b3ca9469f4e63635fc737e12196777f425bca2d2337ea375b00912938fb10f0d`. [Accepted aggregate](<E:/cropsim_wt/w4-controlled-tooling/out/w4-depth4-execution-20261203/aggregate-manifest.json>)

| Boundary | Receipt SHA-256 | Archived bytes and SHA-256 | Decoded bytes and SHA-256 |
|---|---|---|---|
| Opening DAT 28 follows the DAT 27 close | `e98688eaac345e3baa5dbd1734baf52ca514d6c5e04da36923ce1d936b76aca1` | 2,272,711 · `f59f0b1069d57b1cb6593ad9cd0a2f2aefb42b83dee40e1d87b12995df1d4429` | 84,413,024 · `44b95d5c1cd40d9fdd34592e6d6e4d8ec5f8010f5742cb755295fc925a482c52` |
| Direct DAT 80 | `8ba8b7496b60a9d4dedaeddb40c9f1ff76d534ccb12de52b57c6433348402b1d` | 11,034,562 · `bc5631f52381880530131e81ca4882817ec155b2377ad5597aa731dfcf1d490f` | 404,042,835 · `25e26893f9131c1e6834d5c4022a918cca8c51f50e9fed1ea78104861cc9d4e1` |
| Historical DAT 27 → 80 | `271d22686d48695dfe16560d534af62c08d1f04fb78bbf9ea7e50f79a59f2f2f` | Identical to direct DAT 80 | Identical to direct DAT 80 |

The historical continuation receipt recorded 19.972 seconds of process time and a sampled scratch peak of 488,541,375 bytes. The exact candidate player must supply its own child and player peak working set and scratch measurements. [Original campaign custody review](W4_CONTROLLED_DEPTH4_HOST_REVIEW.md)

## Rollback

I reopened the old ZIP, checked 55 unique members against their staged files and recomputed the ZIP SHA-256 `7745af3b028d591dadfc27028ca5dc6d96699740d4b41f0561f0c2c333e740fb` at 45,904,541 bytes. Its staged package manifest SHA-256 is `352ab473b1ee241e95bafb8ee85e08b5d87ed6acf245e129a240b0ee4821c7ad`. [Retained Research release](<E:/cropsim_wt/research-execution-acceptance/out/release/CropSim-Research-Windows-x64.zip>)
