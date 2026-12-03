# Controlled W4 reliability handoff

Branch `research/w4-reliability-controls`, worktree `E:/cropsim_wt/w4-reliability-controls`, based on clean main `114c7e0`. No merge performed. This assignment follows the user's authorization to test reliability and their clarification: “we dont need real situation model, we need to test if our model is reliable”. The resulting scope is synthetic equation, material-accounting and numerical verification, with no parameter fitting or archived-model execution.

## Reviewable changes

- `research/wave4/reliability_controls.py`: reusable standard-library black-box auditor and synthetic test matrix, optional finer runs and saved-bundle auditing.
- `research/wave4/reliability_evidence.json`: compact measured results and binary/artifact identities; these outputs are evidence, not fitted targets for the auditor.
- `examples/research/w4_reliability_v1.json`: complete 80-day control at depth 4 with explicit [D] provenance.
- `docs/science/W4_RELIABILITY_CONTROLS.md`: methods, result interpretation, spatial sensitivity and reproduction commands.
- `docs/handoffs/W4_RELIABILITY_CONTROLS.md`: this handoff.

No production code, admitted coefficient, existing fixture, shared roadmap, ledger, literature queue or canonical installation changed. The host can inspect the branch tip with `git log -1 research/w4-reliability-controls` and integrate these five files after review.

## Results

Fresh existing MSVC Release CTest: **168/168 passed**, no failed tests. The broader new matrix executed **58 MSVC CLI commands plus three clang commands** and passed **5,266,639 assertions**, including six intentional corrupted-output detector controls. Two additional MSVC 80-day refinement runs at depths 4/5 passed; the final auditor rechecked their complete saved bundles with **14,406,966 assertions**. Combined final auditor total: **19,673,605**. Ruff passed. The assertions represent repeated comparisons across patches, organs, snapshots and equivalent representations, not distinct experimental replications.

An additional native smoke ran the exact checked-in depth-4 example for 80 days. Independent auditing passed and its scenario matched the refined control apart from descriptive provenance. See `out/reliability/control-example-verification.json`; its metrics agree with the depth-4 row below. This extra smoke is outside the 63-command matrix count.

Material discovery: final standing structural mass at the default example's depth 1 is 12243.137196 mg, versus 11642.305709 mg at depth 5 (**5.16% higher**). Depth 4 gives 11684.052136 mg; its standing mass and fruit mass differ from depth 5 by **0.359% and 0.416%**. The checked-in test uses depth 4 as a practical local choice. This is measured stability in one scenario, not a universal bound or empirical calibration. The complete [science note](../science/W4_RELIABILITY_CONTROLS.md) records all six refinement levels and interpretation.

## Binary and source identity

- MSVC CLI: `E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release/bin/cropsim.exe`, SHA-256 `ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc`.
- clang CLI: `E:/cropsim_wt/sp-w4-plant-tests/out/build/clang/bin/Release/cropsim.exe`, SHA-256 `89f473c2ab08697e39841ce779780d8cc57bf3a2e16b76fcda8267ccac346982`.
- Build revision reported in bundles: `503500591124`. Production source comparison against main `114c7e0` was empty for `core capi cli data CMakeLists.txt`. Native sources were unchanged by this branch.

## Artifact paths and commands

All artifacts are under `E:/cropsim_wt/w4-reliability-controls/out/reliability/`:

| Path | Meaning |
|---|---|
| `final/report.json` | Complete final broad matrix, fault detections, counts, binary/auditor hashes and three cross-compiler runs. |
| `final/*.json`, `*.csrun`, `*.process.json`, `*.stdout.txt`, `*.stderr.txt` | Exact inputs, complete state/ledger outputs, process commands, exit codes, timing and diagnostics. |
| `fine-01/report.json` | Actual native depth-4/5 runs. The auditor was extended during this run; use the following final re-audit for final check counts and code identity. |
| `fine-final-audit/report.json` | Final auditor and hashes applied to both saved finer bundles. Auditor SHA matches `final/report.json` and the checked-in script. |
| `native-msvc-LastTest.log` | Preserved fresh 168-test native CTest log. |
| `control-example-verification.json` | Exact checked-in example smoke, independent audit, process result and bundle hash. |
| `run-01`, `run-02`, `run-03` | Earlier harness development results, superseded. The first two failures were invalid provenance pointer and assuming tombstones lacked diagnostic zero-growth rows. The model was not edited to accommodate them. |

Commands used from this worktree with PowerShell profiles disabled:

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$exe = 'E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release/bin/cropsim.exe'
$clang = 'E:/cropsim_wt/sp-w4-plant-tests/out/build/clang/bin/Release/cropsim.exe'
& $python research/wave4/reliability_controls.py --exe $exe --cross-exe $clang --out out/reliability/final
& $python research/wave4/reliability_controls.py --exe $exe --out out/reliability/fine-01 --refinement-depths 4 5
& $python research/wave4/reliability_controls.py --exe $exe --out out/reliability/fine-final-audit --audit-bundles out/reliability/fine-01/spatial-depth-4.csrun out/reliability/fine-01/spatial-depth-5.csrun
ctest --test-dir E:/cropsim_wt/sp-w4-plant-tests/out/build/msvc -C Release --parallel 8 --output-on-failure --no-tests=error
& $python -m ruff check research/wave4/reliability_controls.py --config tools/py/pyproject.toml
git diff 503500591124280a19e5a4fe34ea9bf4d273f5d0 114c7e0 -- core capi cli data CMakeLists.txt
```

Both harness modes and saved-bundle auditing returned exit 0. Native CTest passed before the final clean Ruff run. Process-local unattended error-dialog suppression is set by the harness. Fine-level bundles are large and remain outside Git. Existing builds were reused; no compiler installation or canonical deployment occurred.

## Proposed host disposition

Accept the scoped equation/accounting verification and the new complete test control. Record coarse shadow-sampling sensitivity explicitly and require treatment-specific refinement before quantitative conclusions from geometry-driven source. Keep model parameters fixed while checking numerical resolution; calibrating them to compensate for coarse shadows would obscure error.

Do not close exact publication-run W4-29 or empirical biological validation based on these results. Those claims do not block these controlled reliability tests. The current model also omits starvation mortality, temperature-dependent leaf response and fruit fresh-mass/sugar physiology; their absence should not be confused with a failure of conserved structural/substrate accounting.
