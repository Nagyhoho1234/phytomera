# Inspect a committed W4 run in CropSim Research

Research opens committed Twiggy Red whole-plant and controlled outputs from the native CropSim CLI. It displays modeled structural dry matter and carbohydrate bookkeeping under the recorded forcing. The viewer checks the structure and consistency of imported records for display. The source bundle retains the full native diagnostics. [Research playback contract](science/W4_RESEARCH_UI_CONTRACT.md)

The accepted Windows players are [IL2CPP](<E:/cropsim_wt/w4-research-viewer-tests/out/55abcd8/players/research-il2cpp/CropSim.exe>) and [Mono](<E:/cropsim_wt/w4-research-viewer-tests/out/55abcd8/players/research-mono/CropSim.exe>). Keep each executable beside its data directories. Each package includes a README and the sample `examples/research/ctrlplant-ref-d1s1-dat1.csrun.gz`: use its absolute path for the first import. The sample contains DAT 0 and DAT 1 of a declared depth-4 native run. [Release evidence](handoffs/W4_RESEARCH_VIEWER_TESTS.md)

## Open and play a run

1. Open a CropSim Windows player that includes **Open Research runs**. Select that button in the main sidebar.
2. Paste the local path of a `.csrun` or `.csrun.gz` file into **Run A → Bundle path** and select **Load run A**. The file and its decoded JSON can each be up to 32 MiB. A committed prefix provides a smaller file when a full bundle exceeds the limit. **Cancel import** cancels a pending load and retains the previously loaded run.
3. Set **Days after transplant (DAT)** with the slider or its numeric field. DAT 0 shows the initialized transplant. DAT 1 and later show the closing inventory and the ledger and events for that day. Use **Previous day** and **Next day** to move by one stored frame. **Play** advances through the committed frames, **Pause** holds the displayed frame, and playback stops at the endpoint. Press **Play** at the endpoint to start again at DAT 0.
4. Read the stable IDs and recorded events under **Native inventory and events**. The organ list keeps the removal DAT and exported structure of removed organs. Attached totals sum the stock of organs marked attached in the bundle. Event order and native event names come from the day ledger. Opening management and closing developmental events can occur on the same DAT.
5. Choose **Back to simulation** to return to the F/B/S simulator. Reopen Research to continue inspecting the loaded bundles in the same application session. [Single-plant workflow](SINGLE_PLANT_GUIDE.md)

The supported run formats are `cropsim-w4-plant-run-1` and `cropsim-w4-controlled-run-1`, both with the corresponding Twiggy Red version 1 profile. A native producer can write different committed DATs from the same scenario. Use the CLI guides to generate a suitable bundle, including the native hashes where available. [Whole-plant producer](science/W4_PLANT_USAGE.md) · [Controlled producer](science/W4_CONTROLLED_USAGE.md)

## Compare two runs

Load a second bundle into **Run B**, then choose **Compare A and B** in **View**. The pair must have compatible native format, model profile and version, parameter set, and transplant origin. Playback spans the shared committed DATs. The inventory and event panel shows whichever run you select in **Inspect records from**. Organ IDs identify records within the selected run.

B − A is a descriptive difference at the displayed DAT. Both operands retain their case, demand and source settings, subdivision depth, build and data identities in **Run provenance**. The two operand columns and their difference use the same physical unit. Structural stocks and gains use mg structural dry matter per plant. Carbohydrate stock and daily ledger transfers use mg CH₂O per plant. Organ rows and recorded exports use per-organ amounts. The fruit rows report attached fruit dry matter and the separate counts of attached and ripe attached fruit. [Controlled comparison interpretation](science/W4_CONTROLLED_COMPARISON_CONTRACT.md)

## Export the displayed day

**Copy displayed DAT TSV** copies the selected daily or comparison table. **Save displayed DAT TSV** writes it under the application output directory's `research` folder. **Save organ and event TSV** writes the detailed records for the selected run and DAT. Each save uses a new filename. The default application output directory is `runs` under the application's persistent data directory, or the directory supplied with `-output`.

The tables label the selected DAT and units. They carry the format and profile, the producer's declared scenario, build and state identities, and computed SHA-256 digests of the source file and decoded JSON. If the file contains raw JSON, the two computed digests match. A blank DAT 0 flux cell means a daily ledger is unavailable at transplant. The selected native bundle remains the input for continuation in the CLI. [Provenance and export contract](science/W4_RESEARCH_UI_CONTRACT.md#trust-comparison-and-export)
