# W4 depth-1 execution evidence audit

The read-only auditor checks evidence from the bounded depth-1 experiment against the host-pinned build revision `93eee1d7aa49cd5258d836703181a02275f51895`. It rehashes the executables and the original base, reconstructs all allowed depth-1 case fields independently, and checks the archived inputs and provenance against the experiment and original case manifests. Historical native-test runs supply the executable identities through the host handoff. The audit uses the new experiment's receipts and bundles for coverage. [Verified runtime](<E:/cropsim/docs/handoffs/W4_CONTROLLED_VERIFIED_RUNTIME.md>) · [Frozen contract](../science/W4_CONTROLLED_COMPARISON_CONTRACT.md)

## Reproduce the audit

Run from the integrated tooling worktree in PowerShell with profiles disabled. The audit writes its JSON result to stdout. It reads one depth-1 bundle at a time and bounds a bundle's expanded size to 128 MiB.

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$audit = 'research/wave4/controlled_tests/fixtures_a/execution_audit.py'
$root = 'out/w4-depth1-execution-20261203'
& $python -B $audit --manifest "$root/experiment/manifest.json" --base examples/research/w4_plant_v1.json --pilot-manifest "$root/pilot-manifest.json" --require-matrix
& $python -m ruff check $audit --config tools/py/pyproject.toml
```

The audit verifies receipt hashes, stored and expanded archive hashes and lengths, content-addressed paths, build metadata, native case digests, subprocess identity, actual committed horizon and stdout closing state. Native case digests use the untouched numeric and string tokens of the embedded scenario with JSON whitespace removed outside strings. Biology hash arrays are checked for native shape and compared across corresponding trajectories. The audit compares checkpoints and continuations against direct trajectories, restores the evidence linkage to matching checkpoints, and requires one shared archive for byte-identical same-build outputs. It also checks the REF/LOD prefixes, opening fruit 34 lineage and stock, reserve attribution, export timing, exclusion from DAT-28 maintenance and subsequent demand and source, and the plant-v1 projection. Cross-compiler comparisons require exact discrete values and apply the contract's absolute-plus-relative tolerance to continuous values where the records differ.

Telemetry checks match the observed retained file sizes to the runner manifest and compare recorded attempt peaks with sampled aggregate peaks. Runner wall time and the sum of child-process times are separate measurements. The watchdog samples native output growth and reserves headroom. Sampled peaks can miss brief writes between measurements. The independent results auditor covers the full daily mass-accounting and reporting equations.

## Pilot custody and replay

The actual stopped pilot manifest SHA-256 was `bedcbb9a10821afe440f9191d2f656c4991b6c44b7729bad22de38bec896bf98`. All 21 REF-D1S1 pilot receipts passed the independent audit. The 214 other recipes were still planned. One exact MSVC direct/repeat pair, six no-ops, five continuations, five checkpoints, one plant-v1 comparison and one cross-compiler comparison passed. The MSVC and clang DAT-80 trajectories had equal numerical and biological hash records. Fruit 34 was attached and green at DAT 27, with 14.349531557212245 mg structural DM and 0 mg reserve. Its ancestor IDs were 18, 16, 14, 12, 10, 8, 5 and 2.

The 12 pilot archives occupied 5,108,160 retained bytes and expanded to 67,062,777 independently verified bytes. Retained evidence occupied 7,126,979 bytes, excluding the mutable manifest and lock. The 131 samples recorded peaks of 24,981,025 scratch bytes and 30,116,760 total bytes. Runner elapsed time was 13.3927453 s. Native child time summed to 4.5450745 s. The direct bundle was independently decompressed to fresh sibling file `audit-restored-pilot-d7cd203547e04f98aaf52375145db7b8.csrun` outside the experiment directory. Its 12,447,780 bytes and raw SHA-256 `b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8` matched the full DAT-80 receipt.

## Completed matrix custody

The final audit exited 0 with all 235 receipts valid and all twelve direct depth-1 cases committed through DAT 80. The final manifest SHA-256 is `b9a0dec92590cfbd8e404915a3702c743863c26f4dbf7a64d31bd2709c7249ab`. The archived runner source SHA-256 is `ffa0574e9c0760141374ab9d255d00808a45cb0a83abe832dad45686b2922ce0`. All 21 saved pilot receipt paths and digests matched their counterparts after resume.

| Verified comparison | Receipts |
|---|---:|
| REF preflights and complete primary direct runs | 4 preflights, 12 direct |
| Complete same-build repeats | 12 |
| Checkpoints and no-op resumes | 60 checkpoints, 72 no-ops |
| Continuations | 60, including all 12 DAT-27 to DAT-80 continuations |
| Exact plant-v1 projections | 3 |
| Cross-compiler comparisons through DAT 80 | 12 |

All cross-compiler numerical records and snapshots matched exactly, including all 972 biological hashes across the twelve 81-snapshot pairs. The four matched REF/LOD prefixes were identical through DAT 27. Each LOD trajectory removed fruit 34 exactly once at the opening of DAT 28 and retained its removed slot and tombstone thereafter.

| Operator pair | Fruit 34 structural DM exported (mg per plant) | Reserve exported (mg CH₂O per plant) |
|---|---:|---:|
| D0S0 | 1.8452973892626012 | 0 |
| D0S1 | 1.544910443214814 | 0 |
| D1S0 | 16.519475708901282 | 0 |
| D1S1 | 14.349531557212245 | 0 |

Independently rehashed 135 unique gzip archives with 55,794,119 stored bytes and 717,480,981 expanded bytes. Every archive was referenced by a receipt. The experiment retained 72,822,798 evidence bytes, excluding the mutable manifest and lock. The 1,463 samples recorded peaks of 27,293,888 scratch bytes and 97,775,285 total bytes. The pilot and resumed runner invocations took 158.0375927 s combined, and the 235 native process receipts summed to 51.5973499 s. The configured disk allowance was 10 GiB.

Actual evidence remains in `E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/`. All depth-4/5 refinement evidence remains outstanding. The audit establishes depth-1 coverage, custody and reproducibility. The biological hash check compares the stored native hash records and their corresponding parsed states.
