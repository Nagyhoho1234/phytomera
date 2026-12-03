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

An early real Unity EditMode pair supplied 66+43 native frames. Both bundled runs matched fresh CLI hashes, and the 70-row emergence TSV had four unavailable A rows and 27 unavailable B rows, matching the native frame ranges. This readback covered the pair bundle and TSV. Full player, paired DOCX, individual report and scan readback remain pending the exact production driver artifacts. [Player and verifier commands](../SINGLE_PLANT_ACCEPTANCE.md#read-back-a-player-comparison)
