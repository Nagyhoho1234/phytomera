# Independent agent prompt: W4 controlled-comparison tooling

Start with GPT-6.2 Sol, medium reasoning, in `E:\Paradicsom_fejlődés`. This prompt authorizes implementation of the three parallel tasks below. Delegate them to three workers if your session has four available slots including you; otherwise use fewer. Start each worker at medium reasoning. Use high independent review for unresolved scientific or numerical questions. You coordinate, review, and integrate your workers within your own branch.

## Objective and current boundary

Prepare the complete scenario-generation, experiment-execution and reporting tooling for W4-47 while the host finishes native fruit corrections and controlled-runtime acceptance. Produce working code, meaningful tests, usage instructions and a committed handoff. This is original controlled research with a declared initialization and fixed analytic source scale. No parameter fitting or author-run reconstruction is required.

The host owns all native C++, native tests/builds and shared roadmap updates. Your work must not interfere with those files, processes or outputs. No native build, Unity process, GPU job or full experiment execution is authorized by this assignment. You can finish and test the tooling with explicitly synthetic fixtures now. Actual numerical experiments must use a later host-identified verified executable. A staged source interface is not an accepted runtime.

## Read and establish isolated work

Read applicable AGENTS.md files, `E:\Paradicsom_fejlődés\CLAUDE.md`, current `EXECUTION_STATUS.md`, and these software documents:

- `docs/science/W4_CONTROLLED_COMPARISON_CONTRACT.md`
- `docs/handoffs/W4_CONTROLLED_COMPARISON_ADMISSION.md`
- `docs/handoffs/W4_CONTROLLED_COMPARISON_CONTRACT.md`
- `docs/science/W4_FULL_PLANT_CONTRACT.md`
- `docs/handoffs/W4_RELIABILITY_REVIEW.md`
- `docs/handoffs/W4_RELIABILITY_CONTROLS.md`

The contract and HIGH admission are integrated in main at `8649a6065274b73e0c948b1d05f196efa9728b5c`; the observed main checkpoint for this assignment is `4c6d294beb805ccf329306119e2d385015b24b14`. Inspect actual Git state before doing anything. Create a new isolated branch `research/w4-controlled-tooling` and worktree `E:\cropsim_wt\w4-controlled-tooling` from current main. If these names already exist, inspect and preserve them; never reset them. Give each parallel worker its own branch/worktree and exclusive paths. Commit only your owned changes. Do not merge to main.

Read-only staged native interface:

- Worktree `E:\cropsim_wt\sp-w4-controlled-native`, branch `sp/w4-controlled-native`.
- Source candidate `eeb1dbabd994830be60079fb1f7cfce6bb44dd84`; typed seam `a6266dff9af1261ba9d2a87ca135fa402f659e12`; usage/handoff checkpoint `36782ff`.
- `core/include/cropsim/sim/w4_controlled.hpp`
- `core/src/sim/w4_controlled_io.cpp`
- `docs/science/W4_CONTROLLED_USAGE.md`
- `docs/handoffs/W4_CONTROLLED_NATIVE.md`
- `examples/research/w4_controlled_v1.json`

Inspect these through their worktree or git show. Do not merge the unaccepted native candidate into your delivery branch merely to read its format. Record any interface assumptions and request host clarification through your handoff when a source change is needed; do not edit another owner's files.

## Exclusive file ownership and parallel work

Reserve these new files for this assignment. Verify they are unowned/unmodified before creating them. Existing `research/wave4/reliability_controls.py`, its evidence, all old examples and old test files remain read-only.

