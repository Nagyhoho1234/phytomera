# W4 model correction final report engineering review

**Accept the published report at `6dad38e8288ecb0a134757aa42afe226507a9b83` with assembly and rendering code frozen at `fc5d29cde066e9c422cfc4112e09f9a8401c515a`.** The published envelope and the four rendered files reproduced byte for byte. The candidate results and original renderer guard review are recorded separately at immutable commit `703c06975702d817020151f4af8236091c91888d). [Published report](../../examples/research/model_correction/report/index.html) · [Candidate engineering review](W4_MODEL_CORRECTION_ENGINEERING_REVIEW.md)

## Publication replay

Ran both the assembler and renderer against the exact published checkout with the retained project directory supplying external inputs. Both `--check` invocations passed against the committed files. Rebuilt the envelope at a fresh private path and rendered into a fresh private directory with links relative to the publication path. The assembler rejected a nonexistent Git revision before writing and preserved the published envelope when generation was requested at its existing path. [Replay commands](../../examples/research/model_correction/README.md)

| File | Bytes | SHA-256 |
|---|---:|---|
| `evidence.json` | 1,818,192 | `121255b5c77d7f1df7a982f7935a9525fba7f0fb2c9046dbff095ec11029e9a7` |
| `index.html` | 445,062 | `ae050d25396c7907d6d39dd9aed6a014a39b14e764ede6fdf85073a25b19c94e` |
| `scores.json` | 542,059 | `beb347438a5b23b34454b86e5a6074e859823bc0d4a44b1c318a9884991f255c` |
| `residuals.csv` | 792,478 | `c8fb56ba142b94850992e3b851fe31b4d91633464e9ec06a9c0de9b08f86126f` |
| `custody.json` | 19,473 | `dc7020bc331e3f2630c38799c36fa37432d9f7a6093bbe98202f6769a4abc025` |

An independent verifier checked all 53 artifact records against their retained file bytes and all declared Git pins, both tool records, 20 candidate or comparator records with matching code pins, and 40 relative HTML links including in-page targets. Scores reproduce the 75 assessment declarations and 2,358 metrics in the envelope. The CSV reproduces 3,536 report views with prediction-minus-observation residuals, and an independent projection recovered every operand, assessment association and source locator from the committed endpoint sidecars. That count includes repeated selected-policy views and fixed-comparator views of shared observations. Reported assessments comprise 22 fitted and 47 retrospective entries. Prospective validation and numerical parity have pending entries with no results. Four endpoint scopes remain unsupported. [Scientific assessment](W4_MODEL_CORRECTION_ASSESSMENT_REVIEW.md)

## Integrated tests

All **133** focused tests passed on `6dad38e8288ecb0a134757aa42afe226507a9b83` in 21.706 seconds with zero skips. This includes 47 frozen W4-72 tests, 46 candidate tests, 21 assembly and renderer tests, and 19 full-fruit documentary tests. The test run loaded the retained archives and saved native witnesses. The three full-fruit documentary output files also reproduced the integrated Git blobs. Native code, crop data, Unity, existing tests and the frozen public-validation source and example paths have an empty Git diff against the initiation base. No new native model or build ran.

The private review directory `E:/cropsim_wt/model-correction-engineering/out/model-correction-engineering` preserves `publication_replay.py`, `verify_publication.py`, `verify_projection.py`, the replay bytes and logs `publication-replay-6dad38e.log`, `integrated-6dad38e.log` and `full-fruit-replay-6dad38e.log`. This publication review is separate from the immutable engineering acceptance document pinned by the report envelope.
