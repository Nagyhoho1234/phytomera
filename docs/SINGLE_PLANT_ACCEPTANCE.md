# Single plant scenario acceptance

The six RX958 scenarios describe a reproducible exploratory model comparison. They share the exact biological seed, parameter set, and reduced dry-matter profile. The published baseline is paired with cooler, warmer, lower PAR, imposed resource limits, and a topping contrast. Day 42 is available as a short execution prefix for each input. [Scenario pack and run commands](../examples/single-plant/)

## Native scenario checks

- The native CLI resolves each submitted v2 input and preserves its scenario evidence, parameter set, model profile, and exact seed. The test compares normalized forcing metadata with the prescribed values, and checks sowing origin, configured management termination, and numerical safety limit separately.
- For each complete trajectory, the test recomputes standing, removed, and harvested stocks from committed organs. Daily and cumulative dry-matter balances close in gDM. Fresh grams, leaf area in square metres, finite dimensions, and persistent organ identities are checked independently.
- All six day-42 checkpoints reopen with their original external template and parameter paths replaced by unavailable paths. Resumed runs match the complete reference's committed frames, daily hashes, effective parameter evidence, and continuation. The prefix remains nonterminal.
- The temperature cases exercise different emergence days. The reduced PAR case has half the first positive source flux of the same-condition baseline at the opening leaf area. In the day-43 topping case, the opening trusses bear ripe fruit and are picked during the run, while the primary stem count and node count stop increasing.

Run the check with the installed `cropsim.exe` explicit in `CROPSIM_NATIVE_EXE`. This example uses the project virtual environment and adds the worktree package path explicitly.

```powershell
. ./scripts/process_errors.ps1
$env:CROPSIM_NATIVE_EXE = 'E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim.exe'
& 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe' -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_workflow.py', '-v']))"
```

These checks evaluate behavior of the current simulator. The forcing levels and topping date are design inputs [D]. Published source-record evidence for the RX958 reference remains in the resolved crop template. [Model scope and assumptions](SINGLE_PLANT_STATE.md)

## Read back a player comparison

The player comparison driver uses the interactive run and export code. This example compares the full warmer scenario with a day-42 cooler prefix. The two exact observation seeds exercise separate scanner inputs. Calendar alignment is available through the same command with `chronological` in place of `emergence` and a fresh output directory. For the IL2CPP release, select `single-plant-release-il2cpp/CropSim.exe` and use a separate output directory. [Comparison workflow](SCENARIO_COMPARISON.md)

```powershell
. ./scripts/process_errors.ps1
$player = 'E:/cropsim/out/players/single-plant-release-mono/CropSim.exe'
$native = 'E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim.exe'
$directory = Join-Path (Get-Location).Path 'out/warmer-cooler-emergence'
& $player -batchmode -selftest `
  -comparisonA (Resolve-Path examples/single-plant/warmer.json).Path `
  -comparisonB (Resolve-Path examples/single-plant/cooler.json).Path `
  -comparisonDayB 42 -comparisonAlignment emergence `
  -observationSeedA 0 -observationSeedB 18446744073709551615 -comparisonScans `
  -output $directory -logFile "$directory.log" | Out-Null
if ($LASTEXITCODE) { throw "Comparison player failed. See $directory.log." }
& 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe' -I -X utf8 scripts/verify_single_plant_workflow.py `
  --native $native --artifacts $directory --alignment emergence `
  --spec-a examples/single-plant/warmer.json --spec-b examples/single-plant/cooler.json `
  --day-b 42 --observation-seed-a 0 --observation-seed-b 18446744073709551615 --require-scans `
  --evidence-out "$directory/verification.json"
```

The verifier runs new CLI references using the original input paths and requested days. It checks every stored frame and hash, then moves a copy of the paired directory and opens both bundles through their relative manifest paths. It checks exact inputs and seeds, native evidence, the union of aligned days, blank unavailable cells, and B − A. It reads the per-run and paired DOCX tables and compares values and units with the corresponding TSV and CLI metrics. When scan exports are present, it checks the exact effective observation seed and counts plant returns against the committed organ graph. The JSON result records the verified hash count, alignment, last committed days and unavailable row counts for both runs. [Independent verifier](../scripts/verify_single_plant_workflow.py)
