# Implementation and verification status

Updated 3 December 2026. [Single-plant guide](SINGLE_PLANT_GUIDE.md) · [Roadmap](roadmap.html)
**Native research execution and fine-result display are accepted.** The Windows IL2CPP package built at a18507a runs local W4 scenarios with the pinned C++ producer, supports cancellation, preserves previous results on failure, and opens complete fine-resolution bundles in 3D. Independent checks passed: 68 managed, 35 Unity, 34 player scenarios, rendered UI, normal startup and live-child shutdown. All 1,572 baseline hashes and 212 continuation rows matched. Depth 5 continues externally; no refinement or empirical promotion claim follows from this application release. [Current player and guide](W4_RESEARCH_VIEWER_GUIDE.md) · [Acceptance](handoffs/W4_RESEARCH_EXECUTION_ACCEPTANCE.md)

**Corrected 3D Research release.** The player at tested 72a4cad now opens the complete 80-day example with an actual3D plant, orbit/zoom, consistent playback scale and readable controls. Native committed stem dimensions and lamina areas drive the view; fruit/truss/root shapes retain their declared illustrative scope.49 managed, 35 Unity and 20 targeted Research/baseline player checks passed, together with actual GPU offscreen-rendered contrast and framing checks. [Launch and guide](W4_RESEARCH_VIEWER_GUIDE.md) · [Visual/player acceptance](handoffs/W4_RESEARCH_VISUAL_ACCEPTANCE.md)

**Earlier accepted Unity data viewer.** Windows Mono and IL2CPP players built from exact `55abcd8` now provide opt-in native run import, immutable DAT playback, organ/event inspection, descriptive A/B comparison and provenance TSV exports. Verification passed 45 managed checks, 31 Unity tests and 53 player checks per backend, including all 3,144 baseline matrix hashes and saved-run continuation. The existing baseline release is preserved. Inputs are limited to 32 MiB both stored and decoded; the workflow reads committed outputs, while research scenario authoring/execution, reconstructed geometry and empirical promotion remain separate. [Viewer guide](W4_RESEARCH_VIEWER_GUIDE.md) · [Player evidence and paths](handoffs/W4_RESEARCH_VIEWER_TESTS.md) · [High release review](handoffs/W4_RESEARCH_VIEWER_REVIEW.md)

**Latest accepted native additions.** Conditional fruit transport (W4-44) and the controlled whole-plant demand/source runtime (W4-46) are implemented, independently verified and merged. The fruit command integrates prescribed water and retained-carbon exchanges with strict physical-domain checks. The controlled profile provides the two admitted demand rules and two source rules through normal run/save/resume, with one plant resource budget and unchanged existing profiles. [Fruit usage](science/W4_FRUIT_TRANSPORT_USAGE.md) · [Controlled usage](science/W4_CONTROLLED_USAGE.md)

The final combined runtime is source `1ebefa5`, tested at clean `93eee1d` and integrated at `f853d0e`. It passed 187 MSVC Release, 187 clang Release, 56 targeted AddressSanitizer and 432 Python checks with zero skips, plus the documented focused CLI checks. All twelve 80-day depth-1 trajectories matched across compilers, including 972 daily biological hashes. The 1,572 historical hashes and 93 DLL exports remain unchanged. Root reproduced the exact main-example direct/resumed bundle hash. [Independent verification](handoffs/W4_CONTROLLED_TESTS.md) · [High acceptance](handoffs/W4_CONTROLLED_NATIVE_REVIEW.md) · [Pinned executable paths and experiment handoff](handoffs/W4_CONTROLLED_VERIFIED_RUNTIME.md)

These are accepted native research capabilities. Full depth-4/5 experiment reporting, empirical validation and Unity profile promotion retain their separate gates. The previously delivered portable research ZIP remains pinned to its earlier runtime; use the verified isolated executables in the handoff for these additions.

**Verified native research feature.** The C++ CLI command `research-a2-008-internode` advances the supplied main-stem internodes one day. It reports structural growth, dimensions, substrate allocation and closing reserve. To run the checked-in example using the verified MSVC Release binary on this machine:

