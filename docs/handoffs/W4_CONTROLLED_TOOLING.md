# W4 controlled tooling delivery

Delivery branch: `research/w4-controlled-tooling`, worktree
`E:/cropsim_wt/w4-controlled-tooling`, isolated from clean main `a5ee0f5`.
No merge to main, native build, actual native experiment, Unity process, GPU job,
canonical install change, shared roadmap or execution-ledger edit was performed.
The host retains W4-46 native acceptance and W4-47 numerical execution.

## Owned delivery

| Owner | Files |
|---|---|
| A | `research/wave4/controlled_cases.py`, `research/wave4/controlled_tests/test_cases.py`, `docs/handoffs/W4_CONTROLLED_CASES_TOOLING.md` |
| B | `research/wave4/controlled_runner.py`, `research/wave4/controlled_tests/test_runner.py`, `research/wave4/controlled_tests/fixtures_b/fake_cropsim.py`, `docs/handoffs/W4_CONTROLLED_RUNNER_TOOLING.md` |
| C | `research/wave4/controlled_report.py`, `research/wave4/controlled_tests/test_report.py`, `docs/handoffs/W4_CONTROLLED_REPORT_TOOLING.md` |
| Coordinator | `research/wave4/CONTROLLED_TOOLING_INTERFACE.md`, `research/wave4/CONTROLLED_TOOLING_README.md`, this handoff |

The fixture subtree was reserved in the interface before worker implementation.
The existing examples, reliability auditor and its evidence remain unchanged.
Production tools require only Python's standard library. The project Python is
3.12.6; synthetic verification also uses the existing pytest and Ruff installations.

## Implementation and review

The versioned [interface](../../research/wave4/CONTROLLED_TOOLING_INTERFACE.md) was
frozen at coordinator `09f4079` before implementation. Case, experiment and receipt
schemas are `controlled-cases-1`, `controlled-experiment-1` and
`controlled-run-receipt-1`; report schema is `controlled-report-1`.

Worker A commits: `fa49482b80042a1230df72f7059cc1eeaa92f895` and
`e6754b286011d016dedf43f115c8c2c8d1d64ba7`.
Worker B commit: `59c96d9a48f36180410aa583d31f46ad84759c7a`.
Worker C commits: `b43ab25`, `9cb28dc` and `ceb754f`.
The worker commits were cherry-picked individually; their worktrees remain preserved.
Integrated implementation revision: `3185ed4c1ee63fe7850ce2dbd6b9e56e040fb020`.
The subsequent coordinator commit contains only the agreed interface, usage and
delivery documentation. Obtain its tip with `git log -1 research/w4-controlled-tooling`.

A cross-reviewed B, B cross-reviewed C, and C cross-reviewed A without overlapping
edits. Root also reviewed the staged native schema and the scientific accounting and
refinement code. Review corrected uint8-array biology hash parsing, scalar patch
child paths, missing empty day-zero arrays, the LOD plant-v1 projection, canonical
provenance checks and receipt-to-plan/build binding. No disputed scientific or
numerical interpretation remained requiring conditional HIGH escalation.

The [cases handoff](W4_CONTROLLED_CASES_TOOLING.md),
[runner handoff](W4_CONTROLLED_RUNNER_TOOLING.md) and
[report handoff](W4_CONTROLLED_REPORT_TOOLING.md) detail check scope and limitations.

## Integrated verification

```powershell
& $python -m pytest -q research/wave4/controlled_tests
& $python -m ruff check research/wave4/controlled_cases.py research/wave4/controlled_runner.py research/wave4/controlled_report.py research/wave4/controlled_tests --config tools/py/pyproject.toml
git diff --check
```

The integrated suite passed **50 tests and 78 subtests, with no skips**. Ruff and
Git whitespace checks passed. Logs and CLI artifacts remain outside Git under
`out/controlled-tooling-verification/` in this delivery worktree. `pytest-final.txt`,
`ruff-final.txt` and `report-final.txt` record final verification; earlier logs and
outputs are also preserved.

The CLI generated all 36 canonical inputs, planned **705 commands** with optional
cross-compiler controls and **626,040,000,000 bytes** of conservative raw storage,
and generated a standalone HTML/CSV/JSON coverage report. Without optional cross
controls, the default plan has 669 commands. These are command counts, not runs
that occurred. All 36 cells remain inconclusive, with no measured values. The
report enumerates 47 estimands and 3,243 signed contrasts (47 × 23 × 3 depths).

