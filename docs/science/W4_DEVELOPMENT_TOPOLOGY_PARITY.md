# W4-87 native topology and lifecycle parity

The native `prescribed-architecture` command replays the declared graph and events. The parity harness tests the executable from its public command entry in a private build. The fixture data are authored schedules, including the 85-position example. These checks cover conditional inventory replay under the versioned contract. [Contract](W4_DEVELOPMENT_TOPOLOGY_CONTRACT.md) · [Hand fixtures](W4_DEVELOPMENT_TOPOLOGY_FIXTURES.md)

From the repository root, run the focused parity suite with an executable built from the prescribed architecture sources.

```powershell
python -I tests/capi/prescribed_architecture_cli.py `
    path/to/cropsim.exe examples/research/development_topology
```

The seven accepted inputs must match the complete parsed Python reference result and the hand oracle. The checker verifies each ordered event, exact opening and closing ID census, and each daily inventory reconstructed from ledger checkpoints. Repeating the same invocation must reproduce the result bytes. Reversing input JSON member and array order must preserve the parsed result, as must using stdout in place of `--out`. File output checks run through paths containing spaces and Unicode characters.

The 50 rejected inputs include malformed JSON, unknown version, invalid opening assertions, impossible graph and lifecycle schedules, and resource limits. Each must return validation exit `2` with a contextual diagnostic and an empty stdout stream. The harness tests an existing last-good result, an absent destination and stdout mode for every rejection. It also checks that no temporary output remains. The two late invalid transitions exercise failure after a usable event prefix.

The receipt retains the exact result bytes, native binary hash, tested commit, compiler and source hashes. Its workload is the frozen fixture suite. Maximum-size valid workloads and independent publication probes are covered separately. [Native receipt](../../examples/research/development_topology/results/native/manifest.json) · [Frozen reference outputs](../../examples/research/development_topology/results/reference/manifest.json) · [Parity harness](../../tests/capi/prescribed_architecture_cli.py)

## Tested build

The private Release build used MSVC `19.51.36263.0` on x64 at `05bb46b426b4de867fdb6c65800c19f72aa2685f`. All seven emitted results were byte-identical to their frozen Python references. All 50 invalid cases returned validation exit `2` and preserved the last-good bytes. The executable SHA-256 is `01f448f6577aa8436347e8d1e53d50b71dea2812d96538a36cd2c1eb969fb627`. The standard CLI dispatcher ran the new command and the private CTest suite passed 193 tests in 27.64 seconds, including `cli.prescribed_architecture`. The private source includes the proposed CTest registration for integration.

The earlier private receipt at `bb1ea5a` remains in Git. Its parser timed out under Debug AddressSanitizer on a large rejected input. The refreshed candidate checks duplicate JSON members in a streaming validation pass before building the document. The seven result files and all fifty rejection diagnostics reproduced byte for byte.

From that revision, use the existing vcpkg dependencies and private build directory. Set `CROPSIM_PYTHON` to the project Python executable before configuring if you also want the Python-driven CTest entries.

```powershell
. .\scripts\devshell.ps1
cmake --preset ci-msvc -B out/build/prescribed-ci-msvc `
    -DVCPKG_MANIFEST_INSTALL=OFF -DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed
cmake --build out/build/prescribed-ci-msvc --config Release --parallel 4
ctest --test-dir out/build/prescribed-ci-msvc -C Release --output-on-failure
```

A receipt can be generated with the same parity command plus `--receipt-dir` targeting a new directory, `--implementation-revision` with the exact source SHA, and `--compiler`, `--build-scope`, `--build-command` and one `--source` argument for each source file to pin. Use the committed manifest for the source path list. File bytes and recorded artifact hashes can be independently compared with the committed results. The receipt concerns the build under test.
