# External tomato cohort: HR3D, identity, licence, label mapping and seal (plan §11.2)

Custodian record, 2026-12-04. Written by an agent with no development role, before any v4 look and before dataset v4 exists. No point, label or geometry statistic of this cohort was computed. This file pre-registers the cohort's label mapping, preprocessing and evaluation. Where it is more specific than §11.2, it governs the external evaluation. It does not change any §11 rule for Pheno4D or TomatoWUR.

## 1. Identity

| Item | Value |
|---|---|
| Cohort | **HR3D tomato subset**: *Solanum lycopersicum* cv. m82D, 312 labelled point clouds of 17 plants |
| Raw scans | Conn A, Pedmale UV, Chory J, Navlakha S (2017) High-resolution laser scanning reveals plant architectures that reflect universal network design principles. *Cell Systems* 5:53–62. [doi:10.1016/j.cels.2017.06.017](https://doi.org/10.1016/j.cels.2017.06.017) (corpus P14). Companion: Conn et al. (2017) *Curr Biol* 27:2078–2088 |
| Raw data deposits | Mendeley Data [doi:10.17632/9k7zctdyhs.1](https://doi.org/10.17632/9k7zctdyhs.1) (CC BY 4.0, 559 architectures, cited in P14 p. 14). Dryad [doi:10.6075/J0DZ06NT](https://doi.org/10.6075/J0DZ06NT) (CC0-1.0, 713 architectures, 2019-10-28). Neither deposit contains organ labels |
| Labels | Li D, Li J, Xiang S, Pan A (2022) PSegNet. *Plant Phenomics* 9787643. [doi:10.34133/2022/9787643](https://doi.org/10.34133/2022/9787643) (corpus P12). Li D et al. (2022) PlantNet. *ISPRS J Photogramm* 184. [doi:10.1016/j.isprsjprs.2022.01.007](https://doi.org/10.1016/j.isprsjprs.2022.01.007) (corpus P22, **not retrieved**: see §8) |
| Distribution actually acquired | Plant Segmentation Studio (PSS) benchmark release: Du R, Zhai G, Qiu T, Jin S, **Li D**, et al. (2026) *ISPRS J Photogramm* 242:419–454, [doi:10.1016/j.isprsjprs.2026.09.003](https://doi.org/10.1016/j.isprsjprs.2026.09.003). Its arXiv v1 is corpus P17. Code: [github.com/perrydoremi/PlantSegStudio](https://github.com/perrydoremi/PlantSegStudio) at commit `3aade6e1342e`. Data: [PSS Data Link (Cornell Box)](https://cornell.box.com/s/6aeclfgl1jrimt8ipfep50sze4rjnigv), `PSS_Data/Benchmark data/HR3DAllThree/HR3DAllThree/` (546 files; tomato = `HR3DAllThree106.txt` to `HR3DAllThree417.txt`) |

**Counts (from documentation and file names only).** HR3D = 546 clouds: 312 tomato, 129 sorghum, 105 tobacco (P12 p. 7; P17 p. 6, Table 3 p. 12). The PSS `process_log.txt` maps each file to its source name `m82D_<condition>_<replicate>_D<day>_centre_filter.txt`. This gives 17 tomato plants: control (two runs, 2 + 3 replicates), drought 3, heat 3, high light 3 and shade 3. Scan days run from D00 to D34, where D00 = 11 days after planting (P14 p. 12). Each plant has 13 to 25 clouds. Plant identifiers exist, so the bootstrap cluster is the plant (§11.2 item 3).

**Sensor.** Faro Edge ScanArm HD, a blue-laser triangulation arm. Each plant was scanned from two opposite sides, and the arm encoders registered the two scans. The stated error is ±25 µm. Point counts range from tens of thousands to about 1 M per plant (P14 p. 13). The PSegNet derivative states 10 k to >100 k points per cloud (P12 p. 7). Lengths are in mm (P14 p. 7), and the vertical axis in the authors' frame is **y** (P14 p. 13, "up-down (y) direction").

**Format.** Plain-text files with five space-separated columns and no header: `x y z sem ins`. In `sem`, 0 = stem and 1 = leaf. In `ins`, 0 = stem and 1..n = leaf instances (PSS `data/meta_info/HR3D/README.md`, `tools/plant_info.json`). The custodian verified the format on one file only (§4).

## 2. Licence and permitted use

- **Raw geometry:** CC0-1.0 (Dryad) and CC BY 4.0 (Mendeley). Research use is permitted, with citation under CC BY.
- **Label layer and PSS files:** no data licence is stated. The PSS repository is Apache-2.0, which covers its code. The authors published the files as a public download link for benchmarking. One of them, D. Li, is the first author of the label papers. **Licence status of the labels: [?].**
- **Decision [D]:** use the cohort for research evaluation only. Do not redistribute any file or derived per-point array. Cite Conn et al. 2017a,b, Li et al. 2022 (PSegNet, PlantNet) and Du et al. 2026 wherever cohort results appear. If a journal requires an explicit data licence, ask the PSS authors before submission. This is a publication question, not a gate for the evaluation.

## 3. Label compatibility and the frozen mapping (documentation only)

CropSim tomato target classes (`tools/ml/labels.py`, `TARGETS["pheno4d_tomato"]`): 0 other, 1 stem, 2 leaf. Petiole and rachis count as **stem** by default (`petiole_as="stem"`, `LABEL_PARITY.md`).

Evidence for the HR3D semantics:
1. P12 p. 8: classes are the "stem system" and the "leaves" per species. There is no soil, pot or background class, and only leaves have instances.
2. P12 p. 9, Fig. 6(b), Sem.GT for tomato plants 1 to 4, read from the published figure rendered at 400 dpi. The stem colour runs from the main stem **along the petioles to the leaflet bases**. Leaflet blades carry the leaf colour. HR3D therefore labels petiole and rachis as stem, as Pheno4D (P01) and TomatoWUR (P02) do. The text has no explicit petiole rule, so confidence is L? (figure read-off).
3. P12 p. 10, Fig. 7(b): one leaf instance = one whole compound leaf. This does not affect semantic scoring.
4. Cross-check (2026-12-04, P22 PlantNet labels, Li et al. 2022, doi:10.1016/j.isprsjprs.2022.01.007, now mapped): P22 **confirms** petiole and rachis = stem, and also labels tiny apical leaflets and buds as stem. It **conflicts** with item 3 on instances: P22 treats each leaflet as one instance. Instance-level HR3D results are therefore not pre-registered as headline; the semantic stem/leaf mapping is unaffected. P22's published split is by cloud within growth period, so its published scores may include plant leakage.
4. Cotyledons, flowers and buds are not mentioned. Because the scheme has only two classes, every point is stem or leaf, and the mapping needs no ignore class.

**Frozen mapping [D]:**

| HR3D `sem` | Meaning | CropSim target |
|---|---|---|
| 0 | stem system (main stem, side shoots, petioles, rachis) | 1 stem |
| 1 | leaf (leaflet blades) | 2 leaf |
| any other value | not documented | abort the evaluation and declare the cohort non-harmonisable (§11.2 item 4) |

The `ins` column is ignored. The target class "other" has no ground truth. A predicted "other" on any HR3D point counts as an error (FN for the true class). Under §11.8, the IoU of "other" is undefined if it is never predicted and 0 if it is predicted. **Primary metric: plant-mIoU (stem, leaf).** The 3-class mIoU is secondary and is reported with this caveat.

**Comparability.** Absolute levels are comparable to Pheno4D's stem/leaf semantics (petiole = stem), with L? confidence. Two differences remain: HR3D has no soil or pot, and its sensor and plant age differ. The paired contrasts stay the confirmatory quantity.

**Known non-independence, disclosed:**
- `HEIGHT_GAP_DIAGNOSIS.md` lists P14 p. 7 (the published mean plant height of the same plants at D20, 64 mm) as a candidate literature seedling check. That is a paper-level summary, not point data. If a v4 check uses it, the report says so.
- Published HR3D segmentation scores are known: PSegNet tomato stem IoU 91.73 and leaf IoU 96.63 (P12 p. 9).
- The PSS README states an all-species bounding box, and the Box listing gives per-file byte sizes. The custodian read both. Neither informed any decision.

## 4. Acquisition and seal

| Item | Value |
|---|---|
| Sealed path | `C:\cropsim_work\external_sealed\hr3d\` (raw files in `raw\`, set read-only) |
| Files | 312 (`HR3DAllThree106.txt` to `HR3DAllThree417.txt`), **686,658,047 bytes**, 17 plants |
| Seal manifest | `SEAL_MANIFEST.json`: per-file SHA-256, bytes, Box file id, and plant/condition/replicate/day parsed from the published file names. Its own SHA-256 is `20cfc8905112d43d1aa44e385665a02b2143ea317fb707f640590c31e9847ac1` |
| Checksum list | `SHA256SUMS.txt`, SHA-256 `33d81d5d4c7c056fc473ea98f318bda7d464aa27e8936fdc0b429e03b8d1ca00` |
| Published checksums | None. The Box listing gives `sha1 = null`. All 312 byte sizes match the Box listing |
| Sidecars | `box_listing_HR3DAllThree.json`, plus `meta\` copies of the PSS README, `process_log.txt`, `plant_info.json` and LICENSE at the pinned commit |
| Seal record | `SEAL_RECORD.json` (identity, who may open, frozen mapping and preprocessing, pre-open checks) |
| Look log | `LOOK_LOG.jsonl` (entry 0 = custodian acquisition, not counted as a look) and `LOOK_LOG_TEMPLATE.json` |
| Logs | `E:\cropsim\out\logs\hr3d_download.log`, `hr3d_header_check.log`, `hr3d_manifest.log` |
| Scripts | `C:\cropsim_work\hr3d_tools\` (`hr3d_fetch.py`, `hr3d_header_check.py`, `hr3d_manifest.py`) |

**Everything the custodian read from the data files:** the first line of `raw/HR3DAllThree106.txt` (48 bytes), and nothing else. The check printed only: 5 fields, space separator, LF line end, all numeric, last two fields integer-valued, no header row. No value was displayed. All other operations were byte copies and SHA-256 hashes. The label-value set was **not** checked. It is a fail-closed assertion in the evaluation (§5).

## 5. Pre-registered external evaluation (event after 11)

**Who may open.** Only one `external_eval` invocation. It runs after look event 11 (the v4 held-out phase, §11.9) is logged and uses the frozen v4 checkpoints selected by expected-matrix key. It runs once. A crash may resume only on the same checkpoints, and the restart is logged. No other process may open the path. Development configs must not reference it.

**Required before the invocation** (on `a5-harness-fix`, not done here):
- The preflight leakage check rejects any development config or path matching `external_sealed|hr3d|HR3DAllThree`.
- The external loader raises unless phase = `external_eval`.

**Pre-open checks, in order:**
1. Recompute the SHA-256 of all 312 files against `SHA256SUMS.txt`. Any mismatch aborts the run.
2. Check every file's schema: 5 numeric columns and `sem` ⊆ {0, 1}. A failure aborts the run and the paper states that no independent confirmation was made.
3. Validate expected-matrix identity (§11.10, finding 2).

**Preprocessing, frozen from documentation:**
- Read `x y z sem ins`.
- Up axis, primary: **+y** (P14 p. 13). Apply (x, y, z) → (z, x, y), so that the old y becomes z.
- Up axis, sensitivity (report-only, not confirmatory): the native +z.
- Units are mm. Apply no rescale, because `normalise()` is scale-invariant.
- `normalise(xyz, lab, has_soil=False)`: the TomatoWUR path, since the clouds have no soil or pot.
- Voxel 0.012 (normalised units), the adopted v4 N, K_REAL = 4 subsets per cloud, RNG `numpy.random.default_rng(10000 + HR3D index)`.
- No cloud exclusions.

**Arms evaluated** (§11.9 table, "external" column): T0 `height` and `height_radius`, fitted on Pheno4D plants 1 to 4 and applied unchanged; R(b) and M(b) for b ∈ {1 cloud, 1 plant, 4 plants}; F(1 plant); S0. Seeds 0, 1 and 2. A-v1, A-L and A-LD are not evaluated here.

**Estimands and inference** (§11.6, §11.8):
- Primary estimand: sampled-point plant-mIoU, pooled confusion over all 312 clouds.
- Per-seed paired differences Δ_s. The report gives every signed Δ_s, their mean and SD, and the counts of positive, negative and zero Δ_s.
- Bootstrap: 2,000 resamples, **cluster = plant (17)**, one shared draw for both arms and all seeds, RNG seed 20261204.
- **H1-ext:** M(b) − R(b), three budgets. Two-sided bootstrap p (§11.6 formula), Holm step-down with m = 3 and α = 0.05. Report 95 % and 98.33 % intervals.
- **H2-ext:** S0 − R(4 plants), with a 95 % interval and no correction.
- Descriptive secondaries: M(4 plants) − R(4 plants), F(1 plant) − R(1 plant), every arm against T0, 3-class mIoU, per-class IoU, voxel-once IoU (§11.8), the +z axis sensitivity, per-condition results (5 conditions), and day strata D00–D10, D11–D20 and D21–D34.
- **Gain statement:** made only if Holm rejects, Δ_s has the same sign in all three seeds, and all five leave-one-condition-out estimates share that sign. Otherwise the report says "no consistent gain".
- Framing: "independent external cohort (HR3D tomato)". The §11.2 framing rule for Pheno4D and TomatoWUR is unchanged.

**Look-log entry.** Append one record to `C:\cropsim_work\external_sealed\hr3d\LOOK_LOG.jsonl` and to `examples/dataset/report/holdout_looks.jsonl`. Use the fields in `LOOK_LOG_TEMPLATE.json`: UTC time, event number, cohort id `hr3d_tomato_m82D_v1`, phase, invocation id, operator, code commit, checkpoint keys, SHA-256 verification result, schema result, files opened, axis rule, output path, restart reason and statistics exposed.

## 6. Verdict

The cohort is compatible and the licence permits research use with citation (label-layer licence [?], §2). It was acquired and sealed. The label mapping above was fixed from the papers and the PSS README without opening point data.

## 7. Alternatives

None was needed. If the cohort fails a pre-open check, a substitute may be named only in a dated amendment before its data are opened (§11.2 item 4).

## 8. Corpus updates (NOW suite, 2026-12-04)

- P12 map §10 and 3 rows: HR3D label scheme, petiole/rachis = stem (Fig. 6b, p. 9), compound-leaf instance (p. 10).
- P14 map addendum and 3 rows: scanner, y-up frame (p. 13), mm (p. 7), data deposits.
- `PARAMETER_TABLE.csv`: 6 rows added.
- P22 PlantNet ([doi:10.1016/j.isprsjprs.2022.01.007](https://doi.org/10.1016/j.isprsjprs.2022.01.007)) was **not retrieved**. Heyoka resolved Crossref metadata only, with no catalog file. Title searches returned nothing, and Tor stalled during bootstrap. It is listed in `literature/addendum/links.html`.
- The published PSS paper ([doi:10.1016/j.isprsjprs.2026.09.003](https://doi.org/10.1016/j.isprsjprs.2026.09.003)) was not retrieved either. Its arXiv v1 is P17.
- Study folder: `literature/addendum/work/hr3d_2026-12-04/`.
