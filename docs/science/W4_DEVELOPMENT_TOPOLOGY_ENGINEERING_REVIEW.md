# W4-85–88 prescribed topology engineering review

## Scope and baseline

The engineering lane reviewed the wire formats, graph and event domain, deterministic replay, bounded execution, and publication at the W4-85/86 reference and W4-87/88 private native gates. The review worktree started from `6493201195318747bd92acf636b59203e6ad2034`. Review artifacts are separate from implementation, fixture authoring and shared registration.

The existing W4 whole-plant contract uses dense append-only IDs, native parent-before-child identity, specific axis cursors and attached or tombstoned organs. At the baseline, `core/src/sim/w4_plant.cpp::validate_state` enforces four ordered axes, contiguous same-axis internodes, truss/fruit slot registration, fruit positions 1 through 8 and age-conditioned ripeness at 607 degree-days. Its `issued_fruit_slots` counts distinguish issued zero-mass or removed IDs from standing fruit. The prescribed module requires a distinct decoder and state. Existing run/replay and public state readers continue to own the native graph and format. The existing W4 publication helper stages a sibling file, then calls `std::filesystem::rename`. The new entry requires a tested existing-target replacement path on Windows and cleanup of its own staging file on failure. [Accepted native graph contract](W4_FULL_PLANT_CONTRACT.md)

## W4-85 contract admission

**Engineering verdict: pass** for the independently executable conditional inventory reference at `357fa6733a6ff0560e512949df37af1d274f2da0`. The frozen contract Markdown SHA-256 is `f322c7ab9dcf4ace7eef9a1cc06437c94a06742468ba3dbf3f32a4ab5af39d22`, and the input schema SHA-256 is `c7a8efdefcbdb30ca244d14b7664d5af8dedcfde91152efafec29a4796a03a9c`. Both are LF checkout bytes. Commit tree blobs are `c0ca850d57ba6a0a3d48f10d8004b19cd7abc66c` and `8e99b2f8aa341617e4d8a5cf02469302f11a2eeb` respectively. Python 3.12.6 and jsonschema 4.26.0 checked Draft 2020-12 well-formedness and the full-match ASCII ID and Unicode evidence-string patterns. JSON Schema alone does not enforce lexical or cross-row constraints. [Frozen contract](W4_DEVELOPMENT_TOPOLOGY_CONTRACT.md)

- Strict JSON applies to the actual bytes and decoded values. The input gate rejects BOM, raw NUL, malformed UTF-8, surrogate escapes without a pair, decoded duplicate keys at all depths and non-integer day/order tokens, including negative zero, decimals and exponents. Equivalent valid escapes resolve to the same IDs. The 16 MiB and eight-container depth limits apply before recursive parsing.
- Graph references are typed in a single organ namespace and reach the sole root. Opening must respect parent closure. Provenance has a separate bounded acyclic graph. The 256-shoot limit bounds a branch insertion chain to 512 alternating shoot/node records. Validating derived inputs with visited state avoids repeated traversal of shared dependencies.
- Opening events and run events occupy disjoint date windows. Unique `(day,order)` keys impose total order within each phase, including parent/child events and distinct same-day fruit transitions. Terminal disposition is absorbing. Complete opening history must replay to the declared census. Partial opening states and known losses enter the run ledger once while complete lifetime totals stay null.
- Output keys, state and ledger rows, integer identities and canonical array ordering are specified. The two identity censuses, 4,096 possible daily summaries and 32,768 possible event rows avoid retaining a day-by-identity matrix. Semantic parity compares types and ordered arrays. Repeat runs on the same implementation also compare bytes.
- Publication uses a complete validated result and one atomic same-directory replacement. Invalid scenarios, input-path aliases and unsupported targets fail with a diagnostic. Replay checks use the original scenario and compare the entire parsed result. The admitted contract alone does not establish Python or native execution, performance or CLI registration.

## W4-86 reference execution

