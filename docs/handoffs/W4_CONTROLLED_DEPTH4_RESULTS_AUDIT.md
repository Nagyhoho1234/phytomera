# Independent W4 depth-4 results readback

## Completed matrix

The complete actual readback passed all twelve depth-4 cases and the 235 canonical
receipt recipes selected from 239 executed jobs. It independently checked 972
daily rows, 2,431 ordered event records, 564 endpoints and 1,081 signed contrasts.
All twelve same-build repeats, 60 checkpoints, 72 no-ops, 60 continuations, three
plant-v1 comparisons and twelve cross-compiler comparisons passed.

The final machine result is
`out/w4-depth4-execution-20261203/independent-audit.json`. It also verified all
1,645 descriptive cell/contrast changes between the archived depth-1 report and
depth 4, including 65 changed event identities/dates across all twelve cases.
The LOD source contrast at D1 for attached-plus-removed fruit structural DM changed
from +89.24201052238823 mg to -695.7534539317749 mg per plant. This is a descriptive
sign reversal, not a result of a depth-4/5 acceptance test.

All 1,645 prospective depth-4/5 comparisons remain inconclusive. The full report
and independent result agree in JSON, CSV and HTML. For exact runtime identities,
storage measurements and reproducible commands, see
[W4_CONTROLLED_DEPTH4_EXECUTION.md](W4_CONTROLLED_DEPTH4_EXECUTION.md).

The depth-4 report uses the same canonical cases, admissible runtime and material equations as the depth-1 experiment. The readback reuses the runner’s bounded native record reader and computes the carbohydrate and structural accounting, photosynthesis, signed effects and intervention checks independently. It streams gzip verification and preserves the per-prefix comparison, with at most one patch-heavy day in memory per trajectory and two only for a trajectory-to-trajectory comparison.

The report shows the measured depth-4 endpoints and signed effects directly in HTML. Its descriptive depth-1 to depth-4 tables use the signed difference depth 4 minus depth 1. They include actual event changes and do not assign a spatial pass or a continuum error bound. The depth-4/5 acceptance decisions remain inconclusive.

## REF-D1S1 pilot

The direct depth-4 archive was 11,082,056 bytes in gzip and 404,681,027 bytes after recovery. Independent readback verified all 81 daily rows, all carbohydrate and tissue prefixes, and the complete 204-event sequence. DAT-80 estimates were 11,684.052136 mg attached structural DM, 8,336.163462 mg attached fruit DM, and 19,158.506852 mg selected cumulative CH₂O. At depth 4 those quantities fell by 559.085059 mg DM, 478.926164 mg DM, and 914.884299 mg CH₂O respectively compared with depth 1. Five shedding events changed day and leaf 40 shed only at depth 1.

The actual pilot passed all 21 receipts. Independent readback verified 12 unique archives, the 47 reported endpoints and all 47 available descriptive changes. REF fruit 34 held 13.767899332902012 mg structural DM and zero reserve at DAT 27. The exact same-build replay, matched plant-v1 projection, and full cross-compiler trajectory passed. The preserved pilot report and audit are `pilot-report-c-verified/index.html` and `pilot-independent-audit.json` in the evidence directory.

## Evidence layout and reproducibility

The production report and independent raw readback accept the consolidated campaign manifest. It points each receipt to its immutable original case directory through the recorded artifact root. The merged provenance records each original manifest and receipt hash, and counts duplicate preflights separately before scientific deduplication.

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$root = 'E:/cropsim_wt/w4-controlled-tooling/out/w4-depth4-execution-20261203'
$coarse = 'E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/report/report.json'
& $python research/wave4/controlled_report.py --manifest "$root/aggregate-manifest.json" --coarse-report $coarse --audit-workers 8 --out "$root/report-reproduced"
& $python research/wave4/controlled_tests/fixtures_c/execution_results_audit.py --depth 4 --manifest "$root/aggregate-manifest.json" --coarse-report $coarse --workers 8 --report "$root/report-reproduced" --out "$root/independent-readback-reproduced.json"
```
