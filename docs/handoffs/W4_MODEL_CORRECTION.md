# W4 model correction — bounded retrospective delivery

Agent A, 3 December 2026. Base main was clean `167f613967c06b4df087bd5f10f008f77acd404e`. Work used isolated integration branch `work/model-correction` at `E:/cropsim_wt/model-correction`. Root remained orchestration-only; all code, analysis, tests and report generation were delegated. Eleven unique GPT-6.2 Sol workers were used, with at most seven active at once and no descendants. Initial engineering and science work used medium reasoning; consequential inference questions then received a separate independent high review. The runtime advertised thirteen total slots. Separate Agent B work was coordinated through its inbox; no heavyweight native process was started by either track.

## Outcomes and gate boundaries

| Scope | Result | Disposition |
|---|---|---|
| W4-73 diagnosis and contracts | Exact new endpoint contract `8278e9d`, exposure `6ebe4f2`, diagnosis `a59ad81`; independent medium `7b2cfb3` and high `8a1b091` admission before fitting | Accepted. Twenty-three registered cohorts are exposed; zero fresh prospective cohorts. |
| W4-74 F12414 Red ripe-fruit DMC | Monday constant 10.93% FW; trial 3a MAE 2.125556 / 2.155556 pp in source-role / family-excluded challenges; Thursday 2.155 / 2.400 pp | Candidate fails the unchanged 1 pp per-folder gate. Eight of twelve checks pass. Retrospective only. |
| W4-74 F13469B Orange ripe-fruit DMC | Monday constant 10.20% FW; trial 3a MAE 1.692500 / 2.102778 pp; Thursday 1.448363 / 2.093929 pp | Candidate fails the same gate. Eight of twelve checks pass. Retrospective only. |
| W4-74 Hoogstraten total DW given measured FW | Summer coefficient 0.046677957919507 g/g, support 34.70–206.52 g; fall 81/84 fruits on seven dates, MAE 1.203297 g and bias −0.679442 g | Fails 0.5 g MAE, 0.3 g absolute bias and improvement gates. Matched fixed 0.056 comparator MAE is 0.900856 g. Cultivar remains unknown. |
| W4-74 Axiany/Maxifort Reference lab DMC | Median 9.055% FW; fitted MAE/max 0.451667/0.915 pp; leave-date-out 0.716667/1.180 pp; adjacent-pair deletion 0.661667/1.255 pp | Offline adequacy within six exposed dates from one managed crop. No crop replication, forecasting or individual-fruit claim. |
| Leaf and standing-count lanes | Leuven screen remains inconclusive, dwarf foliage shows no detected incompatibility, standing-count transfer remains incompatible | No admissible parameter change. Total DW/tissue ambiguity and joint clock/topology identifiability persist. No fruit-slot inflation. |
| W4-75 conditional native observation operators | Three candidates fail admission; AGC is offline-only under the contract | Held with no qualifying operator. No C++ witness, native parity claim, build/CLI registration or physiological coupling was forced. |
| W4-76 independent assessment | Independent reconstruction of extraction, folds, parameters, residuals and thresholds | Scientific assessment and final publication accepted for retrospective/offline scope. No prospective validation or BIO promotion. |

The Belgian summer deletion diagnostics retain 70/82 support, including only 1/12 fruits on the earliest date and 11/12 on another. Fall exclusions are three low-FW fruits on 18 September. Unsupported rows carry no candidate prediction. The original full-84-row W4-72 failure and its separate 75 g diameter support remain frozen.

The no-change investigation independently verified all 539 saved native snapshots. In the three primary count-failure groups, eight initiated trusses with eight slots each give an eventual fixed-inventory ceiling of 64, below observed standing medians 75, 141 and 71. Earlier fruit set within that fixed inventory cannot explain the gaps. Aggregate source truss fields do not supply tagged truss histories or identify clock and topology separately.

## Exact evidence and reviews

| Endpoint | Frozen executable code | Assessed evidence |
|---|---|---|
| Red | `497371a07bc47d41059eda50204b7e6507b519dc` | `ed90b869b9489975c2b4165966e4ee45c54cf6d5` |
| Orange | `75ba2a3ca94e8545149625702b9654027939baa0` | `43137f7487009ef9d764b71eb6aae65d64b799ea` |
| Hoogstraten | `0b78efb59c02e5044df7f01745e7304c4d48537c` | `c3576573462356de23a3f7d223ca6ad33df62f38` |
| Reference | `5740d3b0f3dca480ab74249b4afb92857d1f2d33` | `ae1b56cc080db353c712a4c7752bb07c8b91e1c4` |
| Leaf/count decisions | Existing fixed screens | `226dfa177a45fc5ebcc4cbb463771f242dfa4cd0` |

[Scientific reconstruction](../science/W4_MODEL_CORRECTION_ASSESSMENT_REVIEW.md), exact author `241231eb1a3924097a4ff1a15b32f91ec27d18a5`, independently matched raw observations, grouping and model selection without importing the candidate algorithms. Numeric comparisons used 1e-12 absolute tolerance with exact discrete membership. [Engineering acceptance](../science/W4_MODEL_CORRECTION_ENGINEERING_REVIEW.md), exact author `703c06975702d817020151f4af8236091c91888d`, independently replayed all thirteen delivered candidate files byte for byte and verified integrity and output-preservation failures. These two documents remain immutable report dependencies.

