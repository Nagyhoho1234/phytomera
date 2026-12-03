# W4-74 F13469B Orange ripe-fruit dry matter content

The Orange candidate failed the v1 retrospective challenge gate. Eight of the twelve required folder checks passed. High-DLI folder 3a exceeded the 1 percentage point MAE limit with both weekly calendars and both challenge designs. The Monday low-DLI fit estimates 10.2% dry matter by fresh mass for the archived fully ripe harvest assay. It is a retrospective fit with no W4-75 admission. [Accepted fitting contract](W4_MODEL_CORRECTION_CONTRACT.md) · [Independent scientific contract review](W4_MODEL_CORRECTION_HIGH_REVIEW.md)

## Folder-level gate

Each cell gives the selected estimator's MAE in percentage points. The source-role challenge uses all four low-DLI calibration folders. The family-excluded challenge leaves the matching low-DLI sibling out of both selection and fitting. All three high-DLI folders must pass separately in all four assessment settings.

| Calendar | Challenge | 1a | 2a | 3a |
|---|---|---:|---:|---:|
| Monday | Published roles | 0.6286 | 0.7000 | **1.6925** |
| Monday | Family excluded | 0.6986 | 0.6066 | **2.1028** |
| Thursday | Published roles | 0.9033 | 0.6156 | **1.4484** |
| Thursday | Family excluded | 0.7000 | 0.6275 | **2.0939** |

The 3a scores use four Monday weeks and three Thursday weeks. All four 3a estimates fall below the corresponding observed weekly ratios. With all four low-DLI folders, leave-one-family-out selection chooses the weighted median on Monday (10.2%) and the weighted mean on Thursday (10.4033%). The selected family-deletion predictions span 9.7897–11.0160% on Monday and 9.7577–11.0169% on Thursday. Equal-folder MAE on the low-DLI data is 1.3155 and 1.3325 pp in the all-folder fits and 1.6311 and 1.6460 pp in the nested held-family scores. The ranges reflect four repeated chamber-year families in one facility.

The frozen W4-72 5.6% comparator gives Monday high-DLI MAEs of 3.9714, 5.1857 and 6.2925 pp for 1a, 2a and 3a. Its Orange high-DLI MAEs on Thursday are 3.9000, 5.1500 and 6.2517 pp. The 4.7% and 6.5% prior ends and both fitted estimator forms remain visible in the machine scores. Neither fitted form clears the 3a threshold even in the all-calibration challenge on either calendar. [Historical evaluation](../handoffs/W4_PUBLIC_DATASET_VALIDATION.md) · [Scores](../../examples/research/model_correction/orange/scores.json)

## Assay and limits

Seven Orange production CSVs contain 92 records. The eligibility rules retain 52 low-DLI and 29 high-DLI records with positive fresh harvest yield, count and DMC. Monday aggregation yields 28 low-DLI and 18 high-DLI weeks. The Thursday repeat yields 28 and 15. Each folder-week uses the median of distinct eligible DMC ratios. The paper describes a ten-fruit weekly assay and the archive lacks batch identifiers and variance. Both calendars reuse the same harvest records. All folder outcomes were already exposed in W4-72. These results concern the archived F13469B Orange chamber regimes and their fully ripe harvest assay. They cannot establish a cultivar or environmental response, individual-fruit DMC, growth, yield, sugar, or any native structural or conserved mass pool. [Historical assay and provenance](public_validation/DWARF_ADMISSION.md) · [Exposure register](W4_MODEL_CORRECTION_EXPOSURE.md)

## Reproduction

Run from the software repository root with Python 3.12 and a tar executable with 7z support. Set the project root to the local directory containing `literature/`. The assessor checks the exact pinned contract, exposure register, source manifest, archive and each selected member. It uses the frozen historical named-column parser and physical row locators. The scientific candidate was frozen at `b22e916858f441e0a5217c7bea8cbefeca0f140d` before assessment. Revision `75ba2a3ca94e8545149625702b9654027939baa0` adds output guards and tests. The regenerated observations, scores and residuals match the initial bytes.

~~~powershell
$env:CROPSIM_EVIDENCE_ROOT = "E:/Paradicsom_fejlődés"
python -m unittest research.wave4.model_correction.orange.test_orange -v
python -m research.wave4.model_correction.orange --project-root $env:CROPSIM_EVIDENCE_ROOT --code-revision 75ba2a3ca94e8545149625702b9654027939baa0 --output examples/research/model_correction/orange --check
~~~

The twelve tests cover the retained inputs, group boundaries, gate, and output-path rejection. The command with `--check` reproduces and compares all four artifact files by byte. Omit the flag and choose a fresh output directory to write a copy. The files give exact fitted coefficients as rational percentages, all inner/outer fit memberships and estimator loss scores, week-to-source row mappings, exclusion flags, original tokens, and 890 signed residuals for both fitted alternatives and the three fixed baselines. [Calibration manifest](../../examples/research/model_correction/orange/calibration-manifest.json) · [Observations](../../examples/research/model_correction/orange/observations.json) · [Residuals CSV](../../examples/research/model_correction/orange/residuals.csv)
