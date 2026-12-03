# Independent engineering review of public dataset validation

**Accept engineering and custody at `973835a905acc75a6611a1c4cb98c69daa84e17d`.** The four extraction and result paths reproduce from the retained public bytes and saved native evidence. The published report reproduces byte for byte. All 47 integrated tests passed using the actual archive and native artifact paths. I ran the suite from the integration checkout and verified zero differences against that revision across the validation code, examples and endpoint science documents before and after the checks.

This review checks source and result custody, extractor behavior, and the matching of native evidence to its declared revision. Scientific admission and the biological interpretation of transfer results are recorded in the corresponding endpoint reviews.

## Source custody

An independent Python script used SHA-256, direct OOXML reads and the installed 7-Zip CLI. It verified all eight records in the retained whole-plant hash list and all ten records in the AGC hash list. It checked the 56-entry Mendeley ZIP with CRC, independently hashed the two observation workbooks and their two dictionaries, and verified the AGC publisher MD5 and byte identity of all nine retained 7-Zip members against the archive. No source was modified or downloaded again.

| Source | Independent readback |
|---|---|
| Leuven 2021 leaf | 51 complete area, fresh-weight and dry-weight records in 13 plant-DAP groups and four DAPs. The separate leaf-weight workbook reproduced 39 exact keys and masses and 12 DAP-71 suffix candidates with matching masses. Those are lineage links to the same observations. |
| Hoogstraten 2020 fruit | 166 complete destructive pairs from 429 rows and 28 date × DAA × zone blocks. The two calendar-derived anthesis waves contain 82 and 84 complete rows, with seven dates each. 199 rows lack only dry weight and 64 lack all three measurements. |
| 4TU dwarf growth and yield | All 42 CSVs from 14 cultivar × treatment folders. Of 465 destructive crop records, 165 are Stage I and 83 are duplicate copies under date, cultivar, DAS and measurement matching. The 14 climate files represent seven byte-distinct climate payloads. Of 282 rows with all five named DW components plus total, 25 reported totals differ from the displayed component sum by over 0.6 g. The maximum is 14.95 g at `Dataset1_Red`, DAS 140, stage V, sample 5. The earlier inventory recorded 150 complete rows and 13 differences. |
| AGC Axiany quality | Six management compartments × eight dates. All 48 quality rows have eight values by source field position. Reference joins the weight and DMC labels in one header field. The first two DMC values are missing in all six compartments, leaving 36 DMC summaries. |

## Native witness custody

The F/B/S witness from source `d7673709bd574af4dc7b8d9469450a0d5ce170fc` was integrated as `78a51aed2b6ff170582475d459e880d930518de4`. The committed receipt was byte-identical to the durable final receipt with SHA-256 `fd50ac62f8e058f5905e6036e2988985c3566bce4ba614ba8ba325d8ef5c55a7`. I verified both installed artifact hashes and checked the reported `msvc 19.51.36263.0` Release build and clean `93eee1d7aa49` short identity against full producer commit `93eee1d7aa49cd5258d836703181a02275f51895`. The two archived input files match that Git revision by bytes. Three receipts match the actual command, scenario, output bundles and both streams. Each native stdout frame equals its retained DAT-160 frame, with 161 consecutive frames per variant.

There are 5,243 positive fruit-frame rows per variant, including 1,372 ripe rows across 49 fruit IDs and first harvest at DAT 114. Independent arithmetic reproduced zero dry-mass error in F/B and maximum `2.78e-17 g` in S against `0.056 × FW`. The independent S radius check had maximum error `1.74e-18 m` against the `0.026 m` radius and `75 g` cap. This was readback of synthetic native evidence, without repeat native processes or a native build by this reviewer. [Committed witness receipt](../../research/wave4/public_validation/evidence/legacy-native-witness.json) · [Retained native outputs](<E:/cropsim_wt/public-engineering/out/public-validation/legacy-witness-final>)

## Verification commands and logs

The private audit scripts and logs are retained under `E:/cropsim_wt/public-engineering-review/out/engineering-review`. `source_audit.py` SHA-256 is `aae16a55cbee390928d40171fce35c425c4fdd77d34eec9b5fd1ae3ad89a095b` and `legacy_readback.py` SHA-256 is `959afab4b5a001afe993c7944e6738cdf7b9845f1222901095673c761aad4a92`.

```powershell
python E:/cropsim_wt/public-engineering-review/out/engineering-review/source_audit.py
python E:/cropsim_wt/public-engineering-review/out/engineering-review/legacy_readback.py `
    E:/cropsim_wt/public-dataset-validation `
    E:/cropsim_wt/public-engineering/out/public-validation/legacy-witness-final
```

At common custody revision `d71ce92731ca473947b05269e60be8d93b1c126e`, direct verification passed on 16 manifest files, five exact ZIP members and both MSVC and clang executable/DLL pairs. Negative probes rejected invalid relative paths, duplicate JSON keys, a non-finite JSON literal, a duplicate ZIP member, unknown build identifier, wrong hash, wrong byte count and Boolean size. An actual Windows junction out of the evidence root was also rejected. Windows denied direct symlink creation without the corresponding privilege.

At integration `b6fb8dcdd23437f29f5945c45adae248f0097aa9`, all 18 XLSX, AGC and dwarf extractor tests passed with both retained-source paths configured and no skips. The AGC archive replay generated identical results twice. Dwarf reproduced the frozen complete archive audit, extra source columns, sample roles, and partial climate-day coverage.

