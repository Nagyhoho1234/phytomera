# Single-plant model structure and follow-up work

Version 1.1, 2 December 2026. Proposed implementation plan [D], grounded in the working `34d0314` documentation / `99b1233` runtime checkpoint. This is planning, not a new implementation or test result. Version 1.1 adds explicit parallel ownership and model/reasoning assignments.

## 1. Deliverable and completion boundary

Project 1 is an interactive, reproducible simulation of **one crop plant** under prescribed conditions and management. Tomato is the first complete workflow. Existing potato/maize, named parameter sets and F/B/S alternatives stay available and receive regression checks. Comparing scenarios means independent single plants with matched inputs where appropriate, not a simulated interacting stand.

The user can configure a plant and scenario, inspect assumptions, run/cancel, follow daily organ development, compare results, and export states, geometry, synthetic scans, reports and off-screen video. Outputs distinguish procedural illustrations, estimates and source-supported mechanisms. We do not claim independent biological validation from conservation tests or synthetic examples.

Project 2 remains in this branch for later: coupled greenhouse climate/equipment, detailed soil/substrate transport, fertigation/salinity, operational economics, stands, sensors and control. Preserve its plans, literature and code candidates. No Project 2 implementation is a dependency of the first deliverable.

## 2. Model structure

```mermaid
flowchart TD
  A[Crop and cultivar profile + model profile] --> R[Resolved run and provenance]
  B[Initial plant + forcing schedule + management] --> R
  R --> K[Native daily coordinator]
  K --> D[Development and organ births]
  D --> G[Persistent organ graph]
  G --> S[Light/source and organ demand]
  S --> L[One resource ledger and realized growth]
  L --> M[Management and lifecycle events]
  M --> C[Validate and commit daily plant state]
  C --> K
  C --> V[Geometry, playback and trait curves]
  C --> O[Synthetic observation and exports]
```

Biology belongs to the C++ core. Unity edits scenarios and displays committed results. Rendering, camera movement, timeline scrubbing, scanning and export must not advance biological time or mutate a plant. Observation noise uses a separate random stream from growth.

| Component | State/contract | Present baseline and next work |
|---|---|---|
| Crop/cultivar profile | Propagule, architecture, process-specific clocks, organ rules, source records and applicability | Existing templates and nine parameter sets; retain provenance-bearing overrides and add explicit model applicability checks. |
| Scenario | Initial state/time origin, forcing, management, endpoint, model profile, seed and output requests | Native run specification and weather input exist; formalize a versioned scenario contract and interactive editor. |
| Development | Emergence, leaf/node/truss initiation, organ thermal age, flowering, ripening, senescence | Existing crop clocks and cohorts; extract explicit responsibilities while preserving current behavior. |
| Organ graph | Stable IDs, botanical parent/axis/rank, attachment, birth, state and dimensions | Existing parent/birth graph; extend with explicit axis/cohort/attachment and event semantics where required. |
| Source/demand/allocation | Resource production, maintenance, potential demand, allocation and realized growth | Reduced S exists; keep its gDM convention. Richer thermal demand and photosynthesis are later, versioned alternatives. |
| Geometry | Deterministic shapes and poses derived from organ state; interpolation/LOD | Existing mesh generation; improve organ fidelity and keep geometric measurements separate from sampled observations. |
| Management/lifecycle | Scheduled events, affected organ IDs, exported/removed mass and stop reason | Existing harvest/topping/lifecycle behavior; general event scheduler and UI remain work. |
| Results/observation | Immutable daily states, traits, events, provenance, scans and manifests | Existing bundles/exports/TLS/reporting; extend for comparison and new contract versions. |

### Plant state and organ hierarchy

The plant owns a rooted botanical graph, cumulative resource accounts, current clocks and an event ledger. Separate botanical attachment from incidental spatial proximity. A root axis may branch spatially across another without becoming its child. Organ IDs remain stable across snapshots, meshes, scans and reports; removed organs remain identifiable in history and IDs are never reused.

For tomato, represent propagule/cotyledons, main and sympodial axes, nodes/internodes, petioles and compound leaves, axillary branches/buds, inflorescences, flowers and fruit cohorts, plus root axes/segments. Do not equate an inflorescence with one fruit. Explicit leaflet detail is a rendering/geometry refinement unless a selected process model requires leaflet state. Physical trellis/support is a prescribed constraint, not greenhouse physics.

