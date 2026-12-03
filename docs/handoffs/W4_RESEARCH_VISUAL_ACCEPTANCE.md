# W4 Research 3D playback and contrast acceptance

The Windows x64 IL2CPP release is at `E:/cropsim_wt/research-visual-acceptance/out/release/CropSim-Research/CropSim.exe`. Launch it with the adjacent files and directories. The regular standalone launch opened the packaged 80-day tomato example and submitted its DAT 80 viewport to the NVIDIA RTX A2000. It recorded `[ResearchGeometry] Off-screen viewport rendered DAT 80 at 1160x804 on NVIDIA RTX A2000 12GB.` The release archive contains the same verified payload.

| Deliverable | SHA-256 |
| --- | --- |
| `out/release/CropSim-Research-Windows-x64.zip` | `958af38b2572b9cac9c6ebccf76fc3e43e9fc89ac4bda19ae73db06dd400873b` |
| `CropSim-Research/PACKAGE_SHA256.json` | `2a5b1b70ae6bc4993d6d531ce1e8a3feba62f558f29e7bd2860dc30890f3b854` |
| `CropSim-Research/GameAssembly.dll` | `cb284df3591124c0012dc3cc4b62b3bf69f36adb91d3b197022da742deecd844` |
| `CropSim-Research/CropSim_Data/Plugins/x86_64/cropsim_native.dll` | `9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a` |
| `CropSim-Research/examples/research/ctrlplant-ref-d1s1-dat80-depth1.csrun.gz` | `c5d75d24ae15394bf9718b0a2fa11c3193ed8801d20fa63ae0a06290c5fc5c91` |

Unity 6000.3.28f1 built source `72a4cadd19cef917e6e8f2f0ca7534a6146f9edd` from the isolated `test/research-visual-acceptance` worktree. Its parent `a0e6d899ff943c2b5d83133682846c1a39d5c0ee` is the production source. The build child adds only the editor verifier, EditMode tests and the local verification script. Git tree comparison confirmed identical build inputs for runtime, Core, shaders, scene and settings assets, themes, data and build scripts. The accepted W3 Project 1 native DLL is from `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin`. All 19 packaged data files matched the repository data byte for byte. The shipped manifest covers 49 payload files. Unity build support folders and debug symbols remain in the isolated evidence directory outside the release. [Previous player acceptance](W4_RESEARCH_VIEWER_TESTS.md)

## Offscreen visual evidence

Unity ran the production Main scene in Play Mode and drove its actual UI Toolkit controls. The harness read the full panel `RenderTexture` via `PanelSettings.targetTexture` and the separate production 3D camera `RenderTexture` via `AsyncGPUReadback`. Both came from the NVIDIA RTX A2000. It captured 13 composited frames and 11 corresponding plant renders. No screen or application capture was used. The pinned source produced the final images and pixel ledger in `out/visual-final/frames`.

| Viewport size | Green pixels in the DAT 80 viewport | Measured enabled Play contrast | Measured disabled Next contrast |
| --- | ---: | ---: | ---: |
| 1280 × 720 | 23,324 | 10.965:1 | 6.139:1 |
| 1920 × 1080 | 52,313 | 11.676:1 | 6.543:1 |
| 960 × 720 | 24,521 | 4.668:1 | 4.597:1 |

The normal and keyboard-focused example button measured 11.441:1 at 1280 × 720. Its focus ring resolved to two UI pixels and changed rendered pixels. At DAT 0 the disabled Previous control measured 6.139:1. The plant grew from 358 rendered vertices at transplant to 13,726 on DAT 80. The harness checked finite projected geometry, all vertices inside the camera frustum at reset framing, actual green pixels in the standalone and composited targets, drag-to-orbit, wheel zoom, and reset. Forward and reverse scrubbing to DAT 27 reproduced the same mesh bounds and camera raster. The final images show the legend identifying the illustrative fruit size as dry mass. The Editor reported a Unity Search index startup exception outside the application. The visual gate exited 0 and generated all expected frames.

## Scientific checks and lineage

