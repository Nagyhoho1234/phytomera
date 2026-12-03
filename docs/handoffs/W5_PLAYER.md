# Wave 5 Windows player release gate

The merged application passed 34 .NET checks and 29 Unity EditMode tests. Both Windows x64 players built successfully. All 18 crop/profile player processes, four comparison exports, and the full RX958 off-screen recording exited 0.

## Source and artifacts

- Player and managed source commit `97f1308d6c0e99cec29f58c3a4d2a6787c046315`, built in `E:/cropsim_wt/sp-w5-player` with Unity `6000.3.28f1`. The Unity and .NET sources match reviewed `f412ea8`. The Standalone scripting backend returned to Mono after the builds. The editor regenerated the local solution order, which was restored after verifying that all project entries matched.
- Native commit `1fa4dd84ce46`, MSVC Release, immutable install `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release`. Both players package native DLL SHA-256 `9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a`. Their 19 packaged `data/` files each match the source checkout by path and SHA-256.
- The independent reference CLI is `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim.exe`, SHA-256 `62a17d3b0cb58883697754350b92a37866aecdc60f14a0accb157b37fade2c77`. Its matching DLL is in the same `bin` directory.
- Windows x64 player directories are `E:/cropsim/out/players/single-plant-release-mono` and `E:/cropsim/out/players/single-plant-release-il2cpp`. Run `CropSim.exe` with its neighboring data and libraries. Unity also generated symbol/debug folders alongside the executables.

| Artifact | SHA-256 |
| --- | --- |
| Mono `CropSim.exe` | `fbd073ca59c4918edbc6704f5393cf59021173af11714c00db4212c50117492b` |
| Mono `CropSim_Data/Managed/CropSim.Runtime.dll` | `eb27c1da9772f3917e5946ce1429021d163acb078b5dce0f4e2836efde600cd5` |
| IL2CPP `CropSim.exe` | `7b63833ba48122e485ce9bd7fa5fad3542598c08d9e15d3831273faf1af70dab` |
| IL2CPP `GameAssembly.dll` | `7600f871a817f04c8d5386603ca660186e01794950d88a4ac0033342a8fd234f` |
| IL2CPP `CropSim_Data/il2cpp_data/Metadata/global-metadata.dat` | `248a500a606834697e0cc7588166ef6b270b35efc1a68d751861c86cb1881374` |

The automatic approval review rejected the proposed replacement of `E:/cropsim/out/install/msvc/Release`. The review described a shared-install replacement covering many files, plus staging and backup artifacts, and required direct user authorization for that exact mutation. It rejected the invocation before process creation. No canonical installation, staging, or backup writes occurred. The release players and CLI above use the immutable tested install.

## Test evidence

All paths under `out/` below are relative to `E:/cropsim`. Local test and build logs are under `out/logs/sp-w5-player`. Run outputs are under `out/test-results/sp-w5-player`.

| Gate | Result | Evidence |
| --- | --- | --- |
| .NET Core runner (Release) | 34/34 passed, exit 0 | `dotnet-97f1308.log` |
| Full Unity EditMode | 29/29 passed, zero failed/skipped, exit 0 | `editmode-97f1308.xml`, `editmode-97f1308.log` |
| Mono Windows x64 build | Succeeded, zero build errors, exit 0 | `build-mono-97f1308.log` |
| IL2CPP Windows x64 build | Succeeded, zero build errors, exit 0 | `build-il2cpp-97f1308.log` |
| Native reference CLI | 10/10 processes exited 0, including capture input | `native-reference/commands.json`, per-case stdout/stderr and bundles |
| Crop/profile player matrix | 18/18 processes exited 0, with daily/final parity | `player-matrix-commands.jsonl`, `backend-native-parity.json`, per-case logs and exports |
| A/B comparison with scans | 4/4 processes exited 0, markers valid | `player-pairs-commands.jsonl`, per-case `comparison_selftest.json` and reports |
| Off-screen capture | Player exited 0, 300 decoded frames and matching video digest | `player-capture-commands.jsonl`, `mono/video` |

### Simulation matrix

Each player ran tomato, maize, and potato in B, F, and S at biological seed 42. Each of the nine independent CLI bundles supplied a day-zero-through-endpoint snapshot and hash for every day. The 1,572 reference days were each matched by both players, giving 3,144 player-to-native daily comparisons. Lifecycle metadata, stage, chronological day, and final hash agreed. All `metrics.tsv`, `provenance.json`, and English Word reports were present and passed file readback.

| Crop | Last day | Rows per case | B hash | F hash | S hash |
| --- | ---: | ---: | --- | --- | --- |
| Tomato | 211 | 212 | `be74e837536471824f74511f5073e25c` | `c5af76c4e80cffc9f907934c5607f68f` | `66268226b39984ae8f6d47c054cc8356` |
| Maize | 150 | 151 | `6b1808705376fa7bdb07b7947d9ef7aa` | `a3de3cb94e6d54607e7ffd9204354dc9` | `b627b04ebe821378d74040e44672074c` |
| Potato | 160 | 161 | `5130dbb4219d97ae33caac989a8a098f` | `ab7ed6673425a20284baa9ac78fa6992` | `c69054d4589b1789488efff6afb5ff64` |

### A/B comparison

Each backend ran both comparison cases. The native biological seed was `18446744073709551615` in both slots. Explicit scanner seeds `0` and `18446744073709551615` were acknowledged for A and B respectively. Per-run and pair artifacts are in `{mono,il2cpp}/{emergence-warm-cool,chronological-baseline-par}`. The two backends produced byte-identical completion markers and aligned TSVs for each case. Independent report, scan, and bundle verification belongs to the acceptance handoff.

