# Scenario editor

Use **Scenario draft** to select a crop, named parameter set, model profile and seed. Tomato, maize and potato use their existing native templates. The seed accepts decimal integers from `0` to `18446744073709551615`. **Run scenario** passes a snapshot of the draft to the native simulator. Playback shows the last successful run until a replacement succeeds.

## Prescribed environment

Use daily mean temperature in °C, PAR or global shortwave energy in MJ/m²/day and water and nitrogen multipliers from 0 to 1. The native model uses the smaller multiplier. PAR takes precedence over global shortwave energy. Radiation and ground area contribute to source production when the effective model selections include S. Day 0 initializes the crop propagule and inherits the crop's calendar origin, which is sowing or planting.

| Forcing type | Input |
|---|---|
| Constant | Enter static inputs. Leave a field blank for its native default. |
| Daily weather rows | Paste tab-separated values in the order day, daily mean temperature, PAR, global light, water, nitrogen, date label. The first two columns are required. Start at day 1 and number the rows consecutively. Leave optional cells empty for static fallbacks. Dates are labels and can be entered as JSON-quoted strings. |
| Daily temperatures | Enter one daily mean temperature in °C per line. Static values supply light, water and nitrogen. |
| Weather CSV path | Supply a CSV path. Use `day` and `temperature_degC` headers and optional `date`, `par_mj_m2_day`, `radiation_mj_m2_day`, `water_stress` and `nitrogen_stress`. An absolute path works across launch locations. Relative CSV paths resolve from the application's working directory. |
| Synthetic season | Enter the mean, amplitude and phase day. Phase day is the warm-going mean crossing of the native 365-day sine. |

Use a dot for decimals. Schedules start on day 1 and cover each entered day once. Use **Validate daily rows** to check pasted values before running. Loading a v1 file with embedded rows and a CSV path displays the rows that drive the native run. If you edit those rows, the next native run computes its new weather hash.

## Exploratory presets

These [D] levels are design inputs for exploratory comparisons. Each preset applies constant forcing to the draft and replaces its previous schedule.

| Preset | Daily mean °C | PAR MJ/m²/day | Water multiplier | Nitrogen multiplier |
|---|---:|---:|---:|---:|
| Baseline | 20 | 6 | 1 | 1 |
| Warmer | 24 | 6 | 1 | 1 |
| Cooler | 16 | 6 | 1 | 1 |
| Lower PAR | 20 | 3 | 1 | 1 |
| Resource limitation | 20 | 6 | 0.6 | 0.8 |

## Endpoints, crop options and evidence

**Management stop day** sets the calendar termination override. **First harvest day** sets the earliest configured harvest timing. A blank calendar override inherits crop settings. A zero disables that configured day. The crop and parameter set supply management or physiological maturity behavior. **Safety limit** guards computation from exceeding a day count. **Run through day** requests a playback prefix for this execution. Leave the request blank to run to the native endpoint, or use `0` to view the initialized propagule. Native preflight requires coverage through the request or an earlier hard bound.

**Crop options** contains the tomato choices for growth habit, ripe fruit harvest, side-shoot removal, age-based leaf removal and topping with a truss limit. Potato options include propagule and maturity class. Changing crop resets the named set and crop options. A draft with explicit template overrides or an explicit leaf clock requires removing those inputs from the scenario JSON before switching crops.

**Scenario file and evidence** shows [M] mapped evidence, [E] estimates, [D] design inputs and [?] unknowns. Mapped scenario entries include source IDs, physical PDF pages, applicability and units. An input edit marks the changed value [D] and retains evidence for untouched inputs, including individual weather values. Native resolved inputs and crop parameter records appear in the playback **Parameters and evidence** panel.

## Scheduled management for tomato

Open **Scheduled management** and choose **Add scheduled event**. Enter a unique event ID and a calendar day from 1 through 5000 within the resolved hard horizon. IDs start with an ASCII letter or digit and use letters, digits, dot, underscore or hyphen. Choose an action and phase, then **Apply scheduled event**. Applying the first event explicitly upgrades a regular v1 draft to v2. V2 remains selected after its final event is removed. Apply or cancel a pending event edit before running or saving. Remove scheduled events before switching crops.

| Action | Phase | Target and effect |
|---|---|---|
| Top primary shoot | Start of day | The emerged primary shoot. The native event arrests its apex with zero removed mass. Existing fruits continue to ripen. |
| Prune organ | Start or end of day | A stable organ ID for an active leaf, cotyledon or inflorescence subtree. The native event records removed tissue. |
| Harvest ripe fruit | End of day | A stable organ ID for an active, attached ripe fruit. The native event records exported fresh and dry mass. The crop option `keep_ripe` isolates the explicit action from automatic harvest. |

Start-of-day events resolve against the opening graph from the previous day. End-of-day events resolve after growth. Native execution orders start-of-day topping before pruning and end-of-day harvest before pruning. The native simulator rejects invalid targets and conflicting changes. Playback displays the applied events reported by the selected native frame.

To look up a stable organ ID, select a stored day from a run of the same draft and use **Inspect matching playback targets** in a pruning or harvest form. Choosing a stored target fills its ID and the day for the chosen phase. Organ exports also include stable IDs for manual entry. A matching run requires the same draft inputs and resolved native files. Rerun after changing conditions that can affect the graph. The native simulator checks target eligibility again when the action executes.

**Use playback day for exploratory topping [D]** schedules the primary shoot for the start of the next stored day. It requires a matching tomato run and an emerged stem on the selected day. The scheduled input is a design choice. Explore another timing by editing the day in the event form.

The draft keeps submitted event order for evidence paths. Deleting a row moves unchanged evidence with the stable event ID. The editor labels new and changed inputs [D] and discards stale evidence for the changed value. The resolved inputs record the native execution order.

## Save, reload and reproduce

Enter a path in **Scenario file and evidence** and choose **Save scenario JSON** or **Load scenario JSON**. These commands preserve the draft's v1 or v2 version. For an imported file, a relative template path resolves beside that file. Saving to a different directory adjusts that path to the same template. The native loader applies the selected template, named set, options, clock and overrides, and verifies weather files, hashes and coverage. Imported organ-group variants, overrides, clocks and memory budgets travel with the draft.

The requested playback day is an execution choice. Record it when sharing a reproduction outside the app. **Save standalone run bundle** captures executed states for playback. V2 scenarios use run format `cropsim-run-3`, which captures the scheduled event continuation. **Load run bundle** displays stored days and their applied events. Select **Continue bundle to endpoint** to resume a partial bundle through its native endpoint. Applying a graph-derived draft event requires playback from a submitted scenario in the current session.

Try the [potato temperature fixture](../tests/data/single_plant/contracts/potato-botanical-temperature.json) with **Run through day** set to `3`. Its schedule covers days 1–3 and the specification retains its 12-day safety limit. To reproduce it with the player, supply `-runSpec <scenario.json> -runDay 3`. The CLI accepts the same fixture with `--days 3`.

See the [frozen v1 contract](SINGLE_PLANT_CONTRACT_V1.md) for shared inputs, the [v2 scheduled management contract](SINGLE_PLANT_EVENTS.md) for event and replay fields, and the [resolved fixture checks](../tests/data/single_plant/contracts/expected-resolved.json) for expected v1 native metadata.
