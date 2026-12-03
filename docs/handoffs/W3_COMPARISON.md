# Wave 3 SP-06 comparison handoff

## Source and ownership

Branch `sp/w3-comparison`, worktree `E:/cropsim_wt/sp-w3-comparison`, base `0afb2e9471c87dab039ba8eb93ab3886aa63c071`. The branch consumed the inspector model, panel and handoff from the presentation owner. The narrow `Located [L]` correction was submitted separately as `9ea85f21c4c1a158b4d6d78379cc3c178feff4b8`.

| Source | Change |
|---|---|
| `96e30d9de1c5b49fa424f3e16ac2650f7abe38f6` | Two-run controller and selected-run compatibility surface, exact alignment, paired reports and manifests, independent scanner seed adapter, and production driver. |
| `652b9d543c4cc159f99cb707141c92dba0a10b0c` | Slot-specific cancellation through staged readback and publication. Canonical native input comparison, matching live/reloaded scalar and daily forcing, and stricter manifest horizon validation. This is the packaged player revision. |
| `f412ea8b12362228d669664a8e69a0a4ebf34f98` | Focused `carbon_g` label and assertion. The current native driver artifacts carry the explicit assimilated dry-matter metric. |

Owned paths are `Core/{ComparisonModel,ComparisonReportWriter,RunData,ReportWriter}.cs`, `Runtime/{ComparisonPanel,ComparisonRun,SimulationController,ScenarioEditorPanel}.cs`, `Tests/EditMode/ComparisonTests.cs` under `unity/CropSim/Assets/CropSim`, with `.meta` files for new assets. The shared .NET runner registers `tools/dotnet/CropSim.Core.Tests/ComparisonTests.cs`. The scenario panel supplies snapshot/replace entry points for the two independent drafts. [Usage and format](../SCENARIO_COMPARISON.md)

Existing `Timeline`, `Report`, `Simulation`, `ShowIndex` and capture APIs remain the selected-run surface. Each slot owns one committed session and a stable inspector key. Replacement candidates publish after successful readback. The one-job scheduler scopes cancellation to the originating slot. Paired load stages and validates both native bundles before publishing either. The inspector reads the selected committed day, with stable-ID highlighting in the renderer's copy. Canonical executed inputs come from streamed native checkpoints. A temporary checkpoint is written when necessary for a live comparison and removed after extraction. Comparison uses the embedded forcing rows without rereading external sources.

## Tests and exact binaries

Native evidence uses clean MSVC Release `1fa4dd84ce46`, ABI 0.1, installed at `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin`. Its DLL SHA-256 is `9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a`. Editor and standalone were run on an NVIDIA RTX A2000 12GB. The packaged native DLL byte hash matched the immutable install.

| Test | Result | Log under `E:/cropsim_wt/sp-w3-comparison/out/logs/sp-w3-comparison` |
|---|---|---|
| Engine-free .NET 8 Release at `f412ea8` | 34/34, exit 0 | `dotnet-final.log` |
| Unity 6000.3.28f1 EditMode at `652b9d5` | 29/29, zero skips, exit 0 | `editmode-652b9d5-native-1fa4dd8.xml`, corresponding `.log` |
| Unity EditMode at `f412ea8` | 29/29, zero skips, exit 0 | `editmode-f412ea8-native-1fa4dd8.xml`, corresponding `.log` |
| Windows x64 Mono player at `652b9d5` | Build and positive pairs exit 0. Invalid alignment exits 20 with `ok: false`. Existing single-run RX958 scenario path exits 0. | `build-mono-652b9d5-native-1fa4dd8.log`, `player-*-652b9d5.log` |

The first Unity preflight caught a null metric caption during initial UI construction. The final source accepts an empty caption. Controller cases cover two real native runs, an unavailable frame beyond an endpoint, validated chronological and emergence alignment, exact inspector colors and selection lifetime, invalid replacement, early and late cancellation, load cancellation without an active native job, portable manifests, forged metadata, independent seeded TLS, external CSV modification and a legacy environment with reordered equal-coverage daily temperatures. D3D12 logged three deferred buffer warnings at Editor shutdown after the actual compute-buffer scan test. The tests passed and the candidate player logs did not contain those warnings.

