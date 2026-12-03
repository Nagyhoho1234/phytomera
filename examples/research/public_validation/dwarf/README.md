# 4TU dwarf-tomato source and scenario inputs

Righini et al., *Dwarf tomato trials in a research vertical farm facility: climate, yield and crop related data*, 4TU v1, CC BY 4.0. The archive is attributed separately from the companion paper. [4TU deposit](https://doi.org/10.4121/1ab846cb-c590-4220-9da7-f17e2217f96c.v1) · [Companion paper](https://doi.org/10.1016/j.biosystemseng.2026.104439)

Run the extractor from the repository root with Python 3.10+ and `bsdtar` with 7z support, such as the Windows inbox `tar.exe`. The source directory contains the retained archive, README, companion paper retrieved through NOW and DataCite metadata. The output path must be new.

```powershell
$source = 'E:/Paradicsom_fejlődés/literature/work/w4_public_dataset_audit_wholeplant_2026-12-03'
python research/wave4/public_validation/dwarf/extract.py --source-dir $source --out out/public-dwarf-source
$env:CROPSIM_DWARF_SOURCE_DIR = $source
python -m unittest -v research.wave4.public_validation.dwarf.test_extract
```

| File | Content |
| --- | --- |
| `source_manifest.json` | Exact SHA-256, byte length, CSV header, header line positions and row counts. The extractor reads all 42 members from one verified archive byte snapshot. |
| `source_audit.json` | Frozen extraction result, including locators for source issues and exact Stage I matching groups. |
| `crop.jsonl` | Destructive observations with raw strings, physical row locators, cultivar, trial, date, reported and calendar clocks, cohort and coverage flags. |
| `production.jsonl` | Dated chamber/cultivar harvest aggregates with raw strings and normalized dry-matter fractions. The percentage literal and bare fraction conventions are explicit. |
| `climate.jsonl` | All original hourly climate records, including the two byte-identical cultivar copies per chamber treatment. Dates preserve the source’s local-looking clock without a timezone conversion. |
| `daily_forcing.json` | Arithmetic means only for calendar days with 24 unique temperatures. Partial days have a null mean. |
| `extraction_manifest.json` | Hashes and byte lengths for all five generated table and audit files. |
| `scenario_manifest.json` | Eight native case IDs, horizons and scenario byte identities. |
| `thermal_receipt.json` | Commands, accepted build, scenario and output hashes for seven temperature cases and one lit control. |
| `details.json` | Complete observation residuals, exclusion locators, source-role summaries, native timelines and sensitivities. The capacity shortfalls use observed minus upper bound. |
| `result.json` | Combined report input. Residuals are held-out only and use predicted minus observed. |

The seven treatment climates produce 14 cultivar × treatment series. Stage I profiles have 165 records, 82 exact groups and 83 repeated copies. Thirty-six exact groups appear under both source model roles. All Stage I rows are marked `initialization_only`. Subsequent sampling has 300 plants across 50 destructive date cohorts. Sample numbers restart across cohorts. The 200 production rows are cultivar × experiment treatment summaries. The paper's low-DLI adaptation/calibration and high-DLI validation roles are retained even though CropSim has not been fitted to these data.

The all-member audit finds 282 records containing the five aboveground components and a reported total. Twenty-five stated totals differ from the displayed component sum by over 0.6 g. The maximum difference is 14.95 g in `Dataset1_Red`, July 5, 2022, sample 5. This extraction covers all 14 crop tables and updates the narrower historical count of 150 complete rows and 13 differences. The archived totals and components retain their reported values. Nine dry cumulative decreases are preserved in six production files. The audit also preserves 28 negative dry-mass cells.

Neither fruit DW label hypothesis is consistent throughout the deposit. Forty-eight class comparisons yield dry weight above corresponding fresh weight under the CSV headers, spread across the six 2021 files. The swapped README descriptions produce 22 across seven 2022 files. Cumulative PAR units differ between the README and CSV. CSVs also list 24.2 plants/m² for the middle density, compared with 24.9 in the companion paper. These fields are kept as deposited.

Every final crop cohort and 27 production dates extend beyond its climate series. The archive has no missing internal timestamps or temperatures, while climate 3 and 3a each have 21 absent CO₂ values and climate 4 has 41. The source clock uses the Stage I calendar date as the transplant proxy. The elapsed times agree with `DAS − Stage I DAS` at every crop observation. Weather alignment flags record complete-hour histories with and without the sampling day. The forcing output preserves partial days and the two separate definitions of climate completeness.

## Held-out results

| Scope | High-DLI observations | Conditional finding |
| --- | ---: | --- |
| Ripe fruit dry-matter content | 41 weekly bins across 6 cultivar × treatment series | The native F/B conversion of 5.6% underpredicts every cohort mean. Cohort MAE spans 3.97–7.46 percentage points against a 1.0-point tolerance. Equal-cohort bias is −5.71 points and RMSE is 5.73 points. The calendar shift and prior-range sensitivities retain the incompatible verdict. |
| Foliage area capacity | 132 paired observations across 22 groups | The largest group-median observed-to-bound ratios are 0.839 for whole-leaf dry weight and 0.629 for the blade-only sensitivity. Five individual points cross the whole-leaf bound. The cohort criterion detects no incompatibility. |
| Standing fruit capacity | 88 sampled plants across 15 groups | Three groups exceed even the next-day upper bound. Median shortfalls are 27 fruit per plant for `Dataset1a_Orange` on May 3, 80 for `Dataset1a_Red` on May 12, and 19 for `Dataset2a_Orange` on April 21, 2022. The component-only sensitivity adds `Dataset2a_Red` on April 21, whose next-day median shortfall is 39.5 fruit. |

All 84 stage V plants are outside the thermal forcing history. Another 19 observations have green-plus-ripe counts that disagree with the reported total, and their component sums are retained in the sensitivity. Destructive plants within dates are subsamples. The report uses counts, group ranges and sensitivity outcomes because the deposit does not provide repeated assay IDs, plot-level treatment replication or separately quantified meter uncertainty.

The seven temperature-only runs initialize the original 390 degree-day Twiggy profile. They use no management and no light to isolate slot issuance. The trial 2a parity run uses the same temperature sequence plus an overhead beam with the nominal 697 µmol m⁻² s⁻¹ and 14-hour photoperiod from Table 1, beginning at midnight by design. Issued slot counts and thermal ages match at every saved day. Its positive attached foliage rows reproduce 217.2114 cm²/g to a maximum coefficient readback error of 8.53 × 10⁻¹⁴ cm²/g. The minimum readback blade share is 0.75. These runs test fixed inventory capacity and the area equation. Absolute biomass and yield trajectories require cultivar-specific transplant state, independent mass boundaries, density and optical history, and a matched harvest export basis.

## Reproduce the accepted comparisons

Run with Python 3.11+ from the integrated repository with the common build manifests and independently reviewed contract in Git history. `--review-commit` identifies the recorded admission. The retained native output from the worker is in `E:/cropsim_wt/public-dwarf-engineering/out/dwarf-native-accepted`. The common F/B receipts and raw bundles are in the shared legacy output root used below. Both artifact sets have exact file identities in their receipts.

```powershell
$build = 'E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin'
$legacy = 'E:/cropsim_wt/public-engineering/out/public-validation/legacy-witness-final'
$review = '30131ee0bcaa1b74ffd8256c6a0497ffa718bc81'
python -m research.wave4.public_validation.dwarf.scenarios --extracted out/public-dwarf-source --out out/public-dwarf-scenarios
python -m research.wave4.public_validation.dwarf.native --scenarios out/public-dwarf-scenarios --build-root $build --out out/public-dwarf-native --review-commit $review
python -m research.wave4.public_validation.dwarf.evaluate --extracted out/public-dwarf-source --scenarios out/public-dwarf-scenarios --thermal out/public-dwarf-native --legacy $legacy --out out/public-dwarf-results
```

The working run used the accepted clean MSVC Release binary from native revision `93eee1d7aa49cd5258d836703181a02275f51895`. The scenario generator verifies the daily temperature input, and the scorer verifies the selected raw observations and native bundles against their manifests. The thermal slot and foliage witnesses and F/B conversion are recomputed from saved bundles before scoring.