```powershell
& 'E:/cropsim_wt/sp-w4-kernel-tests/out/install/msvc/Release/bin/cropsim.exe' research-a2-008-internode 'E:/cropsim/examples/research/a2_008_internode_v1.json'
```

This standalone experiment uses prescribed post-maintenance carbohydrate input. The production Unity workflow continues to use its existing crop profiles. Published whole-plant run reproduction, empirical geometry calibration and high-wire transfer remain separate work. [Example input](../examples/research/a2_008_internode_v1.json) · [CLI and units](science/W4_KERNEL_USAGE.md) · [Verification](handoffs/W4_KERNEL_REVIEW.md)

**Verified native leaf gross source.** The C++ CLI command `research-a2-008-leaf-source` evaluates one leaf or leaf surface patch for one day. Its seven prescribed inputs are absorbed PAR, matching active area, light hours, remaining photosynthesis fraction, quantum efficiency, convexity and saturation rate. The output contains two CO₂ rates, two integrated CO₂ quantities and gross carbohydrate equivalent in mg CH₂O. The caller owns plant maintenance and derives net growth-available input separately.

```powershell
& 'E:/cropsim_wt/sp-w4-leaf-tests/out/install/msvc/Release/bin/cropsim.exe' research-a2-008-leaf-source 'E:/cropsim_wt/sp-w4-leaf-tests/examples/research/a2_008_leaf_source_v1.json'
```

The example returned 175.66403372955963 mg CH₂O. Independent build `f073972` passed 135 native checks each on MSVC and clang Release, 15 targeted AddressSanitizer checks and 112 selected Python checks. All 1,572 frozen legacy daily hashes matched. The leaf-to-internode test verifies a single maintenance debit and separate addition of opening reserve. [Example input](../examples/research/a2_008_leaf_source_v1.json) · [CLI and units](science/W4_LEAF_SOURCE_USAGE.md) · [Independent verification](handoffs/W4_LEAF_TESTS.md) · [Native review](handoffs/W4_LEAF_NATIVE_REVIEW.md)

**Verified prescribed leaf-to-internode profile.** The normal `cropsim run` command accepts a tagged scenario for `twiggy-red-leaf-internode` v1. The scenario supplies a fixed census of leaf patches and main-stem internodes for one represented plant, plus daily absorbed light, temperature, maintenance and any whole-leaf deactivations. The profile carries reserve and realized internode structure across days. Diagnostics give leaf carbon dioxide assimilation, carbohydrate production, maintenance, allocation and reserve on their named material bases, alongside internode structural dry matter and dimensions.

Use the isolated MSVC Release CLI to run the checked-in two-day scenario and reproduce its result from a day-one checkpoint.

```powershell
$cropsim = 'E:/cropsim_wt/sp-w4-profile-tests/out/install/msvc/Release/bin/cropsim.exe'
$scenario = 'E:/cropsim/examples/research/w4_profile_v1.json'
& $cropsim run $scenario --hash-every-day --out w4-whole.json
& $cropsim run $scenario --days 1 --hash-every-day --out w4-checkpoint.json
& $cropsim run w4-checkpoint.json --days 2 --hash-every-day --out w4-resumed.json
```

The CLI stores a typed bundle, verifies the committed prefix on replay and continues through the supplied forcing horizon. The installed Release build `cdb483d` produced byte-identical complete bundles for the uninterrupted run and the resumed run. Independent verification passed 145 native checks each on MSVC and clang Release, 25 targeted AddressSanitizer checks and 420 Python tests. All 1,572 frozen legacy hashes matched. The production Unity app provides the established tomato, maize and potato workflows with the F, B and S models. [Scenario example](../examples/research/w4_profile_v1.json) · [CLI and diagnostics](science/W4_PROFILE_USAGE.md) · [Independent verification](handoffs/W4_PROFILE_TESTS.md) · [Native review](handoffs/W4_PROFILE_NATIVE_REVIEW.md) · [Production app guide](SINGLE_PLANT_GUIDE.md)

