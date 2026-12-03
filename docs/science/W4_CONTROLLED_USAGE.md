# W4 controlled whole-plant comparison

The native `cropsim run` command accepts `cropsim-w4-controlled-scenario-1` with profile `twiggy-red-controlled-comparison` version 1. The 12 cases cross two organ demand operators, two gross substrate operators and three prescribed treatments on one Twiggy Red transplant. [Scientific contract](W4_CONTROLLED_COMPARISON_CONTRACT.md)

| Case component | Selector or treatment |
|---|---|
| D0 | `absolute-headroom` requests each organ's closing beta target minus its opening structural stock, floored at zero. |
| D1 | `daily-increment` requests the stable daily beta increment, capped by remaining structural headroom. |
| S0 | `linear-beer-quantum-slope` applies a fixed low-light quantum slope to Beer-intercepted PAR. |
| S1 | `patch-leaf-response` integrates the nonlinear leaf response and applies reserve inhibition once. |
| REF | Each day has 16 hours at 230 µmol PAR m⁻² s⁻¹ under the overhead beam. |
| SHA | The same hours with 115 µmol PAR m⁻² s⁻¹. |
| LOD | The REF beam, with fruit 34 thinned at the opening of day 28 after verification of its lineage and positive green stock. |

A case ID joins these components, for example `CTRLPLANT-REF-D1S1`. Its complete 80-day forcing, zero initial reserve and growth-rate history, unit absorptance and provenance define the case. Depth 1 is for software regression. Depths 4 and 5 provide the matched spatial comparison. Record the input byte SHA separately when archiving a particular case file.

## Run and resume the example

Use a CLI built from a revision that contains the controlled runtime. Run from the repository root with `cropsim` on your PATH, or replace it with the path to the executable. The [example](../../examples/research/w4_controlled_v1.json) is REF-D1S1 at depth 4.

```powershell
$scenario = 'examples/research/w4_controlled_v1.json'
$out = New-Item -ItemType Directory -Path ('out/w4-controlled-' + [guid]::NewGuid().ToString('N'))
$checkpoint = Join-Path $out.FullName 'day2.csrun'
$continued = Join-Path $out.FullName 'continued-day3.csrun'
$direct = Join-Path $out.FullName 'direct-day3.csrun'

cropsim run $scenario --days 2 --hash-every-day --out $checkpoint
if ($LASTEXITCODE -ne 0) { throw 'Controlled checkpoint failed' }
cropsim run $checkpoint --days 3 --hash-every-day --out $continued
if ($LASTEXITCODE -ne 0) { throw 'Controlled resume failed' }
cropsim run $scenario --days 3 --hash-every-day --out $direct
if ($LASTEXITCODE -ne 0) { throw 'Direct controlled run failed' }
Get-FileHash $continued,$direct
```

The two day-3 bundles have identical bytes on the same build. The day target selects a committed prefix, from the day-0 transplant through day 80. Omitting `--days` targets day 80. The CLI writes the closing snapshot to stdout and saves a `cropsim-w4-controlled-run-1` bundle to `--out`. Each saved bundle includes all biology hashes for its committed prefix. On resume, the CLI checks the embedded scenario, matching build metadata, selectors, parameters, snapshots, diagnostics and biology hashes as it replays the prefix. Failed validation or replay preserves an existing destination file.

## Read the run

| Bundle path | What it records |
|---|---|
| `case_id`, `subdivision_depth`, `forcing_horizon`, `committed_day` | Case, optical resolution, the prescribed horizon and the actual committed horizon. |
| `scenario` and `case_sha256` | The complete parsed input and its SHA-256 over compact default-key-ordered UTF-8 JSON. |
| `implementation` | Base file identity, plant and source parameter vectors, hash policy and build identity including the JSON serializer version. |
| `days[].gross_ch2o_mg` | Gross substrate selected for the daily and cumulative carbohydrate ledger. |
| `days[].leaf_model_gross_ch2o_mg`, `days[].beer_model_gross_ch2o_mg` | Both model estimates on the same post-management opening state. |
| `days[].incident_par_mj_m2`, `days[].beer_intercepted_par_mj_per_plant` | Daily incident energy per horizontal ground area and modeled Beer-intercepted energy per plant. |
| `days[].opening_lamina_area_m2`, `days[].beer_opening_lamina_area_m2` | Integrated finite-patch area and the intrinsic live lamina sum used to calculate Beer interception. |
| `days[].remaining_photosynthesis_fraction` | Reserve feedback applied to leaf photosynthesis. |
| `days[].growth`, `days[].events`, `days[].ledger` | Per-organ allocation and structural growth, event timing and exports, and daily material balances. |
| `snapshots[]`, `daily_hashes`, `closing_state` | Biological state at each committed day including day 0, the corresponding hashes and the final snapshot. |

Both sources use the native finite-leaf light observations for shedding. Gross carbohydrate, maintenance, allocation, reserve and reserve exports are in mg CH₂O. Structural stocks and gains are in mg dry matter. The typed day interface also supports prescribed absorbed patch rows using each day's own post-management patch registry. Supply independent horizontal incident photon doses in mol m⁻² by interval when using prescribed input.

Quantitative comparisons require the matched REF and LOD preflight and the signed depth-4/5 checks in the contract. The source effect combines interception, light response and reserve feedback under a fixed analytic normalization. Its interpretation is specific to the controlled transplant and forcing. [Independent admission](../handoffs/W4_CONTROLLED_COMPARISON_ADMISSION.md)