Player and managed runtime SHA-256 are `fbd073ca59c4918edbc6704f5393cf59021173af11714c00db4212c50117492b` and `b7b1c247754e97d918e4ba23f79656ed7ba3ed86751939bb02f49eec60e68ba7`. Player path `E:/cropsim_wt/sp-w3-comparison/out/players/comparison-mono-652b9d5/CropSim.exe`.

| Production case | Run A final day and hash | Run B final day and hash |
|---|---|---|
| `emergence-warm-cool` | 211 `69aa2531e3d08664e00c2e0049a1af09` | 42 `f22367924507901ff9991d7a11f2f05f` |
| `chronological-baseline-par` | 65 `94e1ec0942b120b93a76b710a9d78649` | 42 `417bb2a32462a8e6491e33e6a2f159a1` |

Player outputs are under `E:/cropsim_wt/sp-w3-comparison/out/test-results/sp-w3-comparison-player`. The independent acceptance worker verified both against 364 direct native CLI day hashes, aligned metrics, individual/paired reports, moved manifests and four TLS scans. Relevant independent logs are `player-emergence-verifier.log` and `player-chronological-verifier.log` under `E:/cropsim_wt/sp-w3-acceptance/out/logs/sp-w3-acceptance`. Both pairs preserve biological seed `18446744073709551615`. Native TLS acknowledged A observation seed `0` and B observation seed `18446744073709551615`. No desktop capture was used. Geometry and highlight checks use exact committed meshes. A paired-view image and the complete 18-case Mono/IL2CPP matrix are outside this candidate check.

## Reproduce

From the isolated comparison root in PowerShell with profiles disabled:

```powershell
. ./scripts/process_errors.ps1
dotnet run --project tools/dotnet/CropSim.Core.Tests/CropSim.Core.Tests.csproj -c Release --no-launch-profile
$root = (Get-Location).Path
$logs = Join-Path $root 'out/logs/sp-w3-comparison'
$env:CROPSIM_NATIVE_DIR = 'E:\cropsim_wt\sp-w3-native-gate\out\install\msvc\Release\bin'
$env:CROPSIM_DATA_DIR = Join-Path $root 'data'
$unity = 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe'
$project = Join-Path $root 'unity/CropSim'
$test = Start-Process $unity -ArgumentList @('-batchmode','-projectPath',$project,'-runTests','-testPlatform','EditMode','-testResults',(Join-Path $logs 'editmode-f412ea8-native-1fa4dd8.xml'),'-logFile',(Join-Path $logs 'editmode-f412ea8-native-1fa4dd8.log')) -WindowStyle Hidden -Wait -PassThru
if ($test.ExitCode -ne 0) { exit $test.ExitCode }
```

Legacy production tests use the isolated `out/install/msvc/Release/bin/cropsim_native.dll` copy of the exact native DLL. Existing A/B native loader stubs were copied from the verified main build to the matching isolated `spikes/native_stub/out/bin_A/Release` and `bin_B/Release` paths. Build the player using Unity batch method `CropSim.Editor.BuildScript.BuildWindowsPlayer -backend Mono -out <isolated-player-folder>`. The exact run used a hidden Unity window and the same environment as EditMode. Run the player hidden with graphics enabled and no data/native environment override so it uses its packaged files.

Use the [documented driver](../SCENARIO_COMPARISON.md#reproduce-with-the-player) with files under `E:/cropsim_wt/sp-w3-acceptance/examples/single-plant`. Use `warmer.json` to native endpoint versus `cooler.json` through day 42 with `-comparisonAlignment emergence`. Use `baseline.json` through day 65 versus `lower-par.json` through day 42 with `-comparisonAlignment chronological`. Add `-comparisonScans -observationSeedA 0 -observationSeedB 18446744073709551615` to both. The single-run check used the original `-runSpec tests/data/single_plant/contracts/rx958-reduced-weather.json -runDay 3` and retained hash `759bce4add696e7ac131cb4ef519e200`.

The Unity and GPU processes exited and the allocation was released.
