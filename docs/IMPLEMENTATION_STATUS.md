# Implementation and verification status

Updated 2 December 2026. This is a working implementation record, not a declaration that the entire research programme is complete.

The repository baseline was committed as `72e4d48`. Subsequent implementation, source-data and audit changes are committed separately. Literature mapping continues outside this software repository in `../literature/work/completion_2026-12-02/`; progress files identify the completed items and source pages. Two explicitly configured GPT-6.2 Sol high agents work on disjoint source batches.

## Working application

The production Unity application loads the native simulator, selects tomato/maize/potato, named parameter sets, seed and F/B/S variant, runs asynchronously with cancellation, and presents stored daily states. Scrubbing does not change biological state. It provides playback, metric charts, camera orbit/zoom, parameter evidence, TSV/DOCX export, simulated TLS display/export, standalone bundle save/load, geometry/organ export and off-screen growth video.

Native capabilities include schema/provenance validation, source-specific leaf clocks, thermal development with calendar management endpoints, crop-specific propagules and organ topology, fruit cohorts, repeated tomato harvest, bounded stochastic root rewriting, per-organ variants, a reduced conserved dry-matter budget, interpolated meshes, state/lease budgets and guarded asynchronous handles. Exports include OBJ/PLY/glTF, RSML, CSV, LAS1.4 and compressed LAZ. TLS uses a deterministic reference BVH, exact triangle intersections, labelled returns, range noise and dropout. Scientific classes are separate from individual organ identifiers. Soil has identifier zero; a soil-only scan is not evidence that the plant was scanned.

Python tools validate templates and parameter sets, retrieve mapped evidence, generate C#/ctypes declarations from the Clang C AST, run seeded native ensembles and compute finite-scale point-cloud box-count/lacunarity descriptors. Descriptors retain their grid convention, scale range and input hash; they are not proof of mathematical fractality. Exclude labelled soil when analysing a plant cloud.

## Lifecycle and source meaning

There is no universal 200-day crop life. The default tomato reference ends a managed harvest scenario after an observed 176 days from planting plus an explicitly estimated 35-day nursery period: 211 days from sowing, not plant death. Separate long-cycle scenarios remain explicit. Newly mapped greenhouse sources also contain 277–297-day commercial growing cycles and a 350-day simulated management scenario; their distinct origins and evidence levels must not be merged.

Maturity, first and repeated harvest, shoot cessation, canopy senescence and management termination are separate. The safety ceiling only prevents an unbounded run. The nine named sets preserve reported values, assumptions and unresolved estimates. Bintje now uses the primary paper's reported 28.2 degree-days per leaf with an assumed base of zero; that serial-axis clock is not a simultaneous whole-plant leaf-production rate. See [crop parameter decisions](CROP_PARAMETER_DECISIONS.md).

## Verification completed at the recorded checkpoints

| Check | Observed result |
|---|---|
| Integrated MSVC Release before latest weather/hardening additions | 73/73 native tests |
| Same integrated Python run, with native evidence tests enabled | 181 passed, no skips |
| Engine-free C# functional/report checks | 14 passed |
| Unity EditMode, including production handles/jobs/bundles/layouts | 14 passed |
| Latest completed backend compiler/sanitizer checkpoint | MSVC73/73, clang73/73, ASan71/71; no sanitizer errors |
| Mono production player | Tomato211-day run; peak-leaf day106 scan with154 plant returns among3920 labelled returns |
| IL2CPP production player | Maize150-day run/report passed |
| Off-screen production growth video | 300 frames,1280x720,30fps,NVENC,RTX A2000; manifest/hash written |
| Independent LAS/LAZ readback | laspy parsed1.4/PF6,coordinates and exact organ/class/day extra fields |
| DOCX | EN/HU OpenXML schema valid; both rendered through Word and visually inspected with Poppler |

Later commits are being rerun against the same matrix. Per-command logs, JUnit XML and player manifests are under `out/logs/` and `out/test-results/`. An early IL2CPP run correctly failed when newly copied data and an older embedded native schema were mixed; refreshing matching native/data files resolved it. A full-path regression missed by ASCII worktree tests was caught by independent evidence tests and fixed with accented/Chinese template, parameter, command-line input and export path tests. Ordinary screen capture is unavailable in this unattended session; its experimental check was removed. Off-screen camera capture passed and remains the supported video path.

Reproduce the integrated checks from PowerShell:

```powershell
./scripts/build.ps1 -Preset msvc -Config Release
./scripts/test.ps1 -Preset msvc -Config Release -Python -DotNet
./scripts/unity/unity_tests.ps1 -Platform EditMode -Results E:\cropsim\out\test-results\unity-editmode.xml
```

The test script selects the installed native CLI for independent crop-evidence tests. AddressSanitizer deliberately excludes loading an instrumented DLL into ordinary Python. Error/crash diagnostics go to CLI or logs; Windows error dialogs are suppressed per process, with no machine-wide setting changes.

## Remaining work

Mapping is still in progress. Source coverage and numerical conservation do not establish crop-model calibration or validated yield forecasts. The three variants explicitly retain scientific approximation status. Detailed cultivar morphology, stress/soil coupling, fully fitted reproductive/source-sink demand, free fractal mode and alternative architectural generators remain research/implementation work. Advanced beam divergence, multiple returns, waveforms and UAV/gantry/handheld/plot scanning remain outside the working TLS reference. Large-scene performance targets, compressed state archives, full application translation and broader user-interface acceptance still require completion. See [backend scope and evidence](BACKEND_COMPLETION.md) for precise native limits.
