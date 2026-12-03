# W4-71 public dataset admission

W4-71 records which observations can test an existing native component, the numerical criteria for those tests, and which questions the deposits leave open. W4-72 owns execution, discrepancies and independent result review. The previous W4-70 inventory established availability. The controlled depth-5 experiment established numerical behavior under prescribed forcing. Neither supplies a biological reference value for these observations. [Inventory](W4_WHOLEPLANT_DATASET_CANDIDATES.md) · [Controlled experiment review](../handoffs/W4_CONTROLLED_DEPTH5_SCIENCE_REVIEW.md)

## Measurement and evaluation units

| Source | Evaluation unit and split | Admitted use |
|---|---|---|
| Leuven tomato leaves, 2021 | 51 leaves, 13 plant-by-date groups and four dates in one greenhouse. All 51 reserved for evaluation. | Conditional upper bound on blade area given the reported total dry weight. |
| Hoogstraten tomato fruit, 2020 | 166 complete destructive samples in two anthesis waves. June wave, 82 samples on seven dates for diagnostics. September wave, 84 on seven dates held out. | Generic maximum diameter and reported whole-fruit dry weight, each conditional on the same fruit's measured fresh weight. |
| Dutch dwarf tomato growth and harvest | F13469B Orange and F12414 Red assessed separately. Folders 1 through 4 retain calibration/reference roles. 1a through 3a provide six held-out cultivar-by-treatment cohorts. | Fixed ripe-fruit dry fraction and conditional capacity checks on foliage area and fruit counts. |
| Axiany quality, Bleiswijk, 2020 | Eight batch-summary dates in each of six managed compartments. Six measured dry fractions in the reserved Reference compartment. | Transfer of one existing generic whole-fruit dry fraction to Reference. Preserve all 48 summaries for extraction. |

