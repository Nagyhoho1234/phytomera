# Run and compare a single plant

CropSim simulates individual tomato, maize and potato plants under prescribed inputs. A comparison runs two independent plants. Start with the RX958 tomato examples below to reproduce a temperature, light, resource or management contrast. [Verification status](IMPLEMENTATION_STATUS.md) · [Roadmap](roadmap.html)

## Open the Windows application

From the software repository root `E:\cropsim`, open either verified Windows x64 package: `out\players\single-plant-release-mono\CropSim.exe` or `out\players\single-plant-release-il2cpp\CropSim.exe`. Keep the executable with its neighboring libraries, `CropSim_Data` and packaged `data` directory. The normal launch writes under the application's persistent `runs` directory. For a known output location, launch from PowerShell with `-output E:\cropsim\out\my-single-plant`. Use **Language / Nyelv** to switch translated controls and individual reports between English and Hungarian. The newer comparison, inspector and scenario controls have English labels. [Package identities](handoffs/W5_PLAYER.md)

Right-drag over the view to orbit, scroll to zoom, or use **Fit plant in view**. In the single-run view, the day slider and **Play / pause** or **Next day** read stored days. [Build and launch instructions](USAGE.md)

## Unified shell and guided lessons

The window opens in one shell. The top bar has **Crop**, **Model profile**, **Scenario**, **Run** (open or run), **Copy table**, **Export** and **Lessons**; the bottom bar has the day slider, **Play / pause** and **Next day**. The shell drives the same controller as the detailed panels below, so every export and comparison works from either place.

- **Model profile**: F, B and S are the baseline models. **W4 research (Twiggy Red)** is the tomato-only research model and keeps its own plant viewport and research panel. **Y (yield model)** runs the Vanthoor (2011) tomato yield model coupled to the botanical architecture for a greenhouse season (tomato only; choosing another crop returns to B). Its two scenarios, **Coupled spring greenhouse** and **Coupled cooler greenhouse**, differ only in the hourly greenhouse forcing. The architecture keeps the organ positions and the yield model supplies the dry-matter budget, so the yield curve is the model's, not the plant drawing's. Y needs a native core that includes the coupling (run spec v2 with `yield.coupling = "architecture"`) and `examples/yield` beside `data` in the player; the build script packages both. [Coupling contract](YIELD_COUPLING.md)
- **Lessons** (menu at the right of the top bar): each lesson loads two preset scenarios (A and B), shows a short bilingual explanation with a plainly worded honesty note, plots one key metric for A and B, and moves the camera along a fixed path. **Free camera** releases the path. The catalog has nine lessons: temperature, light, water and nitrogen, topping, ripe-fruit management, tomato versus maize, tomato versus potato, two model profiles on the same tomato, and **Yield under a greenhouse season** (Y profile, spring against cooler greenhouse). The yield lesson carries its own honesty note: yield comes from the Vanthoor model, verified against published simulations within documented deviations, and is not calibrated to a cultivar. **Record lesson video** in the lesson panel records both plants along the lesson camera path to `lesson_<id>.mp4` in the output folder (off-screen, 300 frames at 30 fps; batch: add `-lessonVideo <mp4>` to `-lesson`). After the E4 re-baseline (2026-12-04) every lesson runs model version 2 and no lesson carries an "(updating)" tag; the topping lesson tops on day 70 (version 2 forms its first truss on day 45), and the temperature, light and tomato-versus-maize texts quote the version 2 outputs.
- **Yield and fruit panel** (right side, whenever the shown run carries coupled-yield data): cumulative harvested yield with toggles for fresh mass or dry matter and for per plant (g) or per m² (kg FW, g DM), standing fruit dry matter, and the leaf area of the yield model against the displayed architecture. The two leaf areas differ, because leaf size in the architecture is capped (about 1.2 against 0.6 m² per plant in the example), and the panel says so. Provenance badges `[M]`, `[E]`, `[D]` are the parameter counts from the run manifest (`yield_coupling`). The same quantities are columns in **Copy table** and the exports (`yield_*`).
- English and Hungarian: every interface string follows **Language / Nyelv**; `-language hu` starts the player in Hungarian. This covers the top and playback bars, lessons, the yield panel, the sidebar (comparison, organ inspector, expert editor and its scheduled events), the W4 research workspace, status lines, chart titles and metric names, and the validation messages raised while editing a scenario or starting a research run. Units, symbols, identifiers and file names stay as they are. Stored parameter and evidence records (`[E] /path · note`, `name = value`) are data from the model files and are shown in the language they were written in. Messages about malformed imported files (run bundles, checkpoints, scenario drafts) are diagnostics and stay in English. `-textDump <file>` (with `-shot`) writes every text in the live interface for a language audit.
- Lessons describe model behaviour, not measured crops. Each states which profile produced it.
- The W4 research plant is drawn in its own viewport, not in the shared 3D view. It is built from committed research geometry (ResearchGeometry) and rendered by a dedicated orthographic camera on an unused layer into a UI image, which the verified research paths and acceptance probes read. Moving it into the shared camera would change those paths and the geometry conventions, so it is deferred.

