# Wave 3 organ inspector handoff

Branch `sp/w3-presentation`, worktree `E:/cropsim_wt/sp-w3-presentation`. The Core model and managed tests are in `98f1e9159174ed0c5d2166b5cba31062d5920a2d`. The panel, EditMode tests, and inspection guide are in `f8a5702b30416dc7e6eaaa728e8d2c7cb3b7c376`, the tested source. The build used the clean MSVC Release native runtime `585c4c16c83b` with ABI 0.1 and DLL SHA-256 `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`.

## Components and integration

`Core/OrganInspectionModel.cs` in `CropSim.Core` decodes committed day snapshots and optional provenance into typed data. It validates present ID, geometry and trait fields, keeps optional fields unknown, and uses the committed parent graph and inactive flags. It tracks the selected `uint` ID across days of one run, including retained history and days before birth. It clears identity on a different run key. The model translates the native organ type into its mesh/TLS class code, keeps the known values in metres, m², g fresh, and gDM, and reads actual management event fields and stop reasons separately.

`Runtime/OrganInspectorPanel.cs` in `CropSim.Runtime` displays searchable, type-filtered records in a virtualized list. Parent and child controls use botanical attachment. The inspector shows current or retained values with compact invariant numeric formatting, lists available `[M]`, `[E]`, `[D]`, and `[?]` evidence, and labels procedural details and senescent tint as display decisions. Each new Unity `.cs` file includes a matching `.meta`. Existing assembly definitions and project globs discover the sources. `tools/dotnet/CropSim.Core.Tests/Program.cs` gained one registration line. The comparison worker may edit that file from this point.

Create `new OrganInspectorPanel(Action<uint?> onSelectionChanged = null)`. Pass the current slot's committed `JObject` snapshot, its own diagnostics `JObject`, and its stable key to `Load(string runKey, JObject snapshot, JObject provenance = null, string runLabel = null)`. Allocate a distinct key for each successfully published run. `Load` and `ClearRun()` keep the application callback quiet. `Select(uint? organId)` invokes it only on a changed selection. The host can recolor its current mesh from the original vertex colors when `HighlightId` matches a vertex's `organ_id`. An absent, removed, harvested, or unconfirmed organ has a null highlight, even if its ID is still selected. [Controller API and user guide](../ORGAN_INSPECTOR.md)

Controller mounting and mesh recoloring remain with the comparison worker. This panel has no native session dependency. Visual QA in the assembled player follows controller integration. Selection in this component uses the list and relationship controls.

## Verification

The engine-free suite passed 30/30 checks, including five new checks for graph navigation, maximum `uint` IDs, tombstones and run boundaries, separate fresh and dry units, evidence and event readback, input immutability, atomic malformed input diagnostics, and the genuine historical v2 checkpoint. A C# 9 `netstandard2.1` compile against the local Unity 6000.3.28f1 UIElements, Core, Newtonsoft and NUnit assemblies reported zero warnings and errors.

Unity 6000.3.28f1 exited 0 with 24/24 EditMode tests, no failures or skips. Inspector tests exercised numeric identification and callbacks, parent and child controls, distinct run keys, timeline and removal states, mass display, event separation, provenance and input immutability. The Editor reported the NVIDIA RTX A2000. Unity regenerated the tracked solution's project order during import. The isolated worktree restored the previous order before handoff.

Commands were run from this worktree with PowerShell profiles disabled. `process_errors.ps1` suppresses Windows dialogs at process scope. The native DLL and existing A/B loader stubs were copied read-only from main into the matching ignored worker paths required by fixed-path EditMode tests.

```powershell
. ./scripts/process_errors.ps1
dotnet run --project tools/dotnet/CropSim.Core.Tests/CropSim.Core.Tests.csproj -c Release --no-restore
$root = (Get-Location).Path
$logs = Join-Path $root 'out/logs/sp-w3-presentation'
$env:CROPSIM_NATIVE_DIR = 'E:/cropsim/out/install/msvc/Release/bin'
$env:CROPSIM_DATA_DIR = Join-Path $root 'data'
$unity = 'C:/Program Files/Unity/Hub/Editor/6000.3.28f1/Editor/Unity.exe'
$unityArgs = @('-batchmode', '-projectPath', (Join-Path $root 'unity/CropSim'), '-runTests', '-testPlatform', 'EditMode', '-testResults', (Join-Path $logs 'editmode-f8a5702.xml'), '-logFile', (Join-Path $logs 'editmode-f8a5702.log'))
(Start-Process -FilePath $unity -ArgumentList $unityArgs -WindowStyle Hidden -Wait -PassThru).ExitCode
```

Evidence in `E:/cropsim_wt/sp-w3-presentation/out/logs/sp-w3-presentation` includes `managed-f8a5702.log`, `unity-api-compile-final.log`, `editmode-f8a5702.log`, `editmode-f8a5702.xml`, `native-version.json`, and `native-sha256.log`.