| Pair | A and B endpoints | A final state hash | B final state hash |
| --- | --- | --- | --- |
| Warmer versus cooler, emergence alignment | D211 management termination, D42 partial | `69aa2531e3d08664e00c2e0049a1af09` | `f22367924507901ff9991d7a11f2f05f` |
| Baseline versus lower PAR, chronological alignment | D65 partial, D42 partial | `94e1ec0942b120b93a76b710a9d78649` | `417bb2a32462a8e6491e33e6a2f159a1` |

### Off-screen growth recording

`mono/video/baseline-growth.mp4` shows the full RX958 tomato S baseline from day 0 to management termination on day 211. The recorder used the existing off-screen URP camera, render texture and asynchronous readback, followed by NVIDIA RTX A2000 12GB `h264_nvenc`. `ffprobe` counted 300 decoded frames at 1280 × 720, 30 fps, with a 10.000 s duration. The file SHA-256 is `f527ce08a8bfe070980865d41f4d6a09bc8bfdc69d8fb00ea2a1c8006518b182`, matching the recorder manifest. The player matched all 212 independent CLI state hashes through final state `98cd0ee0d2f32b71e5c4c63acd474198`.

Representative decoded frames cover simulation D0, D52, D105, D158, and D211. They show emergence and the sparse S morphology against the dark capture background. `decoded-frames/contact-sheet.png`, `ffprobe.json`, `video-readback.json`, and `baseline-growth.mp4.manifest.json` sit beside the video. This gate exercised the selected-run plant-camera recorder. Comparison and organ-inspector UI interactions were exercised in EditMode. The recorder provides a single plant view and the release driver provides no comparison UI or selected-organ overlay recording path.

## Reproduction

Use the isolated source at `97f1308`, the packaged data for player tests, and a fresh output directory for each run. Keep `CROPSIM_NATIVE_DIR` and `CROPSIM_DATA_DIR` on the explicit native and data inputs for the editor and managed runner. Player checks cleared those overrides so they load their packaged assets. A hidden process inherited the repository's process-scoped Windows error mode on each run. Use the existing `scripts/process_errors.ps1` in PowerShell when reproducing locally.

```powershell
$source = 'E:/cropsim_wt/sp-w5-player'
$unity = 'C:/Program Files/Unity/Hub/Editor/6000.3.28f1/Editor/Unity.exe'
$project = "$source/unity/CropSim"
$native = 'E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin'
$env:CROPSIM_NATIVE_DIR = $native
$env:CROPSIM_DATA_DIR = "$source/data"
dotnet run --project "$source/tools/dotnet/CropSim.Core.Tests/CropSim.Core.Tests.csproj" -c Release
& $unity -batchmode -projectPath $project -runTests -testPlatform EditMode -testResults $testXml -logFile $testLog
& $unity -batchmode -quit -projectPath $project -executeMethod CropSim.Editor.BuildScript.BuildWindowsPlayer -backend $backend -out $package -logFile $buildLog
```

Run once per `Mono` and `IL2CPP` backend with a separate `$package`. The XML harness also stages the same DLL in the isolated project's expected ignored native-install directory for existing real-native tests and uses the existing A/B fixture loader DLLs under `spikes/native_stub/out/`. Exact player and CLI command arrays, actual exit codes, and elapsed seconds are in the JSON/JSONL evidence. For an individual invocation after unsetting the editor overrides:

```powershell
& "$package/CropSim.exe" -batchmode -selftest -crop tomato -variant S -output $case -logFile "$case/player.log"
& "$native/cropsim.exe" run $matchingSpec --out $nativeBundle --hash-every-day
```

The matching CLI specs have the packaged crop's template, the same variant and biological seed 42, and use the default parameter set. For the paired exports, launch each command below on both packaged backends with distinct destinations. `$specs` points to `$source/examples/single-plant`.

```powershell
& "$package/CropSim.exe" -batchmode -selftest -comparisonA "$specs/warmer.json" -comparisonB "$specs/cooler.json" -comparisonDayB 42 -comparisonAlignment emergence -comparisonScans -observationSeedA 0 -observationSeedB 18446744073709551615 -output $pair -logFile "$pair/player.log"
& "$package/CropSim.exe" -batchmode -selftest -comparisonA "$specs/baseline.json" -comparisonB "$specs/lower-par.json" -comparisonDayA 65 -comparisonDayB 42 -comparisonAlignment chronological -comparisonScans -observationSeedA 0 -observationSeedB 18446744073709551615 -output $pair -logFile "$pair/player.log"
```

Run capture on Mono using the compatible LGPL `ffmpeg.exe` at `E:/tools/ffmpeg-lgpl/ffmpeg-n8.1.4-win64-lgpl-shared-8.1/bin/ffmpeg.exe` through `CROPSIM_FFMPEG`.

```powershell
& "$package/CropSim.exe" -batchmode -selftest -runSpec "$specs/baseline.json" -capture "$video/baseline-growth.mp4" -output $video -logFile "$video/player.log"
& $ffprobe -v error -count_frames -show_streams -show_format -of json "$video/baseline-growth.mp4"
```

The focused local evidence runners and readback scripts `reference-runs.py`, `player-runs.py`, `verify-player-parity.py`, and `verify-video.py` are in `out/logs/sp-w5-player`. Performance is measured separately in a quiet hardware window. No production source changed during this gate.