**Verified direct-light geometry for the native research profile.** The same `cropsim run` command now accepts the fixed-scene mode `geometry-resolved-direct`. It resolves direct broadband PAR from explicit beams on one-sided lamina patches, accounting for orientation, absorptance and opaque shadows. Opening leaf deactivation removes both the receiving surfaces and the shadows they cast. The coordinator evaluates the nonlinear leaf response at each resolved patch and interval and then settles the plant's daily carbohydrate budget.

```powershell
$cropsim = 'E:/cropsim_wt/sp-w4-light-tests/out/install/msvc/Release/bin/cropsim.exe'
& $cropsim run 'E:/cropsim/examples/research/w4_light_geometry_v1.json' --days 2 --hash-every-day
```

The accepted source is `892618b`, independently tested at `56ad198`, with matching production and test inputs on the integrated checkpoint `c46c8d2`. Verification passed 156 MSVC Release, 156 clang-cl Release and 47 targeted MSVC AddressSanitizer checks with no findings, and all 420 Python tests with zero skips. All 17,049 focused assertions passed in each native configuration. The 1,572 frozen legacy hashes and 93 DLL exports matched. Legacy tomato F, B and S mesh and scanner PLY files matched byte for byte. The optical run resumed byte-identically at every checkpoint, and its resolved light reproduced the daily ledgers, state and hashes in prescribed mode. The independent build is an isolated native CLI install. The established Unity release uses its accepted packaged artifacts. [Run, save and resume](science/W4_LIGHT_USAGE.md) · [Independent verification](handoffs/W4_LIGHT_TESTS.md) · [Native acceptance](handoffs/W4_LIGHT_NATIVE_REVIEW.md)

**Verified native determinate structural inventory.** The named research profile `twiggy-red-determinate-inventory` v1 follows a supplied transplant through dynamic root, main and branch internodes, foliage, truss support and fruit inventories. It rebuilds a leaf-only planar optical scene each day, pays tissue-specific maintenance and shares one carbohydrate reserve across the structural sinks. Opening pruning, fruit thinning and ripe harvest use stable organ IDs and report structural and reserve exports. The normal `cropsim run` workflow saves and resumes the 80-day example. On the isolated test install, all four checkpoint cuts reproduced the uninterrupted bytes, and replay using its resolved absorbed light reproduced the daily ledgers, biological snapshots and hashes. [Run, save and resume](science/W4_PLANT_USAGE.md)

The accepted source `eacdaa2` matches the native runtime in independent build `5035005`. The final matrix passed 168 MSVC Release, 168 clang-cl Release, 59 targeted AddressSanitizer and 420 Python checks, with no sanitizer findings or Python skips. All 92,494 focused assertions passed in each native configuration. The 1,572 frozen legacy hashes and 93 DLL exports matched. Legacy F, B and S mesh and scanner PLY files matched byte for byte, and both earlier W4 light modes matched their biological reference outputs. The research executable is isolated from the existing Unity installation and its production workflows. [Independent verification](handoffs/W4_PLANT_TESTS.md) · [Native acceptance](handoffs/W4_PLANT_NATIVE_REVIEW.md)

**Verified W4-38 software controls.** All three treatments crossed with the four demand/source combinations passed, with 4,870 assertions per native configuration. The controls verify operator behavior, material closure and replay. The BIO cases need separately qualified forcing, initialization, material mapping and a common biological load intervention. [Controls and analytical endpoints](handoffs/W4_ABLATION_CONTROLS.md) · [Comparison design](science/W4_ABLATION_DESIGN.md)

The repository baseline was committed as `72e4d48`. Subsequent implementation, source-data and audit changes are committed separately. Three explicitly configured GPT-6.2 Sol high mappers completed the available corpus outside this software repository: 198 core and 70 addendum map/CSV pairs. The two master tables contain 25,851 and 7,436 rows, respectively, and default evidence queries include both. The corpus audit is `../literature/work/completion_2026-12-02/mapping_corpus_audit.json`. Original Opus prose was preserved while 40 legacy addendum CSV companions were recovered.

