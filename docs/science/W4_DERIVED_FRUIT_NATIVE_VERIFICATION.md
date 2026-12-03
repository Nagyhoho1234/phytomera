# W4-83 derived-fruit native verification

The registered `cropsim derived-fruit` command runs the opt-in `derived-fruit/1` material and numerical contract. The native audit uses the [frozen synthetic request set](../../examples/research/derived_fruit/fixtures/index.json), the [verified Python reference](W4_DERIVED_FRUIT_REFERENCE_VERIFICATION.md), and an independent reflected-hexose oracle for state and extent checks. The production reducer is independent of the oracle.

## Comparison rules

Each nominal result is checked against both the frozen reference and the independent analytic trajectory at every reported row. The comparison covers all state inventories, modeled dry and fresh mass, carbon, both rate sides, all cumulative transfers, realized reaction extents, gas exchanges and unmet demands. The audit derives interval transfers from the oracle's analytic integrals and separately sums accepted forcing durations. It compares all stocks with those independently predicted transfers across each adjacent output window and the entire run. The signed boundary checks use the individual gross channels. The enclosing oxidation test includes explicit finite gas reserves and accounts for fruit and gas mass and carbon.

Event comparisons preserve the physical ordering, marker sets and one-sided rates. Printed times use the [frozen comparison tolerance](W4_DERIVED_FRUIT_NUMERICAL_CONTRACT.md). Localized native certificates also have their own width and independently predicted time checks. The exact three-way contact at `125/2 min` has a single combined event with incoming construction of `6250 µmol/min` and null outgoing rates. The distinct hexose contact at `36028797018963968/36028797018963969 min` and the forcing knot at minute 1 retain separate rows. The incoming construction rate is exactly `2⁻⁵⁵ µmol/min`, its outgoing rate is zero, and its cumulative construction is positive.

The harness repeats every nominal input into a fresh output and compares the raw result bytes. Four cases use independently rerun sparse and irregular output grids. Shared rows and event certificates are preserved in those runs. One coupled case checks migration of its numeric units to hours, millimoles and milligrams with the independent oracle, and scales its native opening stocks, capacities and external fluxes by `2⁻¹⁰` and `2¹⁰` using the canonical CLI units.

## Tested builds

The three executables were built from clean `9fb08061e506f8506f208c44fc0509448b5a5e40`, which includes both opted-in research commands. Their installed dependency list, configure and build commands, regression log hashes, runtime metadata and relevant source file hashes are recorded in the machine manifest.

| Compiler and configuration | Registered regression | `cropsim.exe` SHA-256 |
| --- | ---: | --- |
| MSVC 19.51.36263.0 Release | 209/209 | `a13a74a2bd8e02ea8e4623c9e6f5f4b006db68ace2e296833eb29ada19e4a7a7` |
| clang-cl 23.1.7 Release | 209/209 | `095c2489b4889e8b559a0353fd842bf48b56eb8626c3154478e4367896cf8096` |
| MSVC 19.51.36263.0 Debug with AddressSanitizer | 22/22 targeted research checks | `4989d88d84746d91f150f428bc31c3bd1a7ff641ddc6e30a149be3d25890d2a0` |

## Executed parity and failure checks

Each build passed all 18 nominal requests in an 83-invocation suite. The audit checked 100 rows, 12 event certificates, and 99 conservation windows per build. Eleven requests reached the horizon and seven reached an expected terminal water contact. All nominal raw output SHA-256 values matched across the three builds and each build's separate replay. All eight grid variants and both uniform amount and rate scalings passed on each build.

| Check | Selected recorded absolute error |
| --- | ---: |
| Carbon budget in the small-hydrolysis case | `1.31×10⁻¹⁰ µmol C` |
| Free-water budget at the exact triple contact | `4.72×10⁻¹⁶ g` |
| Dry-mass budget at the exact triple contact | `7.11×10⁻¹⁵ g` |
| Fresh-mass budget in the small-hydrolysis case | `4.00×10⁻¹⁵ g` |
| Largest localized event bracket, negative water minimum | `5.61×10⁻⁴⁵ min` |

All three executables rejected 24 malformed requests and eight publication cases. The latter exercised a same-file input and output, equivalent spelling, hard-link alias, prior successful destination, directory destination, missing parent, Windows junction, and a junction followed by parent traversal. No prior artifact or input bytes changed. The valid late-failure fixture returned code 3 with status `numerical_failure`, saved checkpoint minute 1 and water `5×10⁻³²⁴ g`, and bracket `[1, 1.75] min`. Its prior successful result remained intact and a fresh destination stayed absent.

The [source and build manifest](../../examples/research/derived_fruit/native_evidence/manifest.json) pins the frozen reference and fixture sources, native harness, exact build and dependency records, and both output hashes. The [native trajectories](../../examples/research/derived_fruit/native_evidence/trajectories.json) carry each compiled result, including both rate sides and the sealed enclosure witness. The [verification evidence](../../examples/research/derived_fruit/native_evidence/verification.json) records per-channel actual and expected values, scale-aware comparison limits, interval conservation, event witnesses, failure results, and cross-build comparisons.

## Reproduction

`cli.derived_fruit` invokes the parity harness with the registered `cropsim` executable. It can also be run directly from a checkout containing all the pinned commits.

```powershell
python -I tests/capi/derived_fruit_cli.py $nativeExe (Get-Location).Path
```

To reproduce the machine evidence, supply each compiler's original build record and a fresh output directory with an existing parent. Use the Visual Studio x64 developer environment for the AddressSanitizer runtime. The harness verifies the frozen reference inputs, historical source blobs, observed CLI version and executable hashes, then checks the compiler results against one another.

```powershell
$env:ASAN_OPTIONS = 'halt_on_error=1:abort_on_error=0'
python -I tests/capi/derived_fruit_cli.py $nativeExe (Get-Location).Path `
  --harness-revision 95f78c02c24caf7a4cb85b9efc148c4f27f09817 `
  --build-record $msvcRecord --build-record $clangRecord --build-record $asanRecord `
  --output out/derived-fruit-native-reproduction
```

The validation applies to the bounded synthetic scenarios and declared constituent inventories. Biological validation, real-fruit dry composition, and the historical A2-012 reconstruction remain separate research scopes.
