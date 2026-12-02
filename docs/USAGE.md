# Running the simulator

Build native code and the application from the ASCII workspace junction:

```powershell
Set-Location E:\cropsim
./scripts/build.ps1 -Preset msvc -Config Release
./scripts/unity/unity_build_player.ps1 -Backend Mono -Out E:\cropsim\out\players\production-mono
```

Start `out/players/production-mono/CropSim.exe` for the application. Select crop, named parameter set, model and seed, then run. Right-drag outside the controls to orbit and use the mouse wheel to zoom. The timeline displays already stored days; it does not rerun or alter the simulation. The parameter foldout shows the evidence flags and source-page identifiers used by the native model. Saved reports reference the complete `metrics.tsv` and `provenance.json` files.

The model choices are explicit scientific approximations: B uses botanical anchors, F adds bounded stochastic self-similar rewriting/variation, and S applies a reduced source/sink dry-matter budget with feedback into leaf expansion and fruit size. The application does not present outputs as measured observations or calibrated yield predictions.

## Native command line

Create a UTF8 JSON run specification, for example:

```json
{
  "template": "E:/cropsim/data/crops/tomato/tomato.yaml",
  "paramset": "rx958_managed_reference",
  "variant": "B",
  "seed": 42
}
```

Save it as `out/spec.json`, then:

```powershell
./out/install/msvc/Release/bin/cropsim.exe run out/spec.json --out out/run.json --hash-every-day
./out/install/msvc/Release/bin/cropsim.exe metrics out/run.json --csv out/metrics.csv
./out/install/msvc/Release/bin/cropsim.exe mesh out/run.json --day 106 --format gltf --out out/plant.gltf
```

An omitted day limit runs to the scenario's management or safety endpoint. A shorter explicit `--days` request is a partial run. Neither means biological death. For indeterminate tomato, maturity belongs to fruit cohorts; management terminates the represented season. For maize and potato, the model also records physiological maturity separately from the scheduled management end. Exact inputs, estimates and model limitations remain in the output manifest.

A run may explicitly select `phenology.lifecycle.endpoint_kind` as `physiological_maturity`. It then ends at the actually reached temperature-dependent maturity event, without asserting organism death. An earlier management or safety limit still ends the run with its own reason. Indeterminate tomato rejects a whole-plant maturity endpoint when no such event is defined. Run-spec overrides use JSON Pointer paths, for example `"overrides":{"/phenology/lifecycle/endpoint_kind":{"v":"physiological_maturity","conf":"D"}}`; parameter-set YAML uses its documented dotted/id-selector paths. A maturity endpoint has no fixed predicted terminal calendar day. Reports distinguish the configured earliest harvest from the first harvest actually reached.

Parameter sets accept a registered name or explicit YAML file path. Relative input-template paths resolve beside the run specification. Actual accented and Chinese input/export path names are covered by subprocess tests. Unknown options, unresolved evidence or invalid dimensions return nonzero status and diagnostics.

For measured daily weather, add this block to the run specification:

```json
"environment": {
  "mode": "weather_file",
  "weather_file": "E:/cropsim/out/weather.csv"
}
```

The CSV requires `day,temperature_degC`, with consecutive days starting at 1. Optional columns are `date,radiation_mj_m2_day,par_mj_m2_day,water_stress,nitrogen_stress`. Provide enough rows for the requested scenario. Radiation is daily energy per square metre; global radiation and PAR retain distinct bases. Stress multipliers lie between zero and one. Missing weather days cause a validation error rather than automatic extrapolation or repetition. Parsed rows and their hash are embedded in standalone bundles. Explicit daily-temperature arrays repeat only when `repeat_daily_temperature:true` is requested.

## Scans and descriptors

In the application, select a stored day with a developed canopy and scan it. Ordinary mode includes opaque soil. The separate see-through mode is explicitly labelled fiction. Point exports retain individual organ ids, scientific classes and days; a neighbouring JSON file records the scanner configuration, state hash, seed and class counts. A terminal harvested/senescent crop can produce very few plant returns even while the ground produces many points.

For native TLS, supply a scanner JSON such as:

```json
{
  "positions": [[2,0,1]],
  "target": [0,0,0.7],
  "fov_deg": 45,
  "angular_step_deg": 0.5,
  "max_range_m": 30,
  "range_noise_m": 0.001,
  "dropout": 0
}
```

Coordinates are core right-handed Z-up metres. The Unity view converts to Y-up and changes triangle winding. Native glTF also exports Y-up. Scan/export with:

```powershell
./out/install/msvc/Release/bin/cropsim.exe scan out/run.json --day 106 --scanner out/scanner.json --format laz --out out/plant.laz
& 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -X utf8 -m cropsim_tools.fractal out/plant.laz --exclude-soil --out out/descriptors.json
```

The descriptor tool accepts CSV, ASCII PLY, LAS and LAZ. Soil exclusion requires CropSim labels and removes organ_id zero. Reported slopes and lacunarity are finite-sample descriptors with an explicit grid/scale convention, not a proof of fractality or an inferred botanical species.

## Literature evidence lookup

`python -m cropsim_tools.paramtable stats` reports the core and addendum master tables used by default. `lookup` and `evidence` query both; an explicit `--table <csv>` selects a single corpus file. Updated aggregate files invalidate the loader cache. Core/addendum aliases preserve their source ids; calibration should group identical DOI/hash records as a single underlying study.

## Ensembles and recording

```powershell
& 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -X utf8 -m cropsim_tools.ensemble data/crops/tomato/tomato.yaml --paramset data/crops/tomato/paramsets/rx958_managed_reference.yaml --seeds 42 43 44 --out out/ensemble
```

Each seed retains its specification, provenance, daily metrics and hashes. The summary aligns actual days and reports the available sample count, mean, sample standard deviation and range; it does not silently pad a shorter crop season.

Growth recording renders the camera to an off-screen texture and uses a bounded asynchronous GPU-readback/encoder pipeline. It records the run's actual day range in 300 presentation frames by default; frame count is not crop lifespan. Video requires hardware graphics and an approved compatible ffmpeg executable. Set the process environment variable `CROPSIM_FFMPEG` to its path when using another workstation. The current compatible local LGPL build is documented in the project rules. NVENC is preferred, with Windows Media Foundation H264 as the verified fallback. A manifest records frame count, encoder, adapter, lifecycle and SHA256.

## Automated player smoke

```powershell
./out/players/production-mono/CropSim.exe -batchmode -selftest -scan -crop tomato -output E:\cropsim\out\smoke -logFile E:\cropsim\out\logs\smoke.log
```

The scan smoke selects the stored day with maximum leaf area and requires actual plant returns. It writes `player_selftest.json`, reports, tables, scan points and scanner metadata. `-paramset`, `-variant`, `-runSpec`, `-bundle`, `-scanDay` and `-capture <mp4>` select other supported workflows. Use batch mode without `-nographics` for scan display or video. Errors are redirected to the log and return a nonzero exit code; no Windows error dialog is required.