Crop-specific rules retain maize leaf/ear/tassel placement and potato stolon-tip tubers. Common contracts do not force all species into tomato phenology. At each organ, keep only state needed by the selected model: ID/parent/axis/rank/type, birth and developmental age, active/senescent/removed/harvested status, attachment/pose, realized dimensions/area, potential size/demand and realized dry/fresh mass where defined. Extra water/sugar/cell pools appear only for a model that actually integrates them.

Bud/flower/fruit transitions are explicit proposed events. Fruit set/abortion is a configurable mechanism only when implemented and scoped; current source models that assume all flowers set fruit must say so. Senescent leaves may remain attached; removal and physiological inactivity are distinct. Harvest preserves fruit identity and records export rather than erasing its history.

### Clocks and starting conditions

Store chronological time and a declared origin separately from process-specific thermal ages. Leaf appearance, emergence, fruit development and whole-plant phenology can use different source-supported bases and response curves. A thermal-age increment is not automatically one calendar day.

The first polished workflow retains sowing-based initialization and labels its estimated early phase. A planting/transplant/seedling snapshot mode needs explicit plant age, organ state and resource initialization; do not make a sowing model start at transplant by changing the day label. Imported states must not count nursery carbon twice. A source initialized from a seedling does not validate our germination model.

Indeterminate tomato has fruit-cohort maturity and managed termination, not a universal whole-plant maturity/death day. Keep maturity, harvest, cessation, senescence, management stop and safety stop separate. Display configured endpoints and actual events separately. Long runs must be justified by the chosen management scenario rather than a universal lifespan.

### Model alternatives and coupling ownership

Retain public F/B/S selections and current bundles. Internally resolve a versioned model profile describing architecture, development, light/source, demand/allocation, fruit/root behavior and geometry. Initially expose supported curated profiles, not an unrestricted cross-product of modules. Per-organ variants already supported must remain reproducible.

F is a bounded stochastic/fractal architectural alternative with botanical/reproductive anchors; B is the botanical reference; current S is a reduced resource-coupled model. A new demand or photosynthesis mechanism receives a new profile/version and explicit scope. It must not silently redefine existing S or apply dwarf coefficients to the high-wire tomato reference.

One module owns each flux or state update. RUE-based production and leaf photosynthesis are alternative source estimators, never summed. Fixed root allocation and explicit root demand cannot both charge the same root growth. One owner updates fruit mass; additional fruit models replace that responsibility. Stress application and any supply adjustment must have a documented owner to avoid applying the same limitation twice.

Current S accounts in grams of dry matter, not elemental carbon. Keep that contract until an explicit carbohydrate/elemental-carbon conversion model is justified. Never relabel gDM as gC or apply a second growth-respiration charge to a conversion that already includes it. Detailed fruit water and sugar mass need separate ledgers and declared external water boundaries.

## 3. Daily stepping contract

First extract and document the existing algorithm without changing its order or numerical results. Then introduce a separately versioned enhanced coordinator with the following proposed order [D]:

1. Resolve the day's forcing and ordered events; reject missing/nonfinite/incompatible inputs. Apply start-of-day events once, to existing valid organs.
2. Read the opening plant state for source-area/light calculations. Advance process clocks and propose organ births, potential growth and developmental transitions; a new leaf is not retroactively a full-day photosynthetic source.
3. Compute one source estimate and organ demands. In S, pay explicitly defined maintenance and allocate available resource through the selected ledger. F/B remain declared procedural potential-growth alternatives.
4. Update realized mass, area and dimensions through the selected allometry. Handle senescence transfers once, with conservation and nonnegative-pool checks. Carbon-independent structural anchors remain an explicit limitation until replaced.
5. Apply end-of-day events, including eligible harvest, and book removed/exported pools. Specify same-day event priority and reject contradictory or duplicate actions. A topping event stops the relevant axis, not fruit ripening.
6. Resolve actual lifecycle/stop events, compute traits, validate graph/units/resource closure, and commit one immutable daily state. On failure roll back the entire step, including clocks, RNG counters, event cursors and balances.

Results are stored at daily commits. Optional internal substeps belong only to models that need them and do not change output timestamp meaning. Numerical tolerances are declared per ledger and scale; timestep convergence is tested when substeps appear.

