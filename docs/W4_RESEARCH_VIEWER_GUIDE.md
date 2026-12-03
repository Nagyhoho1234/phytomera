# Run and inspect a W4 scenario in CropSim Research

Research runs Twiggy Red whole-plant and controlled scenarios using the verified native CropSim CLI. It displays committed trajectories, structural dry matter and carbohydrate bookkeeping under the recorded forcing. The viewer checks the structure and consistency of imported records for display. The source bundle retains the full native diagnostics. [Research execution contract](science/W4_RESEARCH_EXECUTION_CONTRACT.md) · [Research playback contract](science/W4_RESEARCH_UI_CONTRACT.md)

[Current Windows player](<E:/cropsim_wt/research-execution-acceptance/out/release/CropSim-Research/CropSim.exe>) · [Windows ZIP](<E:/cropsim_wt/research-execution-acceptance/out/release/CropSim-Research-Windows-x64.zip>) · [Execution, import and rendered acceptance](handoffs/W4_RESEARCH_EXECUTION_ACCEPTANCE.md)

Keep the Windows executable beside its data, `examples` and `research-native` directories in an execution-enabled package. Opening the packaged Research player normally loads the included depth-1 `CTRLPLANT-REF-D1S1` controlled run. It contains every committed snapshot from DAT 0 through DAT 80. [Example provenance](handoffs/W4_RESEARCH_VIEWER_USABILITY.md#bundled-example)

## Run a scenario

1. In Research, expand **Run a research scenario**. Paste the path to a local W4 whole-plant or controlled scenario JSON, or select **Use whole-plant example** or **Use controlled example** to fill in the bundled path. The whole-plant example uses optical depth 1. The controlled example uses optical depth 4.
2. Enter **Target DAT**. Use **0** for the initialized transplant or **1** to run through the first closing inventory. The app allows up to 80 DAT, within the supplied forcing horizon. This is the interactive execution limit. Higher optical subdivisions can take longer and produce larger files.
3. Select **Run native research scenario**. When the CLI finishes and the complete result passes the import checks, Research opens the committed result in **Run A** at the requested DAT and displays its 3D plant. **Cancel research run** stops the active operation. **Back to simulation** also cancels a pending native run. A cancelled or failed run leaves the previous A/B bundles available.
4. The status shows the saved bundle location under `runs/research/native-runs`. Each published job contains the exact submitted `scenario.json`, the committed `run.csrun` and a `receipt.json` with the computed input and bundle SHA-256 values and the verified runtime identities. For a controlled run, the native case SHA-256 identifies the producer's canonical scenario independently of the input file digest.

The execution form accepts scenario JSON up to 32 MiB. The native CLI validates the model inputs, resolves declared defaults and performs the daily transitions. Outputs are modeled structural research. Publication reproduction, empirical validation and fine-depth stability require their respective evidence checks. [Verified runtime](handoffs/W4_CONTROLLED_VERIFIED_RUNTIME.md) · [Whole-plant producer](science/W4_PLANT_USAGE.md) · [Controlled producer](science/W4_CONTROLLED_USAGE.md)

## Author and reopen a draft

1. In **Run a research scenario**, select **New whole-plant draft** to start with the bundled whole-plant inputs. To inspect an existing file, paste its path and select **Open scenario JSON**. The editor shows the native profile, version, transplant origin, forcing horizon and per-input provenance.
2. Select the forcing DAT. Change the daily temperature or the light intervals and beams, then apply those inputs to the indicated DAT range. Beam PAR uses µmol photons m⁻² s⁻¹. The form shows the affected rows and keeps the units and origin with recorded edits.
3. Use **Ordered opening management** to enter the event kind and organ ID and set event order. Candidate eligibility comes from the matching committed close immediately before the opening event. The preview shows its source run and digest. An incompatible run or earlier schedule edit returns eligibility to pending. Native execution checks attachment, organ type and ripeness at the opening event.
4. Enter a draft name and select **Save as new draft**. Reopen it from **Reopen a saved draft** and use **Run saved snapshot** to run its saved bytes. The draft folder contains `scenario.json` and its provenance lineage. The native job keeps that submitted scenario and a separate receipt. A failure or cancellation leaves the saved draft and the current A/B pair available.
5. In **Controlled case**, select the named case and optical depth 1, 4 or 5. The preset's prescribed inputs are read-only. Use **Transfer selected inputs to a whole-plant draft** to start an editable research scenario with the selected inputs and their recorded origin. The 36 included presets are the twelve controlled cases at three depths. Native-valid imported input may use depths 0 through 8, subject to the operation's limits. [Controlled recipe and interpretation](science/W4_CONTROLLED_COMPARISON_CONTRACT.md)

## Continue an imported checkpoint

1. Import an eligible raw `.csrun` or gzip `.csrun.gz` into A or B. Open **Continue a checkpoint** and choose its slot. The form shows the source SHA-256, committed DAT, forcing horizon, optical depth, available staging space and the continuation limits.
2. Enter a later DAT within the shown range. The private verified CLI replays the embedded scenario from transplant and extends the committed record. The app archives the complete source and checks its stored and decoded digests, the producer identity, the replayed prefix and the new result before opening it in Run A. To change the forcing or management, save a whole-plant draft and run it from transplant.
3. A completed continuation job has a new `run.csrun`, `receipt.json` and archived `checkpoint.csrun` or `checkpoint.csrun.gz`. The receipt identifies the source and result by SHA-256 and records the source and target DAT, build and case. Run B, the source file and earlier jobs remain available. **Cancel continuation** and **Back to simulation** cancel an active continuation.

## Open and play a run

1. Open the packaged Windows player. The example plant opens at DAT 80. From the simulation sidebar, choose **Open Research runs**. If the example is available and the welcome screen is showing, select **Open 80-day tomato example**.
2. To use your own bundle, expand **Import runs and inspect provenance**, enter a local `.csrun` or `.csrun.gz` path under **Run A**, and select **Load run A**. The reader allows a stored gzip file up to 512 MiB and decoded JSON up to 3 GiB. Raw JSON uses the 3 GiB limit. Structural and retained-data limits also apply. **Cancel import** cancels a pending load and retains the previously loaded run. [Import limits and validation](science/W4_RESEARCH_EXECUTION_CONTRACT.md#streaming-display-contract)
3. Use the slider or its numeric field to set days after transplant (DAT). DAT 0 shows the initialized transplant. DAT 1 and later show the closing inventory. **Previous day** and **Next day** step through stored frames. **Play** advances to the endpoint, then stops. Press **Play** at the endpoint to start again at DAT 0.
4. Drag across the plant to orbit and scroll to zoom. **Reset view** restores the camera. The stems and planar leaves follow the model's architecture. Fruit, truss supports and roots are schematic. The view shows the selected run and DAT.
5. Expand **Daily metrics and ledger** for attached dry matter, fruit counts, reserves and daily transfers. Expand **Native inventory and events** for stable IDs, event order and removed organs. Opening management and closing developmental events can occur on the same DAT.
6. Choose **Back to simulation** to return to the F/B/S simulator. Reopen Research to continue inspecting the loaded bundles in the same application session. [Single-plant workflow](SINGLE_PLANT_GUIDE.md)

The supported run formats are `cropsim-w4-plant-run-1` and `cropsim-w4-controlled-run-1`, both with the corresponding Twiggy Red version 1 profile. A native producer can write different committed DATs from the same scenario. Use the CLI guides to generate a suitable bundle, including the native hashes where available. [Whole-plant producer](science/W4_PLANT_USAGE.md) · [Controlled producer](science/W4_CONTROLLED_USAGE.md)

## Compare two runs

Expand **Import runs and inspect provenance**, load a second bundle into **Run B**, then choose **Compare A and B** in **View**. The pair must have compatible native format, model profile and version, parameter set, and transplant origin. Playback spans the shared committed DATs. **Inspect records from** selects the run shown in the plant view, inventory and event panel. Organ IDs identify records within the selected run.

B − A is a descriptive difference at the displayed DAT. Both operands retain their case, demand and source settings, subdivision depth, build and data identities in **Run provenance**. The two operand columns and their difference use the same physical unit. Structural stocks and gains use mg structural dry matter per plant. Carbohydrate stock and daily ledger transfers use mg CH₂O per plant. Organ rows and recorded exports use per-organ amounts. The fruit rows report attached fruit dry matter and the separate counts of attached and ripe attached fruit. [Controlled comparison interpretation](science/W4_CONTROLLED_COMPARISON_CONTRACT.md)

The accepted controlled depth 4 and 5 comparison classified 1,645 quantities and contrasts under the prescribed cases. It found 141 sensitive, including 10 of 23 contrasts in attached plus removed fruit structural dry mass. The displayed depth and case define the scope of each comparison. Fresh yield and empirical morphology require their own evidence. [Depth-5 scientific review](handoffs/W4_CONTROLLED_DEPTH5_SCIENCE_REVIEW.md)

## Export the displayed day

Expand **Export this day**. **Copy displayed DAT TSV** copies the selected daily or comparison table. **Save displayed DAT TSV** writes it under the application output directory's `research` folder. **Save organ and event TSV** writes the detailed records for the selected run and DAT. Each save uses a new filename. The default application output directory is `runs` under the application's persistent data directory, or the directory supplied with `-output`.

The tables label the selected DAT and units. They carry the format and profile, the producer's declared scenario, build and state identities, and computed SHA-256 digests of the source file and decoded JSON. If the file contains raw JSON, the two computed digests match. A blank DAT 0 flux cell means a daily ledger is unavailable at transplant. Retain the native bundle to reopen its trajectory or continue its checkpoint. [Provenance and export contract](science/W4_RESEARCH_UI_CONTRACT.md#trust-comparison-and-export)
