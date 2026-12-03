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
| DAT 68 close selected for the player test | `d048a506e4599cc5de779e8d3a4fc14af5687569f0729c71d71aaa082b782d25` | 9,307,721 · `81bdacc5925bd3de4f2918bddb65c41b6178881a10c9e7cc6da2205f04195396` | 342,424,377 · `da059e4b4abe5c1705f5911afc36284d0f55f13bb13500a5f105d324d0d02318` |

The historical continuation receipt recorded 19.972 seconds of process time and a sampled scratch peak of 488,541,375 bytes. The exact candidate player must supply its own child and player peak working set and scratch measurements. [Original campaign custody review](W4_CONTROLLED_DEPTH4_HOST_REVIEW.md)

I independently streamed the selected DAT 68 archive through gzip and SHA-256, checked the original receipt against the accepted aggregate manifest, and checked all three DAT 68 digest vectors against the corresponding direct-run prefixes.

## Windows publication semantics

I tested the proposed publication primitive on this Windows host with three files in an isolated provisional destination. Direct read handles allowing only read sharing blocked file writes, file rename, unlink and parent-directory rename. A same-directory zero-byte `COMMITTED` marker could be created exclusively while all three handles stayed open. A second attempt to create the marker failed. Locking a sibling hard link blocked writes through the original name while permitting the original name to be renamed. The accepted design therefore uses handles on the verified final names through marker creation. Application-level cancellation, cleanup and player readback remain separate gates.

## Application and verifier source

The authoring controls at `7d300fb3c05361a6fa6cc9e84a8ba5b032605bd4` route the selected snapshot's expected digest to the staging callback, including when a user pastes the quoted path that Windows Explorer supplies. I found that the earlier UI accepted a quoted protected path through the ordinary file-run path. The correction unifies preflight, open and protected dispatch normalization and includes a regression on the legacy Run button with quotes and surrounding whitespace. Ordinary unrelated file inputs still follow their original path.

The packaged probe at `189166397b6864ef802dc935c2d2638a87c89f3c` drives the production UI Toolkit document. Its checks identify A and B by loaded paths, stored and decoded digests, selected DAT and supplied state hashes. The native hidden-record rejection requires the producer's replay error and nonzero exit diagnostic. Unsupported build and size cases require the disabled action and the corresponding admission reason. The probe expands ancestor foldouts, submits actions on attached, enabled controls, and reads the plant and panel through render targets. A separate process opens the saved draft and checks its scenario and lineage bytes against their original digests. Source review admits these tests for the exact candidate build.

I approve continuation component `f958f8005c619aed8e3a631d26282e38e2244738` for integration testing. It archives the imported file, checks its stored SHA-256, applies bounded gzip decode and trailer and decoded SHA-256 checks, holds the staged raw input read-only, and launches the verified pinned CLI. C++ validates and replays the prefix. The managed bridge checks complete build and scenario identity, all supplied state hashes and record digests including optical arrays. Record digesting preserves array order and ignores JSON object property order. All three archived job files are rehashed on the worker under direct locks in the final provisional directory. The UI checks cancellation and publishes the exclusive marker while retaining those locks. Failure and cancellation dispose the owned provisional directory.

The original Windows launcher issued two termination requests during a cancellation race. One succeeded, then the second returned Windows error 5 before the process handle signalled. The fix records a successful termination request under the existing lock, preserves first-attempt failure diagnostics, waits for the owned handle and closes it. I rehashed the final component test log and inspected its actual assertions, including eight cancellation iterations, sealed publication and disposal, reordered prefix records with hidden optics mutations, and both families' gzip DAT 2 → 3 runs. The 68 passing component checks recorded 350,904,320 bytes peak working set and 317,792,256 bytes peak private commit for this run. Log SHA-256 is `eda18a5c49f7ca81a496d989a97c33bf982183d0139244f94447722e9ec43269`. [Component run](<E:/cropsim_wt/unity-continuation/out/continuation-qa/run-r3.log>)

## Rollback

I reopened the old ZIP, checked 55 unique members against their staged files and recomputed the ZIP SHA-256 `7745af3b028d591dadfc27028ca5dc6d96699740d4b41f0561f0c2c333e740fb` at 45,904,541 bytes. Its staged package manifest SHA-256 is `352ab473b1ee241e95bafb8ee85e08b5d87ed6acf245e129a240b0ee4821c7ad`. [Retained Research release](<E:/cropsim_wt/research-execution-acceptance/out/release/CropSim-Research-Windows-x64.zip>)

## First IL2CPP candidate

The relocated player built at `0fd4acc` failed when opening Research. The IL2CPP runtime rejected `DriveInfo.GetDriveFormat` in the disk-space preview before the first workflow control ran. The verified identities below identify the rejected candidate and its diagnostic evidence. [Relocated player failure](<E:/cropsim_wt/unity-release-build/out/exact-0fd4acc/player-workflow/workflow-fail.txt>)

Source `0fd4acce994dbfb9b4034e5b03c781900346a836` built with Unity 6000.3.28f1. I independently enumerated the staged tree, opened every member of the ZIP, enumerated a relocated extraction under a path containing spaces, and compared the names, lengths and SHA-256 values across all three. All 92 unique files agreed, including the manifest of 91 payload files. Both filesystem trees passed case-insensitive uniqueness and reparse-point checks. The 19 data files, 37 controlled catalog files and both base scenarios matched their Git blobs at the build revision. [Build invocation](<E:/cropsim_wt/unity-release-build/out/exact-0fd4acc/stage/editor-command.json>) · [Shipping identity](<E:/cropsim_wt/unity-release-build/out/exact-0fd4acc/shipping-identity.json>)