For the reduced S dry-matter model, independently check:

`initial mobilizable reserve + cumulative assimilated DM = standing DM + reserve DM + harvested DM + removed DM + respired DM`.

Internal transfers never appear as new external production. If litter or other pools are introduced, add them explicitly to this identity. State whether attached senescent mass is still in standing DM. Resource-limited geometry must agree with the committed area/mass convention, within documented discretization error.

## 4. Scenario and comparison structure

The resolved scenario contains a schema version; stable ID/label; crop/cultivar and resolved parameter hash; model profile/version; initial state and time origin; forcing; ordered management; endpoint and safety limit; biological seed; and source/assumption records. Scanner, observation seed, camera and report settings are separate output configuration. Store resolved inputs in bundles so runs do not depend on mutable external files.

Use the existing weather/run-spec path rather than inventing a second forcing engine. Initially support temperature, declared global radiation or PAR, and imposed water/N stress with explicit units. PAR takes precedence where both are supplied, with this visible in resolved inputs. Unsupported CO2/VPD/photoperiod effects must not appear as effective controls until a selected model consumes them. Daily means must not masquerade as day/night forcing.

Validate ranges, units, full-day coverage, cultivar/model compatibility and event targets before starting. Schedules do not extrapolate or repeat silently. Scenario differences are shown before running. A comparison shares a chosen chronological or biological alignment, marks unavailable days, and never stretches a shorter crop season to match another.

Initial comparison set [D]: baseline, cooler/warmer temperature contrast, lower PAR, imposed resource limitation, and a management contrast. Numerical levels/onsets must be attached to a sourced case or explicitly marked exploratory before fixture creation. Temperature-sensitive predictions apply only to processes actually coupled to temperature; shading yield claims need a resource-coupled model. Lack of a B/F yield response is a model limitation, not a validated absence of biological response.

Shared playback, side-by-side plants, trait curves and a parameter/event difference table form the first comparison UI. Use paired biological seeds for stochastic contrasts and separate observation seeds. Label axes and fresh/dry mass consistently; display exact known organ traits separately from scan-estimated visible traits.

## 5. Ordered implementation packages

These are new SP packages. The old WP numbering and acceptance records remain historical. Implement only currently authorized packages; this planning document does not start background jobs.

| Package | Concrete output and primary paths | Dependencies / completion check |
|---|---|---|
| SP-01: contracts and baseline | Scenario/model-profile contract, event ordering, applicability matrix and resolved-input fixtures. `data/schema`, `core/src/sim/config.cpp`, Python validation, `docs`. | First. Current runtime lacks the planned standalone run-spec schema: add one without narrowing valid legacy runs. Existing valid run specs and v2 bundles still load; rejected inputs fail with actionable paths. Freeze representative F/B/S hashes. |
| SP-02: plant-state separation | Extract development, graph/event and resource responsibilities from `core/src/sim/simulation.cpp`; retain coordinator/API. Extend internal state only where needed. `core/include/cropsim/sim`, `core/src/sim`, native tests. | SP-01. Behavior-preserving extraction first; same reference hashes and resumed-versus-continuous results. Schema/bundle migrations precede new required fields. |
| SP-03: prescribed scenario execution | Versioned schedules and deterministic plant-event scheduler; mass-aware pruning/topping/harvest with applicability checks. Native/config/schema and CLI. | SP-01, then SP-02 for state-changing events. Unsupported actions rejected; each event applied exactly once, including resume. Missing forcing and failed steps preserve state. |
| SP-04: scenario editor | Presets, schedule/event controls, endpoint explanations, evidence/assumption labels, save/load and validation. `unity/.../Runtime/SimulationController.cs`, extracted engine-free scenario models/UI, `Core/RunData.cs`. | SP-01 allows editor work; execution integration requires SP-03. Editable inputs round-trip to the same resolved native scenario; changing controls never edits a completed run. |
| SP-05: organ and lifecycle presentation | Clear tomato organs/cohorts, compound leaf geometry, senescence/harvest visualization, organ inspector and measured geometry checks. `core/src/sim/geometry.cpp`, crop geometry data, Unity rendering. | SP-02. Stable IDs across days/meshes/exports; no hidden allometry changes to current profiles. Source-versus-design morphology is labelled. |
| SP-06: paired comparison and exports | Two independent runs, synchronized playback, aligned curves/differences, paired manifests and reports. Unity runtime/core/reporting and Python result tools. | SP-04; SP-05 can proceed separately. Distinct endpoints handled, cancel/load/export work per run, seeds and input differences visible. |
| SP-07: bounded scientific improvements | First source-specific thermal organ demand/allometry; then geometry-resolved light and a compatible leaf source model as separate profiles. Native modules/data and source-reproduction fixtures. | SP-02 and scientific gates below. Keep current S comparator; reference reproduction, ledger closure, stability and demand/source ablation pass before UI promotion. |
| SP-08: integrated acceptance | Reproducible tomato scenario pack, lifecycle/management cases, comparison/scanner/report/video validation, performance record, user guide and release limitations. Tests/scripts/docs. | SP-03 through SP-06. SP-07 is admitted profile by profile; unresolved optional mechanisms do not block the baseline release. |

