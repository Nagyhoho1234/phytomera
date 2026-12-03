# W4-88 retained development and standing-count evidence

The fixed Twiggy Red inventory could eventually issue at most **64 fruit per plant**. In the retained transfer runs it had issued **48, 61 and 52** by the next midnight of the three primary mismatch dates. The observed standing medians were **75, 141 and 71 fruit per plant**. Earlier fruit set within the existing inventory would leave median gaps of **11, 77 and 7 fruit per plant** even if every position were issued and every fruit remained attached.

| High-DLI Stage IV group | Primary plants | Median standing fruit per plant | Issued at previous / sampling / next midnight | Median excess at next midnight | Median excess over eventual capacity | Component-only plants / median next-midnight excess |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1a Orange, 3 May 2022 | 5 | 75 | 48 / 48 / 48 | 27 | 11 | 6 / 24 |
| 1a Red, 12 May 2022 | 5 | 141 | 58 / 58 / 61 | 80 | 77 | 6 / 85.5 |
| 2a Orange, 21 April 2022 | 6 | 71 | 48 / 51 / 52 | 19 | 7 | 6 / 19 |
| 2a Red, 21 April 2022 | 0 | — | 48 / 51 / 52 | — | — | 6 / 39.5 |

## Reconstruction

- The transferred native profile in the retained producer `93eee1d7aa49cd5258d836703181a02275f51895` has main-axis truss sites at ranks 6–10 and one at rank 4 on each of branch axes 1, 2 and 7. The native issuance and validation limit is eight fruit positions per truss. All eight sites are already present across each primary group's three-midnight window. The product of the eight distinct sites and eight positions gives the eventual fixed-inventory ceiling. [Native development code](../../core/src/sim/w4_plant.cpp)
- Independently decoded 539 snapshots in eight retained bundles. At every day, distinct fruit IDs and truss-position identities matched the issued-slot registry, including any zero-mass or previously removed fruit records. For the 53 trial-2a snapshot pairs, dark and lit runs agreed on the plant thermal age and issued count. Their cumulative gross inputs were 0 and 54,799.071 mg CH₂O. That control verifies the implemented issuance sequence for this forcing. [Frozen thermal receipts](../../examples/research/public_validation/dwarf/thermal_receipt.json)
- The source's standing count is ripe plus green fruit per destructive plant. The primary analysis requires agreement with any reported total. Harvest and damaged-fruit fields are outside that observation operator. The historical threshold requires at least three eligible high-DLI plants in a cultivar/folder/date group and a median of observed standing minus next-midnight issued counts of at least one fruit per plant. All three primary groups pass the mismatch threshold with the component-only sensitivity as well. The fourth crossing depends on reinstating the six 2a Red rows that disagree with the reported total. [Frozen admission](public_validation/DWARF_ADMISSION.md) · [Frozen W4-74 decision](W4_MODEL_CORRECTION_LEAF_COUNT.md)
- Calendar dates and reported days after sowing reproduce the elapsed days from the Stage-I proxy. The midnight snapshots use complete 24-hour temperature means in °C, integrating from the Stage-I midnight through each preceding calendar day. The next-midnight sensitivity includes the full sampling date. The legacy opening profile has thermal age 390 °C d, three true-leaf records and two cotyledons, a transferred initialization design. The chamber trial defines transplant by seedling development, and its Stage IV describes the start of fruit harvest at population scale. [Companion methods, physical pp. 5–6, Tables 1–3](https://doi.org/10.1016/j.biosystemseng.2026.104439)

## Source populations and exposure

| Population | Plants / groups across source roles | High-DLI plants / groups |
| --- | ---: | ---: |
| All post-Stage-I observations | 300 / 50 | 132 / 22 |
| Primary standing-count chronology | 197 / 34 | 88 / 15 |
| Standing-count chronology using components alone | 216 / 36 | 96 / 16 |
| Direct static area and leaf dry-mass pairs | 299 / 50 | 132 / 22 |
| Static pairs after excluding discrepant aboveground dry totals | 275 / 46 | 126 / 21 |

The 165 Stage-I rows remain initialization-only. They contain 82 exact biological signatures, 36 shared between source roles. These signatures document repeated source records. Plants sampled destructively on the same date are subsamples. The original source roles distinguish calibration/adaptation folders 1–4 at 17.5 mol PAR m⁻² d⁻¹ from challenge folders 1a–3a at 35.1 mol PAR m⁻² d⁻¹. Both roles have prior analyst exposure. The register contains 14 dwarf cultivar/folder cohorts, two Hoogstraten fruit waves, one Leuven leaf cohort and six Axiany compartments. All **23** are exposed and **zero** are newly blind. [Exposure register](../../research/wave4/model_correction/contracts/exposure-v1.json)

The 84 Stage-V plants in 14 cultivar/folder groups fall outside the complete temperature history. The component-only sensitivity restores 19 contradictory reported fruit-count totals, eight from the high-DLI role, after the chronology screen. Static area retains eligible same-row pairs, including 36 high-DLI Stage-V plants. Of 282 complete aboveground dry-component and reported-total records, 25 sums differ by more than 0.6 g per plant, with a maximum difference of 14.95 g per plant. The CSV and README-swapped fruit dry-weight interpretations yield 48 and 22 dry-over-fresh contradictions, respectively. Raw values and both count populations remain available in the frozen evidence. [Source audit](../../examples/research/public_validation/dwarf/source_audit.json) · [Frozen residuals and sensitivities](../../examples/research/public_validation/dwarf/details.json)

## Observation and inference boundary

Righini et al., *Dwarf tomato trials in a research vertical farm facility: climate, yield and crop related data*, 4TU v1, CC BY 4.0, provides the crop and climate rows. The deposit's *Data description* distinguishes ripe, green and damaged counts and reports aggregate fruit truss count and mean fruit per truss (physical p. 4). Its fruit-class DW heading/description ambiguity is on physical p. 5. The separate companion paper, *A validated climate-crop model for the prediction of yield of dwarf tomatoes in Controlled Environment Agriculture*, supplies cultivar and chamber context. F12414 Red plum and F13469B Orange cherry are determinate cultivars. [4TU deposit](https://doi.org/10.4121/1ab846cb-c590-4220-9da7-f17e2217f96c.v1) · [Companion paper, physical pp. 5–6, Tables 1–3 and pp. 16–17, Appendix B](https://doi.org/10.1016/j.biosystemseng.2026.104439)

In the five eligible 1a Red plants the aggregate truss count ranges from 13 to 26, and the reported average ranges from 9 to 11 fruit per truss. Those fields lack tagged truss identities and a documented matching denominator for the standing-count fields. They provide context for the mismatch. The standing counts constrain the minimum issued fruit inventory required by the sampling date. They leave the opening state, branching, truss appearance, set and retention effects unidentified.

Predictive phenology admission requires cultivar-linked opening shoot and node state, sowing, emergence and transplant clocks, and continuous measured drivers through the evaluation dates. It also requires linked plant, shoot, node, truss and fruit identities with dated appearance, anthesis, set, ripening, abortion, shedding, removals and harvest. The observation protocol must define the counted stock and management exports through time. Aggregate source rows and separately sampled cohorts provide no such linked trajectories. Replaying a prescribed date establishes conditional inventory behavior. Independent predictive admission requires trajectories whose timings were withheld from schedule construction and parameter selection, together with a separately admitted observation mapping and evaluation. The retrospective transfer mismatch grants no predictive phenology, default-profile correction, W4-75 or original BIO admission.

## Reproduce the audit

Run from the software repository root with Python 3.10+ and `tar` with 7z support, such as Windows inbox `tar.exe`. The two directories below are the retained inputs. The program resolves immutable Git blobs, verifies all four source files and 42 archive members, verifies the eight scenario/bundle pairs and reconstructs the source operands without importing the earlier scorers. It then compares with the frozen W4-72 and W4-74 operands.

~~~powershell
$source = 'E:/Paradicsom_fejlődés/literature/work/w4_public_dataset_audit_wholeplant_2026-12-03'
$thermal = 'E:/cropsim_wt/public-dwarf-engineering/out/dwarf-native-accepted'
python research/wave4/development_topology/evidence_audit.py --source-dir $source --thermal-dir $thermal --check
~~~

Use `--out` with a fresh file path to write a new audit. The machine-readable audit records the SHA-256 identities, full Git revisions, sample locators, exclusion reasons and primary crossing operands. [Audit JSON](../../research/wave4/development_topology/evidence_audit.json) · [Audit program](../../research/wave4/development_topology/evidence_audit.py)
