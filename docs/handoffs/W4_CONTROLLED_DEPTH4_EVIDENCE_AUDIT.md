# Independent depth-4 evidence and replay audit

The independent custody reader in
`research/wave4/controlled_tests/fixtures_a/execution_audit.py` passed the actual
aggregate manifest at `out/w4-depth4-execution-20261203/aggregate-manifest.json`.
Its complete machine result is `evidence-audit.json` beside that manifest.

It verified all 239 physical executions and the selected 235 canonical recipes,
including the four explicitly retained duplicate REF preflights. Original source
manifest hashes, receipt hashes, artifact roots, accepted executable identities,
raw input and parsed native case identities, committed horizons and process results
were checked without rewriting any source evidence. All 21 pilot receipts were reused.

All 139 physical gzip objects were checked against both stored and expanded
SHA-256/length identities. These contain 135 distinct original bundle hashes; every
physical object is referenced. Stored archives total 694,438,273 bytes and their
expanded lengths total 25,678,159,302 bytes, including the duplicate preflights.

All twelve repeats, 72 no-ops, 60 continuations, 60 checkpoints and three plant-v1
comparisons passed. All twelve clang comparisons matched their MSVC biological
and numerical trajectories exactly, including 972 biological hashes. The four
REF/LOD prefixes matched through DAT 27; each matching fruit-34 export occurred
once at opening DAT 28 and retained its tombstone and slot thereafter.

The supervisor completed eleven isolated case roots with up to nine active
workers and no budget stop. Its sampled campaign peak was 4,868,490,051 bytes
against the shared 10 GiB budget. Original-root stable evidence totaled
713,119,987 bytes. Peaks are sampled observations, not an operating-system quota.

The separate results readback checks the numerical equations and published tables.
See [the complete execution handoff](W4_CONTROLLED_DEPTH4_EXECUTION.md) for exact
commands, binary identities and report links. Depth 5 was not executed, and the
audit makes no depth-4/5 convergence or empirical-accuracy claim.
