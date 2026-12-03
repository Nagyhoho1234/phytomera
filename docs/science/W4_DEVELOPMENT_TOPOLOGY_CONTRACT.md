# W4-85 prescribed development topology and fruit lifecycle

**Input** `cropsim.prescribed_architecture.v1`. **Result** `cropsim.prescribed_architecture.result.v1`.
This opt-in single-plant research module replays a finite graph and explicitly dated changes to it. Its outputs are conditional counts for the declared positions and observation window. A schedule supplied as input supplies the timing of the answer. The format has no cultivar defaults, thermal clock, yield mass, photosynthesis, allocation, water, sugar, geometry, foliage or plant death. The integer horizon is a computation limit. Domain conventions and bounds in this contract are authored design choices [D].

The [JSON Schema](../../research/wave4/development_topology/schema.json) specifies object shape, field types and local bounds. The semantic and lexical rules below also apply. The schema describes input only.

## Scenario, inventory and provenance

The input requires `schema`, `scenario_id`, `start_day`, `end_day`, `provenance`, `schedule_provenance`, `inventory`, `opening` and `events`. The clock uses caller-defined integer scenario days. Day 0 is an indexing origin [D]. It has no automatically assigned sowing, emergence, transplant or civil date. `start_day ≤ end_day`, and both endpoints are included in the run. The opening state is immediately before any event on `start_day`. The schedule provenance locator identifies the day anchor and, for civil-day observations, the calendar alignment and day boundary. Ordinal event order resolves within-day sequence without specifying sub-day elapsed time.

A scenario declares exactly one rooted plant, including when its root shoot is still planned. The entire inventory is available at load. All declared objects begin as planned before complete-history replay. Every object remains addressable throughout the run.

| Array | Identity and parent |
| --- | --- |
| `inventory.shoots` | `id` and `parent_node_id`. Exactly one shoot has a null parent. Every other shoot attaches to an existing node. |
| `inventory.nodes` | `id` and `shoot_id` of an existing shoot. |
| `inventory.trusses` | `id` and `node_id` of an existing node. |
| `inventory.positions` | `id` and `truss_id` of an existing truss. A position has room for one fruit once. |

A shared organ ID namespace ensures each target identifies exactly one object. Every parent must have the specified type. The parent chains must be acyclic and reach the single root shoot. Array order and ID spelling carry no rank, time or parent priority. The graph asserts shoot membership for nodes and branch attachment through nodes. It carries no node-to-node ordering or predecessor relation. The declared child positions of each truss are its planned capacity. Empty trusses, heterogeneous capacities, multiple trusses at one node and branches at specified nodes are permitted. There is no implicit position, ordinal slot or maximum per truss beyond the total input bound. In v1 a shoot, node or truss remains appeared once it appears. Dead or pruned subtrees, replenishment of a fruit position and substitution of an alternate graph are outside this event vocabulary.

An ID is 1–64 ASCII characters matching `[A-Za-z0-9][A-Za-z0-9._-]*` over the entire decoded string, case sensitive. Event IDs are unique across opening and run events. Provenance IDs are unique in their own namespace. Organ, event, provenance and scenario IDs have separate namespaces.

Every inventory row, explicit opening row and event has a `provenance` ID reference. It covers the identity, parent, state, time, order and kind supplied by that row as applicable. `schedule_provenance` identifies the scenario clock, window and schedule boundary. `opening.provenance` identifies evidence for the opening scope and inventory omissions. A provenance record has `id`, `kind`, `source` and `locator`. A derived record also requires one to 32 distinct `inputs` references to existing provenance records. The derived-reference graph must be acyclic. Use a derived record to join varying evidence for a row or record conversion or ordering choices, with locator identifying the derivation. Unreferenced records are allowed. The provenance labels describe the supplied information and their documentary accuracy is reviewed separately from parser validation.