**Engineering verdict: pass** for the independently run reference source `cf08fd9ad8bc4d1fa8518384c58fa45bf09e580a` and hand-fixture commit `4c59ec14bb49a214799c2f1f1829bf112a391f11`. The `reference.py` SHA-256 was `ce54ed237d6dc2edec5b29b14e20466e75f718720c4b65eda1b8a23070461903`. All fixture manifest entries matched their bytes. Python 3.12.6 produced seven results matching the separate hand-derived oracle in every field. File output, standard output and replay with shuffled inventory, opening, provenance and event arrays matched byte-for-byte. All 50 frozen invalid inputs returned a diagnostic, empty standard output and preserved the existing destination. The [independent execution receipt](../../tests/research/prescribed_architecture_review/reference-evidence.json) records result hashes, exact diagnostic text and the supplemental probe transcript. Its SHA-256 is `b5c944475b292c8c74fc508fcf6410cd1f11a7fd3c5c66c607ff6b2fd2558451`.

The supplemental black-box probe exercised decoded duplicate keys, raw NUL, BOM, malformed UTF-8, surrogate pairs, signed zero, Boolean/floating-point tokens, Unicode scalar and byte limits, deep container and graph limits, and deferred-write behavior on a late invalid event. An input-path alias and its hard link were refused. A locked existing regular file on Windows caused replacement to fail while preserving the original bytes and leaving no staging file. The host denied symlink creation due to the Windows process privilege, so that one subcheck was skipped. Source inspection verified both Windows reparse-point and platform file-kind checks in the reference.

The synthetic maximum legal lifecycle workload used 4,096 daily summaries, 8,448 organ and position identities and 24,832 transitions. It ran in 0.814 seconds at 92.5 MiB sampled aggregate resident memory, including the Windows venv launcher and interpreter, and produced 6,154,517 bytes. The entire no-event interval retained identical counts. The canonical JSON SHA-256 was `ac71f381ff19992d98a3071c9f42be2708eefa7bf18647b9fbe17700b47855bd`. A separate branching and shared-provenance workload accepted 256 linked shoots and 256 provenance records. Its deliberately cyclic variants failed. Wall time and memory are local observations of authored workloads.

