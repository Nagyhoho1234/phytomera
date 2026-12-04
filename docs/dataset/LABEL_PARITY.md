# Label parity: CropSim part classes against Pheno4D and TomatoWUR (A5.1)

Code: `tools/ml/labels.py` (tables, checks, hold-out helpers), `tools/ml/common.py` (shims for A4/A5.0), tests in
`tools/ml/tests/test_labels.py`. Plan reference: `docs/TRACK_A_IMPROVEMENT_PLAN.md` section 1.2 and D1.

## 1. Hold-out discipline and looks

- Pheno4D plants 1 to 4 are train, 5 to 7 are test only. All of TomatoWUR is test only. No look below touched plants 5 to 7
  or TomatoWUR clouds. TomatoWUR semantics come from its documentation (P02 p. 9, Table 3), not from the data.
- Disclosure: the planning phase (A4 diagnosis) also inspected `Tomato05/T05_0315_a.txt` (test plant) for label semantics only,
  no parameter was set from it. A5.1 does not use it.
- Looks in A5.1: 24 labelled clouds (tomato plants 1 to 4, days 0307/0315/0325; maize plants 1 to 4, days 0321/0324/0325),
  run twice (48 log lines) in `out/logs/a51_holdout_looks.jsonl`, result in `out/logs/a51_audit.json`,
  reproduce with `python -I -X utf8 tools/ml/labels.py --pheno4d <zip> --out <json> --look-log <jsonl>`.
- Helpers: `assert_pheno4d_train`, `assert_disjoint_plants`, `assert_not_tomatowur(source, purpose)`,
  `assert_no_hash_overlap`, `log_look`. The audit itself refuses held-out plants.

## 2. Machine-checked label semantics

### Pheno4D tomato (columns x y z label): petiole and rachis are STEM
Evidence (train plants 1 to 4, last labelled day 0325; `labels.tomato_stem_evidence`):

| Plant | stem radial median (mm) | stem p90 (mm) | stem points beyond 4 mm of lower-stem axis | far-stem points inside the leaf radial envelope |
|---|---|---|---|---|
| T01 | 23.8 | 80.5 | 0.93 | 1.00 |
| T02 | 30.1 | 76.7 | 0.89 | 1.00 |
| T03 | 30.2 | 91.1 | 0.93 | 1.00 |
| T04 | 29.4 | 70.5 | 0.93 | 1.00 |

Plant heights are 103 to 172 mm, so a stem radial median of 24 to 30 mm cannot be the main stem alone. The extra stem points are
petiole and rachis, which lie within the leaf envelope. Verdicts `tomato_stem_includes_petiole_rachis` and
`tomato_far_stem_inside_leaf_envelope` are true. Earlier days show the same trend (0315: 0.68 to 0.87 beyond 4 mm).
Negative result kept: the test "far stem touches leaflet blades within 3 mm" gives only 0.09 to 0.17 on day 0325 (petioles are long and
blades touch only distally), so it is not used as evidence. The rachis/petiole boundary inside the stem class cannot be resolved
from the labels, and it does not need to be: both map to stem.
Leaf instances are leaflet scale (up to 41 per cloud for T01).

### Pheno4D maize (columns x y z collar tip)
- Index 3 (column 4, collar method): 0 soil, 1 stem (plus unexpanded leaves), >= 2 leaves. All 12 checked clouds have label 1.
- Index 4 (column 5, leaf-tip method): 0 soil, >= 1 leaf regions, no stem label; each region is blade plus stem down to the next
  leaf. Region counts 4 to 6.
- Both columns agree on soil (disagreement <= 0.03 % of points). `check_pheno4d_maize_array` asserts this.
- A4 used the collar column binarised (other/plant). The tip column binarises to the same task. A collar 3-class task
  (`scheme="collar3"`) exists but is unstable day to day and stays deferred.

### TomatoWUR (documentation)
1 leaf, 2 main stem, 3 pole, 4 side stem including petiole, petiolule and rachis, 255 not annotated or noise (P02 p. 9, Table 3).
`check_tomatowur_semantic` rejects any other value (NaN allowed, mapped to ignore). Petiole and rachis are side stem here, so they are
stem on the common target, in agreement with Pheno4D.

## 3. Mapping tables (CropSim organ_class to target class)

New CropSim classes: 16 petiole, 17 rachis (A5.2 emits them; v1 data never contain them, so the v1 tables are unchanged).

| CropSim class | pheno4d_tomato | tomatowur (common3) | pheno4d_maize |
|---|---|---|---|
| 0 none/soil, 3 root | other | other | other |
| 1 stem | stem | stem (CropSim has no main/side split) | plant |
| 2 leaf (blade), 11 cotyledon | leaf | leaf | plant (2, 11) |
| 16 petiole, 17 rachis | stem (policy `petiole_as`, default) | stem | ignore |
| 7, 8, 10, 12, 13 (kernel, ear, seed, tassel, coleoptile) | ignore | ignore | plant |
| 4, 5, 9, 14, 15, 6 (flower, fruit, stolon, inflorescence, mother tuber, tuber) | ignore | ignore | ignore |

`synth_lut(target, petiole_as)` with `petiole_as` in `stem` (evidence-based default), `leaf` (the v1 behaviour, for the sensitivity
arm), `ignore`. `common.synth_map(crop, petiole_as="stem")` is the shim for A5.0.

Real labels to common classes:
- Pheno4D tomato: 0 soil to other, 1 stem to stem, >= 2 to leaf.
- Pheno4D maize: collar or tip column > 0 to plant, 0 to other.
- TomatoWUR common3: 1 leaf to leaf, 2 and 4 to stem, 3 pole to other, rest ignored. `doc4`: leaf, main stem, pole, side stem (CropSim
  cannot emit main/side separately yet, so doc4 is for later use).

## 4. Proposed correction to literature map P01 (for the literature owner to sign off)

`literature/addendum/maps/P01.md` line 36 currently reads:
"Note: in tomato the compound-leaf petiole/rachis visually is labelled as part of the leaf instance in Fig 5 (rachis inside the coloured leaf) [? from figure]."

Proposed replacement:
"Note: in the released tomato labels the compound-leaf petiole and rachis are in the *stem* class (label 1), and only leaflet blades
carry leaf instance labels (up to 41 per cloud). Evidence: train plants T01 to T04 on the last labelled day, 89 to 93 % of stem
points lie more than 4 mm from the lower-stem axis (radial median 24 to 30 mm on 103 to 172 mm tall plants), all inside the leaf radial
envelope [D, data check by A5.1, `docs/dataset/LABEL_PARITY.md`]. The earlier reading of Fig. 5 is superseded."

## 5. Open points

- The petiole to rachis boundary and the leaflet base are not separable from the Pheno4D labels. Sensitivity arm `petiole_as="leaf"` is
  available if the plan's risk row (label semantics uncertain) needs it.
- TomatoWUR side stem merges petiole with true side shoots; CropSim stem branches map to stem in both cases.
