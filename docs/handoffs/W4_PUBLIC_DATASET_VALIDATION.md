# W4 public dataset validation

Completed on 3 December 2026 for the seven admitted component comparisons. The user authorized W4-71 and W4-72 and orchestration-only execution. This track started from clean main `0a547c6d2e95be4ea408cf3a23ab2fdb4bd7aac9` in branch `work/public-dataset-validation`, worktree `E:/cropsim_wt/public-dataset-validation`. All contracts, extraction, analysis scripts, adapters, scenarios, tests and report generation were delegated. Twelve subagents were used at peak, including independent scientific and engineering reviewers; no descendants were spawned.

## Results and supported scope

[Open the local HTML report](../../examples/research/public_validation/report/index.html), [machine-readable results](../../examples/research/public_validation/report/results.json), and [reproduction manifest](../../examples/research/public_validation/report/report-manifest.json). The report contains four source envelopes and 650 common residual rows. Endpoint directories also retain detailed original-unit residuals, raw-field locators, eligibility/exclusions, grouping and sensitivity calculations.

| Admitted comparison | Evaluation group and result | Verdict |
|---|---|---|
| Leuven leaf area upper bound | 51 leaves, 13 plant/date groups; nine exceed the most permissive stressed bound, all at one DAP. Excluding DAP 71 gives nine of 39, still one DAP. | Inconclusive under the frozen two-date repetition rule. |
| Hoogstraten maximum diameter given FW | Fall holdout: 84 fruit, seven dates. Date-balanced MAE 7.822 mm, bias -7.351 mm; only 22/84 within 75 g support. | Fail on error and support. |
| Hoogstraten total fruit DW given FW | Same holdout. Date-balanced MAE 0.900 g and bias +0.331 g. | Fail on both criteria. |
| Axiany Reference fruit DMC | Six dates from one managed crop. MAE 3.408, RMSE 3.445 and maximum error 3.990 percentage points at fixed 5.6%. | Fail; preset 4.7%/6.5% sensitivities also fail. |
| Dwarf ripe-fruit DMC | Six high-DLI cultivar/trial groups, 41 weekly bins. Cohort MAEs 3.971-7.456 percentage points. | All six fail; calendar and prior-range sensitivities retain failure. |
| Dwarf foliage area capacity | 132 high-DLI plants in 22 groups. Largest conservative group-median observed/bound ratio 0.6292. | No detected incompatibility with the generous bound; no predictive pass. |
| Dwarf standing fruit capacity | 88 high-DLI plants in 15 covered groups. Three primary groups exceed even next-day capacity by medians of 27, 80 and 19 fruit per plant. | Fail under the transferred transplant/topology/clock. |

Five transfers failed. The leaf screen is inconclusive, and the dwarf foliage screen detects no incompatibility. These are unfitted conditional transfer tests. Measured fresh mass conditions fruit diameter and total dry-mass conversions. Measured total leaf dry mass supplies only a tissue-conditional structural upper bound. Dwarf issued fruit counts bound standing counts only under the frozen transplanted clock and topology. No result validates a complete physiological trajectory, sweetness or transport fluxes, and no BIO promotion follows.

[Admission](../science/W4_PUBLIC_DATASET_ADMISSION.md) freezes the source-specific decisions. [Independent admission review](W4_PUBLIC_DATASET_ADMISSION_REVIEW.md) identifies author/reviewer commits. [Independent science review](W4_PUBLIC_DATASET_SCIENCE_REVIEW.md) reconstructs all seven outcomes directly from archives and native outputs, without importing the endpoint implementations. [Engineering review](W4_PUBLIC_DATASET_ENGINEERING_REVIEW.md) records independent custody, negative probes, tested revisions and exact replay.

## Preserved evidence and remaining gaps

Raw observations remain immutable in the retained literature archives. No native physiology, coefficients, F/B/S defaults, controlled cases, tolerances, Unity, canonical binaries or experiment worktrees changed. The accepted native producer remains `93eee1d7aa49cd5258d836703181a02275f51895`; later adapter/integration commits are not native binary revisions.

The full 14-table dwarf audit corrects the narrower historical count: 282 complete five-component-plus-total records, 25 discrepancies over 0.6 g and a maximum 14.95 g. Both fruit-DW class mappings have contradictions. All 165 Stage-I records are excluded from held-out scores; 36 distinct seedling signatures cross the published source roles. The 84 terminal plant rows lack chronological forcing coverage. No imputed forcing or corrected totals are used. Primary count groups exclude reported-total disagreements; the component-only sensitivity restores those records. The README's preliminary sensitivity medians were corrected to the primary 27/80/19; machine results were already correct.

