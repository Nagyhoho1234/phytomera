# W4-74 Hoogstraten total fruit dry weight

**The proportional candidate failed the retrospective fall-wave gate.** It covered **81 of 84 fall fruit across all seven dates**. Across those 81 fruit, the date-balanced MAE was **1.203 g** and the signed bias was **−0.679 g**, against limits of 0.5 g and 0.3 g absolute bias. The fixed 0.056 comparator had a lower MAE of **0.901 g** on the same fruit. The failed candidate is retained offline and has no W4-75 native admission. [Score and individual gate checks](../../examples/research/model_correction/belgian/score.json)

## Assay and calibration

The data come from the 2020 Proefcentrum Hoogstraten greenhouse. The cultivar, drying protocol and persistent plant identities are unknown. All 166 eligible observations contain measured maximum diameter, fresh weight (FW) and reported total dry weight (DW) from the same whole fruit. Only measured FW enters the formula. The workbook has 429 destructive sample records, including 199 with diameter and FW but missing DW and 64 missing all three measures. Excluded records retain the original worksheet rows and decimal tokens. The duplicate CSVs and derived percentage columns are outside the fit. [Historical source and assay admission](public_validation/FRUIT_ADMISSION.md) · [Exclusions](../../examples/research/model_correction/belgian/exclusions.json)

The fixed form is estimated reported total DW in grams = **0.04667795791950704 × measured FW in grams**, with inclusive FW support of **34.70–206.52 g**. Date-balanced least squares assigned each of the seven summer dates the same total weight across 82 fruit. An exhaustive leave-one-date-out diagnostic fit the same form on the other six dates and recalculated its FW interval independently each time. The frozen implementation produced a separate summer calibration lock before evaluating any new fall-wave scores. The lock contains the objective operands, worksheet row memberships, coefficients and FW intervals. [Fitting contract](W4_MODEL_CORRECTION_CONTRACT.md#hoogstraten-measured-total-dry-weight) · [Calibration lock](../../examples/research/model_correction/belgian/calibration.json)

## Fall transfer within this source and season

The fall wave comprises 84 complete triplets from seven dates. The three unsupported fruit all came from 18 September (17 days after anthesis), leaving 9/12 that date and 12/12 on each subsequent date. The first date's three rejected fresh weights are 30.31 g, 33.14 g and 33.20 g, with no candidate predictions. Age has no filtering role. MAE and signed bias average date-level means. RMSE pools supported rows. The increase in MAE from the fixed 0.056 comparator to the candidate was 0.302 g. [Coverage, date/zone/FW-size metrics and sensitivity](../../examples/research/model_correction/belgian/score.json) · [Individual residuals](../../examples/research/model_correction/belgian/residuals.json)

| Fall comparison | Eligible scored | Date-balanced MAE (g) | Date-balanced bias (g) | Row-pooled RMSE (g) |
|---|---:|---:|---:|---:|
| Summer-calibrated proportional candidate | 81/84 | 1.203 | −0.679 | 1.499 |
| Fixed 0.056 on identical support | 81/84 | 0.901 | +0.330 | 1.517 |
| Fixed 0.047 on identical support | 81/84 | 1.183 | −0.645 | 1.485 |
| Fixed 0.065 on identical support | 81/84 | 1.368 | +1.304 | 2.168 |
| Original W4-72 full-wave fixed 0.056, failure | 84/84 | 0.900 | +0.331 | 1.490 |

W4-72 reported the original full 84-row DW failure under the limits of 0.5 g MAE and 0.3 g absolute bias. Its 75 g attainable-mass limit supported 22/84 fall fruit for the separate maximum-diameter comparison. The new FW interval comes from summer measured FW. [Frozen W4-72 report](../../examples/research/public_validation/fruit/README.md)

## Summer diagnostics

**Leave-one-date-out support was 70/82. The earliest complete date, 29 June, had only 1/12 supported fruit**, and 3 August had 11/12. Each other date kept all complete fruit. The 1.524 g early-fold MAE is the error on a single fruit, which gives limited information on low-size transfer. The aggregated deletion MAE was 0.959 g and bias was −0.280 g on supported fruit. The descriptive in-sample summer MAE was 0.784 g and bias was −0.177 g across all 82 fruit.

| Omitted date | Supported/eligible | MAE (g) | Signed bias (g) |
|---|---:|---:|---:|
| 29 June | **1/12** | 1.524 | −1.524 |
| 6 July | 12/12 | 1.061 | −1.061 |
| 13 July | 12/12 | 0.610 | −0.610 |
| 20 July | 12/12 | 0.990 | −0.933 |
| 3 August | **11/12** | 0.895 | +0.812 |
| 10 August | 12/12 | 1.227 | +1.227 |
| 17 August | 10/10 | 0.403 | +0.126 |

Across the deletion fits, the coefficients ranged from 0.04561849 to 0.04853623. Their common FW interval was 72.74–200.35 g. At those two edges the predicted DW ranges were 3.318–3.531 g and 9.140–9.724 g, respectively. These spans describe date sensitivity within one greenhouse collection. Residual summaries by size use 50 g intervals solely for reporting. [Fold fits](../../examples/research/model_correction/belgian/calibration.json) · [Common-domain and per-fruit details](../../examples/research/model_correction/belgian/residuals.json)

Both waves were evaluated in W4-72 and share a site-year, with possible plant reuse. Summer spans 21–70 days after anthesis and fall spans 17–58. The observations support a retrospective test of a measured whole-fruit assay, with no claim about developmental mechanisms, native structural dry matter, retained carbon, water pools, measured FW inversion or prospective performance. [Exposure register](W4_MODEL_CORRECTION_EXPOSURE.md)

## Reproduction

Run in the Git repository root with Python 3.12 and new output paths. The implementation and historical extractor dependencies are checked against the exact frozen code revision. The calibration file is verified byte for byte against the summer-only fit before assessment. An evaluated numerical gate failure is recorded in the output, and input, code or lock integrity failures exit with status 2.

```powershell
$archive = 'E:/Paradicsom_fejlődés/literature/work/w4_public_dataset_audit_wholeplant_2026-12-03/Mendeley_9hyv69sm82-1.zip'
$revision = '0b78efb59c02e5044df7f01745e7304c4d48537c'
python -m unittest -v research.wave4.model_correction.belgian.test_run
python -m research.wave4.model_correction.belgian.run calibrate --archive $archive --code-revision $revision --out out/hoogstraten-replay/calibration.json
python -m research.wave4.model_correction.belgian.run assess --archive $archive --code-revision $revision --calibration out/hoogstraten-replay/calibration.json --out out/hoogstraten-replay/assessment
```

The deposited workbook is by Jakub Salagovic, Pieter Verboven, Maarten Hertog, Bram Van de Poel and Bart Nicolai, version 1, CC BY 4.0. [Source deposit](https://doi.org/10.17632/9hyv69sm82.1)
