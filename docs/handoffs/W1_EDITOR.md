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

The scenario UI retains the existing localized crop selector and Run label. New controls and validation messages are in English. Generic management events belong to SP-03. The numerical preset levels are exploratory design inputs. Integrated tests against the merged state-extraction DLL and the player matrix remain later verification. The isolated Unity process exited and the shared main MSVC DLL and Unity slots were released.
