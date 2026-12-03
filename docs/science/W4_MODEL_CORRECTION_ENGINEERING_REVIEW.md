# W4 model correction engineering review

Reviewed the four retained-input candidate CLIs, their committed results and the corrected report renderer. Engineering acceptance covers reproducibility, input and revision checks, and output handling. The separately commissioned science reviews cover the admissibility and interpretation of the results. The reviewer authored the exposure register. Independent contract reviewers evaluated that register. [Contract review](W4_MODEL_CORRECTION_CONTRACT_REVIEW.md) · [High-reasoning contract review](W4_MODEL_CORRECTION_HIGH_REVIEW.md)

## Candidate replay

Two runs per candidate from the retained data reproduced all **13** delivered files byte for byte. Each assessed commit directly follows its named implementation pin. The comparison used the delivered Git blobs and the private CLI outputs.

| Endpoint | Implementation pin | Assessed evidence | Files |
|---|---|---|---:|
| F12414 Red ripe-fruit DMC | `497371a07bc47d41059eda50204b7e6507b519dc` | `ed90b869b9489975c2b4165966e4ee45c54cf6d5` | 4 |
| F13469B Orange ripe-fruit DMC | `75ba2a3ca94e8545149625702b9654027939baa0` | `43137f7487009ef9d764b71eb6aae65d64b799ea` | 4 |
| Hoogstraten total fruit DW given measured FW | `0b78efb59c02e5044df7f01745e7304c4d48537c` | `c3576573462356de23a3f7d223ca6ad33df62f38` | 4 |
| Axiany Reference laboratory DMC | `5740d3b0f3dca480ab74249b4afb92857d1f2d33` | `ae1b56cc080db353c712a4c7752bb07c8b91e1c4` | 1 |

Red and Orange independently read the retained 4TU archive and matched the input identities pinned by their adapters. Both original CLIs could overwrite a preexisting result or follow a redirected output directory. Their guarded revisions require a fresh destination and exclusive file creation. Independent probes preserved unrelated output bytes and left real Windows junction targets empty. A stale `--check` returned a failure while preserving the altered file, and nonexistent code revisions stopped before output. Red's final embedded replay command includes `--check`. The two correction lanes' statistical residual bytes match their predecessors.

The Belgian CLI regenerated its summer calibration lock before scoring. An existing lock and an existing assessment destination were preserved. A same-size altered lock failed before an assessment directory was created. AGC matched the retained archive and Reference member pins. It rejected a malformed code revision, a nonexistent code commit and a one-bit, same-size archive mutation. It preserved an existing result. A direct 7z read and independent calculations recovered the three model-based sets of six AGC predictions, including the registered deletions, and their MAEs and maximum errors.

The decisive SHA-256 values are `115f629ce16e1f16183d5aff5d0138434848f6a26c391673d7024a78e79eefa8` for Red scores, `600f59c0a823e4cbb5d34250b97d50269b58cf980c598da9554aca8a95058622` for Orange scores, `27016ec46aecf27e8374f0c5c594b8685a6c4ebdcd0931ae3462b759f193a801` for Belgian scores and `b90807b257bb13f1716d40264544cdb69942369d786eb238bc978019a98f23f8` for the AGC result. The host log `committed-results-final-replay.log` records all sizes, digests and revision associations.

## Report renderer

Accept the corrected renderer at `1489f2708b1cdb0568550403e99bc89250077f50` for assembling the publication envelope. The first scaffold accepted a nonexistent candidate revision and could follow a Windows junction into any existing output directory. On the corrected revision the report built in a fresh directory, checked published bytes read-only, preserved all preexisting markers, and rejected real empty and nonempty output junctions. Candidate SHA checks accepted a matching implementation pin and rejected both an all-zero revision and a real commit associated with unrelated evidence. The 16 report tests and all nine independent probe cases passed. The assembled report requires a separate exact replay after its envelope and outputs are pinned.

## Integration and archived evidence

The combined test checkout is `d594d72c40ad42ba0bbd520c71e16cc64dfad413`. It includes all four candidate deliveries and the separately reviewed bounded full-fruit documentary delivery. The test command uses retained archive and saved native witness paths for the frozen suite. All 128 focused tests passed with zero skips in 20.966 seconds, including 47 frozen tests, 62 candidate and renderer tests, and 19 full-fruit documentary tests. The retained transcript is `integrated-d594d72.log`. Frozen W4-72 standalone tests passed 47/47, and its three report files rebuilt byte for byte at the pinned report revisions. [Historical replay and evidence locations](../handoffs/W4_PUBLIC_DATASET_ENGINEERING_REVIEW.md)

The full-fruit documentary report rebuilt from contract `f4340fa40c25f95612d2b60e77a3c8e69607b4f5`. Its three generated files matched the integrated Git blobs. [Full-fruit documentary replay](W4_FULL_FRUIT_EVIDENCE_USAGE.md)

| Full-fruit report file | SHA-256 |
|---|---|
| `evidence.json` | `7e82d48982b6683085793a43d12e8c5b24fd85b11f89cd1b1cb524e2567889a8` |
| `index.html` | `62adda877c14bb08f6efcae98fe2e6fdb21edc414ba6d3daa8d3c9b5421c27a5` |
| `manifest.json` | `48d82eb0de5990d252c66c4486ef811fca70fcc2580ae28bc49d4d70cf7e8bed` |

The Git diff against the initiation base is empty for the frozen W4-72 sources, contracts and examples, native code, crop data, Unity and existing test trees. This engineering review used saved native bundles and ran no native model or build. The private evidence directory is `E:/cropsim_wt/model-correction-engineering/out/model-correction-engineering`. It retains the runner, probes, full outputs, test transcripts and replay digests.
