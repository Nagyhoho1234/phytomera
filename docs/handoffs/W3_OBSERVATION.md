# Wave 3 TLS observation seed handoff

The implementation branch is `sp/w3-observation`, based on `962c0e426b942059ec7e689954f25755254c6dc0`. The feature commit is `e3886e928f081005e077057fd443737e5c0f9fd8`. The verified build uses clean `5031b8da546332e0cc7c05d004bdfee5c9502df4`, which fixes the ownership of a C ABI test job handle. The Wave 2 runtime at `585c4c16c83b` remains available for comparison.

The production changes are in `core/src/sim/geometry.cpp`, `capi/src/cs_sim.cpp` and `cli/src/cmd_simulation.cpp`. Tests are in `tests/cpp/sim/test_observation_seed.cpp`, `tests/capi/observation_seed_abi.cpp` and `tools/py/tests/test_observation_seed.py`. The scanner option and published metadata are documented separately. [TLS observation seeds](../OBSERVATION_SEEDS.md)

The shared scanner validates and applies `observation_seed` only to existing dropout and range noise draws. Omission uses the caller seed. CLI summaries and C ABI scan statistics acknowledge successful explicit results via `effective_observation_seed`. The C ABI preserves any previous explicit point set and its metadata when a scan fails or returns cancelled. Validation stays in the scanner job for syntactically valid C ABI input. The public ABI is `0.1`; there are no model, state, crop data or generated binding changes.

## Verified candidate

The immutable preview is `E:/cropsim_wt/sp-w3-observation/out/install/preview-5031b8d/bin`. Its CLI reports MSVC 19.51.36263.0 Release, ABI 0.1 and clean `5031b8da5463`. The DLL SHA-256 is `dcaf29290d140e029b46c910a401e8cca80965250e7ddd9c85bc252b8d985480`. The comparison owner received this path and metadata contract.

- Eight focused CTest cases passed, including analytic ray and point checks, zero and full 64-bit seed edges, independent noise and dropout assertions, invalid option values, scanner leases, published result acknowledgments and cancellation.
- Eighteen focused Python cases passed with zero skips. They include eight CLI rejection cases, the real CLI and C ABI tomato scan at day 60, and nine frozen F/B/S trajectories. The latter matched 1,572 daily hashes. The scan comparison produced byte-identical CLI and C ABI cloud exports, checked every point's day and organ class against the retained graph, and compared the full saved bundle bytes and day hash before and after the C ABI scan.
- For an additional compatibility check, the installed Wave 2 `585c4c16c83b` CLI and preview CLI independently scanned the same tomato scenario with noise and dropout and no explicit override. Both emitted the same summary and 401 CSV returns. The matching CSV SHA-256 is `ea61de1816f5337d2c5a4ed46b42a0dcec67f1bc35b4dcfa5e36019083dbbb82`. Main's installed DLL SHA-256 remained `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`.
- Ruff and `git diff --check` passed. The initial `e3886e9` build found a test-only assignment into a `unique_ptr` with a const deleter type. The follow-up gives each job its own RAII handle. The rebuilt candidate passed the checks above.

## Reproduction

Use the isolated worktree with PowerShell profiles disabled. The project shell scripts apply process-scoped crash dialog suppression. Configure takes the existing main vcpkg prefix as read-only and disables manifest installs. Output stays under the isolated worktree.

```powershell
Set-Location E:/cropsim_wt/sp-w3-observation
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
cmake -S . -B ./out/build/msvc -G 'Ninja Multi-Config' '-DCMAKE_C_COMPILER=cl' '-DCMAKE_CXX_COMPILER=cl' '-DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake' '-DVCPKG_TARGET_TRIPLET=x64-windows-static' '-DVCPKG_HOST_TRIPLET=x64-windows' '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed' '-DVCPKG_MANIFEST_INSTALL=OFF'
cmake --build ./out/build/msvc --config Release --parallel 10
ctest --test-dir ./out/build/msvc -C Release --parallel 8 --output-on-failure --no-tests=error -R 'observation seed|TLS|Scanner ABI|asynchronous jobs' --output-junit ./out/logs/sp-w3-observation/focused-native.xml
cmake --install ./out/build/msvc --config Release --prefix ./out/install/preview-5031b8d
./out/install/preview-5031b8d/bin/cropsim.exe version --json
Get-FileHash ./out/install/preview-5031b8d/bin/cropsim_native.dll -Algorithm SHA256
```

```powershell
. ./scripts/env.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$env:CROPSIM_NATIVE_EXE = Join-Path $env:CROPSIM_ROOT 'out/install/preview-5031b8d/bin/cropsim.exe'
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
& $script:PythonExe -I -X utf8 -c "import pathlib, sys, pytest; sys.path.insert(0, 'tools/py'); import cropsim_tools; assert pathlib.Path(cropsim_tools.__file__).resolve().is_relative_to((pathlib.Path.cwd() / 'tools/py').resolve()); tests = ['tools/py/tests/test_observation_seed.py', 'tools/py/tests/test_single_plant_baseline.py']; selection = 'test_observation_seed or (test_retained_named_set_and_variant and (rx958_managed_reference or bintje or modern_hybrid))'; raise SystemExit(pytest.main(tests + ['-v', '-k', selection, '--junitxml=out/logs/sp-w3-observation/focused-python.xml']))"
& $script:PythonExe -I -X utf8 -m ruff check tools/py/tests/test_observation_seed.py
```

Verification logs are in `E:/cropsim_wt/sp-w3-observation/out/logs/sp-w3-observation`. Use `final-configure.log`, `final-build.log`, `focused-native.log`, `focused-python.log`, their JUnit XML results, `ruff.log`, `version.json` and `dll-sha256.txt`. The `legacy-reference` directory holds both scan inputs, both CSV files and their comparison. To repeat that comparison, invoke each CLI with `scan run.json --day 60 --scanner scanner.json --format csv --out <output>`, using the inputs from that directory.

Native compile capacity is released. Independent review, the managed comparison integration and the final compiler and sanitizer matrix remain Wave 3 gates.