Full growth and yield trajectories require matched cultivar initialization, mass boundaries, density and optical/management history. AGC chronological mean fruit FW additionally requires the laboratory harvest/grade/sample match. Brix, acidity, flavour, firmness, juice recovery and full-fruit transport lack admitted native operators. Whole-stem pairs do not establish ranked internode allometry. Original W4-30/31, W4-33, W4-68/69 and source-specific exact-replay gates retain their own requirements. No fitting was undertaken, and evaluated holdouts must not be used to tune a profile and then presented as new independent validation.

Preserve these full native-output directories and the external source archives; compact committed receipts alone do not replace them:

- `E:/cropsim_wt/public-engineering/out/public-validation/legacy-witness-final` (three F/B/S native bundles, about 45.3 MB).
- `E:/cropsim_wt/public-leaf-engineering/out/public-validation-leaf-native` (MSVC/clang DAT0/1 evidence).
- `E:/cropsim_wt/public-dwarf-engineering/out/dwarf-native-accepted` (seven temperature controls and one lit parity, about 45.4 MB).
- `E:/Paradicsom_fejlődés/literature/work/w4_public_dataset_audit_wholeplant_2026-12-03`, `fruit_dataset_audit`, and the NOW-recovered `agc_public_validation_now` paper.

The dwarf lit control matches the dark control's entire issued-slot sequence, while its source flux differs. The dark controls' biomass is not a physiological prediction for the trial. Actual saved scenarios, source/build hashes, commands, streams and snapshots are independently checked. The dwarf replay wrapper was hardened to inherit process-scoped Windows error-dialog suppression; child-mask/parent-restoration and failure-path probes passed. Existing scientific receipts and result bytes are unchanged. No native build or depth campaign was started. At most two bounded dataset native slots were allocated, with serial launches per slot, and free RAM remained about 100 GiB; the Unity coordinator retained its own application/GPU/build ownership.

## Verification and reproducibility

Use the [top-level replay guide](../../examples/research/public_validation/README.md) and each endpoint README. Inputs, builds, coefficient lineage, source/reviewer admission commits and report tool files have separate frozen manifests. The report pins endpoint evidence snapshot `f4cb7b19d05a590cc260dca00467e3e0cfae6884` and report tooling snapshot `c799f94bb1b28d3c7ea793391d120b0527cb500b`. Independent scientific acceptance commits are `d045b89` and `2df50e2`; the latter verifies the published report at integration `973835a905acc75a6611a1c4cb98c69daa84e17d`.

Root ran the final integrated seven-module suite with every retained archive/native fixture enabled: **47/47 passed, no skips, 5.345 seconds**. Log `out/public-validation-integration/final-tests.txt`, SHA-256 `aa0fb5aac625d1dda74bf2287fb6983c0a783810894f118402a004f7f7a846fa`. Independent engineering replay also passed 47/47. Negative probes cover altered contract/native bytes, wrong revisions, invalid output roots, malformed/duplicate JSON and ZIP members, nonfinite values, and real Windows junction escape. The report's 24 relative links resolve.

Root rebuilt the report with its pinned revisions and published link directory into `out/public-validation-integration/report-final-replay`. All three files match the committed report byte for byte:

| Artifact | SHA-256 |
|---|---|
| `index.html` | `1ba52fbe7db07588c7ef2d1b1d6088ff6c8d11cc640ca3634efaf8fadadf4180` |
| `results.json` | `663c8f6cbcc83248045b7b4f59268713b17bd4877b2d7882db88db3fdad12bc1` |
| `report-manifest.json` | `09c11a469515f985b77e4f8b6acb37703c4c05f2dcfce49a3dff49f921b80667` |

## Integration handoff and proposed roadmap transitions

The Unity coordinator is the sole shared-main and shared-roadmap writer. This track edits only new `research/wave4/public_validation/`, `examples/research/public_validation/`, dataset admission/provenance science documents and its handoffs. It has not edited main, shared roadmap JSON/HTML, master plan/ledger/startup or root execution status. The exclusive external inbox is `E:/cropsim_coordination/public-dataset-status.md`; it records this same status and the final branch tip. No dataset worker or native job remains assigned after delivery.

Propose these exact narrow shared transitions, for the Unity coordinator to integrate after reviewing the clean branch:

- **W4-71 planned → accepted.** Four sources have independently reviewed endpoint-specific schemas, mass/measurement mappings, groups, source roles, exclusions, uncertainty, numerical criteria and immutable manifests. Full-trajectory and unsupported quality endpoints remain explicitly held in the admission register.
- **W4-72 planned → accepted.** Seven admitted conditional component comparisons were implemented, run and independently audited: five failed transfers, one inconclusive screen, and one no-incompatibility capacity screen. Report, original-unit residuals, frozen native/data custody and reproducible commands are delivered. Acceptance concerns the completed bounded evaluation, not a model-validation pass.
- **No other roadmap or BIO promotion transition.** Keep W4-30/31 and W4-68/69 gates unchanged. W4-70 remains accepted inventory.

