# Single plant release performance

The Windows release was measured in sequential runs on 2026-12-03. The workstation had an Intel Xeon w7-3455 with 24 physical cores and 48 logical CPUs, 136,626,503,680 bytes of physical memory, and an NVIDIA RTX A2000 12GB with driver 596.71. Windows 11 Pro for Workstations reported build 26300 and used the Ultimate Performance power plan. At the start of measurement, no listed build, test, player, or encoder processes were running and the GPU reported 0% utilization. The native CLI and DLL used MSVC 19.51.36263.0 Release at clean `1fa4dd84ce46`. Both Windows x64 players used Unity 6000.3.28f1 from merged source `97f1308` with that DLL.

## Run time, memory, and artifact size

The native cases use [Warmer RX958](../examples/single-plant/warmer.json), the reduced-DM S profile, a biological seed of `18446744073709551615`, and the day-211 management endpoint. The paired workflow runs that case and [Cooler RX958](../examples/single-plant/cooler.json) through its caller-requested day 42. The pair aligns by emergence and exports native bundles, paired and individual reports, metrics, and two scans with explicit observation seeds 0 and `18446744073709551615`.

| Workload | Runs | Elapsed range | Peak process working set | Logical stored plant state | Output bytes |
|---|---:|---:|---:|---:|---:|
| Native CLI full warmer run, hashed bundle to disk | 3 | 0.857–0.884 s | 142.4 MiB | 4,994,642 B | 22,951,918 |
| Mono paired player, including two scans and exports | 2 | 7.704–7.710 s | 563.7–564.7 MiB | 5,091,813 B | 24,650,894 |
| IL2CPP paired player, including two scans and exports | 2 | 6.534–6.588 s | 554.8–559.9 MiB | 5,091,813 B | 24,650,894 |

Elapsed time covers launch through exit, including input resolution, the requested computation and file output. The CLI bundle includes the full daily graph, text serialization and hashes. The player runs include launch, visualization setup, computation, scans, and report and bundle output. MiB means 1,048,576 bytes. The monitored process working set includes process-resident runtime and scratch memory. The logical charge is the simulator's day store `state_bytes` summed across the committed runs. Graphics memory, working sets of child processes, and transient OS file caches are outside the process figures. The paired logical charge consists of 4,994,642 B in A and 97,171 B in B.

## Native operation timings

The following measurements use the released C ABI with three freshly initialized native contexts. The timings cover the named calls in isolation after the necessary state exists. The LOD 2 mesh and scanner use committed day 164 from the warmer run. The scanner uses the production pair's camera and explicit observation seed 0.

| Operation | Minimum (ms) | Median (ms) | Maximum (ms) |
|---|---:|---:|---:|
| Resolve the spec and initialize the native simulation | 18.312 | 18.707 | 20.469 |
| Advance initialized S state through managed day 211 | 28.562 | 29.689 | 32.753 |
| Build and acquire LOD 2 mesh | 0.239 | 0.322 | 0.324 |
| Build mesh and write glTF plus binary buffer | 4.793 | 5.454 | 5.495 |
| Build scan mesh and publish LOD 2 scan | 4.472 | 4.656 | 4.673 |
| Export published points as ASCII PLY | 16.295 | 16.539 | 18.215 |
| Export published points as LAS | 3.180 | 3.250 | 3.521 |
| Export published points as LAZ | 2.155 | 2.434 | 2.522 |

The mesh had 5,290 vertices and 8,216 triangles. Its glTF and buffer files totalled 246,671 bytes. The scan had 3,955 returns, with 39 from the plant. PLY, LAS and LAZ files were 365,359 B, 151,688 B and 14,851 B, respectively. Independent readback matched the IDs, classes and day across the point formats, checked the LAS/LAZ coordinate quantization against the PLY positions, and matched glTF triangle groups to live organ IDs. [Acceptance and evidence](handoffs/W5_ACCEPTANCE.md)

## Offscreen video

Two Mono runs of [Baseline RX958](../examples/single-plant/baseline.json) produced 300 offscreen 1,280 × 720 frames through the hardware render, readback and NVENC pipeline. The elapsed interval between the observed simulation-ready and capture-complete log markers was 2.451–2.496 s, or 120.2–122.4 captured frames/s. The complete player process took 7.703–7.715 s and peaked at 513.2–531.9 MiB. The encoded file was 98,473 bytes and played at 30 frames/s for 10 seconds. Interactive playback was outside the measured workload.

## Reproduce the sample

Use the released binaries and a fresh output directory. Apply `scripts/process_errors.ps1` from the repository root in PowerShell. The helper uses process lifetime and polls Windows peak working set and capture log markers at approximately 10 ms. Its `native` mode invokes the generated C ABI bindings against the immutable DLL. A production emergence pair supplies `A/scan_day_164.json`; write its `scanner` member to a UTF-8 JSON file for the native scans. [Production driver and comparison commands](SINGLE_PLANT_ACCEPTANCE.md#read-back-a-player-comparison) [Measurement helper](../scripts/measure_single_plant_performance.py)

```powershell
. ./scripts/process_errors.ps1
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$bin = 'E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin'
$helper = 'scripts/measure_single_plant_performance.py'
$out = Join-Path (Get-Location).Path 'out/performance-example'
New-Item -ItemType Directory -Force $out | Out-Null
$warm = (Resolve-Path examples/single-plant/warmer.json).Path
$cool = (Resolve-Path examples/single-plant/cooler.json).Path
$baseline = (Resolve-Path examples/single-plant/baseline.json).Path
$scan = Get-Content 'E:/cropsim/out/test-results/sp-w5-player/mono/emergence-warm-cool/A/scan_day_164.json' -Raw | ConvertFrom-Json
[IO.File]::WriteAllText("$out/scanner.json", (ConvertTo-Json -InputObject $scan.scanner -Depth 10))
& $python -I -X utf8 $helper process --out "$out/cli.json" -- "$bin/cropsim.exe" run $warm --out "$out/warm.csim.json" --hash-every-day
& $python -I -X utf8 $helper native --out "$out/native.json" --dll "$bin/cropsim_native.dll" --spec $warm --scanner "$out/scanner.json" --day 164 --samples 3
$player = 'E:/cropsim/out/players/single-plant-release-mono/CropSim.exe'
& $python -I -X utf8 $helper process --out "$out/pair.json" -- $player -batchmode -selftest `
  -comparisonA $warm -comparisonB $cool -comparisonDayB 42 -comparisonAlignment emergence `
  -comparisonScans -observationSeedA 0 -observationSeedB 18446744073709551615 `
  -output "$out/pair" -logFile "$out/pair.log"
& $python -I -X utf8 $helper process --out "$out/video.json" --capture-log "$out/capture.log" -- `
  $player -batchmode -selftest -runSpec $baseline -capture "$out/growth.mp4" -output "$out/capture" -logFile "$out/capture.log"
```

The machine description, input and binary SHA-256 values, raw samples, recorded commands, output sizes and combined summary are under `E:/cropsim_wt/sp-w5-acceptance/out/logs/sp-w5-acceptance/performance`. These observed ranges describe the listed workloads on this workstation. The current S model accounts in grams of dry matter (gDM) and remains uncalibrated. The retained F and B alternatives use procedural potential growth.
