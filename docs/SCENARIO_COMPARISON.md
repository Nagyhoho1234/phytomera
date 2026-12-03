# Compare two CropSim runs

Turn on **Compare runs A and B**. Choose **Selected run** to edit that slot's draft, start or cancel its job, and use the individual load and export controls. A and B each own a separate committed simulation. While a replacement runs, playback keeps the previous results. A failed or cancelled replacement leaves both committed runs usable. One job runs at a time.

## Set up the contrast

- **Inspect draft input differences** resolves both drafts on the native side before either run. It compares their requested days, scenario fields, forcing, scheduled events, profile and resolved parameters. It reports whether radiation contributes for each model setup.
- **Use A's biological seed in B** copies the exact uint64 seed and leaves the other B inputs. Both slots can also use independently entered seeds.
- **Apply paired contrast** begins from draft A and populates both drafts. The forcing presets apply the existing baseline to A and the chosen exploratory [D] levels to B. The ripe-fruit management contrast sets A to `remove_ripe` and B to `keep_ripe` under their matching forcing. The simulator still checks event targets against the graph on the execution day.
- **Observation seed** belongs to the selected run's TLS scan. An explicitly entered uint64 controls scanner noise and dropout independently of the biological seed. The scanner must acknowledge it before export. A blank field selects legacy fallback to the biological seed.

PAR affects resource source production when the effective model uses S. Forcing contrasts are exploratory inputs. The outputs are simulated traits and carry the selected model's scope and assumptions.

## Play back aligned days

The paired view uses committed native geometry at the same scale for A on the left and B on the right. **Calendar day** aligns equal day counts from each crop's initialization. The initialization origin can be sowing or planting. **Days since emergence** is available once both runs contain a native emergence event. It aligns the emergence events at day zero and shows earlier days with negative offsets.

The comparison extends through the union of both stored ranges. A view with no frame at the chosen day is empty and its values show **unavailable**. The chart uses green for A, amber for B and blue for B − A. Each difference requires both measurements on that aligned day. A gap stays a gap, and a recorded zero stays zero. The run summaries show the actual last committed day and whether it is a native termination or a partial horizon.

The organ inspector follows the selected run. Within that run, its stable ID persists across days and can identify stored history after removal or harvest. Only attached geometry with that exact ID is highlighted. Selecting the other run resets the inspected ID. [Organ inspector guide](ORGAN_INSPECTOR.md)

## Save, reload and export

**Save both runs and paired manifest** writes `cropsim-comparison-1` metadata and two native standalone bundles. Move the entire manifest directory to keep the bundle paths relative. Each entry stores the exact biological seed, optional observation seed, day and stop metadata, resolved inputs, the native run spec, and bundle SHA-256. Original submitted inputs are included when available as separate draft records. **Load paired comparison** checks both files and their committed metadata before replacing either slot. It loads stored states for playback.

**Inspect committed input differences** and the paired report use the verified native inputs and parameter records. Editing an original draft or its saved provenance cannot change those comparisons.

**Export paired DOCX and aligned TSV** writes `comparison.docx`, `comparison.tsv`, `provenance-A.json` and `provenance-B.json` beside the chosen manifest path. The TSV records aligned day, each actual day/stage/hash and an availability column per slot, followed by A, B and B − A values for each metric. Empty metric cells identify unavailable values. The report summarizes metrics on overlapping aligned days and labels fresh mass in grams and dry matter in gDM.

Use the individual report, bundle, geometry, TLS and video buttons with the desired slot selected. Their files go to `A/` or `B/` under the session output folder in comparison mode. TLS and geometry require a stored day for the active run. Video uses that run's full stored timeline and the off-screen recording path. Turning comparison mode off returns to the original single-run A view.

## Reproduce with the player

Use two versioned scenario files and a fresh output directory. Set explicit observation seeds and add `-comparisonScans` to export each slot's own peak stored leaf-area scan. Omit `-comparisonDayA` or `-comparisonDayB` to request the corresponding native endpoint. With `-selftest`, a successful run exits after writing all requested outputs.

```powershell
CropSim.exe -batchmode -selftest -comparisonA warm.json -comparisonB cool.json `
  -comparisonDayA 65 -comparisonDayB 42 -comparisonAlignment emergence `
  -observationSeedA 0 -observationSeedB 18446744073709551615 -comparisonScans `
  -output E:/cropsim/out/comparison-example -logFile E:/cropsim/out/comparison-example.log
```

The driver uses the interactive run, selection, alignment, scan and export paths. The `comparison_selftest.json` success record identifies the paired manifest, aligned table, report, each last day and state hash, and effective observation seeds when scans were requested. The single-run `-runSpec`, `-bundle`, `-runDay`, `-scan` and `-capture` flags retain their established workflow.