| `kind` | Meaning |
| --- | --- |
| `synthetic` | Authored test or illustrative counterfactual, with its purpose and scenario locator. |
| `user_prescribed` | Deliberate user-provided scenario input, with supplied document or schedule locator. |
| `measured` | Direct, identifiable observation of the declared entity or boundary. Record source title and DOI where assigned, physical PDF page or stable archive member and row/tag, date convention and units as applicable. |
| `derived` | Explicit transformation or synthesis of identified inputs. Record the method and assumptions, including any designed conventions. |

## Opening history and replay

`opening.history` is required and is either `complete` or `partial`. In both cases `opening.shoots`, `opening.nodes` and `opening.trusses` list appeared identities as `{id,provenance}`. `opening.positions` lists non-planned positions as `{id,state,provenance}`. An omitted object is explicitly planned, with evidence from `opening.provenance`. An opening array may list a declared ID only once and only in its typed array. An appeared object requires an appeared ancestor chain. Every listed position, including `unknown`, requires an appeared parent truss. The unknown state explicitly censors a position where appearance, set or previous outcome cannot be established. It cannot change in this run because its starting state is unidentified. A position whose parent is still planned must itself be planned. A planned position is known to have never appeared or set at the opening boundary. Use the planned designation only with a defensible opening scope.

- **Complete history.** `opening.events` describes the full declared cohort history before `start_day`, with the same events and rules as the run. Replay the prefix from all-planned, then require exact agreement with every declared opening state, including planned omissions. `unknown` is disallowed. The prefix may be empty if all opening objects are planned. Initial days earlier than the run do not produce daily summary rows.
- **Partial history.** `opening.events` must be empty. Seed the declared opening states and verify parent closure without assigning dates to earlier transitions. A known opening terminal fruit state represents a known post-set exit, a known green or ripe state represents known standing stock, and a known floral abortion represents a pre-set loss. The historical dates and prior stage sequence of such positions remain unspecified. Missing losses and stock may remain unknown, including history outside the declared cohort. A known opener can change through legal run events. A position cannot be both an opening stock item and an opening exit.

Complete history certifies the event accounting for this declared finite cohort through the reported time. Cultivar lifetime, unlisted historical positions and completeness of a real plant census are separate empirical questions.

## Event order and permitted transitions

An event row requires `id`, `day`, `order`, `kind`, `target_id` and `provenance`. Opening events have `0 ≤ day < start_day`. Run events have `start_day ≤ day ≤ end_day`. In each phase process ascending integer `(day, order)`. Every key is unique, including events on different targets. Gaps are allowed. Equal keys are invalid even for disjoint targets. Do not infer the order of tied events from kind, ID or array position. Input arrays may arrive unsorted. Within-day prerequisites must hold in the already applied prefix, allowing distinct earlier ordinals on the same day. At appearance, each object's immediate parent must already be appeared, except for root-shoot appearance. Parent closure then holds at all later steps. Same-day anthesis, set and ripening can appear in an authored sequence with distinct ordinals. That sequence supplies no elapsed-time estimate or empirical timing claim.

| `kind` | Target | Before → after |
| --- | --- | --- |
| `appear_shoot` | shoot | `planned` → `appeared` |
| `appear_node` | node | `planned` → `appeared` |
| `appear_truss` | truss | `planned` → `appeared` |
| `appear_position` | position | `planned` → `bud` |
| `anthesis` | position | `bud` → `flower` |
| `floral_abort` | position | `bud` or `flower` → `floral_aborted` |
| `set` | position | `flower` → `green` |
| `ripen` | position | `green` → `ripe` |
| `abort` | position | `green` → `aborted` |
| `shed` | position | `green` or `ripe` → `shed` |
| `remove` | position | `green` or `ripe` → `removed` |
| `harvest` | position | `green` or `ripe` → `harvested` |

