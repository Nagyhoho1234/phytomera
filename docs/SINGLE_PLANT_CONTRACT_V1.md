# Single-plant run contract v1

SP-01 defines the frozen opt-in v1 input contract for the daily simulator. The [run specification schema](../data/schema/run_spec.schema.json) and [curated model profile schema](../data/schema/model_profile.schema.json) are Draft 7 JSON Schemas.

## Input and resolution

Write v1 run specifications as UTF-8 JSON with `run_spec_version` set to integer `1`. Omit the version to use the existing native loader. The Python preview checks v1 JSON shape and document-local rules. Native loading additionally resolves template, parameter set, crop options, overrides, and file-based weather. Legacy YAML input remains available through the existing native loader. Canonical v1 exchange uses JSON because YAML scalar parsing varies between readers.

| Input | Resolution |
|---|---|
| `template` | UTF-8 crop template path. The CLI resolves relative paths beside the run spec. Native library callers resolve them from the process working directory. |
| `paramset` | Registered name or path relative to the template directory. Omission or an empty string selects the template default. The native loader checks that the parameter set and template name the same crop. |
| `scenario` | Crop option IDs and values. The native loader applies these after the parameter set and checks that the template provides the option. |
| `overrides` | JSON Pointer keys targeting existing template records. These carry full evidence records and apply after crop options. A raw override edits the named record. The selected model's consumers determine whether a given record affects the run. |
| `clock` | Explicit leaf clock, applied after overrides. Tomato supports `tomato_log_rate` and `thermal_time_base4`, maize supports `maize_apsim_bilinear`, and potato supports `potato_linear_base0`. `fixed_daily_rate` is a procedural option for all three crops, including the existing TPS reference. |
| `model_profile`, `variant`, `variants` | Base profile reference, equivalent F/B/S selector, and optional per-group choices. See the table below. |
| `seed` | Biological RNG seed, default 42. The full integer range from 0 through 18446744073709551615 is preserved. Clients must use exact integer serialization across this range. |
| `environment` | Inline prescribed forcing object. Units, defaults, and applicability are below. |
| `management`, `max_days` | Existing calendar overrides and numerical safety limit. `max_days` accepts 1 through 5000. The CLI `--days` option requests a partial horizon. |
| `memory_budget_bytes` | Integer bytes, at least 1024. The native default is 512 MiB, and the C ABI can cap the budget through its context. |
| `scenario_info` | Optional scenario ID, label, and evidence entries. These identify and explain inputs. |

Use ordinary decimal integer tokens for versions, calendar day/count fields, hash bytes, seed, and memory budget. For example, `1.0` is a floating-point spelling and fails the integer check. V1 uses `template` and an inline `environment`. Unversioned inputs retain `template_path`, a path-valued environment, legacy numeric wrappers, explicit temperature cycling, weather path aliases, and the existing handling of other legacy keys.

New scenario evidence entries use a JSON Pointer `path` to a supplied scenario input, `note`, and `conf` in M/E/D/?. The effective execution memory budget is recorded separately in the manifest and cannot be a scenario evidence target. A mapped entry also requires `src`, positive `physical_page`, `scope`, and `unit`. For a mapped crop-template override, retain the crop record format with `conf: "M"`, `src` IDs, physical page references in `rows` such as `source-id:p7`, `unit`, and `scope: {"v":"applicability"}`. Each page's source ID must appear in `src`. Existing template and parameter evidence stays in the resolved crop template. Exploratory inputs in the examples carry D evidence and their intended purpose.

## Curated profiles and applicability

| Profile reference | Base | Architecture and source |
|---|---|---|
| `{"id":"fractal-anchored","version":1}` | F | Bounded stochastic and self-similar dimensions on crop-specific botanical anchors. Procedural potential growth. |
| `{"id":"botanical","version":1}` | B | Crop-specific botanical phytomers and reproductive anchors. Procedural potential growth. |
| `{"id":"reduced-dm","version":1}` | S | Botanical anchors with reduced RUE, Beer–Lambert interception from opening leaf area, and whole-plant dry-matter allocation. Mass feedback into leaf area and fruit size uses the existing approximation. |