Recommended execution: **SP-01 first; SP-02 plus the SP-04 editor shell next; then SP-03/SP-05; SP-06 and SP-08 integration.** Resolve SP-07 evidence in parallel with independent UI work if agents are later assigned. Never assign overlapping native simulation files to concurrent implementers; one owner integrates coordinator/state changes. Use separate worktrees and one Unity project process at a time.

## 6. Scientific gates and experiment design

Use the [addendum-2 reconciliation](ADDENDUM_2_RECONCILIATION.md) and original [formula audit](../../literature/addendum-2/planning_2026-12-02/FORMULA_AUDIT.md). A2-008 growth/respiration formulas, pool units and thermal increments must be reconciled before a faithful port. Keep a named Twiggy Red dwarf reproduction profile separate from RX958/high-wire transfer. A2-012 supplementary fruit tables/protocols and A2-014 supporting method remain missing. A2-026 per-root versus system mass needs resolution. Their affected implementations remain gated; SP-01 through SP-06 can proceed.

For each new mechanism: specify source/version/pages, inputs, state variables, dimensions, clock, equations, resource ownership, known assumptions, reference cases and acceptance criteria before implementation. Missing evidence is a recorded hold, not an invented coefficient. Archived packages stay inert until a targeted reuse decision verifies licence, dependencies and publication-version correspondence.

After reference reproduction, use a small 2-by-2 demand/source comparison under reference, shading and a documented load contrast: old/new demand crossed with old/new source, 12 deterministic cases for one fixed compatible profile and parameter vector [D]. Do not combine incompatible cultivar coefficients to fill cells. Add stochastic ensembles only after pilot runtime/variance informs their size. More detailed models earn adoption through identifiable improvements and evaluation, not complexity alone.

## 7. Verification and release gates

Each package runs the relevant native/Python/C# tests; broaden to compiler/sanitizer and Mono/IL2CPP matrices at integrated checkpoints. No full rebuild is needed merely for this planning change. Preserve unattended CLI/log diagnostics and process-scoped suppression of error windows.

- **State and events:** stable IDs/valid parents, no time reversal or duplicate birth/event, no harvested organ returning, deterministic same-day ordering, resume equivalence and atomic failure rollback.
- **Physics/accounting:** finite nonnegative pools, independent daily/cumulative closure, one flux owner, valid dimensions, no double stress/respiration, geometry/trait agreement, and timestep convergence where applicable.
- **Biology and evidence:** named cultivar/propagule compatibility, separate clocks/endpoints, cohort ripening/harvest, topping without immediate plant death, source-domain checks and published-process reference reproduction. Calibrate only with identifiable published data and reserve independent cases where available.
- **Application:** scenario save/load, preflight errors, run/cancel, unchanged committed playback, comparison of unequal lifecycles, matching UI/report/native units and source labels.
- **Observation/export:** plant returns actually present in a developed-canopy scan, consistent organ/class IDs, exact versus visible traits separated, bundle portability, DOCX/export readback and off-screen-only video.
- **Performance:** measure typical single-plant run time, state memory, comparison memory, rendering and scan/export time on this workstation. Establish budgets from representative runs before accepting thresholds; renderer-only point capacity is not end-to-end capacity.

