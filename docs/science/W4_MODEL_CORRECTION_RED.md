# W4-74 F12414 Red ripe-fruit dry matter

The low-DLI calibration gives 10.93% dry matter by fresh mass with Monday weeks and 10.97% with Thursday weeks. Both all-calibration fits select the equal-folder weighted median. Folder 3a exceeds the 1 percentage point MAE limit under both calendar origins and both high-DLI challenges. Four of the 12 required checks fail. The Red constant remains a retrospective result, and W4-75 admission is held under v1.

## Calibration and transfer

| Week starts | All-calibration DMC | Fitted MAE (pp) | Nested low-DLI MAE (pp) | Family-deletion DMC range |
|---|---:|---:|---:|---:|
| Monday | 10.93% | 0.847 | 0.885 | 10.900–11.128% |
| Thursday | 10.97% | 0.814 | 0.903 | 10.725–11.176% |

Fitted and nested MAEs give each low-DLI folder equal weight. Nested selection favors the weighted mean when omitting family 2 under either calendar and when omitting family 1 under Monday weeks. The other deletions select the weighted median. The reported deletion range includes all four fits under each calendar and describes sensitivity to the four observed chamber-year families.

| Week starts | Challenge | Folder 1a MAE (pp) | Folder 2a MAE (pp) | Folder 3a MAE (pp) |
|---|---|---:|---:|---:|
| Monday | Published roles | 0.276 | 0.570 | **2.126** |
| Monday | Family excluded | 0.237 | 0.482 | **2.156** |
| Thursday | Published roles | 0.264 | 0.530 | **2.155** |
| Thursday | Family excluded | 0.264 | 0.500 | **2.400** |

The 3a residual bias is negative in all four challenges. Even the unselected mean fitted to all four low-DLI folders has 3a MAE above 2 pp under both origins. The fixed 5.6% baseline gives published-role MAEs of 5.431, 5.900 and 7.456 pp for 1a, 2a and 3a with Monday bins. The scored 4.7% and 6.5% prior ends and both fitted alternatives remain available for every fold and challenge. [Scores](../../examples/research/model_correction/red/scores.json) · [Weekly residuals](../../examples/research/model_correction/red/residuals.csv)

## Evidence and scope

The named production columns yield 52 eligible low-DLI and 39 eligible high-DLI harvest rows out of 108 Red production records. Monday binning gives 27 and 23 weekly targets in those roles. Thursday binning gives 29 and 20. Each target is the median of distinct eligible DMC ratios in its folder and calendar week. Seventeen production rows lack positive or present FW, count or DMC. The source locators, raw tokens, exclusions, distinct ratios and duplicate counts are retained with the archive and member digests. Stage-I seedlings, destructive class DW, and dry yield derived using DMC remain outside the estimand. Static harvest DMC uses the eligible production record regardless of forcing coverage. [Observations and exclusions](../../examples/research/model_correction/red/observations.json) · [Historical assay admission](public_validation/DWARF_ADMISSION.md)

The published-role challenge shares chamber and year with the corresponding low-DLI training folders. The family-excluded challenge omits the corresponding low-DLI sibling from both training and estimator selection. The four chamber-year groups involve physical chambers reused across years. Weekly bins lack recovered laboratory assay identifiers, and neither calendar establishes separate lab or fruit replicates. Interpretation is limited to archived fully ripe harvest DMC in F12414 Red in the seven named 4TU chamber treatments. A single level cannot identify causal DLI or temperature response, new regimes, individual-fruit composition, growth, mass pools, or yield. All folders were previously exposed in W4-72 and this assessment is retrospective. [Frozen fitting contract](W4_MODEL_CORRECTION_CONTRACT.md) · [Exposure register](W4_MODEL_CORRECTION_EXPOSURE.md)

## Reproduction

Run from the physical repository root with Python 3.10 or later, Git, and bsdtar with 7z support. Set the project root to the retained workspace containing `literature/`. The command below checks all four published files against regeneration. To write a replay, omit `--check` and set `--output` to a fresh directory, such as `out/model-correction-red-replay`. Set `--archive-tool` if bsdtar is installed under a different name.

```powershell
$env:CROPSIM_PROJECT_ROOT = 'E:/Paradicsom_fejlődés'
$env:CROPSIM_RED_CODE_REVISION = '497371a07bc47d41059eda50204b7e6507b519dc'
$env:CROPSIM_DWARF_SOURCE_DIR = Join-Path $env:CROPSIM_PROJECT_ROOT 'literature/work/w4_public_dataset_audit_wholeplant_2026-12-03'
python -m research.wave4.model_correction.red --project-root $env:CROPSIM_PROJECT_ROOT --code-revision $env:CROPSIM_RED_CODE_REVISION --output examples/research/model_correction/red --check
python -m unittest -v research.wave4.model_correction.red.test_red research.wave4.public_validation.dwarf.test_extract
```

The scientific code was frozen at `8766a434efed4b1fc04d1b8bf357157eab283605` before the first assessed run. The later pinned revision adds output protections, replay instructions and tests. The selected parameters, metrics, observations and residuals reproduced unchanged. The source, design, review and code digests, exact rational fit parameters, inner and outer splits, calibration selections, and result hashes are in the manifest. All 21 tests passed with retained 4TU data enabled. Native execution and prospective validation are outside this result. [Calibration manifest](../../examples/research/model_correction/red/calibration-manifest.json)