Two core records have no quantitative rows: the one-page `shared-051` conference abstract and `maize-090`, a review of the CERES-Maize book rather than the intended book itself. Addendum E12 covers selected thesis sections. These limitations are retained explicitly; record counts do not imply independent studies or complete model calibration.

## Current project sequence and addendum-2

Both project directions remain in this branch. Finish the single-plant crop simulation first, prioritizing tomato under prescribed scenarios and preserving existing crop/model support. The broader coupled greenhouse/environmental, transport, resource/economic and control project follows later; its plans and research assets remain intact.

The separate addendum-2 dossier contains 33 targeted maps, 53 candidate quantities and 613 indexed pages (175 targeted evidence pages). It includes two already-counted historical core sources. These quantities have not been adopted as production defaults or merged into the original master tables. Its implementation snapshot predates `99b1233`. See [reconciliation and sequence](ADDENDUM_2_RECONCILIATION.md).

## Working application

The production Unity application selects tomato, maize or potato, a named parameter set, an exact unsigned seed and an F, B or S model. Two independent scenario drafts can run asynchronously with slot-scoped cancellation, versioned tomato management schedules, and stored-day playback aligned by calendar day or emergence. The organ inspector reads committed topology, traits and evidence. The app provides per-run synthetic TLS with a separate observation seed, paired and individual TSV/DOCX export, portable standalone and paired replay, geometry and organ export, and selected-run off-screen video. [User workflow](SINGLE_PLANT_GUIDE.md)

Native capabilities include schema/provenance validation, source-specific leaf clocks, thermal development with calendar management endpoints, crop-specific propagules and organ topology, fruit cohorts, repeated tomato harvest, bounded stochastic root rewriting, per-organ variants, a reduced conserved dry-matter budget, interpolated meshes, state/lease budgets and guarded asynchronous handles. Exports include OBJ/PLY/glTF, RSML, CSV, LAS1.4 and compressed LAZ. TLS uses a deterministic reference BVH, exact triangle intersections, labelled returns, range noise and dropout. Scientific classes are separate from individual organ identifiers. Soil has identifier zero; a soil-only scan is not evidence that the plant was scanned.

Python tools validate templates and parameter sets, retrieve mapped evidence, generate C#/ctypes declarations from the Clang C AST, run seeded native ensembles and compute finite-scale point-cloud box-count/lacunarity descriptors. Descriptors retain their grid convention, scale range and input hash; they are not proof of mathematical fractality. Exclude labelled soil when analysing a plant cloud.

## Lifecycle and source meaning

There is no universal 200-day crop life. The default tomato reference ends a managed harvest scenario after an observed 176 days from planting plus an explicitly estimated 35-day nursery period: 211 days from sowing, not plant death. Separate long-cycle scenarios remain explicit. Newly mapped greenhouse sources also contain 277–297-day commercial growing cycles and a 350-day simulated management scenario; their distinct origins and evidence levels must not be merged.

Maturity, first and repeated harvest, shoot cessation, canopy senescence and management termination are separate. The safety ceiling only prevents an unbounded run. The nine named sets preserve reported values, assumptions and unresolved estimates. Bintje now uses the primary paper's reported 28.2 degree-days per leaf with an assumed base of zero; that serial-axis clock is not a simultaneous whole-plant leaf-production rate. See [crop parameter decisions](CROP_PARAMETER_DECISIONS.md).

## Single-plant release verification

Wave 3 and SP-01 through SP-06 are accepted. The merged release source checkpoint is `97f1308`. Its native core, ABI and data match the tested native build `1fa4dd8`. The app and managed sources match `f412ea8`. Both Windows x64 packages use the verified `1fa4dd8` DLL. [Player and native artifact identities](handoffs/W5_PLAYER.md)

