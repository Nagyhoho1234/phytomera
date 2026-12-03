# Twiggy Red determinate structural inventory

The native `cropsim run` command accepts a scenario tagged `cropsim-w4-plant-scenario-1` with profile `twiggy-red-determinate-inventory` v1. The named `twiggy35-inventory-v1` parameter set initializes one transplant and grows a structural inventory of root, main and branch internodes, foliage, truss supports and individual fruit in one stable-ID graph. The represented growth sinks share a single plant carbohydrate reserve. [Contract and parameter evidence](W4_FULL_PLANT_CONTRACT.md)

## Run, save and resume

Run the [80-day controlled example](../../examples/research/w4_plant_v1.json) from a repository checkout that contains it. These commands create a fresh output directory under the checkout's `out/` directory. They use the isolated MSVC Release CLI from independent build `503500591124280a`.

```powershell
$cropsim = 'E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release/bin/cropsim.exe'
$scenario = (Resolve-Path 'examples/research/w4_plant_v1.json').Path
$out = New-Item -ItemType Directory -Path (Join-Path 'out' ('w4-plant-' + [guid]::NewGuid().ToString('N')))
$whole = Join-Path $out.FullName 'plant-whole.csrun'
$checkpoint = Join-Path $out.FullName 'plant-checkpoint-day25.csrun'
$resumed = Join-Path $out.FullName 'plant-resumed.csrun'

& $cropsim run $scenario --days 80 --hash-every-day --out $whole
if ($LASTEXITCODE -ne 0) { throw 'Full plant run failed' }
& $cropsim run $scenario --days 25 --hash-every-day --out $checkpoint
if ($LASTEXITCODE -ne 0) { throw 'Plant checkpoint failed' }
& $cropsim run $checkpoint --days 80 --hash-every-day --out $resumed
if ($LASTEXITCODE -ne 0) { throw 'Plant resume failed' }
Get-FileHash $whole,$resumed
```

`--days` selects the day to reach and defaults to the full forcing horizon. Use `--days 0` on a scenario for the initialized transplant. The resume target ranges from the committed day through the scenario's final day. The CLI writes the selected snapshot to stdout. `--out` writes a `cropsim-w4-plant-run-1` bundle and `--hash-every-day` adds hashes of the canonical biological snapshots. Resume reconstructs and checks the stored prefix, including the resolved parameter vector, snapshots, daily ledgers and any stored hashes. An invalid input or failed calculation preserves any existing destination file.

