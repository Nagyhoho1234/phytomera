# W4 controlled experiment tooling

The finer **depth-4** matrix is now also complete: all twelve cases and 239 physical
jobs passed (235 canonical receipts plus four retained duplicate preflights).
Independent audits passed; nine concurrent case workers stayed within one global
10 GiB budget. See the [depth-4 delivery](../../docs/handoffs/W4_CONTROLLED_DEPTH4_EXECUTION.md)
and its descriptive comparison with depth 1. Depth 5 remains unrun.

Actual depth-1 execution is complete: twelve DAT-80 cases and 235 receipts passed
independent audits on the host-accepted binaries. Measured evidence was 72.8 MB,
with a sampled experiment peak of 97.8 MB. See the
[actual execution handoff](../../docs/handoffs/W4_CONTROLLED_EXECUTION.md) for
reports, binary identities and limitations. Depth-4/5 refinement remains pending.

This tooling prepares the admitted twelve-case controlled experiment. Its generation,
execution and reporting stages are separate. Python does not replace the native plant
model. Synthetic tests verify tooling only; W4-46 native acceptance and W4-47 measured
experiments remain separate gates.

Use PowerShell with profiles disabled and the existing project environment:

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
Set-Location 'E:/cropsim_wt/w4-controlled-tooling'
& $python research/wave4/controlled_cases.py --base examples/research/w4_plant_v1.json --out out/controlled-inputs
& $python research/wave4/controlled_runner.py --input-root out/controlled-inputs --out out/controlled-plan --depths 1 --dry-run
& $python research/wave4/controlled_report.py --manifest out/controlled-plan/manifest.json --out out/controlled-coverage
```

Each output root must be new. A plan or a missing-data coverage report contains no
measured result. The generator verifies the pinned raw base SHA before writing all
36 case/depth files. Scientific IDs remain the same across depths 1, 4 and 5.
Raw-file SHA is distinct from the native parsed-object SHA; Python serialization
must never be used as evidence of native dump equivalence.

Start with depth 1 for the complete exploratory matrix. Each extra optical depth
multiplies centroid samples by four: depth 4 has 64 times the patch count of depth
1, and depth 5 has 256 times. Coarse results do not close the original depth-4/5
refinement gate. Request finer depths explicitly for matched cases and signed
contrasts; keep the fixed plant density and biological parameters unchanged.

Before a real run, obtain the host's verified executable, its source revision and
compiler identity, plus an allocated serial native resource slot. Use the runner's
help and handoff for execution/resume flags. Do not select an executable by searching
the canonical install or PATH. Preserve inputs, bundles, process logs and receipts.
The host must account for fine-level scratch space as well as retained evidence.
Bundle storage uses verified lossless compression and deduplicates identical
results. The runner reports retained and temporary storage separately, checks a
10 GiB default planning budget and monitors native writes. Python archive/restore
copies have byte limits; native writes use a polling watchdog, not an operating
system quota. Compression estimates are provisional until measured on
the actual accepted runtime; they are not guaranteed output sizes.

The interface is [controlled-tooling v1](CONTROLLED_TOOLING_INTERFACE.md). Worker
handoffs explain their supported checks and limitations. The combined delivery
record is [W4_CONTROLLED_TOOLING.md](../../docs/handoffs/W4_CONTROLLED_TOOLING.md).

## Interpretation

Reports retain mg structural DM separately from mg CH2O, MJ per ground area and MJ
per plant. Attached plus exported fruit counts each stock once and is separate from
ripe yield. Each estimand has 23 signed contrasts at each depth. Depth-4/5 agreement
uses the contract's fixed magnitude rule and separate direction class; no tolerance
is fitted after results. Changed discrete events remain visible even if an endpoint
passes. Missing operands are inconclusive; failed integrity/accounting/preflight or
replay is invalid. Depth 1 is regression evidence only. Two optical levels provide
no continuum error bound, empirical validation or whole-trajectory stability claim.

## Tests

```powershell
& $python -m pytest research/wave4/controlled_tests -q
```

These tests use generated inputs and explicitly synthetic native-like fixtures,
including fake process failures. They do not execute the actual native matrix.
Production tools use the Python standard library. The test command uses the
project environment's existing pytest installation; no dependency changes are needed.
