# Wave 1 SP-04 scenario editor handoff

## Tested implementation

Implementation `65739993d128444c2a44fd8e56b7be77d3b25181` on `sp/w1-editor`, based on `311b1512e1d24dd09154d96be648bd2fd84bb142`. Worktree `E:/cropsim_wt/sp-w1-editor`. The editor uses the v1 contract frozen from `29f4a2a` and the MSVC production DLL tested on main `d2a8c24`. The DLL SHA-256 was `C73D2924D6DEDCB38B7965A0C0103CE52BCBA96927AB729B790F5A05BE247D90`.

- `unity/CropSim/Assets/CropSim/Core/ScenarioModel.cs` and `.meta` hold the engine-free v1 draft, local validation, forcing and evidence editing, file handling and request preparation.
- `unity/CropSim/Assets/CropSim/Core/ScenarioPresets.cs` and `.meta` define five exploratory [D] forcing profiles. `Core/RunData.cs` contains the immutable execution request. Unity Core auto-references the installed Newtonsoft plugin.
- `unity/CropSim/Assets/CropSim/Runtime/ScenarioEditorPanel.cs` and `.meta` provide the draft form. `Runtime/SimulationController.cs` stages new native sessions and keeps loaded playback until successful readback. `Native/SimulationSession.cs` wraps the existing async C ABI with `RunToAsync(day)`.
- `unity/CropSim/Assets/CropSim/Tests/EditMode/ScenarioEditorTests.cs` and `.meta` and `CropSim.Tests.EditMode.asmdef` exercise the real native bridge and controller. The assembly adds references to existing Core, Runtime and Newtonsoft.
- `tools/dotnet/CropSim.Core.Tests/ScenarioTests.cs`, `Program.cs` and `CropSim.Core.Tests.csproj` add engine-free tests and the Newtonsoft 13.0.2 reference.
- `docs/SCENARIO_EDITOR.md` documents the controls, units, preset values, file behavior and sample reproduction.

The requested day is stored in `ScenarioRunRequest` alongside exact input JSON. It is an execution choice and leaves the scenario's lifecycle and safety fields intact. Editing individual daily values keeps mapped evidence on unchanged cells and clears any old weather hash when embedded rows change. The native run computes the updated hash and resolves crop inputs and forcing coverage. Scenario Save As rebases a relative template to the same target. Relative CSV paths retain the frozen process-working-directory convention. The interactive **Load run bundle** action shows recorded days by default, with an explicit continuation toggle.

## Exact-commit checks

| Check | Result | Log under `E:/cropsim_wt/sp-w1-editor/out/logs/sp-w1-editor` |
|---|---|---|
| .NET 8 Release | Exit 0, 21/21, including the seven new engine-free checks | `dotnet-6573999.log` |
| Unity 6000.3.28f1 EditMode | Exit 0, 20/20, zero skipped, Direct3D 12 on NVIDIA RTX A2000 12GB | `editmode-6573999.log`, `editmode-6573999.xml` |

For all three frozen F/B/S fixtures, the actual native DLL resolved the same manifest input fields from an editor save/reload and the direct inputs. Day 0 through day 3 hashes matched. The weather edit acquired a new native hash and replayed from a standalone bundle. The controller retained the loaded bundle handle, report, selected day, state hash and playing state after native creation failure, a missing bundle, a forcing-coverage refusal and native cancellation. The first cold Unity run found that the coverage refusal is returned during async job submission. Updating that test to cover the submission boundary gave the final passing result.

From the worktree root with PowerShell profiles disabled:

```powershell
. ./scripts/process_errors.ps1
dotnet run --project tools/dotnet/CropSim.Core.Tests/CropSim.Core.Tests.csproj -c Release --no-launch-profile
```

An isolated copy of the tested production DLL is at `out/install/msvc/Release/bin/cropsim_native.dll`. The existing loader tests also use the prebuilt `spikes/native_stub/out/bin_A/Release/cropsim_native.dll` and `spikes/native_stub/out/bin_B/Release/cropsim_native.dll`. Those were copied from the verified main outputs into the worktree. The exact run used the same production DLL from main for `CROPSIM_NATIVE_DIR`. The isolated copy allows reproduction after main advances.

