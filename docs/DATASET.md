# Synthetic labelled LiDAR dataset (`cropsim dataset`)

Track A of the CropSim 1.0 plan. One command sweeps crop x model variant x scenario x seed x day x scanner and writes labelled point clouds with sample-level ground truth. Everything is simulated: the plants are literature-driven virtual plants and the scanners are models, so the output is neither an observation nor a calibrated yield forecast.

**Plant model version.** `dataset_version` 2 runs the version 2 plant models (versioned run spec, `run_spec_version` 1 with the variant's current `model_profile`, version >= 2). Each sample JSON has `model.{run_spec_version,profile,version}`; `manifest.model_versions` records the requirement and the per-version sample counts. The generator refuses a v2 config pinned to model version 1, and the validator fails a v2 dataset that contains any version 1 sample. (Dataset `cropsim-lidar-v2`, config hash `bb44616516b2`, was built with the v1 models by mistake: see `docs/dataset/DATASET_V2_GAP_DIAGNOSIS.md`.)

```powershell
$native = 'E:/cropsim/out/install/msvc/Release/bin/cropsim.exe'
& $native dataset examples/dataset/smoke.json --out out/dataset-smoke --workers 4    # 24 samples, seconds
& $native dataset examples/dataset/smoke_v2.json --out out/dataset-smoke-v2 --workers 4  # 84 samples with part labels, scene objects and randomisation, about 1 minute
& $native dataset examples/dataset/v1.json    --out D:/data/cropsim-lidar-v1 --workers 16  # 10,800 samples
```

Decision [D]: a native subcommand, not a Python driver. One `Simulation` per (crop, variant, scenario, seed) series is stepped once and every requested day is scanned from it, so a series of 20 samples costs one plant run. Series run on a worker pool (at most 16 threads); results are collected by series index, so output is byte-identical for any worker count. `cli.dataset_smoke` runs the smoke config with 1 and 3 workers and compares every file.

## Config

`dataset_version: 1` or `2`, `name`, `formats` (`ply`, `laz`), `workers`, `split` (`train`/`val`/`test` fractions and `salt`), `crops` (`id`, `template`, `paramset`, `days` since sowing and/or `days_since_emergence` as a list or `{from,to,step}`, resolved per run from that run's own emergence day; template paths are relative to the config), `variants` (F, B, S), `scenarios` (`id`, `environment`, optional `scenario`, optional `variants` restricting the scenario to those variants), `seeds` (`{start,count}` or a list), `deduplicate` (default on for version 2) and `scanners` (a scanner JSON with an `id`; see below). Days beyond a run's numerical safety limit are listed under `skipped` in the manifest, never padded.

## Output

```
<out>/manifest.json                    all samples, SHA-256 of every file, split rule, config echo
<out>/<split>/<crop>/<sample>.ply      binary little-endian PLY: float x y z, float intensity, uint organ_id, ushort organ_class, ushort day
<out>/<split>/<crop>/<sample>.json     ground truth, scanner report and provenance
```

`organ_id` is the instance label (0 is soil) and `organ_class` the semantic class (0 soil, 1 stem, 2 leaf, 3 root, 4 flower, 5 fruit, 6 tuber, 7 kernel, 8 ear, 9 stolon, 10 seed, 11 cotyledon, 12 tassel, 13 coleoptile, 14 inflorescence, 15 mother tuber, 16 petiole, 17 rachis, 18 support pole, 19 pot rim). Coordinates are core right-handed Z-up metres in a local frame. Sample JSON carries organ counts by type, leaf area, plant height, fruit/ear/tuber counts, emergence day, state hash, biological and observation seeds, the effective scanner parameters with a provenance flag for each, per-stage dropout/mixed-pixel counts and multi-view registration residuals.

**Part classes (A5.2, D1).** With `part_labels: true` the petiole (16) and rachis (17) triangles of a tomato leaf are reported as their own class. They keep the leaf's `organ_id`, so the instance label is unchanged, and the leaflet blades stay class 2. The tags come from a per-triangle span list on the mesh (`Mesh::part_spans`, filled by the two vein `tube` calls of `tomato_foliage`). No vertex, index, bounds or existing hash changed: `tools/dataset/mesh_hash_proof.py` found 15 of 15 OBJ meshes (tomato and maize, F/B/S) byte-identical before and after. Maize and potato have no part tags. With `part_labels: false` (the default, so every v1 config) no 16 or 17 point appears. The sample JSON `label_classes` always lists 0 to 19, and `scan_report.points_by_class` counts them. The validator accepts 16/17 only on tomato clouds with the flag on, folds them into the leaf class for its one-id-one-class check, and compares the JSON class histogram with the PLY.

**Scene classes (A5.3, D5).** Pot rim (19, reserved `organ_id` 4000000001) and support pole (18, 4000000002) exist only when a scanner asks for them. Soil stays class 0 with organ id 0. Mapping to a target label set (for example TomatoWUR pole or other) is the consumer's job in `tools/ml`.

Splits are by biological seed: `u` = first 32 bits of SHA-256(`salt:seed`) / 2^32 decides train, val or test, so no seed appears in two splits. The observation seed of a sample is derived from (seed, scanner id, day) with SHA-256.

## Scanner profiles (`core/src/observe`)

A scanner JSON picks `profile` and may override any parameter; overrides are flagged `[D] user-supplied`. Without `profile` the keys apply to `tls_reference`. The legacy `cropsim scan` is unchanged.

| Profile | What it models | Main sources |
|---|---|---|
| `tls_reference` | one ideal first-hit view with soil | design |
| `tls_field_registered` | three positions 120 degrees apart, ~1 mm range noise, incidence-dependent noise, random and grazing-angle dropout, intensity detection threshold, finite beam footprint with mixed pixels, per-view pose error recovered by ICP | L11 p3, L01 p12/p16 |
| `triangulation_pheno4d` | hand-guided laser-line sweeps at a 100 mm stand-off, 116 mm line, 0.012 mm range error, three elevation passes, two depth levels, jittered sweep spacing, 45 micrometre arm pose error, soil included | P01 p5-6 |

Mixed pixels: six sub-rays on the beam footprint; if their ranges differ by more than `mixed_pixel_gap_m` the return is placed at their mean range (a floating edge point). Registration: each view after the first receives a random rigid pose error, then point-to-point ICP (Horn closed form) against the already registered views; the report lists the injected and residual error in mm. Density is a design parameter: the simulated line spacing is about 300 times coarser than the real sensor's, so a cloud has 1e4-1e5 points instead of millions. Every key of every profile is listed with its flag in `profiles.cpp` and in each sample JSON (`scan_report.provenance`).

### Scale-aware spacing rule (A5.3, D3)

`spacing_rule: "voxel_fraction"` sets the sweep spacing (`profile_spacing_m` and `line_spacing_m`; for grid scanners the angular step spans the same length at the view distance) from the plant height H of the scanned mesh:

`spacing = max(spacing_fraction x spacing_voxel_normalised x spacing_crop_radius_h x H, sensor floor)`, which is 0.5 x 0.012 x 1.2 x H = 0.0072 H with the defaults.

Source and provenance. The factors 0.012 and 1.2 are the consumer's own voxel edge and unit length (`tools/ml/common.py` `VOXEL` and `RADIUS_H`), a design decision [D]. The factor 0.5 is [E]: the Nyquist-Shannon half-sampling criterion, so at least two returns cross every voxel edge and voxel occupancy is not limited by scan-line striping. None of the addendum sensing maps states it. The floors are [M] from the sensor papers: 0.012 mm along-line spacing of the Pheno4D laser-line scanner (P01 p6; `spacing_min_m`) and about 2 mm at 5 m, 0.023 degrees, for the TLS profile (L11 p3; `angular_step_min_deg`, derived). The rule depends on plant height only. It is not fitted to Pheno4D or TomatoWUR statistics, and no real-data metric chooses any of its constants. Every sample records `scan_report.spacing` (rule, H, rule spacing, random scale, effective spacing, any budget coarsening).

`ray_budget` is a compute safeguard [D]: when the estimated ray count exceeds it, both spacings are coarsened uniformly and the factor is recorded (`budget_coarsening_factor`). For a seedling a centimetre tall the rule alone asks for 10^7 rays. v2 uses a budget of 2.5e6, so only the first days after emergence are coarser than the rule. `max_points` (v2: 200 000) is the existing deterministic uniform thinning cap, applied after the scan.

### Scene realism (A5.3, D5)

| Key | Meaning | Provenance |
|---|---|---|
| `ground_radius_h` | soil disc radius of at least this many plant heights; v2 uses 1.8 = 1.5 x the normalisation crop radius (1.2 H) | [D] |
| `ground_sweep_radius_h` | sweep scanners add a top-down soil pass on concentric rings out to this many plant heights (v2: 1.2, the crop radius) | [D] |
| `soil_extent` | `disc` (default: radius from `ground_radius_h`) or `pot`: soil disc and sweep pass limited to a per-sample pot radius drawn from `pot_rim_radius_m`, independent of plant height; the rim sits at the soil edge. Used by `tri_matched` from the 2026-12-04 amendment (plan section 9) | [D] design rule, range [E]; Pheno4D plants grow in pots (P01 p6, p15) |
| `pot_rim_probability`, `pot_rim_radius_m` [0.05, 0.10], `pot_rim_wall_height_m`, `pot_rim_width_m` | thin pot wall and rim lip at the soil plane around the plant axis | [E]: Pheno4D plants grow in pots (P01 p15), no dimension reported |
| `pole_probability`, `pole_offset_m` [0.025, 0.06], `pole_radius_m`, `pole_height_h` | vertical round stake beside the plant | [E]: TomatoWUR scenes contain a pole (P02 p9), no dimension reported |

The soil disc beyond the pot stands for the mount or growth-station floor and keeps the soil label, as in v1. Presence, radius, offset and azimuth of rim and pole are drawn from the observation seed and recorded in `scan_report.randomisation.scene`, together with the soil radii.

### Scanner domain randomisation (A5.3, D6)

`randomise: true` draws per sample, deterministically from the observation seed (SHA-256 of biological seed, scanner id and day; counter-based streams 201 to 214), these values: a log-uniform spacing scale in [0.5, 2] (`randomise_spacing_scale`), range-noise scale [0.5, 2], pose-error scale [0.5, 2] (translation and rotation), dropout in [0, 0.05], grazing fade start in [65, 80] and end in [85, 89.5] degrees, and a view count of 2 to 4 (grid: views; sweep: elevation passes evenly spaced from 0 to 80 degrees). Scale ranges are [D], dropout and grazing ranges [E]. All draws, the effective parameters that changed (`effective_params`) and the scene draws are written to `scan_report.randomisation`. No real-data metric chose a range.

### Profile separation (A5.3, D9)

TLS and triangulation clouds are separate scanners with separate ids in the v2 config (`tls`, `tri_matched`), `samples_by_scanner` in the manifest, and the profile name in every sample JSON (`scanner.profile`). The v2 TLS scanner is neither randomised nor rule-spaced. Training and reports name the profile explicitly. The matched, Pheno4D-like subset is the `triangulation_pheno4d` profile only.

### Diversity and de-duplication (A5.3, D4)

`examples/dataset/v2.json`: tomato days 1 to 25 after emergence plus five later days, maize days 1 to 15 after emergence plus five later days, potato ten days as in v1; 60 seeds (43 train, 6 val, 11 test under the v2 salt); variants F, B, S; scenarios baseline (20 C), warm (24 C) and cool (16 C) for all variants, and `lowlight` for S only, because v1 showed F and B clouds identical under baseline and lowlight. Samples whose cloud bytes equal an earlier sample (early days before variants or scenarios diverge) are dropped in series order and listed under `deduplicated` in the manifest. The validator reports the remaining content-hash duplicate rate (limit 1 %, `--max-duplicate-rate`). Do not run the full v2 before the E4 re-baseline: the plants change.

### Cost (measured 2026-12-04, 4 workers on the 24-core host)

`examples/dataset/smoke_v2.json` (3 crops, variants B and S, 2 seeds; 108 samples, 84 after de-duplication, 9.5 M points): 62 s wall. The triangulation scanner is 95 % of it: about 5 CPU-s per sample at 0.4 to 2.5 M rays (about 6 microseconds per ray with the finite-footprint sub-rays), the TLS scanner under 1 CPU-s. One v2 tomato series (30 days, both scanners) takes 118 s on one worker. Estimate for the full v2 on 16 workers: 1,800 series and about 72,000 samples before de-duplication, about 150,000 CPU-s, so roughly 2.5 to 3.5 hours, and about 170 GB of PLY (2.6 MB per sample on average; the matched scanner writes up to 200 000 points x 24 bytes).

## Licence

The synthetic dataset (point clouds, sample JSON, manifest, report pages and figures) is licensed under CC BY 4.0, copyright 2026 Fehér Zsolt Zoltán; the code that generates it is Apache-2.0. Cite the dataset with its manifest `name`, config SHA-256 and the CropSim version. `manifest.json` carries `"license": "CC-BY-4.0"`. The clouds are simulated; no Pheno4D or TomatoWUR data is included. Parameter inputs keep their own licences (`THIRD_PARTY.md`); DROPS-derived calibration files are CC BY-SA 4.0 and are not part of the dataset licence. Card template: `docs/dataset/CARD_TEMPLATE.md`.

## Limits

The plant geometry is the existing procedural organ mesh (no leaf curvature, hairs or specular behaviour). Noise and dropout values flagged [E] have no mapped source. Real data (Pheno4D, TomatoWUR) is held out: it is never used to set a parameter, only to measure the domain gap (`tools/dataset/domain_gap.py`).