Project 1 baseline is complete when these workflow gates pass for the supported tomato presets, retained crops/variants pass their regression set, remaining assumptions are visible, and the guide reproduces the application/exports from saved scenarios. Published-data calibration and each optional research model carry separate maturity claims. No numerical target yield, runtime or universal season length is invented by this plan.

## 8. Preserved second-project backlog

Retain all original research plans, commercial/software comparisons, scenario combinations, maps, archives and handoff files. Project 2 later decides its environmental state, spatial scale, calibration data and coupling frequency before selecting integration contracts. The plant's explicit inputs, state/flux units, event history and versioned exports provide continuity without building unused interfaces now.

The immediate next implementation task is **SP-01: scenario/model-profile contracts and baseline fixtures**. It produces reviewable contracts and tests before changes to the biological algorithm.

## 9. Parallel development and model assignments

The following assignments and reasoning levels are project engineering choices [D], not measured guarantees of model performance. Use **GPT-6.2 Sol high for most implementation**, **GPT-6.2 Astra high for coordination and cross-module review**, and **Astra xhigh for the hardest scientific/coupling decisions**. OpenAI's [current model guide](https://developers.openai.com/api/docs/guides/latest-model) positions Astra for the most demanding work and Sol for complex work at lower cost; the package-specific levels below are our workload assessment. The available agent tool exposes both named models and these reasoning levels. Recheck availability when execution starts; do not silently substitute models or claim an assignment was applied to an already-running session.

Use at most **four concurrent agents total: one coordinator plus three workers**, matching this session's available capacity. Workers are reassigned between waves, not permanently added for every package. The coordinator is the sole merge/integration owner. A dedicated reviewer takes a worker slot when needed; do not hide a fifth agent behind a review task. This schedule plans later delegation and starts no agents now.

### Assignments by work package

| Work | Implementer / reasoning | Independent review / reasoning | Reason for the allocation |
|---|---|---|---|
| Coordinator, contracts and merge decisions | Astra **high** preferred | Worker reviews targeted changes before integration | Cross-layer compatibility, lifecycle semantics and sequencing. Escalate a bounded ambiguous decision to xhigh, not every routine integration step. |
| SP-01 scenario/profile contracts and baseline fixtures | Sol **high** | Astra **high** | Nontrivial schema, provenance and compatibility work, with explicit frozen examples. |
| SP-02 behavior-preserving state/process extraction | Sol **high** | Astra **high**; **xhigh** only for unresolved rollback/serialization design | Requires careful equivalence and ownership, not new biological equations. |
| SP-03 forcing and management execution | Sol **high** | Astra **high** | Event ordering, resource export, atomic stepping and resume correctness cross several contracts. |
| SP-04 scenario UI and engine-free editor state | Sol **high** | Astra **high** at native/UI boundary | Bounded implementation once the contract is frozen; focus on round-trip input fidelity and interaction behavior. |
| SP-05 organ geometry and inspector | Sol **high** | Astra **high** for allometry/state consistency | Geometry and stable organ identity need substantive reasoning. Scientific derivations move to the SP-07 lane. |
| SP-06 comparison, reports and paired manifests | Sol **high** | Astra **high** | Multiple run lifecycles, alignment, memory ownership and provenance. |
| SP-07 equation/units audit and coupling design | Astra **xhigh** | Separate Sol **high** reviewer, returning unresolved derivations to Astra | Most demanding reasoning: inconsistent source equations, conversions, clocks, carbon ownership and transfer limits. More reasoning cannot replace missing supplements. |
| SP-07 implementation after its mechanism contract passes | Sol **high**; Astra **xhigh** for a bounded unresolved numerical algorithm | Astra **high**, or **xhigh** for conservation/stability disputes | Separate source interpretation from coding. Begin with a small independently reproduced mechanism. |
| SP-08 independent acceptance fixtures and failure cases | Sol **high** | Astra **high** final integration review | Tests derive from contracts and independently calculated outcomes rather than copying implementation. |
| Routine deterministic commands, inventories and documentation synchronization | Sol **medium**, or the existing owner without a new agent | Coordinator checks logs/diffs | Lower ambiguity; executing a build does not itself need an expensive reasoning session. Investigating failures returns to high. |

Do not routinely use low, max or ultra: medium suffices for mechanical work, high is the implementation default, and xhigh is reserved for explicit difficult questions. If high cannot resolve a reproducible issue after two substantially different approaches, save a compact reproduction and assign a bounded Astra xhigh investigation. A missing input/source is an evidence hold, not a reason to spend indefinitely at higher effort. A worker changing models is a new, explicit handoff with saved findings and commit references.