## Endpoint result custody

| Endpoint | Independent execution and readback |
|---|---|
| Leaf | Replayed the scorer against the actual Mendeley ZIP and retained MSVC and clang DAT-0/1 bundles. Four sidecars matched by bytes. The private common result matches after mapping its relative artifact paths to the published paths. Direct OOXML comparison verified all 51 row keys and source values. All 612 detailed CSV rows are present. Rehashed the two installed EXE/DLL pairs, scenario, bundles, stdout and stderr. The full snapshots agree across compilers. Both show five distinct positive foliage masses, ten positive foliage records and eight zero nonfoliar areas. |
| Fruit | Replayed the scorer at the archived `b4f2531` delivery and reproduced its three artifacts by bytes. Direct XML verification matched all 429 keys and source values, and all 332 signed residuals joined to 166 admitted observations and their exact roles. The final report carries the later repository-relative artifact paths. Rejected outputs outside the evidence root, outputs inside the frozen witness directory and an altered witness summary. The existing destination marker survived the failures. |
| Dwarf | Re-extraction from the original 7-Zip, scenario generation and scoring at evidence snapshot `f4cb7b1` reproduced the audit, extraction and scenario manifests, detailed result, common result and thermal receipt by bytes. The eight saved native runs contain 539 snapshots and 531 daily ledgers. Rebuilt all 531 used temperature means directly from hourly raw CSV values and matched the actual scenarios exactly. The thermal controls had zero gross input. The lit trial 2a control recorded 54,799.071 mg CH₂O and matched the dark trial's fruit and truss issuance timeline across all 53 snapshots. The retained thermal receipt SHA-256 is `9d5c0763069c7f6bb7d1fec95df87b3f4af8dfd0831eac44143cce5e34bc86a9`. |
| AGC | Re-extracted the actual 7-Zip and re-scored the saved F run at archived `d67d899`. Verified byte identity of normalized observations, data manifest and result. Matched all 48 source-line, date and field mappings to the raw CSVs and all six Reference residuals to distinct source records. Same-size mutation of the native F bundle and a change to the admitted contract both caused rejection and preserved the existing destination marker. |

I also exercised the Windows dwarf native launcher with a bounded Python child. The child inherited error-dialog mode `0x8003`. Parent mode restored to `0x0001` after success, exit 7 and executable launch failure. The child’s stderr diagnostic and exit code remained available. This check launched no additional CropSim process.

## Final report and exact replay

I regenerated the report under a private output directory using the checked endpoint and evidence snapshot `f4cb7b19d05a590cc260dca00467e3e0cfae6884` and tool snapshot `c799f94bb1b28d3c7ea793391d120b0527cb500b`. The three generated files matched the repository copies by bytes. Independently compared the four envelopes and all referenced artifacts against the evidence Git blobs, the ten tool records against tool Git blobs, and each working contract against the exact source Git blob named by its endpoint's separate independent review commit. Each envelope passed the published Draft 2020-12 JSON Schema. Substitution of the earlier valid evidence revision as the tool revision failed before output creation.

The report contains 171 metric entries and 650 common residual rows. The endpoint residual counts are 51 leaf, 332 fruit, 261 dwarf and six AGC. Independent HTML parsing resolved all 24 links, including four section anchors and 17 distinct artifact files. The common test suite exercised containment through an actual Windows junction. The 47-test final run included all real-data and retained-native environment flags and had zero skips. [HTML](../../examples/research/public_validation/report/index.html) · [Results](../../examples/research/public_validation/report/results.json) · [Report manifest](../../examples/research/public_validation/report/report-manifest.json)

| Published file | Verified SHA-256 |
|---|---|
| `index.html` | `1ba52fbe7db07588c7ef2d1b1d6088ff6c8d11cc640ca3634efaf8fadadf4180` |
| `results.json` | `663c8f6cbcc83248045b7b4f59268713b17bd4877b2d7882db88db3fdad12bc1` |
| `report-manifest.json` | `09c11a469515f985b77e4f8b6acb37703c4c05f2dcfce49a3dff49f921b80667` |

Run the following from the integrated repository with Python 3.12.6. For a leaf score replay, supply `--out` with a private directory under the repository. Release documentation correction `475eec8c4915864e3cc6143a66c2e6b3965164cb`, integrated as `e5cea93`, now shows this private `--out` command and documents the relative-path difference in the replay envelope.

```powershell
$report = Join-Path (Get-Location) 'examples/research/public_validation/report'
$out = 'E:/cropsim_wt/public-engineering-review/out/engineering-review/replay-new'
python -m research.wave4.public_validation report `
    --checked-revision f4cb7b19d05a590cc260dca00467e3e0cfae6884 `
    --tool-revision c799f94bb1b28d3c7ea793391d120b0527cb500b `
    --output $out --link-dir $report
```

The private audit directory preserves the final unittest log `integrated-973835a-full-tests.txt`, raw readbacks for fruit, leaf, dwarf and AGC, the three regenerated report files, and `report_973835a_readback.txt`. CropSim execution evidence came from the admitted author runs. This review measured the identity, completeness and replay of those bytes and ran no new CropSim model or native build. Biological limits and individual component verdicts follow the independent science review. [Scientific review](W4_PUBLIC_DATASET_SCIENCE_REVIEW.md)
