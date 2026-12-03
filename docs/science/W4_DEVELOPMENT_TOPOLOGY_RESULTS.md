# W4-88 prescribed architecture and fruit lifecycle results

[Open the local HTML report](../../examples/research/development_topology/report/index.html). It contains daily SVG charts and their underlying values, closing inventory counts, provenance, the invalid-case matrix and the separate retained dwarf standing-count audit.

## Executable results

The Python reference and the private MSVC native entry produced seven exact parsed matches across the published cases, including all organ IDs, states, daily counts and the ordered ledger. The report checked **32** opening and daily accounting boundaries and **347** opening and run event rows against the prescribed scenarios. The seven frozen result files also match byte for byte between implementations. The executable parity harness verified each case against the hand-derived oracle, repeated the same native invocation, shuffled semantically equivalent input and compared file output with stdout. [Reference receipt](../../examples/research/development_topology/results/reference/manifest.json) · [Native receipt](../../examples/research/development_topology/results/native/manifest.json)

| Scenario | Declared positions | Known lifetime set | Known standing at closing | Opening known exits / run exits |
| --- | ---: | ---: | ---: | ---: |
| `boundary-clock` | 0 | 0 | 0 | 0 / 0 |
| `branched-complete` | 10 | 7 | 2 | 1 / 4 |
| `one-set` | 3 | 1 | 1 | 0 / 0 |
| `two-retained` | 3 | 2 | 2 | 0 / 0 |
| `one-removed` | 3 | 2 | 1 | 0 / 1 |
| `partial-opening` | 8 | 4 | 1 | 1 / 2 |
| `synthetic-capacity-85` | 85 | 85 | 85 | 0 / 0 |

In the branched case the completed lifetime identity is 7 set = 2 standing + 5 post-set exits. In the partial case the run identity is 2 opening standing + 1 in-run set = 1 closing standing + 2 in-run exits. Its one unknown position bounds total closing standing in the declared cohort between 1 and 2. Complete lifetime set and exit totals remain null for that case. The three-position controls hold capacity fixed while varying fruit set, then hold set fixed while varying retention. The 85-position result is an authored capacity example. [Lifecycle contract](W4_DEVELOPMENT_TOPOLOGY_CONTRACT.md) · [Fixture design and hand counts](W4_DEVELOPMENT_TOPOLOGY_FIXTURES.md)

Both engines rejected all 50 invalid cases with diagnostics and left the preexisting output byte-identical. Each private native rejection also left an absent destination absent, returned no stdout result and left no temporary result file. The report checks input hashes across both receipts before presenting the outcomes. [Native parity and replay commands](W4_DEVELOPMENT_TOPOLOGY_PARITY.md)

The report pins exact source and result revisions and SHA-256 identities. The native receipt identifies the private candidate `05bb46b426b4de867fdb6c65800c19f72aa2685f`, built with MSVC 19.51.36263.0 x64 Release. The private binary SHA-256 is `01f448f6577aa8436347e8d1e53d50b71dea2812d96538a36cd2c1eb969fb627`. Shared CLI registration and integrated regression are separate acceptance steps. [Publication inputs](../../examples/research/development_topology/report/inputs.json) · [Rendered file receipt](../../examples/research/development_topology/report/manifest.json)

## Retrospective observations

Direct reconstruction from the retained 4TU archive and saved runs yielded an eventual fixed-inventory ceiling of 64 fruit per plant and next-midnight issued ceilings of 48, 61 and 52. The observed standing medians of 75, 141 and 71 exceed the dated bounds by 27, 80 and 19 and the eventual ceiling by 11, 77 and 7. The 165 Stage-I rows remain initialization-only. Chronology excludes 84 Stage-V rows outside temperature coverage and primary counts exclude 19 contradictory totals. The separate component-only sensitivity restores those 19 rows. All 23 registered cohorts have prior exposure and zero are newly blind. [Retained sources, operands, exclusions and sensitivity populations](W4_DEVELOPMENT_TOPOLOGY_EVIDENCE.md)

Prescribed replay verifies inventory and event behavior given the graph and dated schedule. Predictive cultivar phenology requires cultivar-linked opening shoot and node identity, sowing, emergence and transplant clocks, continuous environmental drivers and linked plant, shoot, node, truss and fruit histories of appearance, anthesis, set, ripening and exits. Prospective evaluation requires matching census boundaries and independent event timelines withheld from schedule construction, model selection and parameter estimation. The aggregate crop tables leave those trajectories unidentified. Default-profile correction, W4-75 and original BIO admission retain their existing dispositions.

## Reproduce the report

Run from the software repository root using the project Python environment and a checkout that retains the pinned Git revisions. The check is read-only. The second command writes to a new directory. The report validates both original Git blobs and the working-tree bytes of current publication inputs. It reads private native build source pins from their historical Git revision. The rendered receipt hashes the report program so verification requires the generator bytes as well as the publication inputs.

~~~powershell
python -I research/wave4/development_topology/report.py --check
python -I research/wave4/development_topology/report.py --out topology-report-rebuilt
python -I -m pytest -q tests/test_development_topology_report.py
~~~

The native and reference receipt commands reproduce the actual scenario results and parity checks. The retained evidence replay additionally requires the external, immutable 4TU data and saved bundles at the documented local roots. [Reference reproduction](W4_DEVELOPMENT_TOPOLOGY_REFERENCE.md) · [Private native reproduction](W4_DEVELOPMENT_TOPOLOGY_PARITY.md) · [Retained evidence reproduction](W4_DEVELOPMENT_TOPOLOGY_EVIDENCE.md)
