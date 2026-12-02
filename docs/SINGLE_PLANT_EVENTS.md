# Versioned single-plant management events

Set `run_spec_version` to integer `2` to schedule tomato management. The other run inputs, forcing units, evidence, and profile resolution follow the v1 contract. V2 without events runs the same daily model. Unversioned inputs and v1 keep their existing behavior and use the v2 bundle codec. [Run contract v1](SINGLE_PLANT_CONTRACT_V1.md)

Each optional `management.events` entry has `id`, `day`, `phase`, `action`, and `target`. Event IDs are unique ASCII identifiers matching `^[A-Za-z0-9][A-Za-z0-9._-]*$`. Days are integer calendar days from 1 through the resolved hard horizon, at most 5,000. Organs use positive unsigned 32-bit IDs. The input array can be absent or empty. The submitted order stays in the run spec so evidence pointers remain valid. The manifest exposes the sorted plan in `resolved_inputs.management_events`.

| Action | Phase | Target and eligibility |
|---|---|---|
| `top` | `start_of_day` | `{"kind":"primary_shoot"}` on a tomato with an existing live primary stem. One topping per run. It arrests further primary node initiation [D] with zero removed mass. Existing organs, including extant inflorescences and their future fruit, continue development. |
| `prune` | `start_of_day` or `end_of_day` | `{"kind":"organ","id":N}` for a live tomato leaf, cotyledon, or inflorescence. Inflorescence pruning removes the live subtree, including extant flowers and fruit. Already harvested or removed descendants retain their original history and accounting. |
| `harvest` | `end_of_day` | `{"kind":"organ","id":N}` for a tomato fruit with maturity at least `1 - 1e-9`, a live attachment, and neither inactive flag. |

Events sort by day, phase, action priority, numeric target ID, then ASCII event ID. Topping precedes pruning at the start of day. Harvest precedes pruning at the end of day. Duplicate IDs, duplicate same-day targets, and a pruned ancestor of another same-day target are invalid. The graph at each phase supplies eligibility and descendant information. A future organ ID is checked on its execution day. Concurrent automatic template management keeps its existing timing. Explicit end events precede automatic harvest. `scenario.harvest: "keep_ripe"` allows an explicit harvest schedule to control export. Unknown actions, unsupported organs, other crops with scheduled events, and generic axis targets fail explicitly.

The start-of-day phase works from the previously committed graph. S computes daily source from the remaining opening leaf area and uses the remaining opening dry biomass for maintenance. New leaves do not receive retroactive source credit. Pruning records removed mass once and harvest records export once. Organ IDs and historical mass records remain in the graph with distinct removal and harvest flags. Attached senescent mass remains standing until removal. Fresh and dry quantities use grams. F and B use procedural mass estimates. S uses the existing dry-matter ledger in gDM, including the standing, reserve, assimilated, respired, harvested, and removed pools.

The normal daily result records `kind: "management"`, `id`, `day`, `phase`, `action`, `target`, `affected_organ_ids`, `fresh_mass_g`, and `dry_mass_g` for each committed scheduled action. A zero-mass topping still has a record. A failed day retains its preceding frames, continuation, evidence and event cursor. A run can stop at an earlier observed lifecycle endpoint with later events still outside its executed horizon.

V2 uses `cropsim-run-3` bundles. Alongside the existing continuation keys, `continuation.management` holds the sorted plan's `schedule_hash`, `next_event` index, and `primary_shoot_topped` flag. The hash is XXH3-128 over the sorted native JSON plan. Replay checks the plan, advertised resolved schedule when present, executed frame records, cursor, and topped leaf progress. It also checks reported standing, removed, and exported masses against the organ graph, S dry-matter closure, and final continuation totals. Mass comparisons allow relative error at `1e-9 × max(1 g, magnitudes)`. Genuine `cropsim-run-2` data remains readable with its original run-spec versions. A run-2 bundle cannot carry executed management history or a run-3 continuation. The CLI and C ABI recognize both versions through their existing entry points.

The sample uses leaves confirmed in the eventless day-42 tomato reference and schedules apex arrest and leaf removal on day 43. The DLL and CLI report the sorted plan separately from the original declarations. [Exploratory fixture](../tests/data/single_plant/events/rx958-top-and-prune.json)

```powershell
cropsim run tests/data/single_plant/events/rx958-top-and-prune.json --days 43 --out out/managed-checkpoint.json
cropsim run out/managed-checkpoint.json --days 150 --out out/managed-resumed.json
```
