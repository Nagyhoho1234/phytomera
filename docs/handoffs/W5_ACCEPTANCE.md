# Final independent acceptance

The acceptance branch starts from merged release source `97f1308` in `E:/cropsim_wt/sp-w5-acceptance`. The native source and crop data match clean `1fa4dd84ce46`. The application source includes final comparison revision `f412ea8`. The acceptance worktree uses the immutable MSVC Release CLI and DLL at `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin`. [Native compiler and sanitizer handoff](W3_NATIVE_GATE.md) [Comparison handoff](W3_COMPARISON.md)

## Full Python check

The first final run collected 350 tests and reported 349 passes with one skip. The generated ABI test locates the DLL in the acceptance worktree's install path. Setting the immutable DLL environment variable alone left that path empty. The next run exercised the ABI test and exposed a second setup requirement. Its CLI helper reads `CROPSIM_CLI`. With both CLI variables set and a byte-identical DLL at the expected isolated install path, its eight-case module passed. The source and copied DLL both have SHA-256 `9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a`.

Run from the acceptance worktree in PowerShell with profiles disabled. The virtual environment imports the merged package explicitly and reads the real external literature corpus directory. Logs and JUnit results are under `out/logs/sp-w5-acceptance`.

```powershell
. ./scripts/process_errors.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$env:CROPSIM_LITERATURE = 'E:/Paradicsom_fejlődés/literature'
$env:CROPSIM_NATIVE_EXE = 'E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim.exe'
$env:CROPSIM_NATIVE_DLL = 'E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim_native.dll'
$env:CROPSIM_CLI = $env:CROPSIM_NATIVE_EXE
$localInstall = Join-Path $env:CROPSIM_ROOT 'out/install/msvc/Release/bin'
New-Item -ItemType Directory -Force $localInstall | Out-Null
$localDll = Join-Path $localInstall 'cropsim_native.dll'
if (-not (Test-Path -LiteralPath $localDll)) { Copy-Item -LiteralPath $env:CROPSIM_NATIVE_DLL -Destination $localDll }
if ((Get-FileHash $env:CROPSIM_NATIVE_DLL).Hash -ne (Get-FileHash $localDll).Hash) { throw 'Unexpected DLL identity' }
$verificationPython = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
& $verificationPython -I -X utf8 -c "import os,pathlib,sys,pytest; sys.path.insert(0,'tools/py'); import cropsim_tools; assert pathlib.Path(cropsim_tools.__file__).resolve().is_relative_to(pathlib.Path('tools/py').resolve()); assert pathlib.Path(os.environ['CROPSIM_LITERATURE']).is_dir(); raise SystemExit(pytest.main(['tools/py/tests','-q','--junitxml=out/logs/sp-w5-acceptance/final-python-complete.xml']))"
```

The corrected full run passed **350/350 with zero skips** in 153.81 seconds. It includes the retained 1,572 frozen daily hashes, all six scenario workflows, and comparison verifier rejection cases. Logs distinguish the missing-install skip and missing-CLI-path failure from the corrected run. See `final-python.log`, `final-python-no-skips.log`, `final-python-generated-preflight.log`, `final-python-complete.log` and the corresponding JUnit XML.

## Final players and exports

The final Windows players are `E:/cropsim/out/players/single-plant-release-mono` and `E:/cropsim/out/players/single-plant-release-il2cpp`. Both used the clean MSVC DLL above and the NVIDIA RTX A2000. Completed artifacts and exact production command arguments are under `E:/cropsim/out/test-results/sp-w5-player`. The final independent checks use fresh native CLI invocations from the acceptance worktree.

- All 18 retained single-player runs matched. For each backend and each tomato, maize and potato F/B/S case, the verifier matched every TSV day, stage, state hash and numeric metric to a fresh CLI trajectory. It checked the native parameter evidence, exact seed 42, expected final day and stop condition, and all 18 DOCX tables. Both backends produced identical document bodies per case. The total is 3,144 daily hashes, with 1,572 per backend. The reproduction source, output and evidence are `verify-retained-players.py`, `final-retained-matrix.log` and `final-retained-matrix-evidence.json` in the acceptance log directory.
- Both comparison cases passed on both backends. The emergence pair uses warmer A through managed day 211 and cooler B through requested day 42, with emergence on days 6 and 10. Its aligned table has 216 rows, with A absent in four and B in 173. The chronological pair uses the baseline A through day 65 and lower PAR B through day 42, with 66 rows and 23 unavailable for B. Total readback is 728 daily hashes and 564 aligned rows across both backends. It checks all availability cells and B − A values, scoped native evidence, profile, exact seeds, and the 6-to-3 PAR comparison. [Reproduction and verifier](../SINGLE_PLANT_ACCEPTANCE.md#read-back-a-player-comparison)
- All four pair directory copies reopened through relative bundle paths on disk, with bundle SHA-256, full frames and hashes verified. The final owner EditMode XML separately reports passing `DraftDiffsCancellationAndPortablePairKeepNativeOwnership` and forcing round-trip cases under the application controller. The eight exported scans had live plant IDs and explicit effective seeds of 0 for A and 18446744073709551615 for B. PLY output matched byte-for-byte across the two backends. Per backend, the four scans had 39, 33, 3 and 3 plant returns.
- All 12 paired and individual DOCX report bodies matched the six canonically normalized Word XML bodies from the earlier rendered `652b9d5` proof. The final player reports retain that 34-page Word visual proof by exact body parity and receive fresh structural/metric readback. The reports carry separate fresh grams and dry-matter gDM units. Both native fresh-biomass aliases share the same summary label. The normalized equality results are in `final-docx-xml-parity.json`. [Earlier rendered proof](W3_WORKFLOW.md)
- The final Mono offscreen baseline video has 300 decoded frames at 1280 × 720, H.264 YUV420p, 30 fps and 10 seconds. Its 98,473 bytes hash to `f527ce08a8bfe070980865d41f4d6a09bc8bfdc69d8fb00ea2a1c8006518b182`, matching the player's NVENC capture manifest. FFmpeg decoded frames 0, 149 and 299 from the video file. The opening frame precedes emergence and the two later frames contain distinct visible plant geometry. See `final-video/independent-video-evidence.json` and the representative decoded frames.
- A fresh day-164 native warmer-plant readback checked the glTF 2.0 positions, indices and all 111 organ ranges over 8,216 triangles. LAS and compressed LAZ 1.4 point-format 6 carry the same 3,955 scientific point IDs, classes and days as the PLY, including 39 plant returns. The greatest absolute coordinate difference from ASCII PLY was under 0.00005 m, within half the stored 0.0001 m scale. See `native-export-readback.json`.

The four `*-player-*-evidence.json` verdicts and `*-verifier.log` files identify the two pair cases with their backend and alignment. The owner command records under the player artifact root contain package paths, full argument lists, exit codes, and completion-marker status. The release executable and DLL SHA-256 records are under `E:/cropsim/out/logs/sp-w5-player/release-sha256.json`.

## Quiet performance

Three full native CLI runs, three in-process ABI runs, two paired runs per backend and two Mono captures completed sequentially after the release jobs exited. [Workload definitions, measured ranges, and commands](../SINGLE_PLANT_PERFORMANCE.md)

The raw benchmark records, machine inventory, exact binary and input digests, state-store charges, and artifact sizes are under `out/logs/sp-w5-acceptance/performance`. `summary.json` groups the raw samples. `run-quiet-performance.ps1` in the acceptance log directory preserves the exact batch command. The sample reports observed workstation times, peak process working set and offscreen capture throughput. It leaves interactive frame rate and graphics-memory consumption outside its scope.
