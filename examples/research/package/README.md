# CropSim W4 native research package

Extract `cropsim-w4-research.zip` into a writable location on 64-bit Windows. Open Windows PowerShell in the extracted `cropsim-w4-research` folder. This package contains the accepted MSVC Release CLI, native DLL, crop data and research inputs. The binaries use a static C++ runtime and Windows system libraries.

If you received `SHA256SUMS.txt` with the ZIP, compare its ZIP entry with the result of `Get-FileHash -LiteralPath 'cropsim-w4-research.zip'` before extraction. It also records the digest of the package manifest. Run the following in the extracted folder to verify every payload file against `manifest.json` and prepare a fresh output folder.

```powershell
$root = (Get-Location).Path
$manifest = Get-Content -LiteralPath (Join-Path $root 'manifest.json') -Raw | ConvertFrom-Json
foreach ($file in $manifest.files) {
  $path = Join-Path $root $file.path
  if ((Get-FileHash -LiteralPath $path).Hash -ne $file.sha256) {
    throw "Package file failed verification: $($file.path)"
  }
}

. (Join-Path $root 'scripts/process_errors.ps1')
$cropsim = Join-Path $root 'bin/cropsim.exe'
$examples = Join-Path $root 'examples/research'
$out = Join-Path $root ('runs-' + [guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($out)

function Invoke-CropSim {
  & $cropsim @args
  if ($LASTEXITCODE -ne 0) { throw "CropSim failed with exit code $LASTEXITCODE" }
}
```

## Standalone and fixed-inventory controls

The internode control advances a rank-6 segment under prescribed carbohydrate supply. The leaf control reports gross assimilation under prescribed light. The next two controls advance a fixed leaf and internode inventory using prescribed absorbed light and geometry-resolved direct light, respectively.

```powershell
Invoke-CropSim research-a2-008-internode (Join-Path $examples 'a2_008_internode_v1.json')
Invoke-CropSim research-a2-008-leaf-source (Join-Path $examples 'a2_008_leaf_source_v1.json')
Invoke-CropSim run (Join-Path $examples 'w4_profile_v1.json') --hash-every-day --out (Join-Path $out 'prescribed.csrun')
Invoke-CropSim run (Join-Path $examples 'w4_light_geometry_v1.json') --hash-every-day --out (Join-Path $out 'geometry.csrun')
```

## Whole-plant run and resume

The 80-day Twiggy Red scenario begins at transplant and grows a changing inventory of roots, stems, leaves, truss supports and fruit. The depth-one example is the exact software regression. The CLI writes the selected day snapshot to stdout and the run bundle to `--out`. On resume, `--days` selects the day to reach and the CLI replays the committed prefix before continuing.

```powershell
$scenario = Join-Path $examples 'w4_plant_v1.json'
$whole = Join-Path $out 'plant-whole.csrun'
$checkpoint = Join-Path $out 'plant-checkpoint-day25.csrun'
$resumed = Join-Path $out 'plant-resumed.csrun'

Invoke-CropSim run $scenario --days 80 --hash-every-day --out $whole
Invoke-CropSim run $scenario --days 25 --hash-every-day --out $checkpoint
Invoke-CropSim run $checkpoint --days 80 --hash-every-day --out $resumed

$expected = $manifest.reference.whole_and_resumed_sha256
Get-FileHash -LiteralPath $whole,$resumed | ForEach-Object {
  if ($_.Hash -ne $expected) { throw "Unexpected run bundle digest: $($_.Path)" }
  $_
}
```

Both complete bundles should have SHA-256 `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857`. The bundle includes the declared inputs, resolved parameters, biological snapshots, optical rows and daily substrate and structural ledgers. In this control, 121 organ identities and 64 fruit positions are issued by day 80, 17 fruits are ripe, and the first fruit ripens at the close of day 65.

## Refined whole-plant control

Use the depth-four scenario for quantitative results in this controlled example. At day 80 its standing and fruit structural dry mass differ from depth five by 0.359% and 0.416%, respectively, using depth five as the denominator. The comparison measures numerical sensitivity for this scenario. For a changed treatment, rerun matched cases at finer depths and check the endpoints and treatment differences against tolerances defined for that experiment.

```powershell
$refinedScenario = Join-Path $examples 'w4_reliability_v1.json'
$refined = Join-Path $out 'plant-depth-four.csrun'
Invoke-CropSim run $refinedScenario --days 80 --hash-every-day --out $refined
$digest = Get-FileHash -LiteralPath $refined
if ($digest.Hash -ne $manifest.reference.refined_control.whole_sha256) {
  throw "Unexpected refined run bundle digest: $refined"
}
$digest
```

The expected SHA-256 is `f30aa704374541d7e58a6f69e1e09e3746fca94f4e0988f8d40acea7cb2d5f35`. The repository records the refinement comparison and its review in `docs/science/W4_RELIABILITY_CONTROLS.md` and `docs/handoffs/W4_RELIABILITY_REVIEW.md`.

## Existing crop-data workflow

This example uses the packaged RX958 managed reference parameters with the established reduced dry matter model. It resolves its crop template relative to the input JSON and runs to day 42.

```powershell
$legacy = Join-Path $root 'share/cropsim/examples/single-plant/baseline.json'
Invoke-CropSim run $legacy --days 42 --hash-every-day --out (Join-Path $out 'rx958-day42.csim.json')
```

## Scientific scope

The accepted W4 result describes modeled structural dry matter and carbohydrate accounting under declared forcing, a simplified leaf-only direct-light scene and literature-derived and chosen coefficients. The twelve CTL cases establish software responses to their synthetic controls. Published-scene reproduction, empirical calibration, and the twelve BIO cases await compatible forcing and outcome data. Fruit fresh mass and sugar physiology require separate model and evidence work. Unity promotion and the W4-35 release gate are separate milestones.

`manifest.json` records the accepted production revision, exact tested build, package producer digest and payload digests. Source evidence is indexed in the CropSim repository under `docs/handoffs/W4_PLANT_TESTS.md`, `docs/handoffs/W4_PLANT_NATIVE_REVIEW.md` and `docs/science/W4_FULL_PLANT_CONTRACT.md`. Third-party notices ship in [LICENSES](LICENSES/THIRD_PARTY.md).