Batch options for the shell, all with `-batchmode` and graphics enabled:

```powershell
$player = './out/players/<build>/CropSim.exe'
& $player -batchmode -lesson temperature -output ./out/lesson-temperature -logFile ./out/lesson-temperature.log   # writes lesson_selftest.json
& $player -batchmode -selftest -shellProfile Y -shellScenario '"Coupled cooler greenhouse"' -output ./out/y -logFile ./out/y.log   # Y profile as the shell runs it
& $player -batchmode -shot ./out/shell.png -shotProgress 0.6 -shotLayers -output ./out/shot -logFile ./out/shot.log # off-screen shell screenshot
& ./scripts/unity/lesson_matrix.ps1 -PlayerDirectory ./out/players/<build> -Output ./out/lessons -Shots   # every lesson, with checks
```

## Set up and run the drafts

1. Enable **Compare runs A and B** and use **Selected run** to choose A. In **Scenario draft**, set crop, named **Parameter set**, **Model profile** and **Seed (uint64)**. Tomato, maize and potato retain the F, B and S choices. Use **Scenario file and evidence** → **Scenario JSON path** → **Load scenario JSON** to fill the draft from a fixture. For the temperature example, load `examples/single-plant/warmer.json` into A.
2. Leave A's **Run through day** blank and choose **Run scenario**. A blank request runs to the scenario's native endpoint. Then select B, load `examples/single-plant/cooler.json`, set **Run through day** to `42`, and choose **Run scenario** again. A numbered request stores a prefix through that day or an earlier actual stop. Use `0` to view the initialized propagule. Blank **Management stop day** and **First harvest day** fields inherit crop settings. A zero disables the corresponding configured day. **Safety limit (days)** caps the run. Emergence, maturity, harvest, shoot arrest and management termination describe different events.
3. Use **Cancel run A job** or **Cancel run B job** while that slot's replacement is running or loading. In single-run mode the control is **Cancel active job**. One job runs at a time. Successful replacements publish after validation and readback. The previous committed results remain usable after cancellation or failure. Editing or loading a draft changes inputs for a future run.

**Inspect draft input differences** resolves both drafts before execution. **Use A's biological seed in B** copies the exact seed. **Apply paired contrast**, under **Comparison drafts and observation**, populates both drafts from A and the selected **Exploratory contrast [D]**. The **Ripe-fruit management** contrast compares automatic removal of ripe fruit with keeping it attached. It is separate from the scheduled topping example. **Inspect committed input differences** reads the actual executed inputs and resolved parameters. [Comparison controls](SCENARIO_COMPARISON.md)

