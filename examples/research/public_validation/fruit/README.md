# Hoogstraten fruit component transfer

Both conditional operators missed their prespecified limits on the fall wave of 84 destructive samples across seven dates. The summer wave of 82 samples across seven dates provides reference diagnostics. Both waves were reserved from fitting.

| Held-out endpoint | Date-balanced MAE | Signed date-balanced bias | Pooled RMSE | Verdict |
|---|---:|---:|---:|---|
| S diameter given fresh weight | 7.822 mm | −7.351 mm | 10.305 mm | Fail |
| F/B shared total dry-weight proxy given fresh weight | 0.900 g | +0.331 g | 1.490 g | Fail |

Only 22 of 84 holdout fruit (26.2%) fell within the native 75 g reference size, below the 80% required coverage. The other 62 fruit exceeded it by up to 126.36 g. Within support, diameter MAE was 1.187 mm across 22 fruit on three dates. The fall leave-one-date-out MAE ranged from 6.607 to 8.985 mm for the full capped diameter diagnostic and 0.598 to 1.026 g for dry weight. At dry fractions of 0.047 and 0.065, holdout dry-weight MAE was 1.178 and 1.365 g. Dates share a greenhouse environment and possible plant reuse and these ranges describe sensitivity to the sampled dates.

The native witness reproduced the fixed operators on 5,243 positive fruit frame rows per variant using the accepted executable at `93eee1d7aa49cd5258d836703181a02275f51895`. The S witness spanned 0.0000974–8.61 g. The empirical calculations use each fruit's measured fresh weight as the condition for diameter and total dry weight. The comparison covers component transfer to the measured fruits from these two waves, whose cultivar is unconfirmed. [Admission](../../../../docs/science/public_validation/FRUIT_ADMISSION.md) · [Native witness](../../../../research/wave4/public_validation/evidence/legacy-native-witness.json)

The archive is the retained Mendeley version 1 ZIP. The extractor reads the `Fruit_2020.xlsx` Data worksheet and checks its `Info.xlsx` dictionary. The derived workbook columns `FW` and `DW` are outside the measurement mapping. Worksheet rows are retained for all 429 keys, including 199 with dry weight alone missing and 64 missing all three measurements. [Dataset and CC BY 4.0 licence](https://doi.org/10.17632/9hyv69sm82.1)

## Reproduce from the repository root

```powershell
$archive = 'E:/Paradicsom_fejlődés/literature/work/w4_public_dataset_audit_wholeplant_2026-12-03/Mendeley_9hyv69sm82-1.zip'
$build = 'E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin'
python -m research.wave4.public_validation.native_witness --build-root $build --out out/fruit-native-witness
python -m research.wave4.public_validation.fruit.score --archive $archive --witness-root out/fruit-native-witness --evidence-root . --out out/public-validation/fruit/results
```

The native command expects a new output directory. With the original native witness directory and the same output layout, rescoring regenerates the same three fruit artifacts. A fresh native run records new execution timing in its receipt.

- [Results and signed residuals](results/result.json) gives both operators and 332 residuals in original units.
- [Details](results/details.json) gives native parity custody, target decisions, date and zone diagnostics, support flags and dry-fraction sensitivity.
- [Observations](results/observations.json) gives normalized rows and each exclusion.