`remove` includes thinning. `abort` is the designated post-set green-fruit abortion event. `floral_abort` is before set and creates no issued fruit. Both green and ripe harvest can be prescribed [D], with the prior class retained by the event row. A set transition issues the fruit identified by its immutable position ID. It creates at most one fruit across both phases. Terminal states are absorbing and mutually exclusive, including pre-set floral abortion. Every move is explicit, and days without events carry the earlier state and counters forward.

## Ledger, daily summaries and result shape

Output is one JSON object with `schema` equal to `cropsim.prescribed_architecture.result.v1` and exactly these additional keys.

| Key | Value |
| --- | --- |
| `scenario_id`, `start_day`, `end_day` | Copied from input. |
| `history`, `schedule_provenance`, `opening_provenance` | Opening history mode and the two input provenance references. |
| `provenance` | Input records sorted by ID. Sort each derived `inputs` array by ID. |
| `opening` | Initial summary, with `day: null`. |
| `opening_state`, `closing_state` | Each has `shoots`, `nodes` and `trusses` containing appeared IDs and `positions` containing an `{id,state}` row for every declared position, including planned and unknown. Each array is sorted by ID. |
| `daily` | One summary per run day in increasing day order, after all events of that day. |
| `ledger` | All accepted opening and run events in ascending `(day,order)`, each with the input row fields plus `phase` (`opening` or `run`), `before` and `after`. Structural transitions use state strings `planned` and `appeared`. |

ID sorting is bytewise ASCII. Emit only one state per position and one ledger row per input event. Opening and closing states can be related to any intervening snapshot by replaying the run ledger against the scenario graph. This is a result format for replay and inspection. To verify a result, replay the original scenario and compare the entire parsed output, including keys, integer values, nulls and ordered arrays. Supplying an edited result never authorizes continuation or changes the input. The output need not embed the inventory graph. A different scenario that reaches an equal closing total is still a different experiment.

Every summary has exactly the fields below. All counts are nonnegative integers. Exit vectors are objects containing integer `aborted`, `shed`, `removed` and `harvested` counts. `sum` over an exit vector means the sum of those four values.

| Field | Meaning |
| --- | --- |
| `day` | Null at opening, otherwise the run day. |
| `appeared_shoots`, `appeared_nodes`, `appeared_trusses` | Counts of structural objects in appeared state. |
| `planned_capacity` | Total declared positions regardless of current state and parent appearance. |
| `appeared_positions` | Known appeared positions, including all known floral and post-set states (including terminal). |
| `planned_positions`, `unknown_positions` | Counts of positions explicitly in those states. Unknown contributes to capacity and to no other appearance, floral or fruit class. |
| `buds`, `flowers`, `floral_aborted` | Separate counts for the three pre-set appeared states. Floral abortions persist as terminal records. |
| `attached_green`, `attached_ripe`, `standing` | Known attached green, known attached ripe and their sum. |
| `never_issued` | Known never-issued positions, the sum of planned positions, buds, flowers and floral-aborted positions. |
| `opening_standing` | Fixed known opening standing count in both history modes. |
| `run_set` | Cumulative `set` events in the run, zero at opening. |
| `opening_known_exits` | Fixed vector of known post-set exits at opening. |
| `run_exits` | Cumulative post-set exits in the run, the all-zero vector at opening. |
| `known_lifetime_set` | Opening standing plus known opening exits plus run set. Known distinct issued fruit in the declared cohort. |
| `lifetime_set`, `lifetime_exits` | Complete mode gives `known_lifetime_set` and the componentwise sum of opening known exits and run exits. Partial mode gives null for both. |

Check these integer identities on the opening boundary and at each committed day. For a run prefix, use the same fixed declared opening stock and exits. Check a complete opening prefix separately, with zero initial stock and cumulative counts starting before its first event.

- `standing = attached_green + attached_ripe`
- `planned_capacity = appeared_positions + planned_positions + unknown_positions`
- `appeared_positions = buds + flowers + floral_aborted + known_lifetime_set`
- `planned_capacity = never_issued + known_lifetime_set + unknown_positions`
- `opening_standing + run_set = standing + sum(run_exits)`
- `known_lifetime_set = standing + sum(opening_known_exits) + sum(run_exits)`
- In complete mode, `lifetime_set = standing + sum(lifetime_exits)`.

