# W4-82 independent reference engineering review

The W4-82 Python reference was replayed from exact Git source and exact inputs in separately extracted private directories on Windows. The standard-library interpreter was CPython 3.12.6, 64-bit AMD64. [W4-81 engineering admission](W4_DERIVED_FRUIT_CONTRACT_ENGINEERING_REVIEW.md) · [Executable reference](W4_DERIVED_FRUIT_REFERENCE.md) · [Engineering probe harness](../../research/wave4/derived_fruit/engineering_checks/probe_reference.py)

## Replay and event serialization

All 18 committed requests ran twice to distinct fresh destinations. Each pair reproduced identical complete canonical UTF-8 bytes. The harness independently decoded finite JSON, checked the channel sets against the admitted boundary contract, and checked row order, endpoint sides, successful status and water-stock consistency. The ordered replay digest is `9ce475bd7f34031c0cba59bf4e3ac8fa9df5f0360c2449907fda56fb6d14c7fa`. It hashes the fixture index order as one UTF-8 line per fixture with the ID, a space, the SHA-256 of its result, and a line feed. The coupled refill artifact digest is `d6f0b491060ebd0d4ec70889bd87219390a33b2c0c718c36a38075f1eb78fa78`.

For the coupled case, sparse and irregular queries reused the same accepted trace. The shared rows and event evidence were identical. A separate simulation with the irregular sample list reproduced the interval boundaries, active allocation modes and all queried rows. The repeated-minute fixture retained both order-specific rows at reported minute 1. Its earlier hexose contact had the exact certificate `1/(1+2⁻⁵⁵)` and construction of exactly `2⁻⁵⁵ µmol/min` on the left, zero on the right, and positive cumulative construction. The later row retained the forcing-knot and sample markers. The custom Python sampling entry point also enforced finite built-in numeric values, range, strict ordering and the 16,384-sample cap, including bounded consumption of a rejected iterator.

## Input and failure handling

The probes exercised duplicate decoded keys, missing and unknown fields, wrong versions, invalid UTF-8, BOM, trailing JSON and maximum nesting. Boolean or string numbers, NaN and infinity, exponent overflow, and nonzero exponent underflow were rejected. A valid escaped key and an exact zero with a long exponent produced the same bytes as the equivalent canonical request. The accepted duration threshold is the exact decimal 10⁻⁶ min applied to differences of binary64 request times. The adjacent binary64 values below and above it produced the expected results. The exact byte, segment and sample caps were inclusive. Future invalid forcing was rejected even for a run that would terminate dry at opening.

A genuine late numerical failure used water `2⁻¹⁰⁷⁴ g` with no transfer through minute 1, followed by 0.75 min of evaporation at `2⁻¹⁰⁷⁴ g/min`. Its mathematical final water would be positive and round to zero in binary64. The CLI returned numerical failure 3 and retained the minute-1 wet checkpoint with the entire cumulative ledger zero. The same bracket `[1, 1.75]` and checkpoint were returned with an occupied destination. That destination's bytes were preserved, and the fresh-destination failure left no result.

## Artifact custody

The CLI rejected a preexisting regular destination, the input selected as output, a case alias of the input, a hardlink alias, and a fresh destination below an actual Windows junction. The redirected directory stayed empty. This Windows session lacked permission to create a file symlink (`WinError 1314`), so the file-symlink probe was unavailable. The tests used a stable, physical, existing parent on the same filesystem as staging.

Two additional probes called the CLI entry point with faults supplied by the harness. A flush failure returned publication failure 4 without creating a result. In a separate run, a competing writer created the destination after the staged bytes were verified complete but just before the atomic install. The install returned publication failure 4, kept the competing bytes intact, and removed the staging file. The contract uses a fresh result path with a stable existing parent on a filesystem that supports hardlinks. The independent probes verify no-clobber at the destination and rejection of an existing reparse-point ancestor.

## Exact pins and decision

| Input | Exact Git commit | Git tree or SHA-256 |
| --- | --- | --- |
| Reference package | `76eed9a64df2bbfc77042f61af9f82daf1cd40e9` | Tree `b2533af8cf9a2983e489a77af836155711a80f20` |
| Reference `request.py` | `76eed9a64df2bbfc77042f61af9f82daf1cd40e9` | SHA-256 `ee85f59945cbf0fe42b428e0a8eed476ab27f181e571fa62d0b761f0c47dfe5e` |
| Reference `solver.py` | `76eed9a64df2bbfc77042f61af9f82daf1cd40e9` | SHA-256 `edfeb9bb4f4d6208c6c046eb6aeb129848c46c87f182b466add9a796d8c0eb49` |
| Fixture directory | `cfa70de9be3724565b18578dfc87c70f34e45f7b` | Tree `6d307507d0b9aff41d3dd3c0985868c40a21cb13` |
| Fixture index | `cfa70de9be3724565b18578dfc87c70f34e45f7b` | SHA-256 `bb547b6799d57afdc9d0373a74cac8bec58f0033777c68342bd2fac0200368f8` |

The initial replay at `b9f49d3e6f456a39e25d5b1d51cc480ee94a294a` exposed permissive coercion and unbounded iteration in the documented custom Python sample interface. The follow-up validates the custom and JSON sample grids through a common bounded check. I exported and reran the follow-up from Git with the exact fixture revision. All 78 CLI invocations and the additional in-process probes passed. Each of the 18 default fixture results matched the initial executable byte for byte.

To reproduce, archive and extract `research/wave4/derived_fruit` from the exact reference commit into a private reference directory. Archive and extract `examples/research/derived_fruit/fixtures` from the exact fixture commit into a separate private fixture directory. Run the harness from the engineering checkout with the extracted reference root, extracted fixture directory, and a fresh output directory under an existing physical parent.

```powershell
& 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe' -E -s -B `
  research/wave4/derived_fruit/engineering_checks/probe_reference.py `
  --candidate $fruitReferenceExport `
  --fixtures $fruitFixtureDirectory `
  --output $fruitFreshProbeDirectory
```

The host retained both exact exports, request and result pairs, and per-probe diagnostics in `E:/cropsim_wt/derived-fruit-engineering-review/out/reference-engineering/`. The `exact-76eed9a/probe-transcript.txt` records the final run. Whitespace checks passed for the exact reference diff and engineering files.

**Engineering accepts the pinned executable reference for request validation, deterministic trace serialization, event chronology, dense querying and preservation on failure.** W4-82 numerical acceptance also requires the independent trajectory, budget and refinement results and their reviewed freeze.
