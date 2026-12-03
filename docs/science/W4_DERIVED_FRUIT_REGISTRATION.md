# Derived fruit and prescribed architecture registration

## CLI discovery

| CTest | Registration commit | Harness arguments after the Python script | Label and timeout |
| --- | --- | --- | --- |
| `cli.prescribed_architecture` | `42ac2c16abc00243307c0a9dcb61bece2e19aad6` | Resolved `cropsim` executable and `examples/research/development_topology` | `unit`, CTest default timeout |
| `cli.derived_fruit` | `126633aa06349f69f7c941245cffdea6ed0ccbda` | Resolved `cropsim` executable and repository root | `unit`, 120 s |

Both tests use the existing `CROPSIM_PYTHON` executable check and Python isolated mode (`-I`). A temporary CMake project with language initialization disabled and an imported executable resolved both commands in `ctest --show-only=json-v1`. The probe checked argument order, quoting for paths with spaces, test properties and omission when the Python environment value was unset or pointed to a missing executable. Each registration accompanies its reviewed native source and harness.

## Certified arithmetic dependency

The derived-fruit implementation uses the vcpkg `boost-multiprecision` port under the repository's existing builtin registry baseline `d7174ea7ca8398c3aa270ce7d8e48470913fd71b`. At that revision the port declares Boost 1.92.0 and BSL-1.0, with upstream source `boostorg/multiprecision` at tag `boost-1.92.0`. The port checks source SHA-512 `f4358086999fb80e77196c85108f2f5948800bbbf2bdde1329ddc5237bb498eabf996e6be735b9e59335379236b6e7e71e9ee213f31dcb1117277e22f8fa5749`.

CMake resolves the port's generated `boost_multiprecision` package and consumes `Boost::multiprecision` as a private build dependency of the core and its unit-test target. The arithmetic tests include the private certified-arithmetic header directly. The repository's Windows presets declare target triplet `x64-windows-static` and host triplet `x64-windows`. The reviewed native build must record its actual triplets, resolved package versions and private manifest installation path. This registration record covers CMake discovery and the pinned dependency declaration. Executable parity and native builds have separate receipts.
