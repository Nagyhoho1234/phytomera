# Research labs in Unity — next parallel assignments

Planning checkpoint: 3 December 2026, clean main `1badaae`. This plan authorizes the next assignments when their launch prompts are supplied. It does not record an implementation launch or acceptance. Both main coordinators remain orchestration-only and use only Sol subagents, with up to **11 active subagents per coordinator**, excluding the coordinator and including all descendants/reviewers, subject to actual runtime capacity. Start at medium; use high independent scientific/numerical review for consequential decisions.

[Agent A launch prompt](prompts/UNITY_FRUIT_LAB_START.md) · [Agent B launch prompt](prompts/UNITY_ARCHITECTURE_LAB_START.md) · [Roadmap](roadmap.html)

## Starting evidence and purpose

W4-81–84 are accepted for bounded numerical verification of an authored single-fruit model. W4-85–88 are accepted for prescribed finite inventory/event replay. Their final joint native source is `9fb08061`; main `1badaae` retains that tested implementation and subsequent reviews/publication. MSVC and Clang passed 209/209 each; targeted ASan passed 22/22. All 18 nominal fruit outputs match across three builds. These results remain completed evidence, rather than work to restart.

The accepted Research player is source `061f513`, using private whole-plant producer `93eee1d`; rollback `a18507a` remains available. The next release adds two explicit Research labs alongside that workflow. It does not promote BIO, change F/B/S, infer cultivar phenology, or couple fruit chemistry to plant inventory.

[Fruit handoff](handoffs/W4_DERIVED_FRUIT.md) · [Architecture handoff](handoffs/W4_DEVELOPMENT_TOPOLOGY.md) · [Accepted player](handoffs/W4_UNITY_PROMOTION_RELEASE_HANDOFF.md)

## Ownership and parallel sequence

**Agent A — single-fruit numerical lab and joint release.** Own the new lab host/launch/receipt contract, single-fruit input/results UI, shared Research entry and wiring, private lab-runtime packaging, shared registrations, main/roadmap/status integration and final exact Windows release. Inbox: `E:/cropsim_coordination/unity-fruit-lab-status.md`.

**Agent B — prescribed-architecture inventory lab.** Own isolated architecture input/result adapters, finite graph and dated-event editor, schematic inventory playback/inspection, module tests and track documentation. Supply independently reviewed commits and exact shared-registration requests to A. Inbox: `E:/cropsim_coordination/unity-architecture-lab-status.md`. B does not write shared main, roadmap, controller, launcher or package files.

A freezes the minimal host interface with B early. B can develop its independent Core adapters, fixture tests, editor model and view contract while A establishes the host. A integrates the branch-only B deliverable, then provides a combined candidate player for B's actual module acceptance. A's final joint release follows that acceptance; B's acceptance must not depend on the final release, avoiding a dependency cycle. Workers use isolated worktrees and exact non-overlapping paths.

W4-89 verifies transport and custody using CLI fixtures and test doubles. Its interface freeze does not wait for B's finished adapter or playback. Reviewed B source and tests enter the combined candidate before W4-96 actual-player acceptance, which then feeds W4-92.

| New task | Deliverable | Acceptance boundary |
| --- | --- | --- |
| W4-89 — A | Reviewed lab host, execution/receipt contract and private runtime identity | Both native protocols can be staged, launched and validated without altering existing whole-plant execution. |
| W4-90 — A | Single-fruit input editor, canonical requests, save/reopen and native run | Exact executed snapshot, units and provenance; native validation; cancellation/failure preserves current results and drafts. |
| W4-91 — A | Fruit trajectories, budgets, event inspection and exports | Display/export matches native stocks, cumulative transfers, one-sided rates, shortfalls and chronological event order. |
| W4-92 — A | Joint Windows Research release with both labs | Independently verified exact IL2CPP player/package, old-workflow compatibility, actual ordinary startup and module journeys, hashes, guide and rollback. |
| W4-93 — B | Architecture UI/input/result/observation contract | Explicit finite IDs/events, complete versus partial history and known/unknown totals; schematic geometry declared. |
| W4-94 — B | Graph/opening-history/event editor and saved scenarios | Native-compatible graph/events/provenance, stable IDs, save/reopen and deterministic original-scenario replay. |
| W4-95 — B | Inventory schematic, timeline, counts and exports | Capacity, appeared positions, lifetime set, standing and exits remain distinct; no invented mass, geometry or development. |
| W4-96 — B | Independent module and combined-candidate acceptance | Exact native fixture/readback and failure preservation plus actual packaged UI evidence; final release remains A-owned W4-92. |

All eight IDs are new planned work. Earlier 88 task records retain their accepted/held/planned dispositions. New stages advance only with their own reviewed evidence.

## Shared technical contract to freeze first

Keep the accepted whole-plant runtime `93eee1d` and its result readers intact. Package the lab-capable verified CLI and any required adjacent dependencies in a distinct private directory, outside Unity's baseline plugin search path. Pin executable/dependency/source identities; do not silently substitute the new producer into old checkpoints or mutate their receipts. Prefer the already accepted artifact when its package dependency closure is demonstrable; any required rebuild gets its own exact acceptance.

