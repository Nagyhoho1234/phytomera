# Single-plant daily state and checkpoint ownership

`Simulation` remains the C++ owner of the run specification, effective crop template, committed days, and continuation. The C ABI exposes its existing opaque handle. Snapshot, geometry, and export APIs read committed days.

| File | Ownership |
|---|---|
| `simulation.cpp` | Resolves configuration and forcing, controls daily ordering, and applies the existing harvest and lifecycle rules. |
| `development.cpp` | Advances emergence, leaf and lifecycle clocks, initiates organs and reproductive cohorts, and computes potential dimensions and growth. |
| `resources.cpp` | Converts potential growth to procedural mass in F/B and applies the existing reduced dry-matter budget, allocation, and allometry where any group selects S. |
| `state.cpp` | Appends and looks up organ IDs, commits daily state, serializes snapshots and metrics, and saves and decodes v2 checkpoints. |

Each day starts with a copy of the preceding committed day and the six continuation values. The coordinator resolves forcing before clocks and organ births. Resource realization uses the opening day's leaf area and dry biomass, then updates the candidate organs. Existing harvest, counts, lifecycle priority, and stop events follow in their original order. An organ append assigns the next identity in the candidate graph and records the existing parent and birth day. Old days remain independently readable.

Parameter values already resolved by the run are read from its cache. A speculative step stages new lookups and evidence records alongside its candidate state. State-store admission and preparation of the next evidence records occur before the day is published. An exception while computing, validating, or admitting the candidate leaves the previous day, continuation, evidence and budget unchanged. Each successful day charges the state store and advances the continuation once. A legacy multi-day request can still commit each covered day before the first uncovered day. V1 preflight retains its whole-request coverage check.

Snapshots and diagnostics use the same crop-specific leaf clock fallback as development when a template omits its optional simulation or leaf-clock record. A supplied leaf-clock record retains its original evidence. The fallback is reported as a design value. Reading the fallback does not insert fields into the effective crop template.

The v2 bundle retains its existing `run_spec`, `resolved_template`, `last_day`, `frames`, `continuation`, and `manifest` fields. The continuation keys preserve the leaf, germination and development progress, cumulative harvest, dry-matter assimilation proxy, and tuber-initiation flag. The historical field names are used on save and replay.

Replay rebuilds the parameter cache from the existing `manifest.used_parameters` effective values. Stored values must be finite numeric values within the model's parameter bounds. Explicit crop-template values remain authoritative, including their unit conversion. A conflict with their recorded effective value is rejected. For unknown or missing template values, the cache retains the fallback first resolved during the original run. An older record without an effective value remains loadable and resolves on first use.

On v2 replay, an embedded weather schedule with a supplied `weather_hash` must match its XXH3-128 hash over the stored native JSON rows. A mismatch fails at `/run_spec/environment/weather_hash` before reconstruction. An unversioned checkpoint with inline weather and no stored hash remains loadable. V1 keeps its existing validation and normalization.

Live commit and v2 replay calculate the same day-store charge. The charge is `sizeof(Day) + organ count × sizeof(Organ) + serialized event bytes`. The normal day-zero initializer has no organs or events and remains outside the budget, as it was for historical live runs. An imported day-zero frame with additional graph or event content carries the normal charge. The estimate uses the active build's native type sizes. Extra container capacity, scratch allocations, and renderer allocations are outside this logical day-store charge. Reload recomputes it from frames, so old manifests may report different byte totals than a fresh replay. On the same build layout the recomputed charge for an old live save is at most its former capacity-based charge. A checkpoint saved exactly at the current charge reloads at the same budget, and a later day still needs budget of its own.

Reference verification uses the nine frozen day series and the independent legacy resume cases. [Wave 0 baseline](SINGLE_PLANT_BASELINE.md)