| Worker | Exclusive owned files | Deliverable |
|---|---|---|
| A: canonical cases | `research/wave4/controlled_cases.py`, `research/wave4/controlled_tests/test_cases.py`, `docs/handoffs/W4_CONTROLLED_CASES_TOOLING.md` | Exact canonical input generator and validation tests. |
| B: execution and evidence | `research/wave4/controlled_runner.py`, `research/wave4/controlled_tests/test_runner.py`, `docs/handoffs/W4_CONTROLLED_RUNNER_TOOLING.md` | Serial, restartable experiment runner with complete evidence receipts and integrity checks. |
| C: analysis and reporting | `research/wave4/controlled_report.py`, `research/wave4/controlled_tests/test_report.py`, `docs/handoffs/W4_CONTROLLED_REPORT_TOOLING.md` | Per-day/endpoint extraction, signed contrasts, refinement classifications and a readable standalone HTML/CSV/JSON report. |
| Coordinator | `research/wave4/CONTROLLED_TOOLING_INTERFACE.md`, `research/wave4/CONTROLLED_TOOLING_README.md`, `docs/handoffs/W4_CONTROLLED_TOOLING.md` | Freeze shared interfaces, integrate worker commits and document verified delivery. |

Do not create a shared package initializer that multiple workers edit. Run the new Python tests directly using an explicit test path; do not modify CMake, global pytest configuration or existing test registration. Additional necessary files must stay under a worker-specific new subtree and be declared in the coordinator's ownership table before edits.

Before parallel implementation, freeze a short shared interface for case descriptors, run receipts and report input. Agree on a versioned receipt schema, full case/depth/build identity, artifact-relative paths, completion/validation states and error representation. Case generation, launching and summarization must be usable separately. The report must tolerate missing operands without manufacturing zeros or success. Workers can proceed with isolated fixture data once this interface is frozen.

## Task A: generate and validate every canonical input

Generate all twelve exact `CTRLPLANT-{REF,SHA,LOD}-D{0,1}S{0,1}` cases at depths 1, 4 and 5 from the pinned original `examples/research/w4_plant_v1.json`. Verify its raw SHA-256 is `4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083` before generation. Follow the admitted contract for all initial values, 80 forcing days, selectors, profile, provenance overrides, SHA beam dose and LOD opening day-28 fruit-34 removal. Changing an optical depth does not create a new scientific case ID.

Write generated inputs into a user-selected new output directory, never over the repository's existing examples. Record raw-file SHA-256, full case identity and design provenance. Keep raw byte identity distinct from the runtime's parsed-object digest. Python JSON serialization is not automatically byte-equivalent to `nlohmann::json::dump()` for floating-point values; do not claim equivalence without independent verification. Preserve JSON numeric types and validate the native digest through an explicit compatible method when the executable becomes available.

Tests must independently check the complete allowed deltas, all 80 days, event placement, ancestry/provenance, rejected invalid IDs/depths/base tampering, deterministic generation and preservation of pre-existing destinations. Do not calculate expected cases by simply calling the same implementation under test.

## Task B: run management and evidence preservation

Implement a CLI taking explicit executable path, canonical input root, new output root and selected cases/depths. Check executable existence/hash and preserve source/build identity. Never discover and silently use the canonical shared install: it predates the new dispatcher. A dry-run/plan mode must work without the new executable.

Plan the four REF preflights through day 27 per depth before corresponding LOD interpretation. Record actual fruit-34 lineage, green/attached state, positive stock and reserve. Require matched REF/LOD biological prefixes through day 27 and exactly-once day-28 export before treating LOD as valid. Queue full direct runs, same-build repeats, split-at-27 continuations for every cell, and additional specified boundary/no-op restarts. Account for D1S1 comparison to matched plant-v1 trajectories and cross-compiler receipts without claiming coverage that has not run.

Preserve complete scenarios/bundles or lossless retrievable archives, hashes, stdout/stderr, exit codes, timings, actual committed horizon, compiler/executable identity, source revision and receipt-validation status. A successful process or valid prefix alone does not establish an 80-day successful experiment. Resume from a manifest only after validating its artifacts and identity; do not silently reuse stale or corrupted outputs. Respect atomic/no-clobber behavior and safe resolved output paths, including Windows junction aliases.