The two Belgian collections use separate years, sites and tissues from one versioned deposit. They do not measure a joint source-to-sink budget. The Hoogstraten dry-weight, Axiany dry-fraction and Dutch dwarf dry-fraction tests all exercise the same generic 0.056 conversion. A successful check in any one would apply only to its stated cohort and material. Known inventory values made these unfitted comparisons unblinded. Retain the immutable raw rows, source hashes and exclusion counts. [Belgian deposit v1](https://doi.org/10.17632/9hyv69sm82.1) · [Axiany deposit v2](https://data.4tu.nl/articles/_/12764777/2)

### Leaf area

The Twiggy Red fixed area coefficient operates on whole-leaf structural mass. Report excess over the largest area compatible with observed total dry weight in m². Preserve both whole-leaf and complete-blade cases, one or two surfaces, rounding and the adverse 10% stress assumptions. Replicated conditional excess must persist above 1e-12 m² on at least two plants and two dates under the most permissive bound and when DAP 71 is excluded. Its twelve letter-coded leaves have a tissue-identity ambiguity in the companion workbook. The test can challenge transfer of the fixed rule only if the weighed tissue covers the observed blade area. It cannot establish a predictive pass, even if all observations fit inside the bound. [Leaf contract](public_validation/LEAF_ADMISSION.md) · [Extraction and scoring specification](../../research/wave4/public_validation/contracts/leaf.json)

### Fruit size and dry mass

Use the 166 complete triplets from 429 destructive sample records. Retain separate counts for 199 diameter/FW-only records and 64 without measurements. The two CSVs repeat the workbook. Use date groups for error summaries and preserve zones within dates. For diameter, the held-out criteria are date-balanced MAE ≤5 mm, absolute date-balanced bias ≤3 mm and ≥80% within the 75-g fresh-mass support. For dry weight, MAE ≤0.5 g and absolute bias ≤0.3 g. Report clipped/extrapolated cases, per-date and zone diagnostics, row-pooled RMSE and leave-one-date-out sensitivity. The 0.047 and 0.065 dry-fraction endpoints are fixed sensitivities. No Belgian parameter fitting is admitted. Missing cultivar, geometry, composition and sample histories limit the claims to the fixed conditional transfers. Internode allometry, fruit transport and longitudinal development remain outside these tests. [Fruit contract](public_validation/FRUIT_ADMISSION.md) · [Extraction and scoring specification](../../research/wave4/public_validation/contracts/fruit.json)

### Axiany laboratory quality

Verify the fixed dry fraction on positive ripe fruit in an actual F/B native witness. Compare its percentage-point prediction to the six available Reference percentages, weighting dates equally. MAE ≤1 percentage point and maximum absolute error ≤2 percentage points are the prospective criteria. The crop was Axiany grafted on Maxifort. Keep the published aggregate DMC and the earlier KASPRO-INTKAM yield comparison outside the six observations. The other compartments supply description, with TheAutomators also implicated in earlier model comparison work. All six compartments lack dry-matter reports on the first two dates. No individual variance, replicate treatment effect or chronological mass prediction can be inferred. Hold laboratory mean fruit FW pending matched selection, harvest timing, management and forcing. Preserve Brix, acidity, juice, bite and flavour for audit. They require separate observation operators. [Axiany contract](public_validation/AGC_ADMISSION.md) · [Extraction and scoring specification](../../research/wave4/public_validation/contracts/agc.json)

### Dwarf tomato growth and harvest

Retain the published calibration/reference role of the four 17.5 mol m⁻² d⁻¹ folders and evaluate transfer only in the three 35.1 mol m⁻² d⁻¹ folders. Preserve cultivar, trial, date and destructive sampling group. Of 465 crop records, 165 Stage I rows contain only 82 distinct biological signatures, including 36 shared between roles. Exclude every Stage I record from scores. The remaining 300 crop records supply the eligibility pool. Fourteen calendar series do not represent fourteen independent climate histories. [4TU deposit v1](https://doi.org/10.4121/1ab846cb-c590-4220-9da7-f17e2217f96c.v1) · [Study](https://doi.org/10.1016/j.biosystemseng.2026.104439)

For ripe-fruit dry fraction, group distinct eligible fractions by cultivar, treatment and calendar week, with a second weekly origin as sensitivity. The frozen target is MAE ≤1 percentage point within **each** held-out cultivar-by-treatment cohort. For foliage, compare observed area with the upper bound implied by all observed leaf dry matter being structural, including the complete-blade sensitivity. Flag an eligible held-out group of at least three plants if the median area-to-bound ratio exceeds 1.05 under the permissive tissue mapping. For fruit capacity, compare standing green plus ripe counts with all native fruit identities issued by the sampled date. The robust criterion is a held-out group of at least three plants whose median exceeds the one-day-later native ceiling by at least one fruit. Preserve nominal, tissue-sensitive and clock-sensitive cases, all denominators and missing groups.

Keep daily temperature replay within full measured hourly coverage. All 14 terminal crop observations by cultivar and trial fall beyond it. Conditional static mass/area and weekly assay calculations do not require a crop trajectory. Of 282 complete rows with organ and reported aboveground DW, 25 differ from their component sum by over 0.6 g, with a maximum absolute discrepancy of 14.95 g. Preserve both fields and the fruit-class label ambiguity. Hold class-specific dry mass, cumulative yield dynamics, full growth trajectories and whole-plant physiology. [Dwarf contract](public_validation/DWARF_ADMISSION.md) · [Extraction and scoring specification](../../research/wave4/public_validation/contracts/dwarf.json)

## Freeze and review record

The original profiles and their defaults supply all tested parameters. No endpoint authorizes fitting to a reference or held-out group, choosing a sensitivity coefficient by its score, or promoting a profile. Instrument uncertainty is unreported for several measurements. The thresholds above are design criteria. The endpoint contracts define the reporting units, group weights, missing-data behavior, sensitivity branches and dispositions.

| Scope | Author commit | Independent admission commit |
|---|---|---|
| Leuven leaf | 4e0788ecb77f40f364dec3ba8afa6ecbd6bdbdb1 | af754c222ea419d012f8c812f6953218c710cffc |
| Hoogstraten fruit | 593be81ec118ffc5fea70c8109933df3d4782d71 | a4d6f2574790c7fa4cadf73da748cec0f9c72c96 |
| Axiany quality | 0b9b591f57e67cae84eb7a0941e8c01a0fde8c61 | cf9c0832b0eb5fa40645a337e5efd79e65a192bd |
| Axiany source-methods addendum | a16c0c19ba938cce0c80d88fadef0e9836ba1f07 | 5a81a72aa7df67bc0be6875a2cab27d447a7cc7d |
| Dutch dwarf tomato | d38631169bc4399efaba2d02427eed19b6215d0b | 30131ee0bcaa1b74ffd8256c6a0497ffa718bc81 |

**W4-71 is complete for the four reviewed sources.** Each decision specifies the comparisons W4-72 may execute and the endpoints held for missing measurement or model support. Whole-plant prediction, the earlier Twiggy empirical gates and BIO promotion retain their own evidence requirements. The separate custody audit records archive identity, coefficient lineage, cohort reuse and calibration exposure. [Independent admission review](../handoffs/W4_PUBLIC_DATASET_ADMISSION_REVIEW.md) · [Provenance and independence](public_validation/PROVENANCE_INDEPENDENCE.md)