| Check and source scope | Verified result |
|---|---|
| Native compiler and sanitizer checks at `1fa4dd8` | MSVC Release 120/120, clang Release 120/120, ASan Debug 118/118 with no sanitizer report. Python 318/318 and engine-free .NET 30/30 at that checkpoint. All 1,572 frozen daily hashes matched. [Native gate](handoffs/W3_NATIVE_GATE.md) |
| Final UI checkpoint `f412ea8` and merged `97f1308` | Engine-free .NET 34/34 and Unity EditMode 29/29 at each checkpoint. [Comparison handoff](handoffs/W3_COMPARISON.md) |
| Earlier production Mono `652b9d5` with native `1fa4dd8` | Two comparison pairs verified against 364 native hashes and 282 aligned rows. Four scans and six Word reports passed independent readback. The reports rendered to 34 visually checked pages. [Independent comparison readback](handoffs/W3_WORKFLOW.md) |
| Final merged Python at `97f1308`, native `1fa4dd8` | 350/350, zero skips. [Independent acceptance](handoffs/W5_ACCEPTANCE.md#full-python-check) |
| Final Windows x64 Mono and IL2CPP at `97f1308` | Both builds succeeded. All 18 retained crop/profile runs passed. Both backends matched each of 1,572 native reference days, giving 3,144 comparisons. [Player gate](handoffs/W5_PLAYER.md#simulation-matrix) |
| Final paired workflows on both backends | All four runs passed. Independent readback matched 728 stored hashes and 564 aligned rows across both backends, eight seed-acknowledged scans with plant returns, 12 DOCX reports, and portable relative-path bundle pairs. [Independent acceptance](handoffs/W5_ACCEPTANCE.md) |
| Final off-screen recording | Mono RX958 S baseline, 300 H.264 frames at 1280 × 720 and 30 fps. The ten-second NVENC output was decoded and its hash matched the manifest. The run matched 212 CLI state hashes. [Video evidence](handoffs/W5_PLAYER.md#off-screen-growth-recording) |
| Quiet performance sample | The warmer RX958 S run through day 211 took 0.857–0.884 s as a CLI process including hashed JSON output. The warmer/cooler pair including scans and reports took 7.704–7.710 s on Mono and 6.534–6.588 s on IL2CPP. The measured capture interval was 2.451–2.496 s for 300 off-screen frames. These are batch cases on the Xeon w7-3455 and RTX A2000. [Performance and memory scopes](SINGLE_PLANT_PERFORMANCE.md) |

The release workflow selects the verified CLI at `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim.exe`, build `1fa4dd8`. The separate developer install at `E:/cropsim/out/install/msvc/Release` currently reports `585c4c1`. The packaged player outputs are `E:/cropsim/out/players/single-plant-release-mono` and `E:/cropsim/out/players/single-plant-release-il2cpp`. [Exact reproduction commands](SINGLE_PLANT_GUIDE.md#reproduce-from-powershell)

## Verification completed at the recorded checkpoints

The following checks document earlier integrated milestones and their artifact scope.

| Check | Observed result |
|---|---|
| Integrated MSVC Release | 80/80 native tests |
| Same integrated Python run, with native evidence tests enabled | 196 passed, no skips |
| Engine-free C# functional/report checks | 14 passed |
| Unity EditMode, including production handles/jobs/bundles/layouts | 14 passed |
| Integrated compiler/sanitizer matrix | MSVC 80/80, clang 80/80, ASan 78/78; no sanitizer errors |
| Production player matrix | All 18 crop × F/B/S × Mono/IL2CPP scenarios passed; all 9 backend hash comparisons matched |
| Selected maturity endpoint | Actual maize player ended at physiological maturity on day 120, before configured harvest |
| TLS workflow | Peak-leaf day 106 tomato scan produced 154 plant returns among 3920 labelled returns before the centered-raster refinement |
| Off-screen production growth video | 300 frames,1280x720,30fps,NVENC,RTX A2000; manifest/hash written |
| Independent LAS/LAZ readback | laspy parsed1.4/PF6,coordinates and exact organ/class/day extra fields |
| DOCX | EN/HU OpenXML schema valid; both rendered through Word and visually inspected with Poppler |
| Full report pagination | All 14 pages of an actual 211-day tomato report rendered and visually inspected |
| Point-cloud rendering | All 44 benchmark configurations passed; 10 million points averaged 48 fps; 50 million point off-screen frame passed |
| Ensembles | All 27 crop/model/seed runs passed, including zero and maximum uint64 seed |

Per-command logs, JUnit XML and player manifests are under `out/logs/` and `out/test-results/`. Verification found and fixed mismatched embedded-schema/data versions, Unicode path conversion, stale numeric-index counts, missing PLY class declarations and precision, ignored maturity-endpoint selection, and uint64 seed loss in file/report conversion. The supported rendering path is off-screen camera capture. Build helpers now preserve scene identities and restore the selected scripting backend rather than dirtying project settings.

Reproduce the integrated checks from PowerShell:

```powershell
./scripts/build.ps1 -Preset msvc -Config Release
./scripts/test.ps1 -Preset msvc -Config Release -Python -DotNet
./scripts/unity/unity_tests.ps1 -Platform EditMode -Results E:\cropsim\out\test-results\unity-editmode.xml
```

The test script selects the installed native CLI for independent crop-evidence tests. AddressSanitizer deliberately excludes loading an instrumented DLL into ordinary Python. Error/crash diagnostics go to CLI or logs; Windows error dialogs are suppressed per process, with no machine-wide setting changes.

## Remaining work

Mapping of the original available core and first-addendum corpus is complete. Addendum-2 has a separate targeted review. The numerical checks document simulated behavior under prescribed inputs. The three variants retain scientific approximation status, with cultivar calibration and yield validation still open. Detailed cultivar morphology, stress/soil coupling, fully fitted reproductive/source-sink demand, free fractal mode and alternative architectural generators remain research and implementation work. Advanced beam divergence, multiple returns, waveforms and UAV/gantry/handheld/plot scanning remain outside the working TLS reference. The measured release performance covers the listed batch cases. Broader performance characterization, application-level compressed state archives, full application translation and broader user-interface acceptance remain follow-up work. External experiment gzip/deduplication addresses evidence custody only; it does not close the application state-archive item. The historical 50 million point check measured renderer capacity. [Backend scope and evidence](BACKEND_COMPLETION.md) · [Renderer results](../spikes/unity_pointcloud/RESULTS.md)

The actual depth-1 experiment is now host-accepted at external revision f7724f1, tooling review c3d4c94 and scientific review 5194010. All 12 cases and 235 receipts passed, including 21 unchanged reused pilot receipts, 135 archive identities, 564 endpoints and 1,081 signed contrasts. Integrated tooling verification passed 70 tests plus 78 subtests. Retained evidence is 72.8 MB and sampled experiment-root peak 97.8 MB; reports/logs outside that root are excluded. W4-48/49/50 are accepted. The complete depth-4 campaign 54070d1 is accepted through host review 63d3c35. Depth 5 has not run; W4-51/52 now cover its remaining plan and matched validation. W4-53 admitted the separate research viewer, now accepted and packaged through W4-54/55/56. Original empirical promotion remains conditional. [Host tooling review](handoffs/W4_CONTROLLED_TOOLING_HOST_REVIEW.md) · [Host results review](handoffs/W4_CONTROLLED_RESULTS_HOST_REVIEW.md)

The `A2-012` supplement, conditional exchange contract and bounded native implementation are complete. Full coupled fruit growth/composition, named-run reproduction and independent empirical validation remain open, alongside the `A2-014` supporting method/matched inputs and `A2-026` mass basis. [Independent evidence review](handoffs/W4_PUBLICATION_INPUTS_REVIEW.md)

Full greenhouse systems, coupled soil/substrate transport, operational economics and live control belong to the deferred Project 2 programme. [Scientific readiness](SINGLE_PLANT_SCIENTIFIC_AUDIT.md)

The plant structure and package definitions are in the [single-plant plan](SINGLE_PLANT_PLAN.md). Current package status is tracked in the [roadmap](roadmap.html) and [execution ledger](SINGLE_PLANT_EXECUTION_LEDGER.md).
