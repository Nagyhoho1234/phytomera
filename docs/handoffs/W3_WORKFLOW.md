# Wave 3 scenario pack and independent workflow verification

The isolated branch is `sp/w3-acceptance` in `E:/cropsim_wt/sp-w3-acceptance`, based on accepted native observation integration `1fa4dd8`. The six scenario inputs and independent CLI regression tests are exploratory. Files are [examples/single-plant](../../examples/single-plant/), [test_single_plant_workflow.py](../../tools/py/tests/test_single_plant_workflow.py), and the [scenario acceptance guide](../SINGLE_PLANT_ACCEPTANCE.md).

## Scenario pack verification

The immutable CLI at `E:/cropsim_wt/sp-w3-observation/out/install/preview-5031b8d/bin/cropsim.exe` reported clean `5031b8da5463`, MSVC 19.51.36263.0 Release, ABI 0.1. All 14 workflow tests passed with zero skips. They check six full normalized runs and accounting ledgers, six relocated partial checkpoints, thermal and light contrasts, and topped truss development. All three trusses in the exact opening day-42 reference eventually produced harvested ripe fruit after the day-43 topping, and the set of primary stems stayed fixed. The example uses the existing experimental design levels and independently verifies target eligibility. It makes no quantitative claim about observed cultivar response.

Logs are in `E:/cropsim_wt/sp-w3-acceptance/out/logs/sp-w3-acceptance`, including `native-version.json`, `scenarios.log`, `scenarios.xml` and `scenario-ruff.log`.

```powershell
. ./scripts/process_errors.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$env:CROPSIM_LITERATURE = 'E:/Paradicsom_fejlődés/literature'
$env:CROPSIM_NATIVE_EXE = 'E:/cropsim_wt/sp-w3-observation/out/install/preview-5031b8d/bin/cropsim.exe'
$env:CROPSIM_NATIVE_DLL = 'E:/cropsim_wt/sp-w3-observation/out/install/preview-5031b8d/bin/cropsim_native.dll'
$workflowPython = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
& $workflowPython -I -m ruff check tools/py/tests/test_single_plant_workflow.py
& $workflowPython -I -X utf8 -c "import pathlib, sys, pytest; sys.path.insert(0, 'tools/py'); import cropsim_tools; assert pathlib.Path(cropsim_tools.__file__).resolve().is_relative_to(pathlib.Path('tools/py').resolve()); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_workflow.py', '-v', '--junitxml=out/logs/sp-w3-acceptance/scenarios.xml']))"
```

## Artifact verifier preparation

The [verification script](../../scripts/verify_single_plant_workflow.py) reads outputs from the production driver and independently invokes the native CLI on the caller's original specifications. It validates both bundled histories before and after relocation, A/B availability and differences, run-specific and paired reports, and explicitly seeded scans. The 18 [verifier rejection checks](../../tools/py/tests/test_comparison_artifacts.py) passed without skips. These exercise malformed paths and tables, invalid uint64 tokens, absent player evidence, a reversed B − A sign, shifted calendar days and fabricated values. Logs are `verifier.log`, `verifier.xml` and `verifier-ruff.log`.

An early real Unity EditMode pair supplied 66+43 native frames. Both bundled runs matched fresh CLI hashes, and the 70-row emergence TSV had four unavailable A rows and 27 unavailable B rows, matching the native frame ranges. The corrected EditMode artifacts also passed paired and individual DOCX/TSV readback and B's scan check. The combined scenario and verifier preflight passed 32/32 with zero skips on `d7eccceff06834c7cf4cc3aea142819e83e3fac7`. Logs are `preflight.log`, `preflight.xml`, and `corrected-unity-report-readback.log`.

## Production comparison readback

The Mono player built from `652b9d543c4cc159f99cb707141c92dba0a10b0c` with clean native DLL `1fa4dd84ce46` ran both cases on the NVIDIA RTX A2000. The independent verifier at `d7eccce` used fresh CLI runs from immutable clean `5031b8da5463`. Both production driver invocations and both verifier runs returned zero. The verifier relocated the two paired directories, checked their relative bundle paths and SHA-256 digests, and matched 364 daily hashes against fresh CLI runs.

| Pair | Last day A / B | Emergence day A / B | Aligned rows | Unavailable rows A / B | Matched daily hashes |
|---|---:|---:|---:|---:|---:|
| Emergence, warmer versus cooler | 211 managed / 42 partial | 6 / 10 | 216 | 4 / 173 | 212 + 43 |
| Chronological, baseline versus lower PAR | 65 partial / 42 partial | 7 / 7 | 66 | 0 / 23 | 66 + 43 |

Both paired TSVs matched the native aligned values and B − A. The paired DOCX records the temperature contrast and the baseline to lower-PAR change from 6 to 3 MJ m⁻² d⁻¹. The four per-run reports carried the same native data, evidence and distinct units for grams of fresh mass and gDM. Scan metadata and ASCII PLY files matched native stored days and graph IDs. The four scans included 39, 33, 3 and 3 plant returns, respectively. Their explicit native observation seeds were 0 for A and 18446744073709551615 for B.

The six actual DOCX files opened in Word and rendered to 34 populated pages. Readback included contact sheets of every page, detailed inspection of the paired difference table, and extracted text bounds within each PDF page. The paired summary presents two identically labelled fresh-biomass rows because the native exports carry both synonymous biomass keys.

The production artifacts are under `E:/cropsim_wt/sp-w3-comparison/out/test-results/sp-w3-comparison-player`. The two independent JSON verdicts and command logs start with `player-emergence-` and `player-chronological-` in the acceptance log directory. The Word and Poppler QA files are under `player-report-render`, with the bound checks in `player-report-bounds.log`. [Player and verifier commands](../SINGLE_PLANT_ACCEPTANCE.md#read-back-a-player-comparison)

```powershell
$workflowPlayer = 'E:/cropsim_wt/sp-w3-comparison/out/test-results/sp-w3-comparison-player'
$workflowLogs = 'out/logs/sp-w3-acceptance'
& $workflowPython -I -X utf8 scripts/verify_single_plant_workflow.py --native $env:CROPSIM_NATIVE_EXE --artifacts "$workflowPlayer/emergence-warm-cool" --alignment emergence --spec-a examples/single-plant/warmer.json --spec-b examples/single-plant/cooler.json --day-b 42 --observation-seed-a 0 --observation-seed-b 18446744073709551615 --require-scans --evidence-out "$workflowLogs/player-emergence-evidence.json"
& $workflowPython -I -X utf8 scripts/verify_single_plant_workflow.py --native $env:CROPSIM_NATIVE_EXE --artifacts "$workflowPlayer/chronological-baseline-par" --alignment chronological --spec-a examples/single-plant/baseline.json --spec-b examples/single-plant/lower-par.json --day-a 65 --day-b 42 --observation-seed-a 0 --observation-seed-b 18446744073709551615 --require-scans --evidence-out "$workflowLogs/player-chronological-evidence.json"
```