A separate explicitly synthetic SHA-D0S0 depth-1 CLI recipe completed 18 fake
process receipts and their restart checks. The independent report correctly
rejected that deliberately incomplete accounting fixture as invalid and emitted
no endpoint values. This confirms process/identity success cannot become a
scientific accounting pass. See `synthetic-run/`, `synthetic-report/` and
`integration-assertions.txt` in the verification directory. A also independently
checked a canonical generated LOD input through all 20 synthetic recipe receipts,
hash-verified resume and a preserved Windows junction target.

## Reproduce generation and planning

Run with PowerShell profiles disabled from the delivery worktree. Every output root
must be new; choose fresh names rather than overwrite existing evidence.

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
Set-Location 'E:/cropsim_wt/w4-controlled-tooling'
& $python research/wave4/controlled_cases.py --base examples/research/w4_plant_v1.json --out out/controlled-inputs
& $python research/wave4/controlled_runner.py --input-root out/controlled-inputs --out out/controlled-plan --dry-run --plan-cross
& $python research/wave4/controlled_report.py --manifest out/controlled-plan/manifest.json --out out/controlled-coverage
```

The coverage report contains all 36 cells and all signed effects even when no
experiment has run. Missing measured values remain null/empty and inconclusive.
It is a coverage report, not a measured result.

## Next commands after the host supplies verified binaries and a resource slot

Set the following variables to the host's actual accepted paths and metadata:
`$verifiedExecutable`, `$verifiedSHA256`, `$verifiedFullGitRevision`,
`$exactNativeCompilerString`. For a cross-compiler run also set
`$verifiedCrossExecutable`, `$verifiedCrossSHA256`, `$verifiedCrossRevision` and
`$exactCrossCompilerString`. The full source revision must be the same in both
builds, and compiler strings must match the bundles exactly.

```powershell
& $python research/wave4/controlled_runner.py --input-root out/controlled-inputs --out out/controlled-experiment `
  --exe $verifiedExecutable --exe-sha256 $verifiedSHA256 `
  --source-revision $verifiedFullGitRevision --compiler $exactNativeCompilerString `
  --cross-exe $verifiedCrossExecutable --cross-exe-sha256 $verifiedCrossSHA256 `
  --cross-source-revision $verifiedCrossRevision --cross-compiler $exactCrossCompilerString
& $python research/wave4/controlled_report.py --manifest out/controlled-experiment/manifest.json --out out/controlled-results
```

For serial staged execution, use separate new output roots with `--cases ID ...`
and `--depths 4 5`; generate matching REF inputs for any selected LOD case. Use the
same selection/build flags plus `--resume` to resume an interrupted experiment.
Raw complete bundles are retained and verified directly, without destructive
cleanup. Plan disk requirements first: repeats and all boundary controls require
substantially more storage than the historical 24 GB twelve-pair matrix. The
runner's conservative estimate budgets each command at a full-bundle allowance.

Each actual run verifies the native parsed-case digest from the emitted serializer
tokens. An optional standalone day-zero identity check is:

```powershell
$input = 'out/controlled-inputs/CTRLPLANT-REF-D1S1/depth-4.json'
$dayZero = 'out/verified-controlled-day0.csrun'
& $verifiedExecutable run $input --days 0 --hash-every-day --out $dayZero
if ($LASTEXITCODE -ne 0) { throw 'Controlled day-zero run failed' }
& $python research/wave4/controlled_cases.py verify-native --input $input --bundle $dayZero
```

## Scope and remaining gates

- [x] Exact canonical generation and raw-input identities implemented.
- [x] Serial planning, execution, raw evidence custody and safe resume implemented.
- [x] Independent extraction/accounting, contrasts and prospective refinement implemented.
- [x] Synthetic negative checks and cross-review performed.
- [ ] Host-accepted controlled native executable and resource slot supplied.
- [ ] Actual canonical native matrix, repeats, restarts and cross-compiler runs executed.
- [ ] All actual preflights, ledgers and fine-level evidence independently accepted.
- [ ] Measured W4-47 endpoints/contrasts and refinement classifications available.

Native format compatibility was checked against read-only staged source `36782ff`
(candidate `eeb1dba`, typed seam `a6266df`), not an accepted executable. The native
indent-2 streaming parser has a 256 MiB record cap; compact fixtures are capped at
16 MiB. Actual fine-bundle record limits, memory and throughput need confirmation
with the host's accepted executable. Optical auditing takes native absorbed patch
PPFD as an input and does not independently solve visibility. Exact replay and
plant parity are checked by the runner, while the report independently checks
material/source arithmetic and treatment prefixes. No empirical validation,
publication reconstruction, parameter fitting, continuum-error bound, production
promotion or whole-trajectory stability claim is made by this delivery.
