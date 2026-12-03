# Synthetic labelled LiDAR dataset (`cropsim dataset`)

Track A of the CropSim 1.0 plan. One command sweeps crop x model variant x scenario x seed x day x scanner and writes labelled point clouds with sample-level ground truth. Everything is simulated: the plants are literature-driven virtual plants and the scanners are models, so the output is neither an observation nor a calibrated yield forecast.

```powershell
$native = 'E:/cropsim/out/install/msvc/Release/bin/cropsim.exe'
& $native dataset examples/dataset/smoke.json --out out/dataset-smoke --workers 4    # 24 samples, seconds
& $native dataset examples/dataset/v1.json    --out D:/data/cropsim-lidar-v1 --workers 16  # 10,800 samples
```

Decision [D]: a native subcommand, not a Python driver. One `Simulation` per (crop, variant, scenario, seed) series is stepped once and every requested day is scanned from it, so a series of 20 samples costs one plant run. Series run on a worker pool (at most 16 threads); results are collected by series index, so output is byte-identical for any worker count. `cli.dataset_smoke` runs the smoke config with 1 and 3 workers and compares every file.

## Config

`dataset_version: 1`, `name`, `formats` (`ply`, `laz`), `workers`, `split` (`train`/`val`/`test` fractions and `salt`), `crops` (`id`, `template`, `paramset`, `days` since sowing; template paths are relative to the config), `variants` (F, B, S), `scenarios` (`id`, `environment`, optional `scenario`), `seeds` (`{start,count}` or a list) and `scanners` (a scanner JSON with an `id`; see below). Days beyond a run's numerical safety limit are listed under `skipped` in the manifest, never padded.

## Output

```
<out>/manifest.json                    all samples, SHA-256 of every file, split rule, config echo
<out>/<split>/<crop>/<sample>.ply      binary little-endian PLY: float x y z, float intensity, uint organ_id, ushort organ_class, ushort day
<out>/<split>/<crop>/<sample>.json     ground truth, scanner report and provenance
```

`organ_id` is the instance label (0 is soil) and `organ_class` the semantic class (0 soil, 1 stem, 2 leaf, 3 root, 4 flower, 5 fruit, 6 tuber, 7 kernel, 8 ear, 9 stolon, 10 seed, 11 cotyledon, 12 tassel, 13 coleoptile, 14 inflorescence, 15 mother tuber). Coordinates are core right-handed Z-up metres in a local frame. Sample JSON carries organ counts by type, leaf area, plant height, fruit/ear/tuber counts, emergence day, state hash, biological and observation seeds, the effective scanner parameters with a provenance flag for each, per-stage dropout/mixed-pixel counts and multi-view registration residuals.

Splits are by biological seed: `u` = first 32 bits of SHA-256(`salt:seed`) / 2^32 decides train, val or test, so no seed appears in two splits. The observation seed of a sample is derived from (seed, scanner id, day) with SHA-256.

## Scanner profiles (`core/src/observe`)

A scanner JSON picks `profile` and may override any parameter; overrides are flagged `[D] user-supplied`. Without `profile` the keys apply to `tls_reference`. The legacy `cropsim scan` is unchanged.

| Profile | What it models | Main sources |
|---|---|---|
| `tls_reference` | one ideal first-hit view with soil | design |
| `tls_field_registered` | three positions 120 degrees apart, ~1 mm range noise, incidence-dependent noise, random and grazing-angle dropout, intensity detection threshold, finite beam footprint with mixed pixels, per-view pose error recovered by ICP | L11 p3, L01 p12/p16 |
| `triangulation_pheno4d` | hand-guided laser-line sweeps at a 100 mm stand-off, 116 mm line, 0.012 mm range error, three elevation passes, two depth levels, jittered sweep spacing, 45 micrometre arm pose error, soil included | P01 p5-6 |

Mixed pixels: six sub-rays on the beam footprint; if their ranges differ by more than `mixed_pixel_gap_m` the return is placed at their mean range (a floating edge point). Registration: each view after the first receives a random rigid pose error, then point-to-point ICP (Horn closed form) against the already registered views; the report lists the injected and residual error in mm. Density is a design parameter: the simulated line spacing is about 300 times coarser than the real sensor's, so a cloud has 1e4-1e5 points instead of millions. Every key of every profile is listed with its flag in `profiles.cpp` and in each sample JSON (`scan_report.provenance`).

## Limits

The plant geometry is the existing procedural organ mesh (no leaf curvature, hairs or specular behaviour). Noise and dropout values flagged [E] have no mapped source. Real data (Pheno4D, TomatoWUR) is held out: it is never used to set a parameter, only to measure the domain gap (`tools/dataset/domain_gap.py`).
