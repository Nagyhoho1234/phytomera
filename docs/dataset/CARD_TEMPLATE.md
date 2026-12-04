# Dataset card: <name>

| Field | Value |
|---|---|
| Name / version | `<manifest.name>`, `dataset_version` <1 or 2> |
| Generator | CropSim `<version>` (`cropsim dataset <config>`), config SHA-256 `<manifest.config_sha256>` |
| Plant model | `manifest.model_versions` (required version >= 2 for `dataset_version` 2) and `model.profile` / `model.version` in every sample JSON; v1 frozen baseline models are refused |
| Licence | CC BY 4.0 (`"license": "CC-BY-4.0"` in `manifest.json`); full text `LICENSES/CC-BY-4.0.txt` |
| Copyright | Copyright 2026 Fehér Zsolt Zoltán |
| Data type | Simulated labelled LiDAR point clouds (`simulated_data: true`); not observations |
| Samples / points | `<sample_count>` / `<total_points>` |
| Splits | by biological seed, rule in `manifest.split_rule` |

## Attribution

Please cite: Fehér Zsolt Zoltán, CropSim synthetic LiDAR dataset `<name>`, version `<version>`, CC BY 4.0.

## Third-party inputs

Plant parameters come from published models with per-value provenance (see `THIRD_PARTY.md`). DROPS-derived calibration
files (CC BY-SA 4.0) and WOFOST/PCSE parameter data (EUPL) are inputs, not part of this dataset's licence. Pheno4D and
TomatoWUR were used only for evaluation and are not redistributed.

## Limits

Everything is simulated; scanner noise values flagged [E] are estimates. See `docs/DATASET.md`.
