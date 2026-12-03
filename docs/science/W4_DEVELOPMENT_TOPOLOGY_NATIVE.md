# W4-87 prescribed architecture native entry

`cropsim prescribed-architecture <scenario.json> [--out <result.json>]` evaluates the inclusive horizon in the [v1 scenario contract](W4_DEVELOPMENT_TOPOLOGY_CONTRACT.md). Use the original scenario to replay a result. The command accepts only the v1 scenario schema. Results describe conditional organ counts and event histories.

The file reader caps input at 16 MiB. A lexical pass bounds container depth and unsigned integer tokens before JSON construction. The strict lexer verifies Unicode and the parser rejects duplicate decoded keys. The reducer validates the full graph, opening history, and run schedule before the CLI serializes output.

With `--out`, the CLI checks the destination's file type and compares its identity with the opened input's identity. It reuses the repository's same-directory atomic writer after complete serialization. The file mode emits no stdout. Without `--out`, the CLI writes the same complete UTF-8 result to stdout. Usage failures return 1, input validation failures return 2, and input/output failures return 3. Diagnostics go to stderr.

```powershell
& $privateCropsim prescribed-architecture $scenario --out $result
& $privateCropsim prescribed-architecture $scenario --out $replayed
Get-FileHash -Algorithm SHA256 $result, $replayed
```

Core and CLI source globs discover the new code, and the CLI registers its own subcommand. The shared integration request is the Python subprocess registration `cli.prescribed_architecture` in `tests/CMakeLists.txt`, with the private CLI target and repository fixture root passed to the parity harness. Use the [private toolchain and legacy regression commands](W4_DEVELOPMENT_TOPOLOGY_NATIVE_AUDIT.md#reproduction-and-compatibility-checks-for-w4-87) for integration verification.

## Private verification

The tested revision was `05bb46b426b4de867fdb6c65800c19f72aa2685f`. It includes the independent parity harness `0b437c8`, Catch2 tests `7e6cd26`, and Agent A's CTest registration `42ac2c1`. Build metadata reported the matching clean source revision.

| Configuration | CTest | Elapsed | CLI SHA-256 |
| --- | ---: | ---: | --- |
| MSVC 19.51.36263.0 Release | 193/193 | 27.64 s | `01f448f6577aa8436347e8d1e53d50b71dea2812d96538a36cd2c1eb969fb627` |
| clang-cl 23.1.7 Release | 193/193 | 27.03 s | `ac3606b48e13edf796ef3eec0637a5c012f25dc4b11aabe0528b5bb97c10fa00` |
| MSVC 19.51.36263.0 AddressSanitizer Debug, focused | 38/38 | 234.13 s | `9b3b5f61095ff5bbfd4171098245eda77d35f2d1e97de43eb06f2afa8b0f16e5` |

Both Release builds exercised the legacy native, CLI, and C ABI tests and matched the reference on seven accepted and 50 rejected scenarios. The independent MSVC receipt also reproduced all seven complete reference result files byte for byte. `dumpbin /exports` matched all 93 DLL export name and ordinal pairs, including 45 `cs_` entries, against the accepted Research producer `93eee1d` from release `061f513`. [Independent native fixture receipt](../../examples/research/development_topology/results/native/manifest.json) · [Engineering review](W4_DEVELOPMENT_TOPOLOGY_ENGINEERING_REVIEW.md)

The earlier candidate `4da9e6a` timed out on a prespecified invalid-input subprocess in AddressSanitizer Debug. The callback DOM parser scanned preceding sibling objects on each object close. The tested revision checks duplicate keys in a streaming SAX pass, then builds the DOM without a callback. The earlier timeout logs and binaries are retained separately under `out/logs/prescribed-msvc-asan/ctest-final.txt` and `out/evidence/4da9e6a/`.

The working directory was `E:/cropsim_wt/prescribed-native-io`. Run these commands in PowerShell with profiles disabled. The two Release presets enable warnings as errors. AddressSanitizer used the existing Debug preset, completed without sanitizer findings and ran tests serially. The legacy Debug build warnings remain in the logs. Run one configuration at a time and stop on nonzero exit codes.

```powershell
. .\scripts\devshell.ps1
foreach ($preset in @('ci-msvc', 'ci-clang', 'msvc-asan')) {
  $build = "out/build/prescribed-$preset"
  $config = 'Release'
  $targets = @()
  $selection = @()
  $testJobs = 4
  if ($preset -eq 'msvc-asan') {
    $config = 'Debug'
    $testJobs = 1
    $targets = @('--target', 'cropsim', 'cropsim_tests')
    $selection = @('-R', '^unit\.(W4 plant|W4 light geometry|W4 profile|Prescribed architecture)|^cli\.(w4_plant|w4_light_geometry|w4_profile|prescribed_architecture)$')
  }
  cmake --preset $preset -B $build -DVCPKG_MANIFEST_INSTALL=OFF -DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed
  if ($LASTEXITCODE -ne 0) { throw "Configure failed for $preset" }
  cmake --build $build --config $config --parallel 4 @targets
  if ($LASTEXITCODE -ne 0) { throw "Build failed for $preset" }
  ctest --test-dir $build -C $config --parallel $testJobs --output-on-failure --no-tests=error @selection
  if ($LASTEXITCODE -ne 0) { throw "CTest failed for $preset" }
}
```

The release reports use `ctest-retest` and the serialized sanitizer report uses `ctest-serialized`. Private logs and JUnit results are under `out/logs/prescribed-ci-msvc/`, `out/logs/prescribed-ci-clang/`, and `out/logs/prescribed-msvc-asan/`.
