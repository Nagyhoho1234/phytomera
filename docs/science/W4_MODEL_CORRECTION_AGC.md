# Axiany Reference laboratory fruit dry matter

The equal-date median was **9.055% of fresh weight** across six laboratory summaries from one grower-managed Reference crop in Bleiswijk in 2019–2020. The all-date fit and leave-one-date-out assessment met the v1 thresholds for offline within-crop adequacy. Deleting the three prespecified adjacent pairs also met the thresholds. Axiany was grafted onto Maxifort in the second Autonomous Greenhouse Challenge. [Frozen fitting contract](W4_MODEL_CORRECTION_CONTRACT.md) · [Independent pre-fit review](W4_MODEL_CORRECTION_HIGH_REVIEW.md)

| Assessment | Bias (pp) | MAE (pp) | RMSE (pp) | Maximum absolute error (pp) | Meets thresholds |
|---|---:|---:|---:|---:|---|
| All-date fit | +0.047 | 0.452 | 0.506 | 0.915 | Yes |
| Leave one date out | +0.047 | 0.717 | 0.752 | 1.180 | Yes |
| Delete adjacent pairs | +0.055 | 0.662 | 0.728 | 1.255 | Yes |
| Fixed 5.6% | −3.408 | 3.408 | 3.445 | 3.990 | No |
| Fixed 4.7% | −4.308 | 4.308 | 4.338 | 4.890 | No |
| Fixed 6.5% | −2.508 | 2.508 | 2.558 | 3.090 | No |

Each assessment uses six equal-weight residuals, calculated as prediction minus observation in percentage points (pp). The formal gate requires MAE ≤1 pp and maximum absolute error ≤2 pp for both the fitted and single-date deletion assessments. Single-date deletion medians range from 8.790% to 9.320% FW. Pair-deletion medians range from 8.765% to 9.395% FW and retain the same threshold disposition. The deletion range measures sensitivity to the dates retained in this crop and provides no estimate of crop-to-crop variation. [Calibration splits, scores and residuals](../../examples/research/model_correction/agc/result.json)

## Assay and scope

The fitted quantity describes the source's aggregate laboratory `DMC_fruit` assay. The six Excel serials are 43908, 43922, 43936, 43950, 43964 and 43980. They map to source lines 4–9 in `Reference/TomQuality.csv` in the deposited version 2 archive. Its header merges `Weight` and `DMC_fruit` with a literal tab. The rows have eight comma-separated fields, with DMC in field 8. Archive README physical p. 14 defines the two fields separately. The two missing DMC values at serials 43880 and 43894 remain excluded. All five team compartments, Weight and the other laboratory outputs, production grades and counts, management covariates, published aggregate DMC and modeled yields are outside this model. [4TU dataset](https://data.4tu.nl/articles/_/12764777/2) · [Assay and production sampling](public_validation/AGC_ADMISSION.md)

Laboratory sample grade, ripeness subclass, sample counts and weights, storage and drying protocol are unresolved. The six dates belong to one crop, and W4-72 already published their residuals. The fitted score measures adequacy on the observed dates. The deletion scores describe retrospective sensitivity inside the same crop. The result supports no individual-fruit estimate, grade-specific conversion, forecast at a new date, or transfer to a different compartment, crop or season. W4-75 native admission is held because the laboratory batch and its sample boundary lack a corresponding native input. [Exposure register](../../research/wave4/model_correction/contracts/exposure-v1.json) · [Historical fixed-parameter evaluation](../../examples/research/public_validation/agc/README.md)

## Replay

From the repository root, use Python 3.11 or later, Git, 7-Zip and the retained external archive. Pick a fresh output directory for each run. The score pins code commit `5740d3b0f3dca480ab74249b4afb92857d1f2d33`, the admitted contract and exposure register, and the archive and Reference member byte identities.

```powershell
$archive = 'E:/Paradicsom_fejlődés/literature/work/fruit_dataset_audit/AutonomousGreenhouseChallenge_edition2.7z'
$sevenZip = 'C:/Program Files/7-Zip/7z.exe'
$code = '5740d3b0f3dca480ab74249b4afb92857d1f2d33'
$out = 'out/model-correction/agc-replay'
python -m research.wave4.model_correction.agc --archive $archive `
  --seven-zip $sevenZip --code-revision $code --out $out
Get-FileHash "$out/result.json", 'examples/research/model_correction/agc/result.json'

$env:CROPSIM_AGC_TEST_ARCHIVE = $archive
$env:CROPSIM_AGC_TEST_CODE_REVISION = $code
$env:CROPSIM_AGC_TEST_7Z = $sevenZip
python -m unittest -v research.wave4.model_correction.agc.test_summary
```

The expected SHA-256 for `result.json` is `b90807b257bb13f1716d40264544cdb69942369d786eb238bc978019a98f23f8`.