On the tested executable both complete bundles have SHA-256 `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857`. The example opens at 390 °C d with supplied transplant masses, zero reserve and five zero relative-growth rates. It uses 21 °C daily mean and 16 h at 230 µmol photons m⁻² s⁻¹ on a plane perpendicular to the overhead beam. By day 80 it has issued 121 organ identities, including 64 fruit positions. Seventeen fruits are ripe. The first fruit becomes ripe at the close of day 65. The example uses literature-derived parameters and explicitly chosen transplant and scene conventions. The counts are outputs of that control. [Reference experiment](W4_FULL_PLANT_CONTRACT.md#fully-specified-reference-experiment-and-controls) · [Tested executable and replay](../handoffs/W4_PLANT_TESTS.md#verified-example-and-binary-identity)

## Set forcing and management

| Record | What it controls |
|---|---|
| `initial` | Opening reserve in mg CH₂O, five relative growth rates in chronological order, light mode, subdivision depth and scalar PAR absorptance. The parameter set supplies defaults and the transplant graph. The bundle records resolved values and their provenance. |
| `days[]` | Consecutive post-transplant day, mean temperature in °C, the ordered opening event list and nonoverlapping light intervals in hours. Unlisted hours are dark. |
| `days[].intervals[].beams` | Simultaneous directional beams in `geometry-resolved-direct` mode. Each beam declares `toward_light` and incident `normal_par_umol_photons_m2_s` on a plane perpendicular to that beam. |
| `days[].intervals[].patches` | In `prescribed-absorbed` mode, each day's matching opening registry and absorbed PAR. Each row declares `leaf_id`, `patch_id`, `facet_id`, `child_path`, `active_area_m2` and `absorbed_par_umol_photons_m2_s`. |
| `days[].events` | Objects with `kind` and stable `organ_id`. Use `prune_leaf`, `thin_fruit` or `harvest_ripe_fruit` for eligible attached organs. |

Use the prior committed snapshot to identify a live target and its ripeness before creating a modified scenario. Opening management runs before optics, maintenance and growth. A green fruit is eligible for thinning, and a fruit already ripe at the prior close is eligible for harvest. A removed organ stays in the inventory as a record with its ID, removal date and exported mass. Fruit slots are issued once and retained. The model records births, fruit set, ripening and automatic light- and age-dependent shedding. This profile starts at transplant and ends at the supplied forcing horizon. New foliage can contribute from the following day's opening once it has positive lamina area.

For a management control, fruit `34` can be thinned at the opening of day 28 by setting that day's `events` to `[{"kind":"thin_fruit","organ_id":34}]`. In a separate copy of the original scenario, the corresponding opening harvest of the same fruit is eligible on day 66. Set `kind` to `harvest_ripe_fruit` in that copy's day-66 event list. Run each as a new scenario so the output retains the chosen schedule.

## Read the material and light ledgers

| Bundle path | What it records |
|---|---|
| `implementation.resolved_parameters` and `implementation.build` | Unit-coded controlled parameter vector, provenance and build identity. |
| `snapshots[]` and `closing_state` | Organ graph and thermal ages, attached and ripe flags, stem dimensions, intrinsic lamina areas, and axis/fruit-slot state. They also store plant reserve, five growth rates and cumulative ledgers. |
| `days[].opening_patches` and `days[].intervals[].patches` | Opening one-sided areas and patch identities, local absorbed PAR, CO₂ rates and amounts, and gross carbohydrate per patch/interval. |
| `days[].growth` and `days[].events` | Potential, eligible and realized structural growth by organ, formation demand and allocated substrate, and the ordered events and their structural/reserve exports. |
| `days[].ledger` and `snapshots[].cumulative` | Daily and cumulative substrate fluxes, structural gain, and separate harvest, management and natural shedding exports. |

Carbohydrate production, maintenance, net input, allocation, reserve, and exported reserve use mg CH₂O. Leaf assimilation reports µmol and mg CO₂ separately. Structural gains and exported structure use mg structural dry matter. The tissue ledger separates foliage, stem, truss support, root and fruit. A leaf's blade, petiole, rachis and petiolules are reported shares of its one structural stock. The whole leaf mass and density-specific area coefficient determine intrinsic lamina area once.

Maintenance uses tissue-specific coefficients, opening attached structural mass, temperature and the five stored relative growth rates. It is paid from the day's gross carbohydrate. Unpaid maintenance is reported separately. Net input and the carried reserve fund a single proportional allocation among organs. Tissue-specific formation costs translate allocated carbohydrate to structural gain. Management and natural shedding each record one structural export and its attributed share of reserve in their respective boundary batch. [Daily material balance](W4_FULL_PLANT_CONTRACT.md)

## Optical scope and prescribed replay

A new optical scene is built after each day's opening management from the plant's realized stem poses and leaf sizes. Each represented leaf is a planar equivalent rectangle with one-sided area, split into two physical triangles. The fixed subdivision depth determines the number of centroid samples per triangle. The optical model uses direct broadband PAR, opaque self-shading among represented laminae and explicit scalar absorptance. Only foliage is a radiation receiver and occluder in this plant scene. Roots, stems, truss supports and fruit participate in the structural ledger. The model integrates the nonlinear leaf response separately for each patch and interval.

For a prescribed replay, use a copy of the saved `scenario` with `initial.light_mode` changed to `prescribed-absorbed`. Replace each interval's `beams` with the six input fields listed above from the matching saved day and interval's resolved patch rows. Keep opening controls, events, areas, IDs and hours identical, and update the provenance to state the origin of the rows. Replay uses that day's post-management patch registry. Patches from an earlier day can differ in area or identity. The independent replay matched all snapshots, day ledgers and biological hashes of the controlled geometry example.

The profile covers modeled structural dry matter under declared inputs and simplified leaf optics. Fruit fresh mass and sugar physiology, empirical calibration, and reproduction of the published scene and daily trajectories require separate inputs and model work. The production Unity app continues to provide the established tomato, maize and potato F, B and S workflows. [Scope and validation gates](W4_FULL_PLANT_CONTRACT.md#remaining-empirical-and-comparison-gates) · [Publication-input evidence](W4_PUBLICATION_INPUTS_RECOVERY.md) · [Production app guide](../SINGLE_PLANT_GUIDE.md)
