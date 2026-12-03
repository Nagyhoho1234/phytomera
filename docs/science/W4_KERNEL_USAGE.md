# A2-008 standalone internode growth experiment

`a2_008_internode_experiment_v1` advances the supplied main-stem internodes for one day under prescribed post-maintenance carbohydrate input. It reports potential and realized growth, carbohydrate withdrawal, closing reserve and dimensions. Run the command from the repository root with a built `cropsim` CLI on your path.

```powershell
cropsim research-a2-008-internode examples/research/a2_008_internode_v1.json
```

The [Twiggy Red example](../../examples/research/a2_008_internode_v1.json) applies the published internode curve and formation cost to rank 6. With the example's prescribed starting state and 20 mg CH₂O input, the internode gains about 6.9452 mg structural dry matter and the closing reserve is about 9.9295 mg CH₂O. Curve parameters come from the rank-6, 35 plants/m² reference case. The opening state and day's supply are example inputs [D]. [Resolved contract and evidence](W4_RESOLVED_CONTRACT.md)

## Input and output

| Input field | Meaning |
|---|---|
| `mean_temperature_c` | Daily mean temperature in °C |
| `opening_reserve_ch2o_mg` | Accessible opening carbohydrate reserve in mg CH₂O per represented plant |
| `net_input_ch2o_mg` | Integrated growth-available input for the day in mg CH₂O per represented plant |
| `organs` | Ordered array of internodes present for the full input day. An empty array carries the full available reserve. |

| Internode field | Meaning |
|---|---|
| `id` | Unique integer token from 0 to 4,294,967,295 |
| `rank` | Positive integer token through 4,294,967,295. Rank determines the length coefficient pair. |
| `age_degree_days` | Opening thermal age since appearance in °C d |
| `structural_dm_mg` | Opening realized structural dry mass in mg |
| `maximum_structural_dm_mg` | Potential structural dry mass at the end of growth in mg |
| `peak_age_degree_days` and `end_age_degree_days` | Thermal ages at maximum growth rate and at growth end in °C d |
| `cost_mg_ch2o_per_mg_structural_dm` | Substrate formation cost in mg CH₂O per mg structural dry mass |

Successful output on stdout includes the experiment identifier, provenance, scope, ordered organ results and the plant totals `total_demand_ch2o_mg`, `total_allocation_ch2o_mg` and `closing_reserve_ch2o_mg`. Each organ reports opening and closing potential, potential increment, eligible growth, demand, allocation, structural gain, closing structural mass, closing age, length and diameter. The native field names carry the units. The thermal clock continues after potential growth ends. Unmet potential expires at day end and can leave a persistent gap between realized and potential mass.

The result's `next_step` object contains the next opening reserve and the organ inputs with closing ages and masses. Add the next day's temperature and input. For example, advance the sample with 18 °C and 12 mg CH₂O the following day.

```powershell
$day = cropsim research-a2-008-internode examples/research/a2_008_internode_v1.json | ConvertFrom-Json
$day.next_step | Add-Member -NotePropertyName mean_temperature_c -NotePropertyValue 18.0
$day.next_step | Add-Member -NotePropertyName net_input_ch2o_mg -NotePropertyValue 12.0
$day.next_step | ConvertTo-Json -Depth 6 | Set-Content -Encoding Ascii next-day.json
cropsim research-a2-008-internode next-day.json
```

Exit codes are 0 for success, 1 for command usage errors, 2 for invalid JSON, invalid input or nonrepresentable computation, and 3 for input or output I/O errors. Exit 2 writes a diagnostic to stderr and emits no result.

## Native entry point

Include `cropsim/research/a2_008_internode.hpp` and call `cropsim::research::a2_008_internode_experiment_v1::advance_day` from a target linked to `cropsim_core`. The inputs remain caller-owned. Invalid values throw `std::invalid_argument` and nonrepresentable computations throw `std::overflow_error`. The step uses the contract's absolute-plus-relative tolerance to reject closing mass whose representable change cannot account for the carbohydrate allocation.

The caller supplies the formation cost and potential curve for each organ. The calculation owns a single budget for the represented internodes. Its scientific scope is equation-level reproduction and analysis under prescribed supply. Whole-plant reproduction, empirical geometry validation, source and sink coupling, respiration and yield calibration have separate evidence requirements. [Resolved contract and evidence](W4_RESOLVED_CONTRACT.md)