| Candidate artifact | Bytes | SHA-256 |
|---|---:|---|
| Win64 IL2CPP ZIP | 46,152,204 | `269d548c1a31d4e6b9cf6906b20a04319c0d86506649a47311ebac56c25bef1a` |
| `PACKAGE_SHA256.json` | 16,545 | `3a311b4ec15bed8f0d07615ebbc5edde6ec577b930903fc88e6a13995a60f167` |
| `CropSim.exe` | 667,136 | `7b63833ba48122e485ce9bd7fa5fad3542598c08d9e15d3831273faf1af70dab` |
| `GameAssembly.dll` | 52,555,264 | `802a9e511d7593d4870e5868703bbf2faf585a898aed12177206564960055eec` |
| Baseline `Plugins/x86_64/cropsim_native.dll` | 1,924,096 | `9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a` |
| Private `research-native/cropsim.exe` | 2,978,816 | `7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508` |
| Private `research-native/cropsim_native.dll` | 1,925,120 | `17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb` |

I independently decoded the PE export tables of the candidate baseline DLL and its accepted rollback counterpart. All 93 exported names and ordinals matched. The SHA-256 of their ordered ASCII `ordinal name` lines with LF terminators is `7fa55a73b1e2ae3814c0b839010cd1ff7cb156a0c608034f0e8fbd79de68f204`. This count includes the baseline library's LASzip exports.

## Corrected packaged workflow

The corrected Windows source `1247ec51aba5d494fb3dea093ca1b16bdce75673` queries available bytes using `GetDiskFreeSpaceExW` on the nearest existing directory for the actual staging path. Authoring, continuation preflight and native run admission use the same provider. I reopened its 46,149,556-byte ZIP, verified all 92 members against the staged package, relocated extraction and manifest, and rechecked the data, scenarios and presets against the source revision. ZIP SHA-256 is `bedebde741b8d26c1d1ba56f7f27c47de6e55a861d96af776c79c9e7faf81756`, manifest SHA-256 is `8a03233f576bd024738f1f9ec2b9e531b51063ce9e605e1b1ef3bf7d8eefb218` and GameAssembly SHA-256 is `d2e6f56c02cf99e5bc6d7207aeea03c8b249d9f86b30c52135dccb06496b5533`. Both private producer files and the baseline DLL retained the digests above. [Package identity](<E:/cropsim_wt/unity-release-build/out/exact-1247ec5/shipping-identity.json>)

The actual relocated player's saved beam edit produced input SHA-256 `c6f141227d163a2f0d5214be1c9ae3889d4fab64f404dfea3557c8b5b313f668`. It matched the saved lineage, the archived input and the executed receipt. I read the 143.5 value from the embedded scenario and comparison export, compared DAT 0 and DAT 1 biological hashes with the original, and verified the expected matching transplant and differing DAT 1 result. Both native opening prunes, IDs 7 then 6, produced detached DAT 1 tombstones and exported 25.2 mg structural dry matter per organ. I checked the four small continuation jobs against both native direct references, including exact raw or gzip archive bytes, decoded digest, producer, complete prefix and empty completion marker. [Packaged journey](<E:/cropsim_wt/unity-release-build/out/exact-1247ec5/player-workflow/workflow-verdict.json>) · [UI control ledger](<E:/cropsim_wt/unity-release-build/out/exact-1247ec5/player-workflow/workflow-ui.tsv>)

For each active-child Cancel, Back and window close I verified a distinct observed native child, its stopped state before the action, exit 1, player exit 0, the exact prior bundle and receipt digests and the absence of newly published or provisional jobs. The earlier journey additionally cancelled after preparation. [Cancel](<E:/cropsim_wt/unity-release-build/out/exact-1247ec5/player-cancel/measurement.json>) · [Back](<E:/cropsim_wt/unity-release-build/out/exact-1247ec5/player-back/measurement.json>) · [Window close](<E:/cropsim_wt/unity-release-build/out/exact-1247ec5/player-close/measurement.json>)

The corrected player continued the 342,424,377-byte decoded DAT 68 parent to the 404,042,835-byte DAT 80 direct result. I rehashed the resulting output and the archived parent, independently decoded the archived gzip, checked complete producer and case identities and verified every final job member. The final job contained the raw result, original gzip, receipt and zero-byte marker. Receipt SHA-256 is `464361b298517609519759a36ed73b02d26410f36f411292afabc0f22818f0b6`. The process ended after 118.953 seconds. Across 2,158 samples the counters recorded 577,372,160 bytes peak player working set, 2,871,619,584 bytes peak child working set, 3,207,843,840 bytes maximum sampled combined resident memory and 755,774,933 bytes maximum sampled job-file lengths. These costs describe the named workload. Offscreen DAT 80, 28 and 27 plant readbacks contained 1,789, 1,152 and 1,181 colors respectively. [Fine measurement and readback](<E:/cropsim_wt/unity-release-build/out/exact-1247ec5/player-fine/measurement.json>)

A fresh nonbatch process opened the bundled Run A at DAT 80 through production startup, retained the known stored, decoded and biological digests, and reopened the same saved draft. The uninstrumented ordinary startup did not emit its historical first-viewport-render log in this run. The same hidden-window trial against the accepted rollback also lacked that log. The fresh-process load and the subsequent offscreen captures establish distinct facts. [Nonbatch startup and reopen](<E:/cropsim_wt/unity-release-build/out/exact-1247ec5/player-reopen/workflow-ui.tsv>)