The two lab protocols differ. Fruit uses `derived-fruit --input INPUT --output OUTPUT`; architecture uses `prescribed-architecture INPUT --out OUTPUT`. Read each native contract for exit codes, publication policy and domain limits. Neither result embeds its complete request and verified producer identity. Retain exact scenario bytes and SHA-256 and bind them to output and producer in a lab receipt; architecture also needs that paired scenario for its graph. Do not assume the old embedded-scenario reader can validate either new result.

The host contract covers dispatch/discriminators, immutable scenario snapshot and provenance sidecar, absolute pinned runtime paths, unique physical staging paths, command arguments, drained bounded diagnostics, process ownership/cancellation/shutdown, complete result validation, result/scenario pairing, receipt schema, atomic publication and UI module registration. Imported artifacts lacking a verified run receipt must be labelled with their actual evidence status. Neither file names nor a separately supplied scenario establish verified producer provenance.

Use the existing working Windows IL2CPP launcher mechanism after a compatibility review; do not revive the unsupported `Process.Start` path. Share process plumbing only where safe; leave family-specific command construction, native success/terminal semantics and readers distinct. One application-owned lab invocation at a time; stale async completion cannot replace newer state.

## Required user workflows

In the **single-fruit numerical lab**, open an authored canonical request or local JSON, inspect/edit opening amounts, rates, piecewise forcing and output times, save a new immutable request and run it. Show elapsed minutes, per-fruit units and declared authored provenance. Display modeled constituent dry mass and dry-plus-free-water mass with their material meaning; they are not whole-fruit laboratory assays. Distinguish horizon completion, legitimate water-contact termination and numerical/validation/publication failure. Preserve separate event rows when different mathematical times round to the same reported minute, and retain left/right rates and null sides. Inspect carbon, chemical-water and total-mass budgets including external gases and signed xylem exchange. No new solver, hidden biological equation or photorealistic fruit-size inference is required.

In the **prescribed-architecture lab**, open or author a finite graph, opening history, provenance and dated events. Preview capacity, appeared positions, set, green/ripe standing and disjoint exits. Show partial-history lifetime totals and pre-start losses as unknown where the native contract does. Play opening/daily snapshots and inspect ordered transitions and stable IDs. Use a schematic graph/truss/position layout, explicitly a display convention rather than inferred organ lengths or predicted morphology. Replay from the original scenario; do not invent saved-result continuation or an unsupported CLI day override.

Both labs keep drafts and previous committed results on failure/cancel, preserve exact input/output/receipt identities, and export machine-readable values with units, provenance and row/event ordering. Separate lab results from existing whole-plant Run A/B until a reviewed integration explicitly defines any shared presentation.

## Verification, resources and delivery

Meaningful checks cover canonical and edited cases, strict parsing including late/duplicate/malformed fields, exact native value/readback, units and provenance, unknown history, rejected input, wrong runtime/hash, stale completion, output aliases, cancellation/Back/window-close, failed publication and prior-output preservation. Native remains authoritative for full model admissibility. A resource limit is a measured application workload bound, not a biological lifespan; fruit minutes and architecture horizons do not inherit the old whole-plant DAT 0–80 rule.

Reproduce the 18 fruit and seven architecture fixtures as bounded app/adaptor checks using retained evidence; do not repeat already accepted full compiler/numerical campaigns without a source change, failure or new concern that justifies them. Verify managed, Unity and actual packaged-player behavior. Preserve all 1,572 historical hashes, the 212-row continuation corpus and 93 baseline DLL exports where affected. Final candidate source, runtime pair, package, manifest, ZIP and relocated player must refer to the same accepted bytes. Verify all staged/ZIP members and actual ordinary startup; a successful build or Editor-only test is insufficient. Capture visual evidence through off-screen rendering, never screen capture.

A owns the sole Unity Editor/GPU/build slot. Initially each team has at most one heavyweight native process, max four compilation threads, at most two combined with separate private outputs. Schedule B player checks through A's slot. Do not change machine settings, mount RAM drives, replace installed binaries, delete worktrees or launch another depth campaign. Each inbox records owners, current hashes, gate decisions, slot reservations and next actions.

Final handoffs are `docs/handoffs/W4_UNITY_FRUIT_LAB.md` and `docs/handoffs/W4_UNITY_ARCHITECTURE_LAB.md`, with reproduction commands, exact commits/artifacts, tests, scientific limits and integration disposition. A updates the master plan/ledger and regenerates the roadmap using `scripts/update_roadmap.py`, retaining completed sections collapsed and the current red held/green other status-border rules. Do not hand-edit generated HTML or silently revise old task dispositions.

Original 13 scientific holds and four conditional tasks remain governed by their own evidence. All 23 empirical cohorts remain exposed, with zero new blind cohorts. Numerical verification and prescribed replay do not establish empirical prediction, original full-fruit reconstruction or BIO promotion.