An unknown position counts neither as absence nor as proof of presence in an observation. For the declared inventory, the total standing count lies between `standing` and `standing + unknown_positions` when some positions are unknown. These are logical bounds, with no uncertainty distribution or claim of sharpness for a crop. Known issuance is similarly a lower bound when states are censored. Partial mode never publishes a complete lifetime exit total, even if `unknown_positions` is zero. Opening exits and later exits stay separate.

## Validation, bounds and publication

- Accept one RFC 8259 JSON object encoded in UTF-8. Reject BOM, raw NUL, malformed UTF-8 (including encoded surrogate code points) and unpaired escaped surrogates, duplicate object keys after decoding (at every depth), comments, trailing commas, trailing values and unknown fields. Whitespace permitted by JSON may precede or follow the object. Evidence strings `source` and `locator` are 1–1,024 Unicode scalar values, excluding ASCII C0 controls and DEL. Valid surrogate escape pairs decode to a single scalar. ID comparison uses decoded text.
- Day and order accept integer tokens matching `0|[1-9][0-9]*` (whole token) within schema limits. Reject negatives, signed zero, Boolean values, decimals and exponents, even if a JSON Schema implementation would interpret a decimal or exponent as integral. Bound before converting to the machine integer type.
- Reject inputs larger than 16 MiB (16,777,216 bytes) and container nesting deeper than eight, counting the root object at depth one. Enforce those limits before a recursive DOM parse can overrun its input/stack budget. The maximums are 256 shoots, 2,048 nodes, 2,048 trusses, 4,096 positions, 256 provenance records, 32 references per derived record and 32,768 events across both phases. The opening arrays have their corresponding inventory limits. Day range 0–4,095 bounds daily rows to 4,096. Order range is 0–32,767. Validate counts and reference domains before graph traversal and reduction. Output retains two identity censuses, at most 4,096 fixed-size daily rows and at most one ledger row per event. Its retained row count grows with the sum of days, objects and events.
- Reject an invalid scenario, even when only a late event is invalid. No ledger prefix or daily row from a rejected invocation is a valid result. Evaluate the whole scenario before publishing. Report a diagnostic and failing exit status. Distinguish parse, envelope, topology, opening, event or publication failures by context. Where applicable identify the event, field or ID. Exact diagnostic wording is implementation-specific.
- For file output, build the complete JSON in memory or an exclusive, uniquely named temporary sibling file. Check serialization, write and close before a single atomic promotion to an absent or existing regular-file target on a filesystem that supports atomic same-directory replacement. Reject an output target that is the input itself, an alias of it, a symlink/reparse point or a non-regular file. A regular existing output must remain byte-identical after any rejected input or pre-promotion failure, including replacement failure. Do not remove the destination to enable replacement. Clean up the invocation's own temporary file on recoverable failure. Abrupt termination, a filesystem failure beyond supported replacement guarantees or an external writer is outside that preservation guarantee. A standard-output mode, if offered, emits only a fully validated result and cannot roll back an interrupted stream.
- On the same build and invocation inputs, successful written output is byte-deterministic (no timestamp, environment paths or unordered iteration effects). For cross-implementation parity and shuffled equivalent inputs compare exact parsed keys, scalar values, IDs and array order. Whitespace, object member order and equivalent string escaping can vary by implementation. Input artifact hashes in an experiment receipt identify exact original bytes, independent of semantic normalization.

## Observation mapping and comparative control

The matched endpoint for the retained dwarf destructive census is per-plant standing green plus ripe at the observation boundary. A prescribed scenario can report this endpoint directly only with known standing membership and a matching census scope, sampling boundary and maturity classification. A daily closing count cannot be assumed identical to an unlocated within-day observation. A harvest count is derived from explicit harvested outcomes over the specified window, with the preharvest colour available on the ledger. It cannot be substituted for a standing count. Neither floral state, current or cumulative set, nor potential capacity is a standing observation.

