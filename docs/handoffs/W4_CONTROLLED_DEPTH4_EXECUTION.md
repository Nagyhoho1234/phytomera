# Actual depth-4 controlled experiment

Depth **4**, the intermediate canonical finer level, was executed for all twelve
cases through DAT 80. Depth **5 was not run**. Model parameters, plant density,
initialization, forcing, intervention and scientific tolerances stayed fixed.

The campaign switched from serial execution to concurrent independent cases after
the user's CPU-utilization instruction. Nine case workers ran concurrently under
one monitored 10 GiB campaign budget. Original evidence was preserved. No native
binary was rebuilt or replaced, and main/shared roadmap were not edited.

## Runtime and execution identity

Both accepted binaries report tested revision
`93eee1d7aa49cd5258d836703181a02275f51895`:

| Compiler | Executable | SHA-256 |
|---|---|---|
| `msvc 19.51.36263.0` | `E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin/cropsim.exe` | `7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508` |
| `clang-cl 23.1.7` | `E:/cropsim_wt/sp-w4-controlled-tests/out/build/clang/bin/Release/cropsim.exe` | `de28e00cc114cfc196b2e7700c226f900e2dfcd5344747861552369895012d88` |

The executed runner SHA-256 is
`8d6a0915a02081ecb547b568804e2021d64239dc1a99aeb05ce8ac42d51efede`
(worker commit `ebd7732`, integrated as `e2e362c`). The actual launched parallel
supervisor is preserved as `executed-parallel-supervisor.py` with SHA-256
`1113e417986743a774a8d6d12dbe2f48c9df9323c5457b2154fd43ee81f0d37f`
(worker commit `13bbae7`). The later supervisor change was formatting only.
Each experiment root retains its exact runner source and original process receipts.

## Artifacts and coverage

Campaign root: `E:/cropsim_wt/w4-controlled-tooling/out/w4-depth4-execution-20261203/`.

- [Complete actual report](../../out/w4-depth4-execution-20261203/report/index.html)
- [Report JSON](../../out/w4-depth4-execution-20261203/report/report.json)
- [DAT-80 CSV](../../out/w4-depth4-execution-20261203/report/endpoints.csv)
- [All signed contrasts](../../out/w4-depth4-execution-20261203/report/contrasts.csv)
- [Descriptive depth-1 versus depth-4 changes](../../out/w4-depth4-execution-20261203/report/depth1-vs-depth4.csv)
- [Changed event histories](../../out/w4-depth4-execution-20261203/report/depth1-vs-depth4-events.csv)
- [Aggregate manifest](../../out/w4-depth4-execution-20261203/aggregate-manifest.json)
- [Independent custody audit](../../out/w4-depth4-execution-20261203/evidence-audit.json)
- [Independent numerical/report audit](../../out/w4-depth4-execution-20261203/independent-audit.json)
- [Machine-readable execution summary and artifact hashes](../../out/w4-depth4-execution-20261203/execution-summary.json)

The final aggregate manifest SHA-256 is
`bf618ea9a4f02ff33a414ac09cdf4e65d1a06efe5960b57acd95cd5f8126ac43`.

The stopped REF-D1S1 pilot supplied 21 completed receipts. Eleven isolated case
roots supplied another 218. All **239 physical executions** completed successfully;
the aggregate selects the **235 canonical receipts**. Four extra REF preflights
were executed independently in their paired LOD roots. Their complete original
bytes, inputs and builds matched the selected REF evidence. The extra receipts
remain explicitly recorded; no original manifest, receipt or archive was rewritten.

The aggregate resolves each original receipt's artifact directory through
`receipt_artifact_roots` and records every source manifest hash. The original pilot
manifest remains intentionally incomplete for the other cases: do not resume that
serial plan. The aggregate is the completed campaign entry point.

| Canonical receipt kind | Count |
|---|---:|
| REF DAT-27 preflights | 4 |
| Direct DAT-80 cases | 12 |
| Complete same-build repeats | 12 |
| Checkpoints | 60 |
| No-op resumes | 72 |
| Continuations, including all twelve DAT-27 to DAT-80 splits | 60 |
| D1S1 plant-v1 comparisons | 3 |
| Cross-compiler comparisons | 12 |

All four matched REF/LOD prefixes agreed through DAT 27. Fruit 34 was removed
exactly once at opening DAT 28. Structural exports for D0S0/D0S1/D1S0/D1S1 were
1.8614824204844465, 1.4560927952498939, 16.591800854215258 and
13.767899332902012 mg per plant respectively; every reserve export was zero.
All compared cross-compiler numerical records and 972 biological hashes matched
exactly. All original pilot receipt paths and hashes were retained.

Both independent audit gates passed. The custody audit verified all 239 physical
executions and 139 original archive files, including all redundant preflights. The
separate equation/report readback verified 972 daily rows, 2,431 ordered event
records, 564 endpoints, 1,081 signed contrasts and all 1,645 descriptive 1-to-4
comparisons. It verified 138 archive paths actually used by the canonical receipt
selection; the custody audit also checked the remaining duplicate preflight file.
Those 139 physical files contain 135 distinct original bundle hashes. The readers
share only low-level JSON framing, not the numerical expected-value oracle.
Methods and readback records are documented in the
[custody audit](W4_CONTROLLED_DEPTH4_EVIDENCE_AUDIT.md) and
[numerical results audit](W4_CONTROLLED_DEPTH4_RESULTS_AUDIT.md).

## Actual fruit results