> **Yield profiles (added after v1, 2026-12-03/04).** Run spec v2 adds variant `Y` and the profiles `yield-vanthoor` (crop-level Vanthoor 2011 tomato yield model, variant Y), `yield-vanthoor-botanical` (Y coupled to B architecture) and `yield-vanthoor-fractal` (Y coupled to F). `yield-vanthoor-botanical` and `yield-vanthoor-fractal` are tomato-only (model version 1). C6 adds `yield-wofost-potato-architecture` and `yield-wofost-maize-architecture` (WOFOST 7.2 coupled to the version 2 botanical architecture of potato and maize, variant B, model version 2; the standalone WOFOST C6a runs are documented with them). They are documented in [YIELD_COUPLING.md](YIELD_COUPLING.md) and [science/YIELD_MODEL_Y_CHOICE.md](science/YIELD_MODEL_Y_CHOICE.md). The v1 F/B/S contract below is unchanged.

Model version 2 (track E, 2026-12) is a second, selectable version of the same three profiles: `{"id":"fractal-anchored","version":2}`, `{"id":"botanical","version":2}` and `{"id":"reduced-dm","version":2}`. Version 1 is frozen and unchanged: a version 1 spec, bundle or saved run replays identically (same template hash, same daily hashes). A versioned spec that omits `model_profile` now resolves to version 2 (use `model_profile.version: 1` to keep the legacy model); unversioned legacy specs stay version 1. Version 2 reads the template block `phenology.simulation_v2`, whose records replace the same-named `simulation` records, and changes the architecture (thermal-time ontogeny, gradual internode, stem and root elongation, potato multi-stem canopy, thermal leaf lifespan) for F, B and S and the S budget (gradual propagule release, net-production RUE without separate maintenance, sink-strength allocation, source-dependent fruit set, carbon-driven leaf area). `respired_dry_g` stays 0 in S version 2 because the RUE is a net production rate; the conservation identity keeps its term. The yield-vanthoor profiles exist in version 1 only. See `REBASELINE_2026-12.md`.

All three profiles apply to the existing tomato, maize, and potato template and named parameter-set combinations. They use the resolved template's crop-specific clocks, organ rules, and geometry. A profile alone selects its base variant. A variant alone selects the corresponding profile. Omitting both selects B. Two explicit selectors must agree. `fractal_mode`, if supplied, accepts `anchored`.

The six legacy organ group IDs are `shoot`, `leaves`, `inflorescence`, `fruit`, `storage`, and `roots`. Explicit `variants` override their inherited base selection. Current F-specific branches use the shoot, leaf, and root selections where the crop's implementation supplies them. The presence of any S group enables a single whole-plant dry-matter budget, including groups labelled B or F. Group labels do not imply independent organ source estimators. S uses grams of dry matter (gDM) for source, maintenance, allocations, reserve, and dry export. Fresh-mass metrics remain separately identified in grams.

| Control | Current application |
|---|---|
| Tomato crop options | `growth_habit` selects the existing template scenario. Its determinate option applies lifecycle and leaf-count priors. `side_shoot_removal` controls the existing side-shoot branch, `leaf_removal` permits age-based removal, `topping` enables the existing truss cap with `truss_limit`, and `harvest` controls removal of eligible ripe fruit. |
| Potato crop options | `propagule` selects the existing seed-tuber/true-seed template option and `maturity_class` selects the existing lifecycle priors. Named parameter sets provide their own crop and propagule context. |
| Maize crop options | Existing architecture and cultivar selection use the crop template and `paramset`. |
| Calendar overrides | `management.termination_day` and `management.first_harvest_day` override the resolved template defaults. Zero disables the corresponding configured day. The template supplies harvest intervals and enablement. |

Template choices without executable effects, including truss pruning, hilling, tomato propagation labels, maize tillering and extra-ear choices, are excluded from the v1 `scenario` map. Transplant/seedling snapshot initialization, arbitrary management events, CO₂, VPD, photoperiod, and day/night climate forcing are outside the executable v1 schema.

## Forcing and endpoints

| Field | Unit and range | Current application |
|---|---|---|
| `temperature` or `daily_temperature` | Daily mean °C, −30 through 60 | Daily phenology, temperature-specific development clocks and organ-age calculations where the selected clock consumes temperature. Constant fallback is 20 °C. A daily array begins at day 1 and has no implicit repeat. |
| `mode`, `amplitude`, `peak_day` | `constant`, `chamber`, `synthetic_season`, or `weather_file`. Amplitude °C, phase day from 0 through 365. | Constant and chamber use the same constant-temperature machinery. The existing synthetic mode adds `amplitude × sin(2π × (day − peak_day)/365)` to the mean. `peak_day` is the phase origin in this formula. Defaults are 8 °C and day 90. The full synthetic cycle must stay within the valid temperature range. |
| `radiation_mj_m2_day`, `par_mj_m2_day` | MJ m⁻² d⁻¹ of global shortwave radiation or PAR, respectively. Finite and nonnegative. | Effective when any group enables S. Apply weather row values over the static fields by key, then take PAR if present. A static PAR value therefore takes precedence over row global radiation unless that row also supplies PAR. Otherwise convert global radiation with the template's PAR fraction. Default global radiation is 15 MJ m⁻² d⁻¹. |
| `ground_area_m2` | m² per modelled plant, positive; default 0.4 | S interception and source scaling. |
| `water_stress`, `nitrogen_stress` | Dimensionless multipliers in [0, 1], default 1 | The daily model uses their minimum for leaf appearance and relevant organ maturity. S also uses that minimum for source production. These are imposed limits. |