### Four-slot wave schedule

In every wave the coordinator reviews interfaces, integrates completed commits and maintains the task ledger. Entries below describe the **three worker slots**; a dash means leave capacity idle or use it for targeted review rather than inventing work.

| Wave | Worker A | Worker B | Worker C | Gate to proceed |
|---|---|---|---|---|
| 0: establish contracts | Sol high: SP-01 scenario/profile schema and fixtures | Sol high: independent legacy/bundle and baseline characterization tests | Astra xhigh: SP-07 source audit and bounded mechanism proposals, read-only production access | Coordinator freezes v1 contract; reviewer checks backward compatibility. No biological algorithm changes. |
| 1: split state and build editor | Sol high: SP-02 native extraction | Sol high: SP-04 editor models/UI shell against frozen fixtures | Sol high: independent graph, rollback and resume tests in owned new test files | Native extraction preserves baseline hashes; editor serialization matches contract. Complete tests can land after the native commit. |
| 2: complete scenario execution | Sol high: SP-03 event/forcing implementation | Sol high: SP-04 integration, preset and event controls | Sol high: SP-05 native geometry work, consuming frozen graph contracts | Contract/ABI changes go through coordinator; events pass mass/resume checks. Coordinate native build-file edits centrally. |
| 3: comparison and fidelity | Sol high: SP-06 comparison/report implementation | Sol high: SP-05 Unity presentation in separate files | Sol high: SP-08 scenario/observation acceptance fixtures, or targeted Astra high review | No concurrent editing of shared UI/controller files; current scenario runtime is stable. |
| 4: optional bounded biology | Sol high: one SP-07 mechanism implementation after its audit passes | Sol high: independent source reproduction and demand/source experiments | Astra high: mechanism review; xhigh only for unresolved numerical/coupling questions | Each new profile passes isolated reference, closure and compatibility checks. A held optional model stays held without delaying baseline release. |
| 5: release integration | Sol high: run targeted/full integrated verification and diagnose failures | Sol high: guide, reports and reproducible scenario pack | Astra high: independent release review | Coordinator verifies merged commit, evidence and known limitations; all accepted fixes receive relevant reruns. |

Wave 4 is optional before the first baseline release; it can follow Wave 5 if its evidence gates are not ready. An idle slot may review a finished package, but cannot begin a dependency-bound change against an unfrozen interface. Only the coordinator runs the final integrated build/player matrix, or delegates that ownership explicitly; workers avoid competing Unity, GPU or output-directory jobs.

### Ownership, handoff and merge protocol

- Start from a recorded clean commit and give each worker a separate Git worktree/branch. A task brief names exact owned files, read-only dependencies, frozen contract version, model/effort, acceptance checks and excluded scope. Preserve all earlier worktrees and research files.
- Native worker A owns `simulation.cpp`, `simulation.hpp`, state serialization and the daily coordinator during SP-02/03. Geometry worker C owns `geometry.cpp` and separate geometry tests; it requests header/state changes from A. The coordinator owns shared CMake registration, public ABI changes and generated binding regeneration unless explicitly delegated.
- Split Unity work into separate scenario, comparison and organ-view files. One named owner edits `SimulationController.cs`, `RunData.cs` and each shared report/native bridge file in a wave. Other agents submit a requested interface change rather than editing those files. Independent test writers own new fixture/test files, not production implementation.
- Each handoff contains commit hashes, changed files, resolved/remaining issues, source pages, assumptions, actual test commands/results and reproduction inputs. Store findings before stopping or replacing an agent. Never accept "tests passed" without the tested commit and logs.
- Review and merge small behavior-preserving changes before new physiology. Rebase dependent work onto the merged contract; the coordinator resolves conflicts and reruns the affected checks. Maintain a ledger of planned/running/review/merged/held tasks, ownership and current commits.
- For future model-specific delegation, pass the explicit `gpt-6.2-sol` or `gpt-6.2-astra` model and reasoning level in the agent launch. In this environment an override requires a fresh agent with `fork_turns="none"`; include the task brief and file references rather than relying on inherited chat. Do not revive the stopped addendum-2 agent automatically.