In the frozen native Twiggy readback, count each distinct issued fruit ID, including zero-mass and removed fruit. The native issuance count is analogous to a lifetime-issued count over its supplied graph history. It gives a structural upper bound on observation-matched standing by that date under the tested transfer. The dark witness may issue fruit IDs without developing positive fruit mass. There are eight potential positions per initiated truss in that native profile. The historical comparison did not recover authored floral or actual standing state from native issuance. Native fruit issuance, attachment and ripeness are separate native fields or events. The prescribed module consumes its own explicit schedule and graph. The old validator and saved-run schema retain their native conventions. [Whole-plant contract](W4_FULL_PLANT_CONTRACT.md) · [Native implementation](../../core/src/sim/w4_plant.cpp) · [Replay and transaction contract](W4_PROFILE_INTEGRATION_CONTRACT.md)

| Stage-IV group | Median observed standing | Native issued slots, next midnight | Median excess over next midnight | Eventual capacity on eight initiated native trusses |
| --- | ---: | ---: | ---: | ---: |
| 1a Orange, 3 May 2022 | 75 | 48 | 27 | 64 |
| 1a Red, 12 May 2022 | 141 | 61 | 80 | 64 |
| 2a Orange, 21 April 2022 | 71 | 52 | 19 | 64 |

All three medians exceed the eventual ceiling. Earlier issuance by itself cannot close these discrepancies under that inventory. The source group totals do not determine individual histories of branching, truss appearance, set, ripening or exits. Preserve the 165 Stage-I initialization-only records, 84 uncovered Stage-V plants excluded from chronological comparison, the contradictory-total exclusions and the existing sensitivity populations. The component-only sensitivity preserves the three primary failures. Native first ripe is an individual event. Source Stage IV is a population milestone at which 75% of plants have one or two trusses with ripe fruit ready for harvest, as defined by Righini et al. (DOI 10.1016/j.biosystemseng.2026.104439, physical p. 6, Table 2). All 23 registered cohorts have already been exposed. Example schedules above 64 illustrate authored capacity, including their separate set and retention assumptions. [Leaf and count audit](W4_MODEL_CORRECTION_LEAF_COUNT.md) · [Diagnosis](W4_MODEL_CORRECTION_DIAGNOSIS.md) · [Dwarf admission](public_validation/DWARF_ADMISSION.md) · [Exposure](W4_MODEL_CORRECTION_EXPOSURE.md)

Future predictive admission requires cultivar-linked opening shoot and node identity, sowing/emergence/transplant clock anchors, continuous environmental drivers and tagged histories of plant, shoot, node, truss and fruit appearance, anthesis, set, ripening, loss and harvest. The observation scope and the history needed to distinguish onset, architecture, fruit set and retention need to be identified independently. Aggregate source fields and unrelated histories supply no substitute for those links. [Model-correction delivery](../handoffs/W4_MODEL_CORRECTION.md)

## Acceptance cases

An independent reviewer checks graph and maturity semantics, observations, ordering, parser limits and accounting. The independent reference and hand oracle cover branching and unbranched graphs, heterogeneous capacities, full and partial histories, staged floral transitions, both fruit colours and every terminal outcome. Controls hold capacity fixed while varying issuance and hold lifetime issuance fixed while varying standing. A no-event interval retains state. Reuse an ID, violate a parent or time dependency, attempt an out-of-inventory transition, repeat a transition, set after terminal loss or give events an equal key, and the scenario fails without replacing a last-good result. Check malformed input, representative at-limit and above-limit schedules, ledger and summary replay, canonical ordering, and a late failure after an otherwise valid prefix. The native candidate must match the admitted reference and independent oracle exactly on accepted counts, states and event sequence. Reference and native acceptance are separate gates, as are registration and empirical qualification.