DAT-80 **attached plus removed fruit structural DM, mg per plant**; each exported
stock is counted once. This is separate from fresh fruit mass or ripe yield.

| Treatment | D0S0 | D0S1 | D1S0 | D1S1 |
|---|---:|---:|---:|---:|
| REF | 8,054.265408 | 9,364.064353 | 9,149.147459 | 8,336.163462 |
| SHA | 1,082.039995 | 817.123575 | 1,369.253565 | 958.914305 |
| LOD | 8,067.806139 | 9,669.738212 | 9,294.756559 | 8,599.003105 |

The report includes all 47 estimands, daily accounting, 564 endpoints and 1,081
signed depth-4 contrasts. The archived depth-1 report is linked as a separately
validated baseline; it is not misrepresented as new depth-4 campaign evidence.

For example, the LOD source effect under D1, on attached-plus-removed fruit DM,
changed from **+89.242011 mg at depth 1 to -695.753454 mg at depth 4**. REF-D1S1
fruit DM fell by 478.926164 mg, from 8,815.089627 to 8,336.163462 mg. The source
contrast includes the prescribed source operators' interception and leaf-response
differences; these numbers do not isolate one physiological mechanism.

Every case changed its discrete event sequence between depths 1 and 4. There were
65 changed event identities/dates across the twelve comparisons. Attached and
ripe fruit counts stayed unchanged at each matched treatment: 64/17 in REF and SHA,
63/16 in LOD. Numerical values and event changes are descriptive comparisons of
two specified grids, not evidence that depth 4 is converged.

## Measured resources and performance

| Measurement | Actual value |
|---|---:|
| Concurrent parallel case workers | 9 |
| Parallel case processes completed | 11 of 11 |
| Parallel supervisor wall time | 1,459.015 s (24 min 19 s) |
| Earlier pilot runner wall time | 604.9641403 s |
| Sampled global campaign peak | 4,868,490,051 bytes (about 4.53 GiB) |
| Global budget | 10,737,418,240 bytes (10 GiB) |
| Additional per-case guard | 1.5 GiB |
| Supervisor storage samples | 10,699 |
| Sampled host CPU mean / peak | 28.50% / 100% |
| Physical retained archive files | 139 |
| Physical compressed archive bytes | 694,438,273 |
| Expanded bytes verified across those files | 25,678,159,302 |
| Stable evidence bytes across original experiment roots | 713,119,987 |
| Summed native-child wall durations | 5,531.0958586 s |

The pilot and supervisor phases overlapped, so their times must not be added as
campaign wall time. Summed process durations are not CPU time. Host CPU samples
are system-wide, not attributable solely to this workflow. The global watchdog
covered the pilot, parallel roots and campaign files, with 512 MiB headroom. It
reported no stop or sampled overshoot. Per-case guards did not increase the shared
10 GiB allowance. Sampled limits remain watchdogs rather than filesystem quotas.

The 139 physical archive files include four separately retained duplicate REF
preflights. Original-source artifacts remain losslessly recoverable and all archive
files are referenced. Post-run reporting and auditing use eight read-only workers;
they do not launch more native experiments.
The observed campaign directory, including reports, logs and other retained
artifacts, was 756,726,801 bytes immediately before writing execution-summary.json.

## Verification and interpretation boundary

Integrated checks passed **75 tests and 78 subtests**, including supervisor and
aggregation regressions. The final report suite passed 42 checks after the baseline
coverage clarification, and Ruff passed across all tooling/audits/supervisor files.
Logs are in `final-tooling-tests.txt`, `final-report-tests.txt` and `final-ruff.txt`.
Independent readers use bounded records and chunked
compressed/raw hashing, with separate equations for source, maintenance,
allocation, daily/prefix balances and treatment exports. The full report preserves
the continuous values, ordered events and original evidence links.

To reproduce the read-only outputs, use fresh destination names from the delivery
worktree with PowerShell profiles disabled:

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$campaign = 'out/w4-depth4-execution-20261203'
$baseline = 'out/w4-depth1-execution-20261203'
& $python research/wave4/controlled_report.py --manifest "$campaign/aggregate-manifest.json" --out "$campaign/report-rebuilt-new" --coarse-report "$baseline/report/report.json" --audit-workers 8
& $python research/wave4/controlled_tests/fixtures_a/execution_audit.py --manifest "$campaign/aggregate-manifest.json" --base examples/research/w4_plant_v1.json --depth 4 --wire-reader research/wave4/controlled_runner.py --pilot-manifest "$campaign/pilot-manifest.json" --reference-manifest "$baseline/completed-manifest.json" --reference-evidence-root "$baseline/experiment" --workers 8 --require-matrix
& $python research/wave4/controlled_tests/fixtures_c/execution_results_audit.py --manifest "$campaign/aggregate-manifest.json" --report "$campaign/report" --depth 4 --coarse-report "$baseline/report/report.json" --out "$campaign/independent-audit-new.json" --workers 8
```

No depth-5 native job was executed. All **1,645 prospective depth-4/5 classifications
remain inconclusive**. The report's 1,645 descriptive cell/contrast comparisons
between depths 1 and 4 use no invented acceptance threshold. Changed signs and
event histories cannot establish continuum accuracy, empirical validation,
publication reproduction or whole-trajectory stability.

The delivery remains on `research/w4-controlled-tooling`; host review/integration
is separate. Large artifacts stay outside Git. No parameter fitting, native build,
Unity/GPU job or shared-install change occurred.