Run the probe with the exact reference checked out and Python in the project venv. The `--stress` option uses psutil 7.2.2 to sample the invoked process tree. The hand-oracle command is given in the fixture document. [Probe source](../../tests/research/prescribed_architecture_review/probe_cli.py) · [Frozen fixture and oracle procedure](W4_DEVELOPMENT_TOPOLOGY_FIXTURES.md)

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$reference = 'E:/cropsim_wt/prescribed-reference/research/wave4/development_topology/reference.py'
& $python -B -X utf8 tests/research/prescribed_architecture_review/probe_cli.py --stress -- $python -B -X utf8 $reference '{input}' --out '{output}'
```

The exact author trace freeze `d5a2ca00dca6964420055500ef32a7f369ef257a` matched all independently generated result files byte-for-byte. The [author manifest](../../examples/research/development_topology/results/reference/manifest.json) SHA-256 was `8fe48f103c5a7106d56b2cba2c8124eed81bcf3364922e37588bb33202cb8630`. All 29 artifact hashes were reproduced. Every invalid case matched the independent input digest, exit status, diagnostic text and last-good-preservation outcome. The pinned project reference test file also passed all four tests in 9.38 seconds.

## W4-87 native acceptance review

### Initial candidate

The exact private combined source `4da9e6a5cb3c3c3239e8cc58a9e570cb5a596703` includes reducer `876f868bcd068a97b980516f704d8825b8815672`, native transport and CLI `779568d1895845627dcf4e6987a47679deacb91e` and its UTF-8 diagnostic correction `db35b2e8a560cd05d1a72a65fab0652dc37ee313`. Source inspection checked the parser's pre-DOM integer and depth bounds, duplicate decoded object keys, strict Unicode, UTF-8-safe parse diagnostics, stable typed graph references, one-event state transitions and committed accounting. Input and output identities are read from file handles. On Windows the CLI rejects non-regular output and reparse points, then uses the existing W4 atomic sibling replacement for a complete result. Against base `6493201`, the native paths are four additive research files and one shared CTest registration change from Agent A.

MSVC 19.51.36263.0 Release reported clean build revision `4da9e6a5cb3c`, and the tested binary SHA-256 was `4499f825f374180291b4f62acb01ef1fd7a68f325e231483bd233aa21246a8d3` before and after the independent probe. Every executable adversarial case passed. Successful replacement of an existing different file, same-input and hard-link rejection, a failed replacement of a locked regular file, and cleanup of the staging file were verified. The Windows host denied symlink creation during the probe and that subcheck was skipped. The first execution receipt at review commit `c50812f8bfbcf8efd11565353d8d70345ce0b314` had SHA-256 `1608984514f45ae7280a6e280bee33de9afcfa1acdacd7913c1b401c43212e83`.

The seed, maximum shoot/provenance graph and maximum legal workload matched the frozen reference outputs byte-for-byte. The workload of 4,096 days, 8,448 distinct identities and 24,832 events took 3.714 seconds with 90.3 MiB sampled resident memory on this build. Output was 6,154,517 bytes with SHA-256 `f7264e7b91b38f6f9d07c2c70d4d66a1d8fe0927f9f688f7da496b5707f344f7`. For the complete MSVC CTest run, the builder reported 193/193 passing tests in 33.43 seconds, including the prescribed CLI and the previous W4 plant, light, profile, fruit and controlled CLI checks. The exact CTest log `out/logs/prescribed-ci-msvc/ctest-final.txt` in the private build worktree has SHA-256 `204d11cff9b69930492ffac675a111dbf6ca00c8147d79e995e50732fd5d9a9a`.

### Revised intake candidate

The first Debug/ASan CTest run passed 37 of 38 checks. Its prescribed CLI suite timed out after 60 seconds in an invalid-input subprocess. Inspection of the installed nlohmann JSON 3.12.0 header confirmed that its DOM callback `end_object` traverses existing siblings to remove discarded values. This creates quadratic work on event arrays that retain all objects. Revision `05bb46b426b4de867fdb6c65800c19f72aa2685f` uses strict SAX validation for decoded keys, then ordinary DOM parsing. The inventory transitions, bounds and output semantics are preserved. The new parser passed the same strict JSON and failure-publication probes on the exact MSVC Release binary SHA-256 `01f448f6577aa8436347e8d1e53d50b71dea2812d96538a36cd2c1eb969fb627`.

The same maximal legal input ran in 0.333 seconds at 87.1 MiB sampled resident memory on the revised candidate. The seed, provenance graph and maximum workload matched all reference output bytes again. The exact MSVC retest passed 193/193 checks in 27.64 seconds, including the registered parity suite in 5.11 seconds. The private log `out/logs/prescribed-ci-msvc/ctest-retest.txt` has SHA-256 `c76a3f2736e6e6f6b7c79cab6f83b8734d2183db06d97675d9d56b9b1b798b4a`. Both generations of the [independent native replay receipt](../../tests/research/prescribed_architecture_review/native-evidence.json) are retained in the current file, SHA-256 `42b210dd70bfd051769f7a401515152f58c12c2ffd76a36b86784a6f1bcd145c`.

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$native = 'E:/cropsim_wt/prescribed-native-io/out/build/prescribed-ci-msvc/bin/Release/cropsim.exe'
& $python -B -X utf8 tests/research/prescribed_architecture_review/probe_cli.py --stress -- $native prescribed-architecture '{input}' --out '{output}'
```

## W4-88 retained count readback

The retained evidence script and audit at `84420a177ca7c679362a5400d8d36f53c87480d2` reproduced under Python 3.12.6 with `-I` and `--check`. The machine-readable audit SHA-256 was `f4b7aa4ddfcdd7ffda46b5eea004002cbd0bf0e27e2381ac9e562666c1e1ad1f`. A separate engineering readback counted distinct issued fruit IDs directly in all 539 saved snapshots, checked that ID sets increase monotonically and matched each count to the sum of the per-truss issue cursors. The retained graph contains five main truss sites and three lateral truss sites. The native limit of eight positions per truss gives eventual capacity 64. In each frozen primary crossing, I recalculated the observed median from the retained standing rows and selected the native snapshot one day after the stored sampling DAT. [Retained evidence procedure](W4_DEVELOPMENT_TOPOLOGY_EVIDENCE.md)

| Stage-IV group | Eligible plants | Next-midnight DAT | Standing median | Issued at next midnight | Median excess |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1a Orange, 3 May | 5 | 64 | 75 | 48 | 27 |
| 1a Red, 12 May | 5 | 73 | 141 | 61 | 80 |
| 2a Orange, 21 April | 6 | 52 | 71 | 52 | 19 |
