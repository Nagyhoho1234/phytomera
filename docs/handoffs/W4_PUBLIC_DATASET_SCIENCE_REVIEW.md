# Independent scientific review of the public measurements

**Accept W4-72's numerical results for the seven admitted component comparisons in final report integration `973835a905acc75a6611a1c4cb98c69daa84e17d`.** Five transfers failed their frozen tests. The Leuven leaf screen was inconclusive and the Dutch foliage screen detected no incompatibility. No endpoint establishes positive predictive validation of whole-plant growth. All coefficients are unchanged. The review reconstructed source rows from the three retained archives and read native saved outputs directly. Independent calculations did not import the endpoint extractors, scorers or witness helpers. [Frozen decisions and source identities](W4_PUBLIC_DATASET_ADMISSION_REVIEW.md) · [Consolidated admission](../science/W4_PUBLIC_DATASET_ADMISSION.md)

## Outcomes and uncertainty

| Held-out or evaluation target | Independent result | Disposition |
|---|---|---|
| Leuven leaf area upper bound | Of 51 leaves, 50 exceed the one-surface, whole-leaf raw bound. In the most permissive stressed case, nine exceed it across three plants, all at DAP 46. Omitting DAP 71 retains nine of 39, still at one DAP. | Inconclusive. Two dates were required. |
| Hoogstraten maximum diameter given FW | Fall wave, 84 fruit, seven dates. Date-balanced MAE **7.822 mm**, bias **−7.351 mm**, pooled RMSE 10.305 mm. Only 22/84 fall in the model's ≤75 g range. | Fail on MAE, bias and size coverage. |
| Hoogstraten total fruit DW given FW | Same fall fruits. Date-balanced MAE **0.900 g**, bias **+0.331 g**, pooled RMSE 1.490 g. | Fail on MAE and absolute bias. |
| Axiany Reference fruit DMC | Six dates in one compartment. Bias **−3.408**, MAE **3.408**, RMSE **3.445**, maximum absolute error **3.990** percentage points. | Fail on MAE and maximum error. |
| 4TU ripe-fruit DMC | Six high-DLI cultivar–trial groups, 41 Monday-based group-weeks. Cohort MAEs range from **3.971 to 7.456 percentage points**. | All six fail the 1-point limit. |
| 4TU foliage area capacity | 132 high-DLI plants in 22 destructive-sampling groups. The largest group-median observed-to-bound ratio is **0.8390** for whole leaves and **0.6292** for the blade-only sensitivity. | No detected incompatibility with the generous bound. |
| 4TU standing fruit capacity | 88 high-DLI plants in 15 covered groups. Three groups' median standing counts exceed even the next-day cumulative issued inventory, by **27, 80 and 19 fruit per plant**. | Fail under the transferred transplant, topology and clock. |

### Fixed component operators

I verified the shared native F/B/S bundles against their receipts. Each contains 5,243 positive fruit-frame records. F and B reproduce the template's 0.056 dry/fresh factor. In F all 1,372 ripe frame records give 5.6%. S reproduces its capped-radius calculation over a realized 0.0000974–8.61 g. These are repeated simulation frames, and the S probe's realized range is narrower than its 75 g reference. Observational calculations apply the unchanged conditional formula using the measured FW. They do not predict the measured fresh mass or the harvest timing.

The archive's Belgian fruit workbook reproduces all 332 signed residuals across both waves. In the held-out wave the 22 fruit within mass support occupy only three of seven dates. Their diameter MAE is 1.187 mm and DW MAE is 0.333 g. On the full held-out wave the prior-endpoint DW MAEs are 1.178 g at 0.047 and 1.365 g at 0.065. On the restricted subset these are 0.674 and 0.353 g. Neither a subset nor a new coefficient replaces the frozen full-wave test. [Fruit results and sensitivities](../../examples/research/public_validation/fruit/README.md)

For AGC, direct archive values on the six eligible Reference dates are 9.59, 8.79, 8.74, 8.14, 9.32 and 9.47%. Default prediction-minus-observation residuals are −3.99, −3.19, −3.14, −2.54, −3.72 and −3.87 percentage points. The sensitivity MAEs are 4.308 and 2.508 points at 4.7 and 6.5%. All twelve reported summary metrics match the independent calculations. Repeated laboratory dates cannot identify independent treatment effects or individual-fruit variability. [AGC results](../../examples/research/public_validation/agc/README.md)