`weather_file` mode takes a CSV path or embedded `daily_weather` rows. The CSV path resolves from the process working directory. CSV requires consecutive `day` values starting at 1 and a `temperature_degC` column. The native CSV parser also accepts `temperature`. Optional columns are `date` (label), both radiation fields, and both stress multipliers. Embedded rows use integer `day`, scalar `temperature`, and optional fields with the same units. If both path and rows appear, the embedded rows drive the run. File-based rows are parsed once, validated, stored in the bundle, and hashed. The same hash is calculated for user-supplied rows. The hash identifies the exact native JSON rows using XXH3-128 in the existing 16-byte encoding. A supplied hash must match those rows. This detects accidental mismatch.

Preflight checks the entire supplied schedule and checks coverage before a native `run_to` request advances the plant. Coverage must extend through the requested valid day or an earlier configured management termination, bounded by the safety interval. A shorter explicit request is valid when covered. Physiological maturity is discovered while stepping, so coverage cannot assume an earlier maturity stop. The caller can request a covered partial horizon or provide forcing through the known hard bound. An already-terminal run requires no additional forcing. A coverage refusal leaves all committed days intact.

Day 0 initializes the crop propagule and retains the resolved sowing or planting origin record. Crop-template maturity, harvest, growth cessation, senescence, management termination, and safety stop keep separate meanings. The configured maturity endpoint requires a crop-specific physiological maturity reference.

## Resolved inputs and replay

Versioned runs store their normalized input as `run_spec` and effective crop data as `resolved_template` in the existing `cropsim-run-2` format. Their `manifest.resolved_inputs` gives the scenario metadata, crop and parameter-set selection, template hash, base profile, effective group choices, biological seed, initialization, forcing basis and coverage, and hard lifecycle horizon. Radiation is explicitly inactive without S. When weather rows are used, the summary identifies the chosen radiation basis per row. The individual weather values stay in `run_spec.environment`. `manifest.clock_metadata` and `manifest.used_parameters` give the effective clock and parameter evidence. Replay uses the embedded crop template and weather rows, so those input paths can move. Unversioned v2 bundles keep the existing loading behavior and manifest format.

The [F/B/S fixtures](../tests/data/single_plant/contracts/) include a reduced-DM daily-weather case, a true-seed potato partial run under B, and an F base with explicit organ-group overrides. Their expected resolved fields live beside the specs. Use the Python validator in a project checkout, then run a covered prefix through the native executable.

```powershell
python -m cropsim_tools.run_spec tests/data/single_plant/contracts/rx958-reduced-weather.json
cropsim run tests/data/single_plant/contracts/rx958-reduced-weather.json --days 3 --out out/contract-run.json
```

## Historical SP-03 event-order proposal

V1 rejects `management.events`. SP-03 implemented scheduled tomato management in a separate v2 contract. The original [D] proposal below records the design order that informed it. [Versioned management events](SINGLE_PLANT_EVENTS.md)

1. Sort by increasing calendar day, then start-of-day before end-of-day. Require a unique stable event ID and a typed organ or axis target.
2. Resolve and validate start-of-day targets against the opening committed graph. Apply topping before pruning on distinct compatible targets. Compute source from the remaining opening tissue and continue through development, allocation, and realized growth.
3. Resolve end-of-day targets against the updated graph, then apply eligible harvest before remaining end-of-day removals. For equal action priorities, sort by target type, numeric stable target ID, then event ID in ASCII order.
4. Reject duplicate IDs, competing changes to the same target, and actions whose removal invalidates another same-day target. Validate dependencies on affected descendant targets as well. A topping stops the relevant axis and preserves fruit eligibility. Event bookkeeping includes removed or exported mass and never reuses organ IDs.
5. Resolve lifecycle termination after management and validate the candidate state before a daily commit. Failure rolls back the whole step. A resumed run applies each committed event exactly once.

V1 continues to use the existing daily model and its original automatic harvest and topping order.
