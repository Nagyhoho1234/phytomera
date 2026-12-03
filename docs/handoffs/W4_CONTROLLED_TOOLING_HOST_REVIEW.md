# Host review of W4 controlled tooling and pilot custody

**ACCEPT W4-48** for the exact tooling delivery `f7724f115333519336a88bc9f679503f401fbda0`. **ACCEPT the custody and reproducibility portion of W4-49** for the actual REF-D1S1 depth-1 pilot. The host results review owns the pilot accounting verdict and W4-50 result acceptance. This review covers the completed depth-1 matrix's evidence identities and reproduction controls.

The review used an isolated checkout of the delivery tip. A trial Git merge against host main `0bf84d0` produced tree `de410b2ca05c03914eb6df0d6e40bfd269af77fc` with 18 added tooling, test, and handoff files. Both the merge-base diff and the trial merge diff confirm that the delivery adds no native, example, model data, roadmap, or ledger changes. The accepted runtime and execution prompt preserved with the artifacts match their host main copies after normalizing line endings. The source and artifact verification launched no native experiment or build.

## Exact identities

The evidence root is [the external execution directory](<E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203>). That location also serves as the base for artifact paths below. The relative `out/` links in the external execution handoff resolve from its delivery worktree because the evidence is outside Git.

| Item | SHA-256 |
|---|---|
| `experiment/manifest.json` and `completed-manifest.json` | `b9a0dec92590cfbd8e404915a3702c743863c26f4dbf7a64d31bd2709c7249ab` |
| `pilot-manifest.json` | `bedcbb9a10821afe440f9191d2f656c4991b6c44b7729bad22de38bec896bf98` |
| `experiment/inputs/controlled_runner.py` | `ffa0574e9c0760141374ab9d255d00808a45cb0a83abe832dad45686b2922ce0` |
| `report/report.json` | `4c6b12151be310a24ab0694d1cec53d9fd092c247261be15d17d4f035c2b7c8d` |
| MSVC 19.51.36263.0 executable | `7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508` |
| clang-cl 23.1.7 executable | `de28e00cc114cfc196b2e7700c226f900e2dfcd5344747861552369895012d88` |
| Installed MSVC native DLL | `17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb` |

Both current executable hashes and the DLL hash match the [host runtime handoff](W4_CONTROLLED_VERIFIED_RUNTIME.md). All receipts bind the pinned executables and exact compiler strings to tested clean Release revision `93eee1d7aa49cd5258d836703181a02275f51895`. The embedded controlled bundle build metadata names nlohmann JSON 3.12.0. All 235 report evidence rows preserve the receipt SHA-256, build, process, and artifact entries. Report audit scope identifies the 12 direct runs and four preflights as bundle accounting and artifacts, and the 219 reproducibility receipts as receipt and artifacts.

The archived runner is byte-for-byte identical to the Git blob at executed commit `77bc66447c80d37f330fa88285a0a71c0997aa47` and at the delivery tip. The production report file is identical at `c1cc9f4f708e013bfa0bd5ac153a0bf724029084`, the executed runner commit, and the final tip. The report change added measured coarse values to HTML before execution. The later commits add independent auditors and handoffs. The runner's executed change adds the pilot gate and measured storage.

## Input and replay review

The generator checks the original base file SHA-256 `4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083` from `b8fa660`. It applies the declared selectors, provenance, optical depth, SHA beam dose, and single DAT-28 LOD event. Fresh generation reproduced all 12 retained depth-1 inputs and both case manifest copies byte-for-byte. The independent audit reconstructs the frozen forcing and checks every native embedded scenario against its retained input. It hashes the native JSON tokens with only insignificant whitespace removed, preserving numeric types and keeping the case digest separate from the input file digest. [Frozen scientific contract](../science/W4_CONTROLLED_COMPARISON_CONTRACT.md)

The runner validates canonical inputs before planning, binds explicit executable paths and hashes before invoking the serial child, and checks the executable again after a successful process. It verifies the bundle and stdout closing state, then applies the named mode-specific checks. Resume binds the frozen plan, case identities, validator source, build, receipt hashes, artifacts, and dependencies before reusing completed results. Per-root locking protects updates. Immutable receipt paths and atomic manifest publication preserve prior receipt evidence.

| Completed, valid receipt type | Count |
|---|---:|
| REF preflight through DAT 27 | 4 |
| Direct trajectory through DAT 80 | 12 |
| Exact same-build repeat | 12 |
| Checkpoint | 60 |
| Exact no-op resume | 72 |
| Continuation, including 12 DAT-27 splits to DAT 80 | 60 |
| Exact plant-v1 shared projection | 3 |
| Cross-compiler through DAT 80 | 12 |
| **Total** | **235** |

