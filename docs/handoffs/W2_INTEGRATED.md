# Wave 2 integrated verification

The integrated gate uses clean main commit `585c4c16c83bab77827616b877fefa7ad8279253`. It includes the v2 management runtime and v3 replay hardening, editor integration, tomato geometry, independent cases, and glTF sidecar URI correction. Checks ran against `E:\cropsim`. The verification record is maintained separately on `sp/w2-integrated`.

All commands use PowerShell with profiles disabled and process-scoped crash dialog suppression. The test runner receives the project's real literature directory and the ordinary installed MSVC Release CLI. The venv's existing package resolves to the main checkout.

```powershell
Set-Location E:/cropsim
. ./scripts/env.ps1
$env:CROPSIM_ROOT = 'E:\cropsim'
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:PYTEST_ADDOPTS = '--junitxml=E:/cropsim/out/logs/sp-w2-integrated/msvc-release-python.xml'
powershell -NoProfile -File ./scripts/build.ps1 -Preset msvc -Config Release
./out/install/msvc/Release/bin/cropsim.exe version --json
powershell -NoProfile -File ./scripts/test.ps1 -Preset msvc -Config Release -Jobs 8 -Python -DotNet
powershell -NoProfile -File ./scripts/build.ps1 -Preset clang -Config Release
./out/install/clang/Release/bin/cropsim.exe version --json
powershell -NoProfile -File ./scripts/test.ps1 -Preset clang -Config Release -Jobs 8
powershell -NoProfile -File ./scripts/build.ps1 -Preset msvc-asan -Config Debug
./out/install/msvc-asan/Debug/bin/cropsim.exe version --json
powershell -NoProfile -File ./scripts/test.ps1 -Preset msvc-asan -Config Debug -Jobs 8
```

Unity uses the installed main MSVC Release build and the main crop data. Run the existing EditMode suite in the hidden batch editor with the graphics device enabled. The native DLL is read-only throughout the editor run.

```powershell
Set-Location E:/cropsim
. ./scripts/process_errors.ps1
$logs = 'E:\cropsim\out\logs\sp-w2-integrated'
$env:CROPSIM_NATIVE_DIR = 'E:\cropsim\out\install\msvc\Release\bin'
$env:CROPSIM_DATA_DIR = 'E:\cropsim\data'
$unityArgs = @('-batchmode', '-projectPath', 'E:\cropsim\unity\CropSim',
  '-runTests', '-testPlatform', 'EditMode',
  '-testResults', (Join-Path $logs 'unity-editmode.xml'),
  '-logFile', (Join-Path $logs 'unity-editmode.log'))
$editor = Start-Process 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe' -ArgumentList $unityArgs -WindowStyle Hidden -Wait -PassThru
$editor.ExitCode
```

## Installed artifacts

Each installed CLI reported the clean source revision `585c4c16c83b` and ABI `0.1`. The PowerShell `Get-FileHash -Algorithm SHA256` results for the installed `cropsim_native.dll` files were:

| Preset and configuration | Compiler | ASan | DLL SHA-256 |
| --- | --- | --- | --- |
| MSVC Release | MSVC 19.51.36263.0 | Off | `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45` |
| clang Release | clang-cl 23.1.7 | Off | `4edf30ee64a751bb7263cfedc913d7a77ce7e0e92f7ed783e76b884a10739ba1` |
| MSVC ASan Debug | MSVC 19.51.36263.0 | On | `0352a354f279f8165fc81bb4c62966d3a237cc70323fcc2d733c138cb09d61ad` |

## Verification results

- MSVC Release CTest passed 117 of 117 cases. clang Release CTest also passed 117 of 117. Both include the glTF sidecar URI regression, independent event atomicity and geometry cases, archived legacy runs and C ABI checks.
- Full Python passed 309 of 309 cases in 135.58 seconds, with zero skipped, failed or errored. The JUnit result includes all 27 retained named crop, parameter-set and variant combinations, with all 1,572 frozen day hashes matching across the nine frozen tomato, potato and maize trajectories. It includes all 32 independent management acceptance cases, including 12 deliberate v3 corruption checks, and all 12 management event cases. The native evidence and parameter-table suites ran with the real literature directory.
- Engine-free .NET passed 25 of 25, including v2 schedule editing and round-trip semantics.

- MSVC ASan Debug CTest passed 115 of 115 cases in 349.74 seconds, with no AddressSanitizer reports. The existing ASan test registration omits `capi.smoke_ctypes` and `cli.unicode_paths`. Both cases passed in the two Release builds.
- Unity 6000.3.28f1 EditMode passed 21 of 21 in a hidden batch editor, with no skipped cases or inconclusive results and with exit code 0. The v2 editor test saved and reopened the scenario, checked native plan ordering and applied targets, resumed the v3 checkpoint, and compared state hashes on all 46 days from 0 through 45. Failed and cancelled replacement playback checks passed. The log shows Direct3D 12 on the NVIDIA RTX A2000. The installed MSVC Release DLL SHA-256 matched before and after the editor run, and the editor exited.

## Provenance and logs

The three native builds were installed before main advanced beyond `585c4c1`. Main advanced to `d7bff5fba53dc637d572734c28f32f84428db3fc` during the test window for the requested living roadmap, execution ledger and URI review documentation. The intervening paths were `docs/SINGLE_PLANT_EXECUTION_LEDGER.md`, `docs/handoffs/ROADMAP.md`, `docs/handoffs/W2_REVIEW.md`, `docs/roadmap-status.json`, `docs/roadmap.html` and the separate `scripts/update_roadmap.py`. They did not alter tested sources, data, build or test helpers, or Unity assets. Unity used the DLL built at `585c4c1` with those same Unity sources. Its generated change to `CropSim.slnx` project order was restored to the tracked contents after the editor exited. Main was clean after verification.

Logs are under `E:/cropsim/out/logs/sp-w2-integrated`. The `msvc-release`, `clang-release` and `msvc-asan-debug` prefixes each have `-build.log`, `-test.log`, `-ctest.xml`, `-version.json` and `-dll-sha256.txt` evidence. The MSVC log includes the .NET result. `msvc-release-python.xml` records the full Python suite, and `python-package.log` records its package path. `unity-editmode.log`, `unity-editmode.xml` and `unity-provenance.txt` record the editor result and the DLL before-and-after identities.

The integrated Wave 2 gate passed. Player builds and the off-screen export matrix remain later milestones.
