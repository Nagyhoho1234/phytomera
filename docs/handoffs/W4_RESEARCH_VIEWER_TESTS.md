# Independent W4 Research viewer verification

**Accept W4-56 for Windows x64 Research playback and export.** The Mono and IL2CPP packages each passed 53 player cases on the NVIDIA RTX A2000 12GB. The accepted workflow covers local import, playback of committed inventories, same-DAT comparison, TSV export and return to the simulator. The evidence supports display and export of modeled structural output under declared forcing. Empirical prediction and the fine-resolution experiment retain their separate gates. [Release criteria](W4_RESEARCH_UI_ADMISSION.md#release-evidence-required)

## Windows packages

Build source `55abcd8b8fee6175aad22e2360b06a68735c696c` integrates the managed adapter, the Unity panel and the strict JSON reader correction. Unity 6000.3.28f1 built both Windows x64 players from the isolated `E:/cropsim_wt/w4-research-viewer-tests` checkout. Each packages the accepted Project 1 native build `1fa4dd84ce4697f59f7e3661103fc180556f38dc` from the immutable W3 gate install. Its DLL SHA-256 is `9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a`. [Baseline identities](W5_PLAYER.md)

| Backend | Player directory under `E:/cropsim_wt/w4-research-viewer-tests/out/55abcd8/players` | SHA-256 manifest | Payload files |
| --- | --- | --- | ---: |
| Mono | `research-mono` | `447daddac2785c74f40c1f7e733ac76296ecec217293c7c5084e4d9cdf70efb5` | 196 |
| IL2CPP | `research-il2cpp` | `5ac6d983f703263957716128cfc82674288cd98b73134e623442aac6f3002de7` | 711 |

Run `CropSim.exe` alongside its adjacent libraries and read `README.md` for the built-in example. Both packages contain `examples/research/ctrlplant-ref-d1s1-dat1.csrun.gz`, the accepted depth-4 native DAT 1 prefix, SHA-256 `7d9039002eefac21ab993c94992bb8649fc6a9f6b0f3f9b061045b92568731a2`. Each `PACKAGE_SHA256.json` covers its full player directory, including data, README, example and Unity build support files. The 19 copied `data/` files match the source checkout by path and digest. [Example provenance](W4_RESEARCH_UNITY.md#focused-regression-fixture)

| Build artifact | SHA-256 |
| --- | --- |
| Mono `CropSim.exe` | `fbd073ca59c4918edbc6704f5393cf59021173af11714c00db4212c50117492b` |
| Mono `CropSim_Data/Managed/CropSim.Core.dll` | `4d07973a07c0d199249e9ca83a0cd1de36ffc5d90fc119092e28c8b7a970c093` |
| Mono `CropSim_Data/Managed/CropSim.Runtime.dll` | `b34fb429480b70b48b65d458cf7f4b602c7a3b66eef7847edc4cd634cc81bf87` |
| IL2CPP `CropSim.exe` | `7b63833ba48122e485ce9bd7fa5fad3542598c08d9e15d3831273faf1af70dab` |
| IL2CPP `GameAssembly.dll` | `bf48b9ff39c4ff67a9abc58c8e0d270776ebf05ded4ed43ff6d6cee7c703c4ad` |
| IL2CPP `CropSim_Data/il2cpp_data/Metadata/global-metadata.dat` | `18d894238cac6e4a1cdc5a51716ef70f9ad9558172fe70748fa70ba15cf66ae1` |

The retained Project 1 files under `E:/cropsim/out/players/single-plant-release-mono` and `E:/cropsim/out/players/single-plant-release-il2cpp` matched their W5 SHA-256 manifest. The Research packages are in distinct directories. [Retained Project 1 release](W5_REVIEW.md)

## Verification results

| Gate | Accepted evidence |
| --- | --- |
| Managed and EditMode | Release managed runner 45/45, including native whole-plant and controlled fixtures. Full Unity EditMode 31/31 with zero failures or skips. The Research panel tests exercise forward and reverse scrub, Play and Pause, endpoint handling, comparison/export, cancelled and invalid replacement, and return to the simulator. |
| Windows builds | Mono and IL2CPP both exited 0 with zero build errors. The test runner recorded actual Windows executable commands, exit codes, hardware adapter and result files. |
| Import, comparison and TSV | Each player passed 14 successful Research cases, producing 32 TSVs with 572 organ rows and 60 event rows verified against native JSON. Checks include both formats, two depths, raw/gzip SHA equivalence, the packaged example, unavailable optional state hashes, explicit provenance labels, ordered organ and event values, descriptive B − A, and blank daily flux at DAT 0. Both file and decoded payload caps are inclusive at 32 MiB. Swapped extensions exercised gzip magic detection. |
| Rejection | Each player rejected 29 inputs or requests with exit 20 and a CropSim diagnostic. These cover incompatible profiles and out-of-range comparison, incorrect format, malformed UTF-8 and JSON, unsupported numeric values, duplicate keys including skipped diagnostics, truncated gzip and JSON, wrong gzip trailer, stored and decoded size caps, and closing-state, identity, hash, day-count and organ/event consistency. |
| Baseline and saved runs | Both players completed all nine crop/profile combinations for tomato, maize and potato in B, F and S. Each matched 1,572 independently recorded native daily hashes, stages and endpoints. Both loaded the old cooler tomato save at day 42, reproduced all 43 saved hashes, and resumed to the day-211 management endpoint with final hash `343a6c51914729bc139c92b5497164cc`. All 212 resumed hash rows agree between the backends. |

The evidence root is `E:/cropsim_wt/w4-research-viewer-tests/out/55abcd8`. It contains `dotnet-native-final.log`, `editmode.xml`, `editmode.log`, `build-mono.log`, `build-il2cpp.log`, the command and exit records, `retained-w5-sha256.json`, and `release-readback-summary.json`. The detailed player logs and result ledgers are in `mono-tests`, `il2cpp-research-tests`, and `il2cpp-baseline-tests`. On the Mono saved-run case the initial verifier expected `run_spec.json`. The player had exited 0 and written its established provenance export, which supplies the seed for the corrected readback in `mono-tests/readback-summary.json`. The original result and the corrected readback both remain. No relaunch was needed.

The earlier `e5ad559` checkpoint accepted a trailing comma and duplicate property inside a producer-only diagnostic. The corrected build rejects both and reports a controlled input diagnostic for a 50-digit displayed quantity. Editor shutdown logged the same three D3D12 buffer names and sizes as the W5 baseline. The test scope covers this Windows x64 workstation and automated control assertions and player readback. [Adapter correction](W4_RESEARCH_ADAPTER.md) · [Baseline test scope](W5_PLAYER.md)

## Native input lineage

The W4 files are existing native outputs. The independent Python readback checks the controlled archive and decoded JSON identities against the experiment receipts and derives expected stocks, fluxes, counts, organ records, ordered events and signed differences directly from the JSON. It uses no native simulation, renderer, managed importer or production export code to calculate expected results. The accepted depth-1 experiment and its fine-resolution limits keep their own review. [Scientific admission](W4_RESEARCH_UI_ADMISSION.md) · [Native experiment review](W4_CONTROLLED_RESULTS_HOST_REVIEW.md)

| Input | Committed DAT / forcing horizon | Native lineage |
| --- | --- | --- |
| Twiggy Red whole-plant prefix | 25 / 80 | `example-prefix-25.csrun` from the independent W4 plant tests at `503500591124`. Source and payload SHA-256 `132509192dd67cc8a12187ed14a5c7aa7c66a0de6f115e85d0a02d00304bd8ff`. |
| `CTRLPLANT-REF-D1S1`, depth 1 | 27 / 80 and 80 / 80 | Accepted experiment preflight and direct receipts at native `93eee1d7aa49`. Decoded SHA-256 `7409741205cf8749fa0af459e2639d23ca9680bc4b6075ea2c03e32304b5bcec` and `b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8`. |
| `CTRLPLANT-LOD-D1S1`, depth 1 | 80 / 80 | Accepted experiment direct receipt at native `93eee1d7aa49`. Stored SHA-256 `5e94b7ac17a3dbe5807d32275bfaca49327a6ab05fc0b911263925426f864b32` and decoded SHA-256 `0471bfec1b145a22609b24161690e4a08472678a87609f6c12f84e028a72877e`. |
| `CTRLPLANT-LOD-D1S0`, depth 1 | 80 / 80 | Accepted experiment direct receipt at native `93eee1d7aa49`, exercising the Beer-source gross carbohydrate transfer. |
| `CTRLPLANT-REF-D1S1`, depth 4 | 1 / 80 | `control-day-one.csrun` from the independent W4 controlled tests at `93eee1d7aa49`. Source and payload SHA-256 `9bb583b38f8d3188fb431a716bb4309f86d9148a3a0e5d393b7845b6ba7c1a86`. |

The raw/gzip repeat uses a byte-for-byte decoding of the archived REF direct JSON. Optional hash absence uses a derivative of the native plant prefix with `daily_hashes` removed. The malformed and size-limit cases are local derivatives of the REF preflight. `inputs.json` records derivations, absolute input paths, digests and controlled receipts. The evidence sources are read-only for verification.

## Removal oracle and units

| DAT | Attached structure, mg structural DM per plant | Attached fruit, mg structural DM per plant | Attached / ripe fruit | Fruit 34 |
| --- | ---: | ---: | ---: | --- |
| 0 | 165.23888888888888 | 0 | 0 / 0 | Daily flux unavailable and no events |
| 27 | 1698.7783460902983 | 14.349531557212245 | 1 / 0 | Attached to truss 18 |
| 28 | 1817.6214815549915 | 0 | 2 / 0 | Opening `thin_fruit` first in the ledger, with 14.349531557212245 mg structural DM and 0 mg CH₂O exported |
| 29 | 1953.1168849789078 | 12.15996609245926 | 2 / 0 | Detached record retains the prior export and DAT 28 removal, with no second export |
| 80 | 12862.31258593504 | 9235.624040947567 | 63 / 16 | Detached record remains in the committed inventory |

The verifier derives the respective export fields from each native snapshot and ledger. DAT 28 has eleven events in native order. The DAT 29 empty event list leaves the prior exported amount on the organ record and contributes zero new exports. Independent JSON sums use attached records only. Comparison uses the smaller committed horizon and preserves the per-plant basis in A, B and B − A. [Field and unit contract](../science/W4_RESEARCH_UI_CONTRACT.md#frame-identity-and-units)

## Reproduction

The Windows builds use Unity 6000.3.28f1, the isolated `unity/CropSim` project, process-scoped quiet error handling from `scripts/process_errors.ps1`, and the tested baseline DLL at `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin`. The build logs record the exact project, player backend and destination. Staging uses a fresh directory. Run this from the isolated checkout.

```powershell
$w4 = 'E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203'
$plant = 'E:/cropsim_wt/sp-w4-plant-tests/out/logs/w4-plant-tests/example-prefix-25.csrun'
$fine = 'E:/cropsim_wt/sp-w4-controlled-tests/out/logs/w4-controlled-tests/control-day-one.csrun'
python scripts/verify_w4_research_viewer.py prepare --evidence $w4 --plant $plant --fine $fine --output $fixtures
python scripts/verify_w4_research_viewer.py package --package $package --backend $unityBackend `
  --source-revision $revision --sample tests/data/single_plant/research/ctrlplant-ref-d1s1-dat1.csrun.gz

$w5 = 'E:/cropsim/out/test-results/sp-w5-player'
$legacy = "$w5/mono/emergence-warm-cool"
python scripts/verify_w4_research_viewer.py player --backend $backend --inputs "$fixtures/inputs.json" `
  --package $package --data data --output $freshVerdict `
  --baseline-reference "$w5/native-reference" `
  --legacy-prefix "$legacy/comparison/runs-2df44309133a4d1e9fb7d391dda22609/B.csim.json" `
  --legacy-metrics "$legacy/B/metrics.tsv"
```

Use the corresponding package and `mono` or `il2cpp` for `$backend`. Each process records its command, exit code, diagnostics and file readback under `$freshVerdict`. Open the packaged `CropSim.exe` alongside its adjacent data directories to use the viewer. [User workflow](../W4_RESEARCH_VIEWER_GUIDE.md) · [Player automation options](W4_RESEARCH_UNITY.md)
