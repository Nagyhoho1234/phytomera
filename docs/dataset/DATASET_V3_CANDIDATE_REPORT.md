# Dataset v3 candidate: D1 to D5 and preflight, before and after (2026-12-04)

Candidate `C:/cropsim_work/dataset-v3` (not copied to E:, no training). Generator: main e91a91d (v2.2 final) plus dataset-fixes
F1 (5333506, 4df8009), F3 (eee4a5e), F4 and amendment (fad4149), config 9488a25. Config `examples/dataset/v2.json`, SHA-256
`965484dd...`. 59,897 samples (11,743 content duplicates dropped before writing), 6.09 G points, 1,800 series, 0 failed series,
44 workers, 9,180 s. All samples model version 2. One documented look: `examples/dataset/report/holdout_looks.jsonl`
(real statistics from the cache, `real_statistics_recomputed: false`). Metrics are for the Pheno4D-matched `tri_matched` scanner.

| Check | Tomato before (v2 data) | Tomato after | Maize before | Maize after |
|---|---|---|---|---|
| D1 stem radial / share | 0.32 / 2.45 F | 0.44 / 0.62 F | 4.71 / 0.26 F | 5.34 / 0.33 F |
| D2 height ratio / min leaf share | 3.97 / 0.003 F | 0.31 F / 0.53 pass | 0.72 pass / 0.000 F | 0.14 F / 0.000 F |
| D3 sparse / voxel ratio / NN ratio | pass | 0.0 / 1.08 pass / **4.62 F** | 12.7 voxel, 3.02 NN F | 13.6 voxel F / 5.56 NN F |
| D4 duplicates, train seeds | pass | pass (0.0, 43) | pass | pass |
| D5 soil radial ratio | pass | 1.18 pass | 3.19 F | 3.44 F |
| Preflight (CPU checks) | exit 10, S leaf share 0.0017 | pass (leaf share ok) | exit 10, density | pass (density only warns) |

Prediction check (diagnosis section 4 and 6, "no F2" row): predicted tomato F/F/P/P/P and maize F/F/F/P/F, preflight both pass. Matched
except tomato D3: its NN spacing ratio fails (4.62), predicted pass. Cause not investigated (F7, the point cap and randomised
spacing clamp, was not applied; no parameter was tuned). Tomato D2 height 0.31 against the projected 0.19 (v2.2 final height fix).
Maize D5 stays failed as projected: the plants are tiny (height ratio 0.14), so a 5 to 10 cm pot fills the normalised disc.
Maize D1/D2/D3 fail for the causes in the diagnosis (plant size and label semantics; real day 1 leaf share is also 0.000).

Not applied: F2 (seedling geometry, Track E decision), F6, F7, F8, F9.