To edit one run's forcing, open **Prescribed environment** and choose **Forcing type**. Use **Apply preset to forcing** in **Exploratory presets [D]** to replace that draft's forcing with the selected constant preset. Daily mean temperature is in °C, PAR or global shortwave energy in MJ/m²/day, and water and nitrogen are prescribed multipliers between 0 and 1. The model uses the smaller multiplier. PAR takes precedence over global energy. Radiation drives the reduced dry-matter budget when the effective model uses S. **Daily weather rows**, **Daily temperatures**, **Weather CSV path** and **Synthetic season** are available. For pasted weather, use **Validate daily rows**. Daily schedules begin at day 1 and need coverage for the requested horizon. [Forcing fields and formats](SCENARIO_EDITOR.md#prescribed-environment)

For tomato schedules, open **Scheduled management** → **Add scheduled event**. Enter a unique **Event ID** and **Event day (1–5000)** within the effective horizon. Choose **Action**, **Phase**, and **Stable organ ID** when applicable. **Apply scheduled event** upgrades a v1 draft to v2 when applying its first event. **Inspect matching playback targets** and **Use stored organ and event day** can fill a target from the same draft's committed run. **Use playback day for exploratory topping [D]** uses the opening of the next stored day. The native simulator checks eligibility on execution. [Event order, scope and eligibility](SINGLE_PLANT_EVENTS.md)

| Tomato action | Phase | Effect |
|---|---|---|
| Top primary shoot | Start of day | Arrests an emerged primary apex with zero removed mass. Existing trusses and fruit can continue development. |
| Prune organ | Start or end of day | Removes a live leaf, cotyledon or inflorescence subtree and accounts for the removed mass. |
| Harvest ripe fruit | End of day | Exports mass from an eligible attached ripe fruit. Choose `keep_ripe` in the ripe-fruit crop option to isolate the scheduled action from automatic picking. |

The RX958 fixtures use day 0 at sowing, a managed stop on day 211 and a numerical safety cap of day 280. The 211-day setting combines 176 elapsed days between the reported transplant and last-harvest dates with an estimated 35-day nursery period. These are scenario settings. Crop lifespans have no universal day limit. [RX958 and other crop decisions](CROP_PARAMETER_DECISIONS.md)

## Inspect plants, curves and scans

- **Align by** → **Calendar day** aligns equal day counts from the runs' respective sowing or planting origins. **Days since emergence** is available once both have stored emergence and places those events at offset zero. Earlier days use negative offsets. Use the aligned slider, **Play / pause aligned days** or **Next aligned day**. The range is the union of both histories. An unavailable day has an empty view and missing metrics. **Aligned metric** plots A in green, B in amber and B − A in blue where both measurements exist.
- For a day with a stored frame, pick the active run and open **Organ inspector**. Search in **Find ID or type**, use the type list, then select a row. **Parent …** follows the botanical attachment. **Show children (…)** filters the list to that organ's children, and **Show all organs** clears that relationship filter. Within one run, the selected ID persists while scrubbing. Earlier days can show **not born yet**. Removed or harvested organs remain inspectable as history. Only attached geometry with the selected ID is highlighted. Selecting the other run resets the inspected ID. [Organ inspector](ORGAN_INSPECTOR.md)
- Coordinates, radii and widths are in metres, lamina area is one-sided in m², and birth day follows the calendar origin. Developmental age uses reference days at 20 °C. Fresh mass is in g fresh and dry matter in gDM. Fruit, tuber and kernel maturity is a stored fraction displayed as a percentage. `biomass_g` and `fresh_biomass_g` are synonymous fresh-biomass columns. An unavailable value is blank or shown as **unknown**. **Parameters and evidence** and **Run parameter evidence** distinguish mapped [M], located [L], estimated [E], design [D] and unknown [?] inputs. **Stored day events** lists actual management and stop records separately from traits.
- Enter an **Observation seed** for the selected run in **Comparison drafts and observation**, commit the field, then navigate to a stored day with foliage. **Scan current day (soil occludes)** writes `scan_day_<day>.ply` and `scan_day_<day>.json`. Enable **Point cloud view** to display the scan for that run and day. **Scan see-through soil (FICTION)** explicitly bypasses soil occlusion. Blank seed uses the biological seed for observation. An explicit observation seed governs the scan's dropout and range noise independently of growth. The JSON records both seeds, the state hash and class counts. Plant returns have nonzero organ IDs. [Observation seed contract](OBSERVATION_SEEDS.md)

Enter seed values as exact decimal integers from `0` to `18446744073709551615`. Use integer tokens in scenario and scanner JSON and quoted decimal argument text in PowerShell. A floating-point editor or spreadsheet may round these values.

## Save, reload and export

Use **Save scenario JSON** for the selected draft. A native standalone bundle contains resolved inputs, stored days and continuation. **Save standalone run bundle** writes `run.csim.json`. Supply **Bundle path** and **Load run bundle** to reopen it in the selected slot. Leave **Continue bundle to endpoint** off for playback of a partial bundle, or enable it to resume. Version 1 run specifications use `cropsim-run-2` bundles, as do legacy runs. Version 2 uses `cropsim-run-3` with scheduled-event continuation. [Version 1 contract](SINGLE_PLANT_CONTRACT_V1.md) · [Version 2 replay](SINGLE_PLANT_EVENTS.md)

In **Paired files**, choose **Paired manifest path**, then **Save both runs and paired manifest**. The `cropsim-comparison-1` manifest references both standalone bundles by relative path and carries bundle digests, exact seeds, and committed input and day metadata. Move the entire manifest directory to keep its relative bundle paths. **Load paired comparison** checks both saved runs before publishing them together and restores stored playback. **Export paired DOCX and aligned TSV** writes `comparison.docx`, `comparison.tsv`, `provenance-A.json` and `provenance-B.json` beside the manifest path. [Paired files and missing values](SCENARIO_COMPARISON.md#save-reload-and-export)

For the selected run, **Copy table** copies the run's stored-day TSV. **Export report** writes `report_en.docx` or `report_hu.docx`, `metrics.tsv` and `provenance.json`. **Export current geometry and organs** writes the displayed day's OBJ and organ JSON. In paired mode individual exports, including scan and video, go under `A/` or `B/` in the session output directory. **Record growth video** writes a plant-camera view of the selected run's entire stored timeline to `growth.mp4` and `growth.mp4.manifest.json`. Capture uses off-screen camera rendering and needs a hardware graphics adapter and compatible ffmpeg. Set `CROPSIM_FFMPEG` in the launch environment when using a different installation, and `CROPSIM_ENCODER` (for example `h264_mf`) to force an encoder; the default tries NVENC first. ffmpeg is started through a Win32 launcher, because `System.Diagnostics.Process` fails in the IL2CPP player. Both the Mono and IL2CPP players record. The default 300 frames at 30 fps are presentation settings. The verified recording is the RX958 S baseline through managed day 211 at 1280 × 720, with a ten-second H.264 file encoded by NVENC. [Recording setup](USAGE.md#ensembles-and-recording) · [Recording evidence](handoffs/W5_PLAYER.md#off-screen-growth-recording)

## Reproduce from PowerShell

From `E:\cropsim`, use the verified CLI at the explicit path below. It reports native build `1fa4dd8`. The separate developer install under `E:\cropsim\out\install\msvc\Release` is at `585c4c1`. The six exploratory [D] fixtures share S, `rx958_managed_reference` and the maximum biological seed. The baseline uses 20 °C and 6 MJ/m²/day PAR. [Baseline](../examples/single-plant/baseline.json) · [Cooler, 16 °C](../examples/single-plant/cooler.json) · [Warmer, 24 °C](../examples/single-plant/warmer.json) · [Lower PAR, 3 MJ/m²/day](../examples/single-plant/lower-par.json) · [Resource limits, water 0.6 and nitrogen 0.8](../examples/single-plant/resource-limits.json) · [Top at opening of day 43](../examples/single-plant/topped.json)

```powershell
Set-Location E:\cropsim
. ./scripts/process_errors.ps1
$native = 'E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim.exe'
$out = './out/reproduce-single-plant'
New-Item -ItemType Directory -Force $out | Out-Null
& $native version --json
& $native run examples/single-plant/baseline.json --out "$out/baseline.csim.json" --hash-every-day
& $native run examples/single-plant/topped.json --days 42 --out "$out/topped-prefix.csim.json"
& $native run "$out/topped-prefix.csim.json" --out "$out/topped.csim.json" --hash-every-day
& $native metrics "$out/baseline.csim.json" --csv "$out/baseline-metrics.csv"
& $native mesh "$out/baseline.csim.json" --day 106 --format gltf --out "$out/plant.gltf"
```

The player comparison driver uses the interactive execution, alignment, scanning and export paths. The verifier runs fresh native references and checks the relocated bundle pair, stored hashes, aligned rows, report tables and scans. Use a fresh `-output` folder when repeating a comparison. [Acceptance procedure](SINGLE_PLANT_ACCEPTANCE.md)

```powershell
$player = './out/players/single-plant-release-mono/CropSim.exe'
$pair = Join-Path (Get-Location).Path 'out/reproduce-emergence-pair'
& $player -batchmode -selftest `
  -comparisonA (Resolve-Path examples/single-plant/warmer.json).Path `
  -comparisonB (Resolve-Path examples/single-plant/cooler.json).Path `
  -comparisonDayB 42 -comparisonAlignment emergence `
  -observationSeedA '0' -observationSeedB '18446744073709551615' -comparisonScans `
  -output $pair -logFile "$pair.log" | Out-Null
if ($LASTEXITCODE) { throw "See $pair.log for the player failure." }
. ./scripts/env.ps1
& $script:PythonExe -I -X utf8 scripts/verify_single_plant_workflow.py `
  --native $native --artifacts $pair --alignment emergence `
  --spec-a examples/single-plant/warmer.json --spec-b examples/single-plant/cooler.json `
  --day-b 42 --observation-seed-a '0' --observation-seed-b '18446744073709551615' `
  --require-scans --evidence-out "$pair/verification.json"
```

For a single-run player smoke use `-batchmode -selftest -runSpec <scenario.json> -runDay <day> -output <folder> -logFile <path>`. Omit `-runDay` for the native endpoint, add `-scan` for the peak leaf-area scan or `-capture <mp4>` for the off-screen video. CLI scan formats and scanner inputs are described in [scan usage](USAGE.md#scans-and-descriptors). Player scan and video commands use graphics-enabled batch mode.

Both packaged backends passed this emergence comparison and a calendar comparison of `baseline.json` through day 65 versus `lower-par.json` through day 42. For the calendar comparison, supply `-comparisonDayA 65 -comparisonDayB 42 -comparisonAlignment chronological` and switch the fixture names. Set the same fixtures, `--alignment chronological`, `--day-a 65` and `--day-b 42` in the verifier. Use a distinct output directory for each backend and pair. [Readback and reproduction](SINGLE_PLANT_ACCEPTANCE.md)

## Model scope

F is a bounded stochastic/fractal alternative with botanical anchors. B uses procedural botanical architecture. S adds a reduced source/sink dry-matter budget. These models provide exploratory simulation outputs and have no general cultivar yield calibration. S tracks grams of dry matter. Elemental carbon, coupled transport, plant-water and sugar pools fall outside this budget. Water and nitrogen factors are prescribed inputs. Leaflets, petals and fruit pedicels are procedural geometry [D]. Read the stored graph for the represented organs and attachments. Separate latent buds and detailed sympodial axes are absent where the current graph does not store them. [Geometry and tolerances](SINGLE_PLANT_GEOMETRY.md) · [State contract](SINGLE_PLANT_STATE.md)

TLS is sampled opaque first-hit triangle observation with range noise and dropout. Its returns describe visible geometry under the scan settings. Beam divergence, multiple returns, waveforms and mobile or plot scanners are deferred. The held SP-07 mechanisms require resolution of `A2-008` growth and respiration equations and pool/step units, the `A2-012` fruit supplements, the `A2-014` supporting method, and `A2-026` mass per root versus per plant. Project 2 preserves the deferred greenhouse, transport, economics, sensing and control work. [Scientific readiness](SINGLE_PLANT_SCIENTIFIC_AUDIT.md) · [Project 2 plans](SINGLE_PLANT_PLAN.md#8-preserved-second-project-backlog)

## Release package and acceptance demo (B4)

`scripts/package_release.ps1 -PlayerDirectory <player> -OutputZip <zip> -Version <v>` builds the single release ZIP: the player without Unity back-up or Burst debug folders, the LGPL ffmpeg in `ffmpeg\` (the recorder uses `CROPSIM_FFMPEG`, then this folder, then the developer copy), a bilingual `README_FIRST.txt`, an optional per-user `Install-CropSim.ps1` (copies to `%LOCALAPPDATA%\CropSim`, adds a Start Menu shortcut, `-Uninstall` removes both), `VERSION.txt` and `SHA256SUMS.txt`. The first launch shows a welcome card (EN or HU); it stores a flag file in the Unity persistent data folder and never appears in batch mode unless `-welcome` is passed.

`scripts/unity/g1_demo.ps1 -Zip <zip> -Output <folder>` runs gate G1 unattended in `-batchmode` (graphics on): unzip and checksum, the tomato yield lesson in Hungarian with paired DOCX, TSV, video and screenshot, single runs of tomato, maize and potato with Hungarian DOCX reports, and an EN/HU numeric identity check. It writes `g1_report.json` and exits non-zero on the first failure. The paired DOCX follows the interface language.
