# W4-61 native research scenario execution

Production is on `feature/research-native-execution` at `95c97b79ba73400fbbc9ff429c4be4f3a8c6f05a`, including `748f171d19ec66a22f9d4657853c7a1ff3d78f7f`. It uses the embedded-scenario validation callback from the W4-62 importer at `5cd8dd168469819edb4f145a9629209049afea88`. [Execution contract](../science/W4_RESEARCH_EXECUTION_CONTRACT.md) · [Operator guide](../W4_RESEARCH_VIEWER_GUIDE.md)

- `ResearchExecutionScenario` admits the versioned whole-plant and controlled inputs with explicit DAT 0–80 and up to 32 MiB of UTF-8 scenario bytes. It compares all embedded scenario values, allowing the pinned serializer's plant defaults and equivalent numeric representations. Optics, forcing, management and provenance remain native inputs.
- `ResearchExecution` and `ResearchExecutionProcess` use a unique staging directory, the original staged bytes, the exact executable and adjacent DLL, and one hidden child with both pipes drained to 4,096-character tails. Successful native exit and full import with matching scenario, requested DAT and build precede publication. A successful job saves the input, bundle and receipt together. Failure or cancellation removes the pending job while leaving existing committed results available.
- `ResearchExecutionPanel` exposes the explicit run and cancel controls. `ResearchPanel` retains the last committed runs and selects Run A at the endpoint of a successful execution. Leaving Research, detaching the panel and destroying the controller cancel a pending execution.
- `BuildWindowsPlayer` packages the verified executable and DLL beside the player under `research-native` when `-researchNativeDir` or `CROPSIM_RESEARCH_NATIVE_DIR` is set. The staged directory includes `RUNTIME_SHA256.json`. The current example trajectory and two exact source scenario examples go under `examples/research`. The F/B/S DLL continues to use `CropSim_Data/Plugins/x86_64`. A build without a configured research runtime follows the previous packaging path. [Verified native pair](W4_CONTROLLED_VERIFIED_RUNTIME.md)

## Verification

Ran from `E:/cropsim_wt/research-native-execution` with PowerShell profiles disabled:

```powershell
$env:CROPSIM_RESEARCH_NATIVE_DIR = 'E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin'
. ./scripts/process_errors.ps1
dotnet run --project tools/dotnet/CropSim.Core.Tests/CropSim.Core.Tests.csproj -c Release
```

Exit 0. All 58 managed checks passed. The execution checks exercised pinned native plant DAT 0 with a producer default, pinned controlled depth 1 DAT 1, native rejection with exit diagnostics, byte-for-byte staging in a Unicode path, scenario provenance and forcing discrepancies, wrong runtime identity, active child cancellation, dual-pipe pressure, prior output preservation and atomic publication. `git diff --cached --check` passed. No Unity Editor, player build or full controlled campaign was launched by this implementation worker.

For integrated player acceptance, launch a packaged player with `-researchScenario <path> -researchRunDays <DAT> -quitAfterResearch -output <directory>`. The existing research automation receipt includes the executed scenario SHA-256 and the committed bundle path for scenario runs. The independent verifier owns Unity, the package and rendered evidence.
