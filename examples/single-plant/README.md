# Reproducible RX958 scenario pack

These six tomato scenarios share the RX958 managed reference parameter set, the reduced dry-matter model S (model version 2 since the E4 re-baseline, 2026-12-04; version 1 stays available for old runs), and biological seed `18446744073709551615`. The inputs use run specification v2 and carry exploratory [D] evidence. They exercise model responses to prescribed conditions. They do not calibrate cultivar responses or predict observed yields. [Forcing presets](../../unity/CropSim/Assets/CropSim/Core/ScenarioPresets.cs)

| Input | Daily mean temperature (°C) | PAR (MJ m⁻² d⁻¹) | Water multiplier | Nitrogen multiplier | Management contrast |
|---|---:|---:|---:|---:|---|
| [Baseline](baseline.json) | 20 | 6 | 1 | 1 | |
| [Cooler](cooler.json) | 16 | 6 | 1 | 1 | |
| [Warmer](warmer.json) | 24 | 6 | 1 | 1 | |
| [Lower PAR](lower-par.json) | 20 | 3 | 1 | 1 | |
| [Imposed water and nitrogen limits](resource-limits.json) | 20 | 6 | 0.6 | 0.8 | |
| [Topped](topped.json) | 20 | 6 | 1 | 1 | Primary shoot arrest at the opening of day 70 |

Water and nitrogen values are dimensionless prescribed multipliers. The model uses their minimum. The topping date is an exploratory management choice (E4 re-baseline: day 70, was 43 under model version 1). On day 69 the matching model-version-2 baseline has an established primary stem and four initiated trusses; the first truss appears on day 45. The event targets the primary shoot and leaves those trusses in place. All six scenarios share the template's automatic picking of eligible ripe fruit. [Event contract](../../docs/SINGLE_PLANT_EVENTS.md) [Forcing and model units](../../docs/SINGLE_PLANT_CONTRACT_V1.md)

Day 0 is sowing. The RX958 template resolves a managed termination on day 211 and a numerical safety limit of day 280. Those values describe the model settings and carry their own evidence in the bundle.

## Run and resume

Run these commands from `E:\cropsim` with the verified native CLI at the explicit path below. The CLI resolves each template relative to its input JSON. Saved bundles carry the resolved crop and forcing and can be reopened after relocation. [Packaged player and native build](../../docs/SINGLE_PLANT_GUIDE.md#reproduce-from-powershell)

```powershell
$native = 'E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim.exe'
New-Item -ItemType Directory -Force out/single-plant | Out-Null
& $native run examples/single-plant/baseline.json --out out/single-plant/baseline.csim.json --hash-every-day
& $native run examples/single-plant/baseline.json --days 42 --out out/single-plant/baseline-partial.csim.json --hash-every-day
& $native run examples/single-plant/topped.json --days 42 --out out/single-plant/topped-partial.csim.json --hash-every-day
& $native run out/single-plant/topped-partial.csim.json --out out/single-plant/topped.csim.json --hash-every-day
```

Use the full baseline and the day-42 baseline prefix to check unequal comparison horizons with identical forcing. Day 42 is a caller-selected partial run. Its saved lifecycle stays nonterminal and retains the template endpoint and safety limit. A warmer/cooler pair also exercises comparison by days since emergence because emergence occurs on different calendar days.

[Independent verification](../../docs/SINGLE_PLANT_ACCEPTANCE.md)
