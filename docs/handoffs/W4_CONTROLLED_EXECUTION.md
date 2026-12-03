# Actual W4 depth-1 experiment delivery

This is the historical depth-1 delivery. The subsequently authorized finer matrix
is recorded in [W4_CONTROLLED_DEPTH4_EXECUTION.md](W4_CONTROLLED_DEPTH4_EXECUTION.md).
It ran depth 4 only, with all depth-5 conclusions still pending.

All twelve canonical depth-1 cases completed DAT 80 on the accepted native binaries.
All **235 actual receipts passed**, with zero failed or resource-limited receipts.
Separate evidence/replay and results/accounting audits passed. Depth-4/5 resolution
conclusions remain pending; this is coarse exploration and regression evidence.
The host retains integration and W4-47 acceptance. Main and shared roadmap were not edited.

Branch `research/w4-controlled-tooling` continues delivery `d9a3142` in
`E:/cropsim_wt/w4-controlled-tooling`. Runner execution commit
`77bc66447c80d37f330fa88285a0a71c0997aa47` adds measured storage and a resumable pilot.
Report commit `c1cc9f4f708e013bfa0bd5ac153a0bf724029084` displays measured depth-1
endpoints/effects inside HTML. The executed runner SHA-256 is
`ffa0574e9c0760141374ab9d255d00808a45cb0a83abe832dad45686b2922ce0` and its exact
source is retained in the experiment. No native source, coefficient, forcing,
initialization, plant density or prospective scientific tolerance was changed.
The final delivery tip is identified by `git log -1 research/w4-controlled-tooling`.

## Accepted executable identity

Both receipts use tested build **`93eee1d7aa49cd5258d836703181a02275f51895`**.
This is the tested build, not a later main merge. Hashes were verified before
execution and by the runner and independent auditors.

| Toolchain | Exact executable | SHA-256 |
|---|---|---|
| `msvc 19.51.36263.0` | `E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin/cropsim.exe` | `7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508` |
| `clang-cl 23.1.7` | `E:/cropsim_wt/sp-w4-controlled-tests/out/build/clang/bin/Release/cropsim.exe` | `de28e00cc114cfc196b2e7700c226f900e2dfcd5344747861552369895012d88` |

The alongside MSVC DLL `cropsim_native.dll` also matched handoff SHA-256
`17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb`.
The host runtime handoff and execution instructions were preserved with the artifacts.
Neither installation was rebuilt or replaced. Native execution was serial.

## Retained artifacts

Evidence root: `E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/`.
Large artifacts remain outside Git.

