# Unity promotion and release handoff

W4-64–66 are implemented, independently reviewed and integrated. **W4-67 is accepted.** The exact Windows x64 IL2CPP build `061f513` passed ordinary startup rendering in active RDP session 2 on 3 December 2026 and is the current Research download. [Independent active-session acceptance](W4_UNITY_ACTIVE_STARTUP_ACCEPTANCE.md)

## Accepted build and evidence

- Built source: `061f5130ba568ca0000a20437907ab76367803f0`, Unity `6000.3.28f1`, Windows x64 IL2CPP, clean tracked inputs and zero build errors.
- [Current Windows player](<E:/cropsim_wt/unity-release-build/out/exact-061f513/stage/CropSim-Research/CropSim.exe>) · [Current Windows ZIP](<E:/cropsim_wt/unity-release-build/out/exact-061f513/CropSim-Research-Windows-x64.zip>)
- [Complete per-file shipping identity](<E:/cropsim_wt/unity-release-build/out/exact-061f513/shipping-identity.json>) · [Verification summary](<E:/cropsim_wt/unity-release-build/out/exact-061f513/verification-summary.json>) · [Post-test integrity](<E:/cropsim_wt/unity-release-build/out/exact-061f513/package-integrity-after-gates.json>)
- [Full acceptance record and reproducible passive launch](W4_UNITY_WORKFLOW_ACCEPTANCE.md) · [Guide](../W4_RESEARCH_VIEWER_GUIDE.md) · [Independent custody review](W4_UNITY_PROMOTION_CUSTODY_REVIEW.md) · [Independent science review](W4_UNITY_PROMOTION_SCIENCE_REVIEW.md) · [Managed/native verification](W4_RESEARCH_WORKFLOW_TESTS.md)

| Artifact | Verified identity |
|---|---|
| ZIP, 46,154,210 bytes | `2792b7e31de04a54b535ead871c5915a830caeff852e2bccc6ec9d1b84245907` |
| `PACKAGE_SHA256.json`, 91 payload files | `049f60c80303f114794d223edda104b16ebc28ae531deb851798ce310b5309d5` |
| `GameAssembly.dll` | `f9eba56f4358518c53bdcc1a95fd8ab156820621a6287ea63caf839eb8af7a20` |
| Native Research producer | `93eee1d7aa49cd5258d836703181a02275f51895` |
| Private CLI / DLL SHA-256 | `7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508` / `17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb` |
| Baseline Unity native DLL SHA-256 | `9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a` |

Every one of 92 unique ZIP members, including the manifest, matches the staged player and a clean extraction under a path containing spaces. All 19 data files, 37 catalog files and both base scenarios match their source Git blobs. The producer identity remains the pinned native revision, not the later application or documentation HEAD.

## Implemented and verified behavior

W4-64 supplies exact-byte untouched input handling, editable whole-plant drafts, immutable canonical controlled presets, separate lineage sidecars and explicit/default provenance. Original row identities preserve measured evidence through removal, reordering and edits. The frozen manifest `7d48a9734658b4cf4cd4964855f1c2c86a9e3ecc6510260120c195496ee7698e` and all 36 presets passed independent pinned native DAT0 validation.

W4-65 supplies New/Open/Controlled selection, forcing and ordered management editing, range application, Save/Reopen, native validation and visible provenance. Both launch paths bind the saved or selected snapshot digest, including quoted paths. Actual packaged controls changed the first beam from 230 to 143.5, retained the transplant hash, changed DAT1 and exported the change. Management leaves 7 then 6 yielded the expected ordered removals, tombstones and 25.2 mg structural-DM exports. Failures and cancellation preserved both displayed runs and drafts. Fresh-process draft reopen passed.

W4-66 supplies immutable raw/gzip continuation, full scenario/build/prefix verification, exact source custody and new receipts. Both families' DAT2→3 outputs match uninterrupted native results byte for byte. Prepared files are verified on a worker under locks; only the short `COMMITTED` marker operation publishes them. Actual Cancel, Back and window close killed only the verified owned child and preserved previous files. The Windows launcher cancellation race and unsupported IL2CPP disk query were corrected. The application document now has responsive parent containment; this does not fabricate a missing host display.

Before the active-session startup check, the exact build passed 15 independently recorded gate exits covering Unity EditMode, hardware Visual, frame oracle, IL2CPP build, staging, ZIP, relocated UI, fresh reopen, fine replay, Cancel, Back, window close, baseline compatibility, viewer smokes and execution/import smokes.

- 94 managed checks, zero skips, warnings or errors, with Core/test/native/scenario tree equivalence from tested `1247ec5` to the accepted build. Complete retained raw/gzip projections match 81 daily, 5,350 organ and 204 ordered event rows per encoding.
- 39 Unity EditMode tests and the exact hardware Visual replay, including three-size contrast, orbit, zoom and reverse scrub. All images came from RenderTexture/AsyncGPUReadback on NVIDIA RTX A2000; no screen capture.
- Nine tomato/potato/maize F/B/S cases match all 1,572 historical daily hashes. The entire 212-row legacy continuation TSV matches the accepted player. All 93 named native export/ordinal records are unchanged.
- All 10 previous viewer and 14 previous execution/import smokes pass. Final package integrity was rechecked after use.

