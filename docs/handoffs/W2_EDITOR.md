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
