# CropSim public dataset validation

[Open the local results report](report/index.html) · [Machine-readable results](report/results.json) · [Report manifest](report/report-manifest.json)

The comparisons apply to the specific measurement and model operator named in each endpoint. Each endpoint directory holds its result, underlying evidence and replay commands.

- [Leuven leaf area and mass](leaf/README.md)
- [Hoogstraten fruit diameter and mass](fruit/README.md)
- [4TU dwarf growth and yield](dwarf/README.md)
- [Axiany fruit quality](agc/README.md)

[Independent admission review](../../../docs/handoffs/W4_PUBLIC_DATASET_ADMISSION_REVIEW.md) · [Result schema](../../../research/wave4/public_validation/result.schema.json) · [Frozen admission commits](../../../research/wave4/public_validation/manifests/admission.json)

## Verify the retained sources and producer

Run these commands from the software repository root in PowerShell with Python 3.12. Replace the directories if the same bytes are retained elsewhere. The source check verifies the retained archive and document bytes and five exact ZIP members. The 7z member checks are in the dwarf and AGC adapters. The build check hashes the accepted standalone executable and DLL.

```powershell
$data = Join-Path (Get-Item 'E:/Paradicsom_fejl*').FullName 'literature/work'
$msvc = 'E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin'
$clang = 'E:/cropsim_wt/sp-w4-controlled-tests/out/build/clang/bin/Release'

py -m research.wave4.public_validation verify-inputs --literature-work $data
py -m research.wave4.public_validation verify-build --build-id msvc --build-root $msvc
py -m research.wave4.public_validation verify-build --build-id clang --build-root $clang
```

[Retained source hashes](../../../research/wave4/public_validation/manifests/inputs.json) · [Native build identity](../../../research/wave4/public_validation/manifests/builds.json) · [Independent native acceptance](../../../docs/handoffs/W4_CONTROLLED_VERIFIED_RUNTIME.md)

## Reproduce the legacy native witness

The fixture uses the accepted generic RX958 legacy inputs, a fixed seed, chamber settings and 160 days in each of F, B and S. The operators are verified over the actual C++ fruit frames. The fixture consumes no public measurements. The three serial runs took about 1.24 seconds combined and retained 45.3 MB on the run host. Use a fresh output directory to keep the archived runs intact.

```powershell
$witness = 'out/public-validation/legacy-witness-replay'
py -m research.wave4.public_validation.native_witness --build-root $msvc --out $witness
py -m research.wave4.public_validation verify-witness --witness-root $witness
```

The retained host run with complete bundles is under `E:/cropsim_wt/public-engineering/out/public-validation/legacy-witness-final`. Re-execution records its own run time and paths. Compare the verified operator summaries and byte receipts with the evidence used by each endpoint. [Exact recipe](../../../research/wave4/public_validation/manifests/legacy-witness.json) · [Original bounded receipt](../../../research/wave4/public_validation/evidence/legacy-native-witness.json)

## Rebuild the report

The published report verifies the contract bytes in the working tree and the frozen author commit, the distinct independent review commits and the result and supporting evidence hashes. The report manifest pins the endpoint evidence snapshot and the report tooling commit. Keep these snapshots and the original author and reviewer Git objects available. See the native build manifest for the producer revision.

```powershell
$report = Get-Content examples/research/public_validation/report/report-manifest.json -Raw | ConvertFrom-Json
py -m research.wave4.public_validation report `
    --checked-revision $report.checked_revision `
    --tool-revision $report.tool_revision `
    --link-dir examples/research/public_validation/report `
    --output out/public-validation/report-replay
py -m unittest research.wave4.public_validation.test_public_validation
```

Use a new private destination for each rebuild. The published files use links relative to the published report directory. Omit `--link-dir` to open a private report in its output directory. With no result file arguments the report locates each endpoint's committed result. Explicit result paths allow a partial report, which lists any missing endpoints.
