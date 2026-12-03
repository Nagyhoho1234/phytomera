# W4 Research viewer engineering handoff

The Unity viewer begins at **Open Research runs** in `SimulationController`. `ResearchPanel` imports on a worker thread through the managed Research adapter and publishes a complete candidate into the selected slot on the Unity thread. Cancellation and validation failure preserve the existing run and selected DAT. Timeline navigation reads immutable native frames. The Research pane hides the baseline scene and suspends interactive playback while open. Returning restores scene layout and resumes the simulator's existing playback state. [Viewer guide](../W4_RESEARCH_VIEWER_GUIDE.md) · [Scientific admission](W4_RESEARCH_UI_ADMISSION.md)

## Automated Windows smoke

Use a distinct output directory on each invocation. Supply the actual Research-enabled player path and existing input bundles. The flags below open the same panel and use its import, DAT selection and export methods. A successful process writes `research_selftest.json` with the graphics adapter, displayed and last visible DAT, operand format and input hashes, operand committed DAT and native state hash, and export paths.

```powershell
$start = @{
    FilePath = $researchPlayer
    ArgumentList = @(
        '-batchmode', '-researchA', ('"' + $pathA + '"'),
        '-researchB', ('"' + $pathB + '"'),
        '-researchDay', '28', '-researchExport', '-quitAfterResearch',
        '-output', ('"' + $newOutput + '"'), '-logFile', ('"' + $log + '"')
    )
    Wait = $true
    PassThru = $true
    WindowStyle = 'Hidden'
}
$process = Start-Process @start
if ($process.ExitCode -ne 0) { throw "Research smoke failed. See $log." }
Get-Content (Join-Path $newOutput 'research_selftest.json')
```

Omit `-researchB` for one run and select a DAT within its committed range. Without `-researchDay` the viewer uses its initial closing frame, clamped to the common range for a pair. With two operands, `-researchExport` saves the comparison and an organ/event TSV for each operand. With one operand it saves the daily and organ/event TSVs. Invalid input, an incompatible pair, an out-of-range DAT or export failure produces a CropSim error and exits 20 in batch mode. The normal F/B/S `-bundle`, `-selftest`, `-runSpec` and comparison flags retain their established entry points.

## Focused regression fixture

`tests/data/single_plant/research/ctrlplant-ref-d1s1-dat1.csrun.gz` is a deterministic gzip encoding of the accepted direct day-one depth-4 `CTRLPLANT-REF-D1S1` bundle. Its native source was the independent MSVC Release verifier's `control-day-one.csrun` at revision `93eee1d7aa49`. Decoded SHA-256 `9bb583b38f8d3188fb431a716bb4309f86d9148a3a0e5d393b7845b6ba7c1a86` and compressed SHA-256 `7d9039002eefac21ab993c94992bb8649fc6a9f6b0f3f9b061045b92568731a2` identify the 1,894,819-byte payload and 44,968-byte fixture. The tests exercise DAT 0 and DAT 1 including reverse navigation, start/pause/endpoint, exact supplied hashes, day-zero missing flux, same-DAT comparison output, and preservation of the active run after failed or cancelled replacement and a return to the simulator. [Native example provenance and replay checks](W4_CONTROLLED_TESTS.md)

Independent player verification should use actual bundles from both admitted families. The native verification archives include the plant `example-prefix-0.csrun` and `example-whole.csrun`, controlled `control-day-one.csrun`, and the 80-day depth-1 `CTRLPLANT-REF-D1S1` and `CTRLPLANT-LOD-D1S1` pair. DAT 28 in the latter checks the thinning event and historical organ record. [Native runtime identities](W4_CONTROLLED_VERIFIED_RUNTIME.md) · [Viewer release gates](W4_RESEARCH_UI_ADMISSION.md#release-evidence-required)

The implementation compiled with the Unity 6000.3.28f1 Roslyn compiler and the existing Editor assembly references for CropSim.Core, CropSim.Runtime and CropSim.Tests.EditMode. Independent Unity Editor run results, Windows builds, player checks and packaging belong to the separate W4-56 handoff.