The MSVC and Clang DAT0/DAT1 foliage witnesses each reproduce 2.172114 × 10⁻⁵ m²/mg on ten positive foliage records. I recomputed all 612 workbook-derived Leuven cases, including stress adjustments, signed observed-minus-upper residuals, and both date selections. The robust equal-plant mean positive excess is 0.000666970 m², or 0.000867061 m² without DAP 71. The maximum is 0.00823107 m². An exceedance tests a necessary condition under the specified tissue and surface conventions. A nonexceedance does not identify structural mass. The leaf CSV carries the test's observed-minus-upper sign, while the common report uses predicted minus observed. [Leaf results and residual definitions](../../examples/research/public_validation/leaf/README.md)

### Dutch chamber trials

I checked 96 Monday-based harvest-week values, 299 area/DW pairs and 197 standing-count records across both source roles. The common output's 261 high-DLI residuals match the detailed operands, using predicted minus observed. The frozen diagnostics report observed minus capacity. Primary harvest DMC MAEs, Orange then Red, are 3.971 and 5.431 points for 1a, 5.186 and 5.900 for 2a, and 6.293 and 7.456 for 3a. Both week-start conventions and the 4.7%, 5.6% and 6.5% predictions reproduce the delivered group bias, MAE and RMSE. The published weekly percentages provide no individual assay variance. [Dwarf results and frozen inputs](../../examples/research/public_validation/dwarf/README.md)

For every modeled day I rebuilt the mean from the 24 source temperatures, aligned to the Stage-I specimen date. In all seven thermal runs, every snapshot's cumulative fruit IDs equal the summed issued truss slots. The 2a lit control matches the dark run's entire 53-snapshot count sequence. Stage V remains outside the covered chronological window. These checks do not use the dark control's masses.

| Stage-IV group | Validated count rows | Median excess at sampling midnight | Median excess at next midnight | Next-midnight median when discrepant total rows are retained |
|---|---:|---:|---:|---:|
| 1a F13469B Orange, 3 May 2022 | 5 | 27 | 27 | 24.0 (6 rows) |
| 1a F12414 Red, 12 May 2022 | 5 | 83 | 80 | 85.5 (6 rows) |
| 2a F13469B Orange, 21 April 2022 | 6 | 20 | 19 | 19.0 (6 rows) |

The primary eligibility rule requires the ripe-plus-green count to agree with the reported total where present. The component-only sensitivity restores one conflicting row to each of the two 1a groups and preserves all raw fields. The three failures persist. The high-DLI groups share chamber conditions within cultivar pairs. Thresholds, commercial template transfer, and initial thermal age are design choices. This evidence does not distinguish an incorrect transplant age from a cultivar-specific capacity difference.

## Tested revisions and independent replay

The frozen admission aggregate is `79d5978`. Tested author revisions are `a71d8a8` for Axiany, `dee5289` for Belgian fruit, `498df57` plus `c1004fe` for Leuven, and `1d39d02` for 4TU. The aggregate reporting tree at the revision above contains all four results. Native producer `93eee1d` produced the pinned bundles. The endpoint READMEs give the versioned production replays. The local independent scripts consume the archives, native bundles and results. Run in `E:/cropsim_wt/public-admission-review`:

```powershell
python -X utf8 out/public-science-review/components.py
python -X utf8 out/public-science-review/dwarf.py
```

Independent script SHA-256 digests are `ae4ae5d1270d4aea995be818a58f7c8785b3d652ce8f2d35ec5997e3d88b64a8` and `ee21cf4107b84525b3924d4446d41f6718a3c95d4a176432a100c179edeffb1`, respectively. No response was fitted to these errors. The records supply neither matched structural stocks nor a full source-to-sink budget, grade-matched marketable yield, sweetness physiology or species-wide accuracy.

## Final report readback

The reviewed numerical operands are at `f4cb7b19d05a590cc260dca00467e3e0cfae6884`. I checked the integrated report at `973835a905acc75a6611a1c4cb98c69daa84e17d` against those frozen operands. The individual result JSON, details, signed residual CSV, sensitivity files and contracts have identical Git content at both revisions. Each complete embedded result object equals its standalone JSON in the final tree. The report includes all four sources and 650 common-format residuals (51 Leuven, 332 Hoogstraten, 261 dwarf and six Axiany). The additional 612-row Leuven sensitivity CSV and low-DLI diagnostics remain accessible through the source artifacts. The updated dwarf account distinguishes the three primary next-midnight shortfalls from the reinstated-row sensitivity. [Final machine report](../../examples/research/public_validation/report/results.json) · [Local HTML report](../../examples/research/public_validation/report/index.html)