Independent review found destination-overwrite defects in initial Red/Orange/report writers and insufficient candidate revision checking in the initial renderer. Owners corrected them, retained fresh-output generation and read-only verification, and exercised actual Windows junctions, preexisting markers, wrong revisions and changed source bytes. Statistical algorithms and thresholds were unchanged. Red's final one-line replay-command correction was refrozen and independently replayed before integration.

[HTML report](../../examples/research/model_correction/report/index.html) · [Replay guide](../../examples/research/model_correction/README.md) · [Contract](../science/W4_MODEL_CORRECTION_CONTRACT.md) · [Exposure and input hashes](../../research/wave4/model_correction/contracts/exposure-v1.json). Source archives, saved native bundles and older reports remain at the immutable retained paths in [W4-71/72 delivery](W4_PUBLIC_DATASET_VALIDATION.md). Reproduction needs those retained local files; no private author measurements or new article retrieval were required.

## Integration and verification

Exact integration `d594d72c40ad42ba0bbd520c71e16cc64dfad413` passed 128 focused tests with no skips: 47 frozen W4-72 tests, 62 endpoint/renderer tests and 19 full-fruit documentary tests. The original W4-72 three-file report and Agent B's three-file report reproduced byte for byte. Final publication `6dad38e8288ecb0a134757aa42afe226507a9b83`, with code freeze `fc5d29cde066e9c422cfc4112e09f9a8401c515a`, passed 133 focused tests with no skips: 47 frozen, 46 candidate, 21 assembly/renderer and 19 B documentary checks. All five A report files and all three B report files reproduced byte for byte. [Final scientific readback](../science/W4_MODEL_CORRECTION_REPORT_SCIENCE_REVIEW.md), author `c9759f2`, and [final engineering review](../science/W4_MODEL_CORRECTION_REPORT_ENGINEERING_REVIEW.md), corrected tip `2d2096a`, independently accepted the exact publication.

Agent B's complete reviewed branch `046b1f4` was clean-merged at `aa5f6669f61d452e2daca63cf7a41534b7829413` after root read the exact scientific and engineering reviews. [B delivery](W4_FULL_FRUIT_COMPLETION.md) remains bounded documentary evidence: W4-77 full material closure is partial/held, W4-78 delivers a design only, W4-79 is held, and W4-80 delivers an eligibility audit without numerical or predictive acceptance. V27, downstream glycolytic/product/respiration-substrate routing, physical DM/water basis and realized hydraulic/cell coupling retain essential holds. No shared registration was requested. Do not blanket-accept W4-34 or W4-77–80.

The Git diff from the initiation base is empty for native code, crop data, Unity, existing tests and the frozen public-validation code/examples. Measured total DW is an assay output; it does not redefine structural substrate or Agent B's conserved carbon/water pools. Research release `061f513`, native producer `93eee1d`, rollback `a18507a`, F/B/S defaults, saved runs, ignored evidence, installed binaries, retained datasets and older worktrees are preserved. No Unity release, depth campaign, exact-author-run or BIO promotion was launched.

The report has 53 verified artifact pins, 20 candidate/comparator records, 75 assessments, 2,358 metrics and 3,536 report residual views. Repeated selected-policy, estimator, comparator and sensitivity views reuse underlying assays; they are not independent observations. All 40 HTML links resolve. HTML SHA-256 is ae050d25396c7907d6d39dd9aed6a014a39b14e764ede6fdf85073a25b19c94e. The evidence, scores, residuals and custody hashes are in the separate final review tables.

## Final integrator receipt

Root independently ran the delegated integrated runner on clean revision `1f97df052770563c3767aaa41b8bbf191b177fb6`: **133 passed, zero skips, 23.180 seconds**. Root also reran both read-only report checks, regenerated the envelope and four rendered files into fresh scratch paths, checked all artifact and candidate pins and all 3,536 operand/source-locator views, and reproduced B's three payloads byte for byte. Roadmap generation/check and Git whitespace checks passed. The protected native/crop/Unity/existing-test/frozen-study paths still have no diff against `167f613`.

The original reviewed author/reviewer commits are retained as ancestors through history-only merge `1f97df0`, including the candidate code/result, contract/exposure, review and earlier renderer guard pins. The merge's before/after tree was identical: `5ab8ee89394499200500a17fdca35e7207f155e9`. All fourteen audited evidence tips plus report/code pins are ancestral. A normal non-shallow clone of main therefore retains the Git objects required for report replay; the external immutable datasets must still be restored at the declared roots. No old branch or worktree was removed.

Root logs are under `E:/cropsim_wt/model-correction/out/model-correction-final/`:

| Receipt | SHA-256 |
|---|---|
| `root-integrated-1f97df0.log` | `401f219bc6206e9e4a011f46c9cb98fb760f7ef8bf5d80b5c757003c9cdbd27f` |
| `root-publication-1f97df0.log` | `b194eec76a7881abb6b502453b23f3fabe25a098bd05d9663bb668a4d06a5b53` |
| `root-full-fruit-1f97df0.log` | `f363e2835f30ad87995fff78167558ae7e28c844d085308df3caca09a807f363` |

The final receipt changes orchestration documentation only; tested implementation and report bytes remain unchanged. The final main pointer and both teams' integration disposition are recorded in `E:/cropsim_coordination/model-correction-status.md`. All delegated jobs completed; no native, Unity or campaign job remains assigned.