Integrate `work/public-dataset-validation` as a clean branch merge, retaining the author/reviewer Git objects referenced by the manifests. The final inbox gives the exact delivery tip. The ordered implementation/acceptance commits preceding this final handoff are listed below.

```text
0247d8820f09a0d31c6d9cf3fbedfe83046ca6f8 Read literal cells from verified XLSX workbooks
14d7232fb354c6a9c5c94f39bb10f05b3a914b7c Freeze Leuven leaf area upper-bound transfer screen
6b74e6375683e97443cd737c0fa26642c4b0e55e Pin public validation input and native runtime bytes
e7316edda515607d60d2749c54e32001accb4b5f Freeze Axiany quality extraction and fixed fruit dry-fraction transfer test
f16b327f0db4d829803482bb28d0f786cd51e92b Admit conditional Leuven leaf area transfer screen
973853ef0f10089f0fb55b9e082d4cb850fd1bb0 Freeze Hoogstraten paired fruit component admission and transfer criteria
52951940e68b5859742e5c79a2b77bf951ee3a59 Verify and extract six Axiany fruit quality series
d5b61705ce3fc7e5f60d3a4896f785e37dfd38a4 Admit fixed Hoogstraten fruit component tests
a6a606ad7f2aab4305630b09b0036285134bb9de Admit fixed Axiany ripe fruit dry-fraction transfer test
78a51aed2b6ff170582475d459e880d930518de4 Verify F B S operators against accepted native output
1204452f2ebcf180534cbeade65a9f44a5e563e3 Document Hemming primary crop methods and previous yield-model calibration
a422ad109e98dbee67d3142f77a4ebb2f3174c73 Freeze and audit 4TU dwarf tomato source extraction
034e6f47a40b46cbefb37f365ace2614a0554a92 Verify recovered Axiany primary study and update admission receipt
b6fb8dcdd23437f29f5945c45adae248f0097aa9 Freeze dwarf tomato chamber admission and conditional transfer tests
c1f4c355faee5acd433a12c30207843471d80ba4 Audit public tomato data custody and experimental independence
d67d89945612bf0afc720a7932ab9751c3678474 Evaluate the admitted Axiany dry-matter fraction transfer
60b1c5b342b0262a28e0492a32f2c73d62563fe8 Admit three bounded 4TU chamber transfer endpoints
233a99ac734bf7b44c7577dbd3b21ffdd88b43ba Consolidate four independent public dataset admission decisions
b4f2531c96297afc83faa69ca39e59bfe069dbd4 Evaluate frozen Hoogstraten fruit component transfers
e2ef61ff828f50805b7a2958a00f8e7198ed54bb Freeze one-day native leaf area witness scenario
598443f19f5f62b45ba53c5141233753ecce3f49 Evaluate Leuven leaf area transfer against native witness
519f0e8e1172075b2f45393a54e8c4f86847b370 Document minimum Python version for AGC native replay
ce515cdd143a97e2b1ee3051186dfad5c077b836 Anchor fruit report links at the shared evidence root
6b93557f08da1fdba9c9b4ed0fbf226c30738e47 Check independent admissions and build public validation reports
f4cb7b19d05a590cc260dca00467e3e0cfae6884 Evaluate admitted 4TU dwarf native transfer bounds
22d7e189528ac3497feca8ccc8ab8fe613d54fbb Report primary dwarf fruit-capacity group medians
dc5850f8d4494435a5f45d424549731e5f017359 Pin reproducible report source and evidence snapshots
b0eef17df9f439c2402824145d53323707aa636a Expose process scoped native dialog suppression
ed01ca40b2256c6878baa3c9c72e4762a0444d5a Suppress native dwarf replay dialogs in child process
973835a905acc75a6611a1c4cb98c69daa84e17d Publish checked four-endpoint validation report
f4a3ec0507d7797ed4e447b47d04d3ab7a94dee8 Independently verify seven public-data transfer outcomes and scope
a3fcb2498394311530ed9eaa70af11c92ea14735 Verify final report against independently checked operands
e5cea9334c3b0efb074e056d523bf09ad30bf7db Document private leaf validation replay outputs
0f5b9ce521e83f29f2db31f069bf94566ca5e46a Independently verify public validation engineering and evidence custody
```

Independent engineering acceptance `046a90a2cb453b2d4de5585616a0449da2553fa5` reviews exact integration `973835a`, the unchanged evidence/report, the private leaf replay documentation correction `e5cea93`, and the Windows wrapper probes. No engineering or scientific delivery blocker remains. Later review and this handoff are documentation only.