```powershell
. ./scripts/process_errors.ps1
$caseRoot = (Get-Location).Path
$editorOut = Join-Path $caseRoot 'out/logs/sp-w1-editor'
New-Item -ItemType Directory -Force $editorOut | Out-Null
$env:CROPSIM_NATIVE_DIR = Join-Path $caseRoot 'out/install/msvc/Release/bin'
$env:CROPSIM_DATA_DIR = Join-Path $caseRoot 'data'
$unityArgs = @('-batchmode', '-projectPath', (Join-Path $caseRoot 'unity/CropSim'), '-runTests', '-testPlatform', 'EditMode', '-testResults', (Join-Path $editorOut 'editmode-6573999.xml'), '-logFile', (Join-Path $editorOut 'editmode-6573999.log'))
$editor = Start-Process -FilePath 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe' -ArgumentList $unityArgs -WindowStyle Hidden -Wait -PassThru
$editor.ExitCode
```

The scenario UI retains the existing localized crop selector and Run label. New controls and validation messages are in English. Generic management events belong to SP-03. The numerical preset levels are exploratory design inputs. The isolated Unity process exited and the shared main MSVC DLL and Unity slots were released. The merged verification follows below.

## Integrated verification on main

The editor and checkpoint budget tests were integrated in `e1cba30e9a5e5b31807eb9605d07b8127e1d2240`. The checkout used to build the player was `f926f654053a16b6016dc10b23714a6bacc72170`. Only `docs/SINGLE_PLANT_EXECUTION_LEDGER.md` changed between these two commits. The installed native CLI and DLL reported MSVC Release `966b96bfcb1d`, clean, ABI 0.1. That native build includes state extraction `725c8f6`.

| Check | Result | Log under `E:/cropsim/out/logs/sp-w1-editor-integrated` |
|---|---|---|
| .NET 8 Release | Exit 0, 21/21 | `dotnet-e1cba30.log` |
| Unity 6000.3.28f1 EditMode | Exit 0, 20/20, zero skipped | `editmode-e1cba30.log`, `editmode-e1cba30.xml` |
| Windows x64 Mono player build | Exit 0, zero build errors, RTX A2000 12GB with Direct3D 12 | `build-mono-f926f65.log` |
| Four Mono player smokes and direct native comparisons | Four exit 0, all 224 daily hashes, stages and exported numeric metrics matched | `player-*.log`, `native-*.log`, `verify-smoke.log` |

The packaged Mono player is `E:/cropsim/out/players/sp-w1-editor-integrated-mono`. It contains `MonoBleedingEdge/EmbedRuntime/mono-2.0-bdwgc.dll` and the copy of the installed native DLL. SHA-256 identities are recorded in `E:/cropsim/out/test-results/sp-w1-editor-integrated/smoke-verification.json`.

| Artifact | SHA-256 |
|---|---|
| `CropSim.exe` | `fbd073ca59c4918edbc6704f5393cf59021173af11714c00db4212c50117492b` |
| `CropSim_Data/Managed/CropSim.Runtime.dll` | `f3cb4936634c6a05c093c27a768571adea899a233728d9b8842c73f6c43a28aa` |
| Packaged and installed `cropsim_native.dll` | `59fd870694af79cf85bf3a6e50527d739dbceedd881751855d35e3579a657689` |
| Installed `cropsim.exe` CLI | `6e3cab563d9e53c9a23b423768cda77f9de221d7e18567c2f2be0aa40c1fc6e2` |

| Player input | Last day | Matching days | Final native state hash |
|---|---:|---:|---|
| `rx958-reduced-weather.json` | 3 | 4 | `759bce4add696e7ac131cb4ef519e200` |
| `potato-botanical-temperature.json` | 3 | 4 | `0b5b09d0d23b1749f1acd827de7d7b02` |
| `tomato-fractal-mixed.json` | 3 | 4 | `f51a1a27fec7eae3fef0ab7f971aa9a7` |
| Default B tomato, seed 42, managed season | 211 | 212 | `be74e837536471824f74511f5073e25c` |

The player resolved all three v1 inputs as the direct CLI did and matched the frozen metadata. The player input for RX958 preserved `18446744073709551615`. The potato prefix retained the 12-day safety limit while stopping readback on day 3. All four outputs contained their scenario, provenance, daily metrics and readable DOCX. The default B tomato reported 172 plant returns among 4,061 total TLS returns on peak-leaf day 106. The TLS metadata referenced the same day-106 state hash as the direct CLI and the PLY vertex count matched the scanner record. This check compares the stored states and their presentation exports against the native source of truth.