The final retained depth-4 `CTRLPLANT-LOD-D1S1` DAT68→80 job produced the exact 404,042,835-byte archived direct output (`25e26893f9131c1e6834d5c4022a918cca8c51f50e9fed1ea78104861cc9d4e1`). The parent was 342,424,377 decoded bytes. Actual DAT80/28/27 daily, organ and event exports match the native reference, including fruit34's DAT28 thinning and its attachment at DAT27. Runtime was 117.484 seconds; sampled player/native peaks were 577,540,096 / 2,871,693,312 bytes, with a common-time combined peak of 3,207,884,800 bytes and logical job scratch peak of 755,774,933 bytes.

Checkpoint admission is 512 MiB stored gzip and 512 MiB decoded/raw, with a target strictly greater than source DAT through `min(forcing horizon,80)`. The depth guard permits native-valid whole-plant checkpoints at depths 0–4 and canonical controlled checkpoints at depths 1 or 4; controlled depth 5 is outside this continuation envelope. These are workload guards. The measurements describe the named retained case, not a universal bound for arbitrary custom schedules. Display keeps its separate 512 MiB stored-gzip and 3 GiB decoded/raw limits. Authoring offers depths 1/4/5 while preserving imported native-valid depths 0–8. DAT80 is an interactive workload limit, not a biological lifespan or convergence claim.

## Integration and scientific scope

Implementation author commits include draft/catalog `aa4334a`, `1b07115`, `c6615b0`; UI `2f8ecbc`, `7d300fb`, `b362cf3`; continuation `f958f80`, disk-space fix `5210171`; responsive root `834bcc0`; and passive observer `5e575dd`, `f46fb1d`, `206d43c`. Root clean-integrated reviewed changes in `work/unity-promotion-release` and main. Exact package source is `061f513`; subsequent review/status/guide commits do not replace that identity. Detailed independent review tips are science `66d2fab`, custody `d9fded7`, managed `afdec3c`, and verifier guide/handoff `d7672e4`.

Dataset delivery `27c524b` was clean-merged as `ce76017`, preserving author/reviewer Git objects and retained native evidence. W4-71/72 are accepted for their bounded four-source admission and seven completed component evaluations: five failed transfers, Leuven inconclusive and dwarf foliage with no detected incompatibility. No positive whole-plant validation follows. [Dataset delivery](W4_PUBLIC_DATASET_VALIDATION.md)

W4-68/69 were not started. They still require an affirmative scope-specific W4-31 decision, its original qualification/dependency gates, the matched twelve-case Twiggy Red empirical design (or separately prospectively admitted alternative), independently accepted native implementation and profile contract. Controlled refinement and public component availability/results cannot clear those gates. Preserve all 141 depth4/5 sensitivity flags, including ten of 23 fruit contrasts. No BIO profile, coefficient fit or C++ biological change was introduced.

## Ordinary first render and rollback

The fresh non-batch launch in active RDP session 2 automatically displayed the canonical bundled `CTRLPLANT-REF-D1S1` at DAT 80. The existing 928 × 645 pixel plant target in the 1160 × 806.25 UI-point viewport measured 4.76627% non-background pixels on an NVIDIA RTX A2000 using Direct3D 12. The probe wrote `workflow-pass.txt` and exited 0 after 5.313 seconds. It used zero UI actions, explicit render calls or panel target substitutions. After the launch, all 92 package members still matched the pinned manifest, ZIP and relocated extraction by SHA-256 and length. [Launch receipt](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/launch.json>) · [Observation](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/ordinary-startup-observation.json>) · [Independent acceptance and hashes](W4_UNITY_ACTIVE_STARTUP_ACCEPTANCE.md)

The historical passive attempt in disconnected session 2 recorded the correct automatically loaded DAT 80 and canonical digests with a 0 × 0 Unity main display, panel tree and viewport. It exited 31. The earlier `a18507a` package also missed its ordinary render marker in the disconnected session. [Historical launch](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive/launch.json>) · [Historical observation](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive/ordinary-startup-observation.json>) · [Historical session state](<E:/cropsim_wt/unity-release-build/out/exact-061f513/host-display-state.json>) · [Earlier package host control](<E:/cropsim_wt/unity-release-build/out/exact-1247ec5/host-startup-control-a18507a/result.json>)

The accepted rollback player remains `a18507a98aaed163f0991468e80b6fc3db7d20dc`. Its ZIP SHA-256 was reverified as `7745af3b028d591dadfc27028ca5dc6d96699740d4b41f0561f0c2c333e740fb`. Rollback restores the guide and download pointer to that package and retains all new drafts, receipts, immutable native bundles, failed import and startup evidence, and exact `061f513` evidence. The active-session check ran from the staging directory and exited normally. Release verification preserved the canonical installed binary, RAM mount and machine settings, and all owned test processes exited. [Rollback player](<E:/cropsim_wt/research-execution-acceptance/out/release/CropSim-Research/CropSim.exe>) · [Rollback ZIP](<E:/cropsim_wt/research-execution-acceptance/out/release/CropSim-Research-Windows-x64.zip>) · [Rollback acceptance](W4_RESEARCH_EXECUTION_ACCEPTANCE.md)
