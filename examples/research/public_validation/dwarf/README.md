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

The seven treatment climates produce 14 cultivar × treatment series. Stage I profiles have 165 records, 82 exact groups and 83 repeated copies. Thirty-six exact groups appear under both source model roles. All Stage I rows are marked `initialization_only`. Subsequent sampling has 300 plants across 50 destructive date cohorts. Sample numbers restart across cohorts. The 200 production rows are cultivar × experiment treatment summaries. The paper's low-DLI adaptation/calibration and high-DLI validation roles are retained even though CropSim has not been fitted to these data.

The all-member audit finds 282 records containing the five aboveground components and a reported total. Twenty-five stated totals differ from the displayed component sum by over 0.6 g. The maximum difference is 14.95 g in `Dataset1_Red`, July 5, 2022, sample 5. This extraction covers all 14 crop tables and updates the narrower historical count of 150 complete rows and 13 differences. The archived totals and components retain their reported values. Nine dry cumulative decreases are preserved in six production files. The audit also preserves 28 negative dry-mass cells.

Neither fruit DW label hypothesis is consistent throughout the deposit. Forty-eight class comparisons yield dry weight above corresponding fresh weight under the CSV headers, spread across the six 2021 files. The swapped README descriptions produce 22 across seven 2022 files. Cumulative PAR units differ between the README and CSV. CSVs also list 24.2 plants/m² for the middle density, compared with 24.9 in the companion paper. These fields are kept as deposited.

Every final crop cohort and 27 production dates extend beyond its climate series. The archive has no missing internal timestamps or temperatures, while climate 3 and 3a each have 21 absent CO₂ values and climate 4 has 41. The source clock uses the Stage I calendar date as the transplant proxy. The elapsed times agree with `DAS − Stage I DAS` at every crop observation. Weather alignment flags record complete-hour histories with and without the sampling day. The forcing output preserves partial days and the two separate definitions of climate completeness.
