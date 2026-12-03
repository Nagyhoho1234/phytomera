# W4-86 prescribed architecture Python reference

The executable replays the finite, inventory-only v1 graph and schedule. It requires Python 3.12 for the documented run and uses the standard library. The independent readback reconstructs each summary from hand-asserted memberships and checks every ledger row against the hand-derived transitions. [Contract](W4_DEVELOPMENT_TOPOLOGY_CONTRACT.md) · [Fixture design](W4_DEVELOPMENT_TOPOLOGY_FIXTURES.md) · [Reference](../../research/wave4/development_topology/reference.py) · [Inventory checker](../../research/wave4/development_topology/check_inventory.py)

## Frozen run

The exact contract is `357fa6733a6ff0560e512949df37af1d274f2da0`, the production Python source is `cf08fd9ad8bc4d1fa8518384c58fa45bf09e580a` and the hand-oracle fixtures are `4c59ec14bb49a214799c2f1f1829bf112a391f11`. Result and receipt commit `d5a2ca00dca6964420055500ef32a7f369ef257a` froze seven output files and 50 rejected invocation records. The receipt SHA-256 is `8fe48f103c5a7106d56b2cba2c8124eed81bcf3364922e37588bb33202cb8630`. It includes source and artifact hashes, invocation commands, rejection context and last-good outcomes. [Run receipt](../../examples/research/development_topology/results/reference/manifest.json)

| Scenario | Closing capacity | Known life-to-date set | Closing standing | Closing unknown |
| --- | ---: | ---: | ---: | ---: |
| `boundary-clock` | 0 | 0 | 0 | 0 |
| `branched-complete` | 10 | 7 | 2 | 0 |
| `one-removed` | 3 | 2 | 1 | 0 |
| `one-set` | 3 | 1 | 1 | 0 |
| `partial-opening` | 8 | 4 | 1 | 1 |
| `synthetic-capacity-85` | 85 | 85 | 85 | 0 |
| `two-retained` | 3 | 2 | 2 | 0 |

All 25 daily summaries, seven opening summaries, 347 ledger rows and both sorted identity censuses per case agree with the hand-oracle checker. Identical invocations reproduced the same file bytes. Reversed scenario object and array order reproduced the same parsed outputs. `one-set` and `two-retained` keep capacity fixed with different issuance. `two-retained` and `one-removed` share lifetime issuance and differ in attached stock after removal. `partial-opening` reports four known issued positions and one unknown at closing, with complete lifetime totals null. The 85-position authored schedule is a synthetic capacity example with prescribed set and retention.

All 50 malformed or invalid invocations returned a diagnostic and preserved the last-good file byte for byte. The two late invalid transitions also preserved destination absence and emitted no stdout result. The focused pytest suite passed all four checks with the project venv Python 3.12.6. It includes a 16 MiB lexical boundary, a complete replay with 8,448 organ IDs and 24,832 transitions, a 256-record provenance graph with up to 32 references per record, and a 4,096-day quiet replay. File publication checks exercise same-file and hard-link rejection and a forced replacement failure. The symlink check can inject Windows reparse attributes when the current session lacks native symlink creation privilege. [Executable checks](../../tests/test_prescribed_architecture_reference.py)

## Reproduction on Windows

Run from the repository root using the project venv. The sample writes the trace to the process temporary directory.

```powershell
$referencePython = 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe'
$referenceFixtures = 'examples/research/development_topology'
$referenceOutput = Join-Path $env:TEMP 'cropsim-prescribed-one-set.result.json'
& $referencePython research/wave4/development_topology/reference.py "$referenceFixtures/one-set.scenario.json" --out $referenceOutput
& $referencePython research/wave4/development_topology/check_inventory.py "$referenceFixtures/one-set.scenario.json" "$referenceFixtures/one-set.oracle.json" $referenceOutput
& $referencePython -I -m pytest -q tests/test_prescribed_architecture_reference.py
```

Omit `--out` for validated UTF-8 JSON on stdout. File mode writes and closes an exclusive temporary sibling before a single same-directory replacement. An existing regular output survives input rejection and pre-promotion failure on filesystems supporting atomic replacement. The scenario and result paths must identify distinct files.

The test suite regenerates the seven results and the rejected invocations in scratch space, verifies the hand oracles and compares against the frozen receipt. To regenerate the tracked artifacts at the pinned revision in a reproduction worktree, use the following command and compare the resulting Git diff.

```powershell
& $referencePython tests/test_prescribed_architecture_reference.py --freeze cf08fd9ad8bc4d1fa8518384c58fa45bf09e580a
```

The exercise verifies conditional replay and lifecycle accounting for declared graphs. Cultivar timing, branching, set and retention require empirical histories linked to the observation boundary. [Observation mapping and evidence limits](W4_DEVELOPMENT_TOPOLOGY_CONTRACT.md#observation-mapping-and-comparative-control)