Use serial native execution and bounded-memory processing. Reference full bundles occupied about 0.40 GB at depth 4 and 1.60 GB at depth 5; twelve pairs may exceed 24 GB before repeats. Check disk requirements, preserve artifacts, verify archive retrieval, and avoid loading all runs at once. No destructive cleanup or machine-wide settings. Use project process-scoped crash-dialog suppression and hidden helpers.

Test orchestration with a fake executable clearly labeled as test infrastructure: nonzero exit, timeout/interruption, missing/truncated output, wrong horizon/case/build, tampering, replay mismatch, preflight failure, existing destination and safe resume. These receipts are synthetic and must never appear as scientific results. Do not launch the actual matrix until the host supplies the verified executable and resource slot.

## Task C: independent extraction and reporting

Build independent checks of every-prefix carbohydrate and structural accounting, units, selected versus diagnostic gross, opening/closing stocks and exactly-once exports. Do not reuse native production code as the expected-value oracle. Reuse an existing auditor only after demonstrating its equations and supported format apply; leave it unmodified. Keep checks that require full bundle evidence distinct from arithmetic tests on small summaries.

Extract the full contract's DAT 0-80 tables and DAT-80 endpoints, including tissue-class standing/gain/export quantities, attached and removed fruit by reason, attached-plus-removed fruit counted once, fruit counts, reserve, selected gross, requested/paid/unpaid maintenance, allocation, incident and modeled intercepted energy, alternate leaf source diagnostics and discrete event histories. Use explicit material units. Report attached-plus-removed fruit separately from ripe yield.

For every estimand and depth, calculate all 23 signed contrasts: four simple effects plus one interaction per treatment (15), four SHA-minus-REF and four LOD-minus-REF (8). Verify the interaction through both equivalent differences of simple effects.

Implement the exact prospective depth-4/5 rule `abs(x4-x5) <= max(a, r*abs(x5))` with the metric-specific cell and contrast tolerances from the contract. Also report three-way direction class, raw sign reversal and unresolved within-band effects. Test +1 versus -0.5 mg, +2.1 versus +1.99 mg, zero denominator, exact threshold boundaries, count changes and missing/invalid operands. A completed valid pair can be resolution-sensitive; missing finer evidence is inconclusive; failed accounting/preflight/replay is invalid. No parameter or tolerance adjustment after results.

Generate readable standalone HTML plus machine-readable CSV/JSON in the chosen output root. Include coverage, actual build/input/artifact identities, per-cell validation, every contrast, magnitude/direction decisions, changed discrete event histories and linked evidence receipts. Escape labels and paths in HTML. Clearly label synthetic demonstrations. No invented measured results, empirical validation, author reproduction, continuum-error bound or whole-trajectory stability claim. The generated experiment report is separate from the host's shared roadmap HTML.

## Verification and delivery

Use PowerShell with profiles disabled and `E:\Paradicsom_fejlődés\.venv\Scripts\python.exe`. No global dependency changes; prefer existing standard-library/venv tools. Keep existing artifacts and worktrees. No article retrieval is needed. Production remains native C++ plus Unity; Python here generates, orchestrates and audits experiments.

Have workers cross-review each other's interfaces and negative cases without overlapping edits. Use high review if a disputed numerical or scientific interpretation remains. Run the integrated tooling tests after clean integration, retaining commands, logs and exact revisions. Synthetic test success closes tooling checks only; it does not close W4-46 native acceptance or W4-47 actual experiment completion.

The final coordinator handoff must include branch and commit, changed files, worker commits, test commands/results, runnable generation/dry-run/report commands, agreed interface version, dependencies, known gaps, and exact next commands once a verified binary is supplied. Include a checklist distinguishing implemented tooling, synthetic verification and actual native runs (pending unless independently evidenced). Do not edit `docs/roadmap-status.json`, `docs/roadmap.html`, the shared execution ledger or root status files. Report the result to the host for review and integration; do not merge main or publish.

Begin now: inspect state, create isolated worktrees, freeze the small interface, and launch the three bounded tasks in parallel. Do not stop after returning another plan.
