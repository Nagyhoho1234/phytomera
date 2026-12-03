# W4-84 · Derived fruit numerical verification

The local HTML report presents the bounded numerical verification of `derived-fruit/1` under prescribed exchange. It uses 18 authored synthetic requests. The verified Python reference and the three native builds each produced 100 rows, including 12 physical event certificates per native build. The independent stock-change audit covered 99 windows per native build. All 18 nominal raw result hashes matched across the three native builds. [Open the report](../../examples/research/derived_fruit/report/index.html)

The HTML gives the trajectories, cumulative accepted transfers, one-sided rates, ordered events, and separate carbon, free-water, dry-mass and fresh-mass budgets. Native comparisons include independent stock and transfer checks, reference parity, and bracket certification. The largest fraction in an independent check can be a root-bracket width fraction. The dedicated reference comparison column reports numerical errors. Both sealed accounting witnesses include finite external oxygen and carbon-dioxide reservoirs around the same modeled fruit chemistry. [Reference verification](W4_DERIVED_FRUIT_REFERENCE_VERIFICATION.md) · [Native verification](W4_DERIVED_FRUIT_NATIVE_VERIFICATION.md)

The kinetic laws, openings and drivers are authored assumptions. No empirical calibration or fit was performed. Modeled dry and fresh mass are outputs of the declared constituent inventory, with assay equivalence unvalidated. All 23 registered cohorts are exposed and zero are blind. A2-012 full-fruit closure, the original BIO and W4-75 holds, W4-77–80's existing limits, A2-014, Twiggy paired-internode and exact-publication-run claims retain their prior scope.

## Reproduce the report

Run these commands from a checkout containing the pinned Git commits. Git and standard-library Python are sufficient to render the existing evidence. The checked publication retains repository-relative links to its companion files.

```powershell
python -B -m unittest research.wave4.derived_fruit.report.test_report
python -B -m research.wave4.derived_fruit.report --check
$reportOutput = Join-Path ([System.IO.Path]::GetTempPath()) ('derived-fruit-' + [guid]::NewGuid().ToString('N') + '.html')
python -B -m research.wave4.derived_fruit.report --output $reportOutput
Get-FileHash -LiteralPath $reportOutput -Algorithm SHA256
```

`--check` compares the canonical publication to independently rendered UTF-8 bytes and verifies the input and output hashes read-only. `--output` stages and flushes complete bytes beside a new destination before an atomic no-replace publication. Its parent must be an existing physical directory on a filesystem that supports hardlinks. The input manifest pins the renderer, evidence and independent reviews. The frozen native manifest records executable and build-receipt hashes, toolchain and dependency versions, commands and exact tested source. Shared build files are verified at their recorded historical Git revision, and the scoped source and evidence files are also checked in the current checkout. [Report input manifest](../../examples/research/derived_fruit/report/manifest.json) · [Report output SHA-256 receipts](../../examples/research/derived_fruit/report/outputs.json) · [Native build manifest](../../examples/research/derived_fruit/native_evidence/manifest.json)

To re-execute the reference or native checks, use the commands and prerequisites from the corresponding verification records. The native evidence replay takes the original executable/build records and a fresh destination directory. [Reference commands](W4_DERIVED_FRUIT_REFERENCE_VERIFICATION.md#exact-reproduction) · [Native commands](W4_DERIVED_FRUIT_NATIVE_VERIFICATION.md#reproduction) · [Independent numerical review](W4_DERIVED_FRUIT_NATIVE_NUMERICAL_REVIEW.md) · [Independent engineering review](W4_DERIVED_FRUIT_NATIVE_ENGINEERING_REVIEW.md)
