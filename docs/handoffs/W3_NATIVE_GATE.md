# Wave 3 native verification

This gate uses clean commit `1fa4dd84ce4697f59f7e3661103fc180556f38dc` in `E:/cropsim_wt/sp-w3-native-gate`. It includes reviewed observation seed support and the merged organ inspector. The native source, crop data and native and Python tests are identical to the focused observation preview at `5031b8da5463`. The engine-free .NET suite also covers the inspector's retained `L` confidence record.

## Reproduction

Use PowerShell with profiles disabled. The project developer shell applies process-scoped crash dialog suppression. Each preset uses an independent build and install directory. The shared vcpkg prefix supplies dependencies with manifest installation disabled.

```powershell
Set-Location E:/cropsim_wt/sp-w3-native-gate
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$logs = Join-Path $env:CROPSIM_ROOT 'out/logs/sp-w3-native-gate'
New-Item -ItemType Directory -Force $logs | Out-Null
$targets = @(
  @{Name='msvc'; Config='Release'; Compiler='cl'; Asan='OFF'},
  @{Name='clang'; Config='Release'; Compiler='clang-cl'; Asan='OFF'},
  @{Name='msvc-asan'; Config='Debug'; Compiler='cl'; Asan='ON'}
)
foreach ($target in $targets) {
  $build = "./out/build/$($target.Name)"
  $install = "./out/install/$($target.Name)/$($target.Config)"
  $prefix = "$($target.Name)-$($target.Config.ToLowerInvariant())"
  cmake -S . -B $build -G 'Ninja Multi-Config' "-DCMAKE_C_COMPILER=$($target.Compiler)" "-DCMAKE_CXX_COMPILER=$($target.Compiler)" '-DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake' '-DVCPKG_TARGET_TRIPLET=x64-windows-static' '-DVCPKG_HOST_TRIPLET=x64-windows' '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed' '-DVCPKG_MANIFEST_INSTALL=OFF' "-DCROPSIM_ASAN=$($target.Asan)"
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  cmake --build $build --config $target.Config --parallel 10
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  ctest --test-dir $build -C $target.Config --parallel 8 --output-on-failure --no-tests=error --output-junit (Join-Path $logs "$prefix-ctest.xml")
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  cmake --install $build --config $target.Config --prefix $install
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  & "$install/bin/cropsim.exe" version --json
  Get-FileHash "$install/bin/cropsim_native.dll" -Algorithm SHA256
}
```

```powershell
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_NATIVE_EXE = Join-Path $env:CROPSIM_ROOT 'out/install/msvc/Release/bin/cropsim.exe'
& $script:PythonExe -I -X utf8 -c "import pathlib, sys, pytest; sys.path.insert(0, 'tools/py'); import cropsim_tools; package = pathlib.Path(cropsim_tools.__file__).resolve(); assert package.is_relative_to((pathlib.Path.cwd() / 'tools/py').resolve()); print(package, flush=True); raise SystemExit(pytest.main(['tools/py/tests', '-q', '--junitxml=out/logs/sp-w3-native-gate/python.xml']))"
dotnet run --project ./tools/dotnet/CropSim.Core.Tests/CropSim.Core.Tests.csproj -c Release --no-launch-profile
```

Python uses this worktree's package and isolated MSVC Release CLI and DLL. The literature path resolves to the project's external corpus directory. The comparison owner received the immutable MSVC Release install at `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin`.

## Verification results

- MSVC Release passed 120 of 120 CTest cases in 3.85 seconds. clang Release passed 120 of 120 in 2.91 seconds. Each includes the three new observation seed C++ and C ABI checks, event replay, preserved legacy behavior and glTF sidecar URI handling.
- MSVC ASan Debug passed all 118 registered CTest cases in 227.90 seconds, with no AddressSanitizer reports. The existing ASan test registration omits `capi.smoke_ctypes` and `cli.unicode_paths`. Both cases passed in both Release builds.
- Full Python passed 318 of 318 cases in 151.04 seconds. There were zero skips, errors or failures. The tests include all nine observation seed cases, generated ABI and installed DLL checks, all 27 retained crop, parameter-set and variant combinations, all 1,572 frozen day hashes, and the parameter-table and corpus checks with the real literature directory.
- Engine-free .NET passed 30 of 30, including five inspector checks, exact `L` confidence and provenance, and v2 scenario editing. The editor's visible `Located [L]` check is in the separately owned Unity suite.

## Artifact identity and logs

All three installed CLIs reported clean `1fa4dd84ce46` and ABI `0.1`. The installed DLL hashes matched the captured hashes after testing.

| Configuration | Compiler | ASan | `cropsim_native.dll` SHA-256 |
| --- | --- | --- | --- |
| MSVC Release | MSVC 19.51.36263.0 | Off | `9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a` |
| clang Release | clang-cl 23.1.7 | Off | `af151f266642a112c8a4ecfe0dbf96cfef2c07ede3e67161deb69ce8bdfaf3bc` |
| MSVC ASan Debug | MSVC 19.51.36263.0 | On | `8872efc8bf8ac052ff477cb94277aac22af1af039eeb5926fb8f28331048e0d5` |

Logs are in `E:/cropsim_wt/sp-w3-native-gate/out/logs/sp-w3-native-gate`. Preset prefixes `msvc-release`, `clang-release` and `msvc-asan-debug` identify configure, build, install, test, CTest JUnit, version and SHA-256 files. `python-test.log` and `python.xml` record the full Python run. `dotnet-test.log` lists the 30 managed checks.

The main MSVC DLL remained `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45` throughout this gate. All builds and installs used the isolated worktree. The native gate is complete and the build slot is released. Unity, player and export verification are tracked separately.