- [Actual standalone report](file:///E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/report/index.html)
- [Complete report JSON](file:///E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/report/report.json)
- [DAT-80 CSV](file:///E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/report/endpoints.csv)
- [Daily CSV](file:///E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/report/days.csv)
- [Signed contrast CSV](file:///E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/report/contrasts.csv)
- [Execution manifest](file:///E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/experiment/manifest.json)
- [Independent result audit](file:///E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/independent-audit.json)
- [Independent custody audit](file:///E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/evidence-audit.txt)

The completed manifest SHA-256 is
`b9a0dec92590cfbd8e404915a3702c743863c26f4dbf7a64d31bd2709c7249ab`.
`completed-manifest.json` preserves that exact manifest. A stopped pilot snapshot
is retained as `pilot-manifest.json`, SHA-256
`bedcbb9a10821afe440f9191d2f656c4991b6c44b7729bad22de38bec896bf98`.
Every pilot receipt path and digest was unchanged after resume; no pilot job was
repeated. `run-experiment.ps1` records exact plan, pilot and resume commands.

## Actual coverage and independent verdicts

The complete REF-D1S1 pilot ran 21 jobs, passed both independent audits and lossless
restore, then the same immutable manifest resumed its remaining 214 jobs. The
12-case runner plan and the initial storage gate fit the monitored 10 GiB budget.

| Actual completed receipt kind | Count | Verdict |
|---|---:|---|
| REF DAT-27 preflights | 4 | Eligible fruit 34, correct lineage, green/attached and positive stock |
| Direct DAT-80 cases | 12 | Complete valid native outputs |
| Same-build repeats | 12 | Exact original complete bundle bytes |
| Checkpoints | 60 | Exact direct prefixes |
| No-op resumes | 72 | Exact original complete bytes |
| Continuations | 60 | Exact prefixes/full continuations, including all 12 DAT-27 to DAT-80 splits |
| D1S1 plant-v1 comparisons | 3 | Exact shared biology/diagnostics projection |
| clang-cl comparisons | 12 | All compared numerical/discrete records and 972 biological hashes matched exactly |

All four matched REF/LOD prefixes agreed through DAT 27. Each LOD run exported
fruit 34 once at opening DAT 28 and retained its tombstone and issued slot. Exported
fruit structural DM for D0S0/D0S1/D1S0/D1S1 was respectively 1.8452973892626012,
1.544910443214814, 16.519475708901282 and 14.349531557212245 mg per plant. All four
reserve exports were zero. There was no substituted organ or intervention date.

Independent result readback checked **972 daily rows, 2,444 ordered events,
564 endpoints and 1,081 signed contrasts** (47 estimands × 23 contrasts). It derives
source, maintenance, allocation, daily/prefix balances and treatment exports from
actual inputs and native rows, without importing the production runner/report.
Both equivalent simple-effect identities reproduce every interaction. HTML, CSV
and JSON agree. See [results audit](W4_CONTROLLED_EXECUTION_RESULTS_AUDIT.md) and
[custody audit](W4_CONTROLLED_EXECUTION_EVIDENCE_AUDIT.md) for methods and commands.

## DAT-80 coarse results

Values below are **attached plus removed fruit structural DM, mg per plant**.
Removed fruit is counted once. This is separate from ripe yield and fresh mass.
The linked report includes all other stocks, fluxes, counts, units and effects.

| Treatment | D0S0 | D0S1 | D1S0 | D1S1 |
|---|---:|---:|---:|---:|
| REF | 7,891.773262 | 9,574.679626 | 9,030.552913 | 8,815.089627 |
| SHA | 922.062139 | 830.990249 | 1,137.842147 | 942.720629 |
| LOD | 7,900.452438 | 9,889.302415 | 9,160.731562 | 9,249.973573 |

D0 is absolute target headroom, D1 daily increment; S0 is the fixed linear Beer
source, S1 the geometry-resolved leaf response. For REF fruit stock, the signed
S1-minus-S0 effect is +1,682.906364 mg at D0 and -215.463286 mg at D1; the
interaction is -1,898.369650 mg. These are outputs of the declared coarse model.
The source contrast combines interception, nonlinear response and reserve feedback;
it does not isolate a single physiological mechanism.

REF/SHA have 64 attached fruits and 17 attached ripe fruits at DAT 80; LOD has 63
and 16. All closing reserves are zero. Missing finer trajectories prevent any claim
that these mass differences or their directions are spatially resolved.

## Measured storage and execution time

| Measurement | Actual value |
|---|---:|
| Unique lossless gzip archives | 135 |
| Stored archive bytes | 55,794,119 |
| Expanded unique archive bytes | 717,480,981 |
| Retained evidence bytes, excluding mutable manifest and run lock | 72,822,798 |
| Sampled peak current-attempt scratch bytes | 27,293,888 |
| Sampled peak experiment total bytes | 97,775,285 |
| Telemetry samples | 1,463 |
| Pilot runner elapsed | 13.3927453 s |
| Resumed runner elapsed | 144.6448474 s |
| Combined runner elapsed | 158.0375927 s |
| Summed native child elapsed | 51.5973499 s |
| Configured experiment budget | 10,737,418,240 bytes (10 GiB) |

These are measured, unlike the earlier approximately 0.3 GiB planning estimate.
Final evidence is about 69.45 MiB; sampled experiment peak is about 93.25 MiB.
Reports, input-generation directories, logs and an independently restored full
pilot bundle are sibling artifacts outside the experiment-root budget. Sampled
native peaks can miss brief write bursts between polls; boundary observations also
capture completed native output and compression/restore overlap. No budget stop
or overshoot was observed. Existing evidence was preserved.

## Proposed next matched fine batch — not executed

Validate the REF source effect under daily-increment demand using exactly:

- `CTRLPLANT-REF-D1S0`, depths 4 and 5.
- `CTRLPLANT-REF-D1S1`, depths 4 and 5.

These four cells provide both operands of `REF S at D1 = Y11 - Y10` at both
depths for every estimand. They do not provide D0 effects, the full factorial
interaction, SHA-minus-REF or LOD-minus-REF contrasts. All those missing results
must remain inconclusive. The prospective scientific tolerances stay unchanged.

Only inputs and a dry plan were generated in `proposed-fine-inputs/` and
`proposed-fine-plan/`; no fine native job was launched. The 78-job same-build plan
includes repeats, restarts, REF preflights and D1S1 plant-v1 comparisons. Its current
5% planning fraction gives 1,290,650,000 retained bytes plus 4,000,000,000 scratch
bytes (about 4.93 GiB). Actual depth-1 aggregate compression was 7.7764%, and the
largest observed archive fraction above 1 MiB raw was 8.4041%. A more conservative
planning overlay of 1.25 × that maximum, 10.5051%, gives about **6.25 GiB** total
for this batch. The overlay uses measured storage only; it changes no model value
or scientific tolerance. Historical fine-bundle sizes support the separate raw
scratch allowance. This extrapolation is provisional. Start with one fine cell,
measure archive/scratch use, and continue only if it fits the unchanged 10 GiB
budget and a host-released native slot. Do not silently enlarge the budget.

## Verification, changes and delivery boundary

Post-change integrated tooling checks passed **70 tests and 78 subtests**, zero
skips, and Ruff passed including both independent audit sources. Logs are retained
as `tooling-tests.txt`, `tooling-ruff.txt` and `final-ruff.txt` in the evidence root.
The only execution-enabling code changes were pilot staging/storage telemetry and
the HTML coarse-value display. The launch helper needed a UTF-8 BOM for Windows
PowerShell's Unicode path parsing; its failed prelaunch dry-run log was retained.
There was no failed native job, native rebuild, Unity/GPU job or parameter fitting.

Worker B execution commit: `b8c7189a7841fb59116f0bc58c42a1dcc5e38214`.
Independent evidence worker commit: `227eb8df3fb59f1b850df166e08cc2d2c969b1f9`.
Result audit worker commits: `af5b383`, `73f4571`, `f399515`, `1d14480`, `abda39b`.
All owned changes were cherry-picked into the delivery branch; large results
remain in their retained directories. No unresolved numerical disagreement or
substantive native defect required conditional HIGH escalation.

All **1,645 prospective depth-4/5 decisions remain inconclusive**. There is no
continuum-error, empirical-validation, author-run reproduction or whole-trajectory
stability claim. Host review/integration and broader W4-47 refinement remain open.
