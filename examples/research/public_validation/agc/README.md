# Axiany fruit quality

The fixed generic tomato F dry-matter fraction of **5.6% failed** the transfer test on six dated Reference laboratory summaries. They reported 8.14–9.59% dry matter. Bias was −3.4083, MAE 3.4083, RMSE 3.4454 and maximum absolute error 3.99 percentage points. The prespecified limits were MAE ≤ 1 and maximum absolute error ≤ 2 percentage points. The prior endpoints of 4.7% and 6.5% yielded MAE of 4.3083 and 2.5083 percentage points, respectively. Neither bound passed.

The accepted MSVC build `93eee1d7aa49` exercised the resolved generic tomato coefficient on 1,372 positive ripe fruit frame records. The first ripe fruit had 75.0 g fresh mass and 4.2 g dry mass. The synthetic RX958 run tests the conversion rule. Six repeated Reference dates from one managed crop support this transfer result. The source supplies no per-date sample sizes, variance or fruit identities for estimating errors. No AGC rows were used for fitting.

The 48 extracted observations cover six management regimes. Dry matter is absent on two dates per regime. All eight Reference quality dates have production entries, with seven recorded positive Class A fruit counts. The ten-stem production registrations and the laboratory quality summaries share dates but provide no common fruit identifiers. The first production date, Excel serial 43510, remains recorded as 2019-02-14.

Mean fruit fresh weight awaits an Axiany profile or justified transfer, matched initialization and realized forcing and management, and identification of the harvested laboratory cohort. Brix reports soluble solids. Flavour, acidity, juice recovery, firmness, Brix, sugar composition and full-fruit transport have no scored native measurement operator in this comparison. [Admission](../../../../docs/science/public_validation/AGC_ADMISSION.md)

## Evidence and replay

The [source pins](inputs.json) identify the CC0 archive, README and eight CSV members. [Observations](observations.json) retain the calendar serial, source line and management group for each sample. The [data manifest](data_manifest.json) pins the normalized observations. [Machine results](result.json) hold each primary residual and the three metric sets. Observed and predicted dry matter are in percent of fresh mass. Residuals and error metrics are in percentage points.

Run these commands from the integrated repository root using Python 3.11 or later and 7-Zip. Replay was verified on Python 3.12. The commands write into a private output directory.

```powershell
$archive = 'E:/Paradicsom_fejlődés/literature/work/fruit_dataset_audit/AutonomousGreenhouseChallenge_edition2.7z'
$native = 'E:/cropsim_wt/public-engineering/out/public-validation/legacy-witness-final'
$out = 'out/public-validation/agc-replay'
python -m research.wave4.public_validation.agc.observations --archive $archive `
  --seven-zip 'C:/Program Files/7-Zip/7z.exe' --out $out
python -m research.wave4.public_validation.agc.score --native-run-root $native --out "$out/result.json"
Get-FileHash "$out/observations.json", "$out/result.json", examples/research/public_validation/agc/observations.json, examples/research/public_validation/agc/result.json
```

The scorer checks the committed observation bytes and re-verifies the native F bundle and its scenario against the pinned [shared witness](../../../../research/wave4/public_validation/evidence/legacy-native-witness.json). To reproduce the native outputs using the accepted executable, use a fresh destination and point `$native` to it for scoring.

```powershell
$build = 'E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin'
python -m research.wave4.public_validation.native_witness --build-root $build --out out/public-validation/legacy-witness-replay
```

Set `CROPSIM_AGC_TEST_ARCHIVE` to the archive path, `CROPSIM_AGC_TEST_7Z` to the 7-Zip executable if needed, and `CROPSIM_AGC_TEST_NATIVE_RUN` to the saved witness directory to include the byte-replay checks.

```powershell
python -m unittest -v research.wave4.public_validation.agc.test_observations research.wave4.public_validation.agc.test_score
```
