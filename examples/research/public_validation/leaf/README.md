# Leuven 2021 leaf area transfer screen

**Inconclusive under the preregistered replication rule.** In the most permissive stressed case, nine of 51 samples exceed the native area bound. The exceedances occur in three plant groups, all at 46 days after planting (DAP). Excluding DAP 71 retains nine exceedances among 39 samples in ten plant groups. The rule requires exceedances at two DAPs with and without DAP 71. The equal-plant-group mean positive excess is 0.000666970 m² across all 13 plant groups and 0.000867061 m² after excluding DAP 71. The largest excess is 0.00823107 m² for Extra1 leaf b at DAP 46. The unadjusted whole-leaf one-surface case exceeds the bound for 50 of 51 samples at four DAPs. [Frozen admission](../../../../docs/science/public_validation/LEAF_ADMISSION.md) · [Results](result.json)

The frozen design checks whether the existing Twiggy relation can reach the measured area if structural mass is bounded by the sample's total dry mass or by the all-blade equivalent. It allows one- and two-surface area conventions. The 10% adverse perturbations and print-resolution allowances are design sensitivity scenarios. The cohort has one greenhouse, and cultivar, specimen dissection and area method are unresolved. If measured area included blades beyond the weighed sample or an incompatible geometric definition, this bound cannot assess those rows on that basis. This comparison supplies no estimate of true structural mass and no predictive pass. No parameters were fitted. [Admission and limits](../../../../docs/science/public_validation/LEAF_ADMISSION.md)

## Data and native evidence

Šalagovič et al.'s Mendeley Data v1 archive is distributed under CC BY 4.0. The normalized extraction retains Excel rows 2–52, eight source columns and as-stored numeric precision. Each entry uses the DAP, plant and leaf key. The 51 leaves comprise 13 plant-by-date groups and four dates. The companion leaf dry-weight workbook provides lineage only. Its 39 exact keys and 12 DAP 71 suffix candidates with equal masses provide no additional independent evaluation rows. [Dataset](https://doi.org/10.17632/9hyv69sm82.1) · [Input byte manifest](../../../../research/wave4/public_validation/manifests/inputs.json) · [Normalized observations and lineage](observations.json)

The unchanged inventory was run on the checked one-day witness under the MSVC and clang Release builds at `93eee1d7aa49cd5258d836703181a02275f51895`. Each executable emitted ten positive foliage records across five masses and eight zero-area nonfoliar records. Both builds match all DAT 0 and DAT 1 biological hashes and organ readbacks. The median of MSVC's observed positive-foliage area-to-mass ratios is 2.172114 × 10⁻⁵ m²/mg. The adapter verifies its invariant at each positive mass under both builds and applies the linear relation externally. Each native run took under 0.04 s on the execution host. The short witness has no zero-stock foliage records. [Scenario](native_sla_witness.json) · [Readback and bundle hashes](native_readback.json) · [Pinned native builds](../../../../research/wave4/public_validation/manifests/builds.json)

- `residuals.csv` contains 612 original-unit comparisons for 51 samples across 12 area, tissue and stress cases. Signed excess equals the comparison area minus the native upper area. The common result uses the opposite residual sign. [Per-observation results](residuals.csv)
- `sensitivity.json` contains per-plant and per-DAP counts, exceedance fractions, mean positive excess and maxima for each comparison, with the full and DAP 71-excluded populations. [Sensitivity summaries](sensitivity.json)

## Reproduce

From the repository root in PowerShell, use the retained source directory and the two verified standalone native installations. The synthetic witness command uses two serial DAT 1 runs and writes a new private output directory. Both binaries and their DLLs are checked against the shared build manifest. The scorer checks the frozen contract, native bundles, native logs and source archive before comparing.

```powershell
$leafWork = 'E:/Paradicsom_fejlődés/literature/work'
$leafBuilds = 'E:/cropsim_wt/sp-w4-controlled-tests/out'
$leafMsvc = Join-Path $leafBuilds 'install/msvc/Release/bin'
$leafClang = Join-Path $leafBuilds 'build/clang/bin/Release'
$leafNative = Join-Path 'out' ('public-leaf-' + [guid]::NewGuid().ToString('N'))
python -m research.wave4.public_validation.leaf.witness --out $leafNative --msvc-root $leafMsvc --clang-root $leafClang
if ($LASTEXITCODE -ne 0) { throw 'Leaf witness failed' }

$leafResults = Join-Path $leafNative 'results'
python -m research.wave4.public_validation.leaf.evaluate --literature-root $leafWork --native-out $leafNative --msvc-root $leafMsvc --clang-root $leafClang --out $leafResults
if ($LASTEXITCODE -ne 0) { throw 'Leaf scoring failed' }

$env:CROPSIM_LEAF_LITERATURE_WORK = $leafWork
$env:CROPSIM_LEAF_BUILDS = $leafBuilds
$env:CROPSIM_LEAF_NATIVE_OUT = $leafNative
python -m unittest research.wave4.public_validation.test_xlsx research.wave4.public_validation.leaf.test_leaf
```

The replay writes five result files under the private run directory. The copies of the observations, native readback, residuals and sensitivity summaries can be compared byte for byte with this example. The replay result envelope records artifact paths relative to the repository, so those paths reflect the replay directory. The raw accepted bundles and logs from the initial execution remain in the leaf worktree at `out/public-validation-leaf-native/`. Their content identities appear in the readback receipt. For extraction alone, run the source module with an explicit destination.

```powershell
python -m research.wave4.public_validation.leaf.source --literature-root $leafWork --out out/leaf-observations.json
```