The current receipt index matches the on-disk receipts, with zero failed, resource-limited, or historical attempts. The MSVC plan accounts for 223 receipts and clang-cl for 12. The 12 MSVC direct and 12 clang-cl trajectories form 12 DAT-80 pairs. All compared numerical and discrete trajectory records and all 972 recorded daily biological hashes agree exactly. Matched REF/LOD prefixes agree through DAT 27, and each scheduled LOD removes fruit 34 exactly once at DAT 28. Same-build repeats, no-ops, and the full continuations share the archive of the byte-identical result. Short checkpoints and continuations preserve the compared direct prefixes.

All 21 completed pilot paths and SHA-256 digests are unchanged in the final manifest and on disk. The stopped manifest records 214 recipes still planned. The pilot's 12 archives total 5,108,160 stored bytes and 67,062,777 expanded bytes. Independently rehashing the retained restored DAT-80 pilot file gave 12,447,780 bytes and SHA-256 `b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8`, matching the direct receipt's original identity.

## Archive and storage review

The runner keys archives by original SHA-256 and verifies both stored and expanded hashes and lengths. It bounds gzip and restore writes, publishes the archive after verification, and releases only the current attempt's raw staging or restored scratch files. A previously recorded archive must match its metadata. Restore uses a new destination and verifies the recovered original bytes. Tests cover tampering, unsafe aliases, no-clobber publication, resume, and resource stops that preserve earlier evidence. The read-only audit rehashed archives sequentially in 1 MiB blocks, bounded any expanded depth-1 bundle to 128 MiB, and retained record fingerprints for comparisons. It found no unreferenced archive and no raw checkpoint scratch remained on disk.

| Measured quantity | Pilot | Final |
|---|---:|---:|
| Unique gzip archives | 12 | 135 |
| Stored archive bytes | 5,108,160 | 55,794,119 |
| Expanded unique archive bytes | 67,062,777 | 717,480,981 |
| Retained evidence bytes | 7,126,979 | 72,822,798 |
| Sampled peak current-attempt scratch bytes | 24,981,025 | 27,293,888 |
| Sampled peak experiment-total bytes | 30,116,760 | 97,775,285 |
| Telemetry samples | 131 | 1,463 |
| Runner elapsed, seconds | 13.3927453 | 158.0375927 |

Measured retained bytes exclude the mutable manifest and lock. Total-peak samples cover the experiment root and include completed-output and compression/restore boundary observations. Reports, separate logs and generated inputs, and the independent restored copy are siblings outside this accounting scope. The 10,737,418,240-byte budget combines available volume space, a metadata reserve, and native write headroom. It polls native output at roughly 0.1-second intervals, so transient writes can exceed a sample or threshold between observations. Python controls its own archive and restore write sizes. No budget stop or overshoot was observed. Summed native-child elapsed time is 51.5973499 s. The resumed runner invocation took 144.6448474 s.

## Host verification record

Commands ran in `E:/cropsim_wt/w4-controlled-tooling-host-review` with the existing Python environment. The ignored [review log directory](<E:/cropsim_wt/w4-controlled-tooling-host-review/out/host-tooling-acceptance>) contains `pytest.txt`, `ruff.txt`, `evidence-audit.txt`, `verify-bindings.py`, `verify-bindings.txt`, `canonical-inputs.txt`, `merge-tree.txt`, and `ownership.txt`.

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$evidence = 'E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203'
$review = 'out/host-tooling-acceptance'
& $python -m pytest -q research/wave4/controlled_tests
& $python -m ruff check research/wave4/controlled_cases.py research/wave4/controlled_runner.py research/wave4/controlled_report.py research/wave4/controlled_tests --config tools/py/pyproject.toml
& $python -B research/wave4/controlled_tests/fixtures_a/execution_audit.py --manifest "$evidence/experiment/manifest.json" --base examples/research/w4_plant_v1.json --pilot-manifest "$evidence/pilot-manifest.json" --require-matrix
& $python -B "$review/verify-bindings.py" $evidence
& $python research/wave4/controlled_cases.py --base examples/research/w4_plant_v1.json --out "$review/generated-depth1" --depths 1
git diff --check 0bf84d0...f7724f1
git merge-tree --write-tree 0bf84d0 f7724f1
```

The exact tooling suite passed 70 tests and 78 subtests with zero skips. Ruff and both Git whitespace checks passed. The depth-1 manifest contains only depth-1 work. Any fine replay, storage extrapolation, or numerical refinement requires separate evidence.
