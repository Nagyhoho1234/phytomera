# Wave 2 SP-04 scenario event editor handoff

## Managed implementation

Implementation `9a898488de6f8bafb9989ff9311f100a66b70fbe` on `sp/w2-editor`, based on `9e479dc2b019992645cf91efbbb46ee28e71fd3f`. Isolated worktree `E:/cropsim_wt/sp-w2-editor`.

- `unity/CropSim/Assets/CropSim/Core/ScenarioEvents.cs` and `.meta` hold the typed draft events and read-only native graph preview. `Core/ScenarioModel.cs` integrates the v2 schema and preserves the eventless v1 default. `Core/RunData.cs` exposes native applied-event text per playback day.
- `unity/CropSim/Assets/CropSim/Runtime/ScenarioEventsPanel.cs` and `.meta` provide event add, edit and delete controls, phase and target lookup, and one exploratory [D] topping preset. `Runtime/ScenarioEditorPanel.cs` integrates the subsection and blocks run/save during a pending event edit. `Runtime/SimulationController.cs` reads existing committed snapshots, checks current resolved native inputs before using their targets, and displays applied events from stored frames.
- `unity/CropSim/Assets/CropSim/Tests/EditMode/ScenarioEditorTests.cs` includes a v2 integration case that derives top and prune targets from native playback, then verifies reordered native execution and v3 replay after an editor save/reload. `tools/dotnet/CropSim.Core.Tests/ScenarioTests.cs` adds four engine-free validation and roundtrip checks. `docs/SCENARIO_EDITOR.md` documents the controls and provenance behavior.

The contract was coordinated with the SP-03 native owner. V2 shares v1 inputs and adds ordered `management.events`. The draft converts to v2 when the user explicitly applies an event. Deleting the last event keeps v2. Submitted order remains available for evidence pointers. Event evidence follows a stable event ID across row shifts. A field change drops evidence attached to its previous value and adds [D] for the changed input. Unaffected crop inputs, advanced fields, evidence and integer widths travel with the document.

The editor validates the action, target shape, phase, unsigned organ ID, within-document conflicts and explicit calendar limit. The native simulator resolves the template, actual graph, dependencies and hard horizon. The graph inspector uses a committed frame from an equivalent submitted scenario. A short native resolution probe detects changed source files even when paths match. The [D] topping preset uses the next stored day after a live primary tomato stem was observed. Manual organ targets are interpreted in their native execution frame. Playback uses the committed native simulation and the requested run day stays a separate execution option.

## Exact-commit checks

Engine-free .NET 8 Release passed 25/25, exit 0. The suite preserved all 21 prior checks and added v2 lossless save/reload, exact max uint64/uint32 values, explicit versioning and atomic rejection, stable-ID evidence rebasing, and playback matching and phase checks. Log `E:/cropsim_wt/sp-w2-editor/out/logs/sp-w2-editor/dotnet-9a89848.log`.

Run from the isolated worktree with PowerShell profiles disabled:

```powershell
. ./scripts/process_errors.ps1
dotnet run --project tools/dotnet/CropSim.Core.Tests/CropSim.Core.Tests.csproj -c Release --no-launch-profile
```

Native candidate integration and Unity compilation are pending a reviewable SP-03 DLL and the reserved isolated Unity slot. The new case `CropSim.Tests.ScenarioEditorTests.V2EditorScheduleMatchesNativeResolvedPlanAndReplay` exercises that boundary. The exact DLL and both worktree commit identities should accompany the XML and Unity log when the gate runs. No Unity process was started in this checkpoint.

## Isolated Unity against the first native preview

Unity 6000.3.28f1 compiled editor source `9a898488de6f8bafb9989ff9311f100a66b70fbe` from checkout `006a3dd065a27f1766c16c288ab88f53614878a3`, which adds this documentation. The immutable SP-03 preview DLL at `E:/cropsim_wt/sp-w2-events/out/install/preview-173289b/bin/cropsim_native.dll` reports clean MSVC Release `173289bcb51b`, ABI 0.1. SHA-256 `8388b0a6a5ca198138ac6307185cd254f1ab825d11ae7edfc127f6a18767829a`.

All 21 Unity EditMode cases passed with zero skips, exit 0, on the NVIDIA RTX A2000 12GB. This includes the positive v2 editor save/reload, sorted plan and v3 checkpoint/replay case. The continued run matched the continuous run over days 0–45. The compiled assembly contained the expected add, apply, cancel, playback target, stable ID and exploratory topping labels, including the en dash and middle dot. The Unicode probe checked the compiled text and the source encoding. Unity reported no C# errors.

Evidence under `E:/cropsim_wt/sp-w2-editor/out/logs/sp-w2-editor` comprises `editmode-9a89848-native-173289b.xml`, `editmode-9a89848-native-173289b.log`, `native-build-info-173289b.log` and `compiled-labels-9a89848-native-173289b.log`.

The legacy production EditMode tests use a fixed local DLL path. An isolated copy of the exact preview was installed at `out/install/msvc/Release/bin/cropsim_native.dll` for that path. The existing A/B loader stubs were copied from the verified main outputs into the matching isolated `spikes/native_stub/out/bin_A/Release` and `bin_B/Release` paths. Reproduce from the isolated editor root with profiles disabled:

```powershell
. ./scripts/process_errors.ps1
$root = (Get-Location).Path
$logs = Join-Path $root 'out/logs/sp-w2-editor'
$env:CROPSIM_NATIVE_DIR = 'E:\cropsim_wt\sp-w2-events\out\install\preview-173289b\bin'
$env:CROPSIM_DATA_DIR = Join-Path $root 'data'
$unityArgs = @('-batchmode', '-projectPath', (Join-Path $root 'unity/CropSim'), '-runTests', '-testPlatform', 'EditMode', '-testResults', (Join-Path $logs 'editmode-9a89848-native-173289b.xml'), '-logFile', (Join-Path $logs 'editmode-9a89848-native-173289b.log'))
$editor = Start-Process 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe' -ArgumentList $unityArgs -WindowStyle Hidden -Wait -PassThru
$editor.ExitCode
```

The independent review's malformed-bundle findings remain open against this preview. The final editor gate uses the corrected native candidate. The isolated Unity process exited and the slot was released.