The demo is the accepted native depth-1 `CTRLPLANT-REF-D1S1` direct record from producer `93eee1d7aa49`, direct attempt `e6bd3a2028a943bd8be6835dcd15fc4b`. Its decoded SHA-256 is `b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8`. The control retains fruit 34 after DAT 27. The separate retained `CTRLPLANT-LOD-D1S1` case uses the accepted depth-1 archive with decoded SHA-256 `0471bfec1b145a22609b24161690e4a08472678a87609f6c12f84e028a72877e`. It removes that fruit on the opening of DAT 28. The editor imported this operand as Run B and rendered DAT 27, 28 and 80. The displayed geometry excludes fruit 34 from DAT 28 while the native inventory preserves its tombstone and 14.349531557212245 mg structural DM export. [Native lineage](W4_RESEARCH_VIEWER_TESTS.md#native-input-lineage) · [Experiment acceptance](W4_CONTROLLED_RESULTS_HOST_REVIEW.md)

The independent test recomputed internode length and diameter from native `w4_plant_geometry.cpp`, checked parent-tip positions and lateral directions, and matched the run's retained native geometry dimensions. It computed one-sided lamina area from reconstructed corners and checked the native `opening_patches` by organ in the correctly aligned following interval after opening management. DAT 80 used its committed dimensions because the run contains no DAT 81 interval. Geometry projections preserve the attached organ IDs and use unmodified closing stocks. Fruit, truss and root glyph dimensions are illustrative display decisions. The checks cover modeled structural dry matter and committed display geometry under declared forcing. Empirical plant architecture, fresh yield and optical re-evaluation have separate scientific gates. [Geometry contract](../science/W4_RESEARCH_GEOMETRY_CONTRACT.md)

## Release verification

- Full managed Release runner 49/49 with retained native inputs. Full Unity EditMode 35/35 on the NVIDIA adapter. The initial local EditMode attempt from an empty isolated worktree omitted the accepted loader stubs and default DLL and used a null graphics backend. The final run staged immutable copies and used hardware graphics. Both logs remain.
- The IL2CPP release exited 0 with zero build errors. Ten focused Research player smokes passed and independently read back exported TSVs against native JSON. They exercised REF at DAT 0, 27, 28 and 80, same-DAT LOD comparison, unequal horizons, the retained depth-4 DAT 1 prefix, a native standalone plant prefix, incompatible input and an out-of-range request. The smoke case labels `demo-before-thinning` and `demo-after-thinning` refer to the protocol's day boundary, while the actual REF control remains unthinned.
- The accepted Project 1 compatibility suite passed all ten player cases. Tomato, potato and maize in variants B, F and S matched 1,572 independently recorded daily hashes, stages and endpoints. The legacy saved run matched all 212 accepted resumed rows, including final day 211 and hash `343a6c51914729bc139c92b5497164cc`.
- The normal startup check launched the packaged executable with its working directory and only diagnostic output arguments. The process remained live when the hardware render marker appeared, then the harness stopped its own test process. No native W4 simulation was executed for acceptance.

The evidence root is `E:/cropsim_wt/research-visual-acceptance/out`. It holds `dotnet-final.log`, `editmode-gpu/results.xml`, `visual-final/editor-command.json`, `visual-final/frames/rendered-acceptance.json`, `release/build-command.json`, `release/build.log`, `release/startup/result.json`, `release/research-smoke/run-summary.json`, and `release/baseline-smoke/run-summary.json`, `release/legacy-readback.json`, and the shipping package and archive hashes.

## Reproduction

Use an isolated checkout of the pinned source with Unity 6000.3.28f1, the immutable W3 native DLL, the accepted loader stub pair for full EditMode, and the previous Research verification input ledger. Set the process-scoped Windows error mode via `scripts/process_errors.ps1`. The recorded JSON commands use explicit paths. A fresh visual output directory is required for reverse-scrub evidence.

```powershell
$env:CROPSIM_NATIVE_DIR = 'E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin'
$inputs = 'E:/cropsim_wt/w4-research-viewer-tests/out/fixtures-final/inputs.json'
$lod = (Get-Content -Raw $inputs | ConvertFrom-Json).'lod-full'.path
$env:CROPSIM_W4_CONTROLLED_FIXTURE = $lod

# Run these Unity operations separately in the isolated project.
# Visual flags:
#   -batchmode -projectPath $project -executeMethod CropSim.Editor.ResearchVisualAcceptance.Run
#   -visualOutput $frames -visualRemoval $lod -output $runtime -logFile $visualLog
# Player build flags:
#   -batchmode -quit -projectPath $project -executeMethod CropSim.Editor.BuildScript.BuildWindowsPlayer
#   -backend IL2CPP -out $package -logFile $buildLog

python scripts/verify_research_visuals.py frames --output $frames
python scripts/verify_research_visuals.py package --package $package --revision $revision
python scripts/verify_research_visuals.py startup --package $package --output $startup
python scripts/verify_research_visuals.py smoke --inputs $inputs --package $package --output $smoke
```

Staging moves Unity's two non-shipping support directories and native PDB to the separate evidence area before packaging. The manifest is verified before player invocation. [Viewer workflow](../W4_RESEARCH_VIEWER_GUIDE.md)