### Integrated reproduction

Use the main checkout and installed Release files identified above. Launch PowerShell with profiles disabled. For .NET, use the same command as the isolated reproduction. For EditMode, set `CROPSIM_NATIVE_DIR` to `E:/cropsim/out/install/msvc/Release/bin` and `CROPSIM_DATA_DIR` to `E:/cropsim/data`. Use the same Unity invocation as the isolated reproduction with `E:/cropsim/unity/CropSim` as the project and integrated XML and log paths.

The build helper delegates to `CropSim.Editor.BuildScript.BuildWindowsPlayer`. The exact integrated run used the same method directly with graphics enabled and a hidden window:

```powershell
. ./scripts/process_errors.ps1
$repo = 'E:\cropsim'
$logRoot = Join-Path $repo 'out/logs/sp-w1-editor-integrated'
$playerDir = Join-Path $repo 'out/players/sp-w1-editor-integrated-mono'
$env:CROPSIM_NATIVE_DIR = Join-Path $repo 'out/install/msvc/Release/bin'
$env:CROPSIM_DATA_DIR = Join-Path $repo 'data'
$buildArgs = @('-batchmode', '-quit', '-projectPath', (Join-Path $repo 'unity/CropSim'), '-executeMethod', 'CropSim.Editor.BuildScript.BuildWindowsPlayer', '-backend', 'Mono', '-out', $playerDir, '-logFile', (Join-Path $logRoot 'build-mono-f926f65.log'))
$build = Start-Process 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe' -ArgumentList $buildArgs -WindowStyle Hidden -Wait -PassThru
if ($build.ExitCode -ne 0) { exit $build.ExitCode }
```

Clear any `CROPSIM_DATA_DIR` and `CROPSIM_NATIVE_DIR` environment overrides before starting the player. Use its folder as the working directory. Start each run hidden with `-batchmode -selftest` and its own `-output` and `-logFile`. Supply `-runSpec <absolute-fixture-path> -runDay 3` for each frozen fixture. Use `-crop tomato -variant B -scan` for the default full run. Run the installed CLI with `run <fixture-path> --days 3 --out <reference-bundle> --hash-every-day` for each fixture. For default tomato, omit `--days` and use the explicit default input under `native-reference/default-tomato-spec.json`. The verification invocation used the project venv's Python on `out/logs/sp-w1-editor-integrated/verify-smoke.py`. The per-case outputs and native reference bundles are under `E:/cropsim/out/test-results/sp-w1-editor-integrated`.

The full 18-case Mono/IL2CPP player matrix remains for release verification. All integrated verification processes exited, and the Unity/GPU slot and shared installed MSVC dependency were released.

## Final MSVC asynchronous completion gate

Main `171e71d9386717d40899e70a3ef221aa75f48a3d` includes the asynchronous completion correction `ca027df92daecaac7846e2b32a6ddb39d86b711c`. The installed DLL's `cs_build_info` reported clean MSVC Release `171e71d93867`, ABI 0.1. The DLL SHA-256 before and after the test was `820c88c8ce0c7c2f3fbe459f77f3b6716f45ce69d6af84e609d812a976e3a8e0`.

The targeted Unity EditMode suite `CropSim.Tests.ScenarioEditorTests` passed all six cases with zero skips and exit 0. The three frozen fixture comparisons, embedded weather rehash and replay, native coverage rejection and controller failure/cancellation restoration all passed. Unity 6000.3.28f1 ran on an NVIDIA RTX A2000 12GB. The Unity process exited and the slot was released.

Evidence under `E:/cropsim/out/logs/sp-w1-editor-integrated` comprises `scenario-editmode-171e71d.xml`, `scenario-editmode-171e71d.log` and `native-build-info-171e71d.log`. Reproduce with the integrated EditMode invocation, adding `-testFilter CropSim.Tests.ScenarioEditorTests` and selecting the logs above. Keep the explicit `CROPSIM_NATIVE_DIR` and `CROPSIM_DATA_DIR` environment values and match the installed DLL hash. The preceding 20 Unity, 21 .NET and four Mono results identify their earlier native build and cover the unchanged editor and player source.
