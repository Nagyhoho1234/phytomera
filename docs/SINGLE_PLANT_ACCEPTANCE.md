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
$env:CROPSIM_NATIVE_EXE = 'E:/cropsim/out/install/msvc/Release/bin/cropsim.exe'
& 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe' -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_workflow.py', '-v']))"
```

These checks evaluate behavior of the current simulator. The forcing levels and topping date are design inputs [D]. Published source-record evidence for the RX958 reference remains in the resolved crop template. [Model scope and assumptions](SINGLE_PLANT_STATE.md)
