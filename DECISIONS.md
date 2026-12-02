# Architecture decisions and risks

Short ADRs. Status values: **Accepted**, **Provisional** (accepted, but a named spike can overturn it), **Superseded**. Context: RESEARCH_PLAN.md v0.3, SOFTWARE_DESIGN.md v1.0. Date for all entries: 2026-12-02 unless stated.

---

## ADR-01 Monorepo at `software/`
**Status:** Accepted.
**Decision:** One git repository rooted at `E:\Paradicsom_fejlődés\software` holding core, C ABI, CLI, Unity project, Python tools, data, tests and docs. Literature, outputs and the venv stay outside.
**Why:** The core, its ABI, the C# bindings and the data schemas change together; one history keeps them consistent. Literature PDFs are copyrighted and large and must not be committed.
**Consequence:** `outputs/` and `literature/` are reached through configured paths (`CROPSIM_OUTPUT_ROOT`, `CROPSIM_LITERATURE_ROOT`).

## ADR-02 ASCII junction `E:\cropsim`
**Status:** Provisional (WP-01 and WP-03 verify).
**Decision:** Create the directory junction `E:\cropsim → E:\Paradicsom_fejlődés\software` (`mklink /J`, no admin needed). All scripts, presets, Unity and IL2CPP invocations use the junction path.
**Why:** The real path has `ő` and `é`. vcpkg port builds, some MSBuild tasks and IL2CPP have a history of failing on non-ASCII paths; the environment audit recommended an ASCII junction.
**Consequence:** If a tool resolves the junction to the real path and fails, that tool's step must run from a short ASCII build directory instead (fallback: `E:\cropsim_build`). Never `subst`.

## ADR-03 C++20, exceptions inside the core only
**Status:** Accepted.
**Decision:** C++20 (as the plan). `Expected<T, Error>` (tl-expected) for recoverable errors, exceptions allowed internally, caught at every ABI and CLI entry.
**Why:** C++23 `std::expected` needs `/std:c++latest`-style flags on MSVC; C++20 is solid on both compilers.

## ADR-04 MSVC primary, clang-cl secondary, Ninja Multi-Config
**Status:** Accepted.
**Decision:** MSVC 14.51 is the reference compiler for releases and goldens. clang-cl 23 builds the same tree for warnings, clang-tidy and a second determinism reference. Ninja Multi-Config presets for the command line, `Visual Studio 18 2026` preset for the IDE.
**Why:** Unity's IL2CPP and the VS debugger fit MSVC best; clang-cl catches a different class of bugs at the same ABI.

## ADR-05 Static libraries and static CRT (`x64-windows-static`)
**Status:** Accepted.
**Decision:** vcpkg triplet `x64-windows-static`; `CMAKE_MSVC_RUNTIME_LIBRARY = MultiThreaded$<$<CONFIG:Debug>:Debug>`. `cropsim_native.dll` is one self-contained file.
**Why:** No dependency DLLs next to the plug-in, and no clash with whatever `msvcp140.dll` the host process loaded. Binaries built with MSVC 14.4x and later crash with older `msvcp140.dll` versions (the `std::mutex` constexpr change), and players run on other machines (Q44, Q46).
**Consequence:** No CRT objects (FILE*, heap pointers to free) cross the ABI; this is already an ABI rule.

## ADR-06 Standalone vcpkg at `E:\tools\vcpkg`, manifest mode, pinned baseline
**Status:** Accepted.
**Decision:** Clone microsoft/vcpkg into `E:\tools\vcpkg`, bootstrap, set `VCPKG_ROOT` in the dev shell only (no permanent environment change). `vcpkg-configuration.json` pins the builtin baseline commit.
**Why:** The VS-bundled vcpkg follows VS updates; a separate clone with a pinned baseline gives reproducible dependency versions. A git submodule was rejected for clone size.

## ADR-07 Data libraries: yaml-cpp, nlohmann-json, json-schema-validator
**Status:** Accepted.
**Decision:** yaml-cpp 0.9 (MIT) reads YAML into nlohmann::json (MIT); pboettch json-schema-validator 2.4 (MIT) validates with JSON Schema draft-07.
**Why:** Proven, permissive and in vcpkg. rapidyaml is faster but templates are small, and yaml-cpp's API is easier for agents to use correctly. The validator supports draft-07 only, so the shared schemas are draft-07 (Python uses `Draft7Validator`).

## ADR-08 Embree 4 for ray casting, own reference BVH beside it
**Status:** Accepted.
**Decision:** Embree 4 (Apache-2.0) via vcpkg with internal tasking (no TBB), static, features `geometry-triangle`, `geometry-instance`, `filter-function`, `ray-mask`. An own double-precision binned-SAH BVH implements the same `IRayScene` interface.
**Why:** The LiDAR budget (TLS scan of a plant in under 5 s with sub-ray beams, ensembles of scans, plot instancing) favours Embree's SIMD traversal and instancing. The reference BVH is an independent check for the analytic-target tests (validation item 9), a deterministic tie-breaking reference, and a fallback if the Embree build breaks. A BVH-only solution was rejected on speed; OptiX was rejected because the core must stay portable (Linux, P10) and CPU-only.

## ADR-09 LASzip for LAS/LAZ, own writers for PLY/CSV
**Status:** Accepted.
**Decision:** LASzip 3.5 (Apache-2.0 since 2022, previously LGPL) writes LAS 1.4 PF6 with extra bytes and LAZ. PLY and CSV writers are our own.
**Why:** The plan left the LASzip licence to confirm; it is now permissive. PLY is trivial and we need full control of labels and header comments.

## ADR-10 Catch2 v3 for C++ tests
**Status:** Accepted.
**Decision:** Catch2 v3 (BSL-1.0) with CTest discovery and JUnit reporter.
**Why:** Named in the plan; built-in benchmarks cover the performance budgets. GoogleTest would also work; no reason to switch.

## ADR-11 Own Philox4x32-10 with keyed streams and own distributions
**Status:** Accepted.
**Decision:** Counter-based generator keyed by (run seed, module, entity); counter = (day, draw index). Own distribution code; `std::` distributions banned.
**Why:** Plan §4 requires per-module streams so that adding a module does not shift others; a counter-based generator makes that, and thread-count-independent LiDAR noise, natural. `std::normal_distribution` and friends differ across standard libraries. PCG was considered; it needs stream bookkeeping that keyed counters avoid.

## ADR-12 The C++ core is the validation authority
**Status:** Accepted (deviation from plan §6.1, which had the core read only validator-written JSON).
**Decision:** The core loads YAML or JSON and performs schema plus semantic validation itself (schema embedded in the DLL). Python checks schema, source ids and DOIs and delegates semantic checks to `cropsim validate --json`.
**Why:** The app must validate an LLM-filled template at run time without Python. Keeping semantic checks in one language keeps the plan's "one place for validation logic". Python keeps what needs the network (DOI checks) and the literature table.

## ADR-13 Binary names
**Status:** Accepted.
**Decision:** `cropsim_core` (static lib), `cropsim_native.dll` (C ABI), `cropsim.exe` (CLI).
**Why:** A DLL and EXE both named `cropsim` would collide on `.pdb` and import `.lib` names in one output directory.

## ADR-14 URP with Render Graph, D3D12 first
**Status:** Accepted.
**Decision:** URP 17.3 (Unity 6.3), custom passes as Render Graph renderer features, graphics API list D3D12 then D3D11.
**Why:** The plan's reasons (lighter than HDRP on 12 GB, enough for emissive and bloom styles) plus faster batch renders. Unity 6.3 URP is Render-Graph based, so all custom passes are written that way from the start. D3D12 is the Unity 6.1+ default; D3D11 stays selectable by command line in case batchmode rendering misbehaves.

## ADR-15 IL2CPP for release players, Mono for development
**Status:** Provisional (spike S1 / WP-03).
**Decision:** Release players use IL2CPP; the Editor and quick dev players use Mono.
**Why:** IL2CPP is the more complete option (performance in C#-side chart and table code, harder to tamper with) and the user installed the module. Risk: Unity 6.3 IL2CPP with VS 2026 / MSVC 14.51 is not documented; MSVC 14.44 is installed as a fallback toolset. If neither works, release players use Mono and this ADR is superseded.

## ADR-16 Own native loader with shadow copy, no `[DllImport]` of the core
**Status:** Provisional (spike S1).
**Decision:** Load `cropsim_native.dll` with `LoadLibraryExW` from a shadow copy in the Editor; call through generated `delegate* unmanaged[Cdecl]` function-pointer tables; same loader in players without the copy.
**Why:** Unity cannot unload a `[DllImport]` plug-in, so every core rebuild would need an Editor restart (R18). With our loader, `FreeLibrary` after `cs_context_destroy` gives hot reload.
**Consequence:** Bindings are generated from the C headers (no hand-written P/Invoke). Avoid signatures where an unmanaged function pointer is the first parameter (IL2CPP bug report).

## ADR-17 Point clouds: GraphicsBuffer + procedural draw
**Status:** Provisional (spike S2 / WP-06).
**Decision:** 16-byte points in a structured GraphicsBuffer filled zero-copy from the core, drawn with `Graphics.RenderPrimitives(Indirect)` as camera-facing splats; compute-based stable decimation per quality tier; eye-dome lighting pass.
**Why:** Handles 10 M points in about 160 MB of VRAM with one draw call, works in batchmode capture, no package dependency (R28). VFX Graph and GameObject instancing were rejected (§7.5 of the design).

## ADR-18 Own charts on UI Toolkit Painter2D
**Status:** Accepted (plan [D]).
**Decision:** Engine-free `ChartModel` plus Painter2D elements; export images through `PanelSettings.targetTexture`, with a CPU rasteriser fallback if batchmode panel rendering fails.
**Why:** Few chart types; no unmaintained dependency (XCharts is in maintenance mode); same code renders on screen and off-screen.

## ADR-19 DOCX with DocumentFormat.OpenXml 3.5.1 vendored, link.xml
**Status:** Provisional (spike S4 / WP-05).
**Decision:** Vendor DocumentFormat.OpenXml 3.5.1, DocumentFormat.OpenXml.Framework 3.5.1 and System.IO.Packaging 8.0.1 (all MIT, netstandard2.0) as managed plug-ins; preserve them in `link.xml`. NuGetForUnity was rejected to keep restores scripted and pinned.
**Fallbacks:** template fill through `System.IO.Compression`; python-docx outside the app (plan §6.6).

## ADR-20 Recording: render requests, NV12 compute pass, AsyncGPUReadback, ffmpeg stdin, NVENC; no WaitForEndOfFrame
**Status:** Provisional (spike S3 / WP-04).
**Decision:** As plan §6.7, with these additions: frames are driven from `Update` with `RenderPipeline.SubmitRenderRequest` and `Time.captureDeltaTime`, not with `WaitForEndOfFrame` (unreliable in batch mode); RGBA → NV12 conversion with vertical flip on the GPU before readback; segmented video output for resumable jobs; GPU gate refuses vendor 0x1414 / "Basic Render" devices; NVENC probe with software and image-sequence fallbacks.
**Why:** Off-screen only (user rule), frame-exact and render-speed independent; NV12 cuts readback and pipe bandwidth by 62 %.

## ADR-21 Own i18n string tables
**Status:** Accepted.
**Decision:** `data/i18n/en.json` and `hu.json`, consumed by the engine-free `CropSim.Core` (UI, DOCX) and by the Python DOCX fallback; template labels carry `{en, hu}`.
**Why:** The same strings must reach UI Toolkit, the DOCX builder (engine-free) and Python. The Unity Localization package brings Addressables and asset tables that `CropSim.Core` cannot use.

## ADR-22 Coordinate frames
**Status:** Accepted.
**Decision:** Core right-handed Z-up metres; Unity left-handed Y-up; mapping `(x, y, z) → (x, z, y)` with winding flip, done by the core on request so Unity uploads without touching data. Exports always right-handed Z-up (glTF converted to its Y-up convention on write).

## ADR-23 Crop data layout
**Status:** Accepted.
**Decision:** `data/crops/<crop>/<crop>.yaml` (generic), `<crop>.variants.yaml` (derived), `paramsets/<name>.yaml` (named cultivar sets, Q12), `data/sources/sources.yaml` (one registry for all crops). Evidence flags exactly as plan v0.3 (`M`, `L`, `E`, `?`, `D`); PARAMETER_TABLE confidences map onto `M` with notes.
**Why:** Plan §2.2 adds parameter sets per crop; one directory per crop keeps template, derived blocks and sets together.

## ADR-24 Variants per organ group behind one interface
**Status:** Accepted.
**Decision:** `IOrganGroupModel` per organ group (shoot, leaves, inflorescence, fruit, storage, roots), composed by `PlantModel`; variant S adds a carbon loop over groups' demands. F has anchored and free modes.
**Why:** Plan v0.3 requires all three variants for all crops, per-organ-group mixing (Q51) and a free fractal mode (Q50). One plant-level interface could not mix variants without special cases.

## ADR-25 File globbing per module directory
**Status:** Accepted.
**Decision:** Core modules, CLI commands and test directories are compiled by `file(GLOB CONFIGURE_DEPENDS ...)` per directory; CLI commands and test files self-register.
**Why:** Parallel work packages can then add files without editing a shared CMakeLists or command table, which keeps WP ownership non-overlapping. The usual objection to globbing (missed new files) is handled by `CONFIGURE_DEPENDS`.

## ADR-26 P0 spikes in separate throwaway Unity projects
**Status:** Accepted.
**Decision:** The recording, DOCX and point-cloud spikes each create their own Unity project under `spikes/`; the native-plugin spike happens in the real project `unity/CropSim`. Production code is ported later by wave-2+ WPs.
**Why:** Four parallel agents cannot safely edit one Unity project (asset database, `Library` lock). Separate projects also keep spike leftovers out of the product.

## ADR-27 Keep every day's state; compress, never evict
**Status:** Accepted.
**Decision:** The day store keeps every `DayFrame` (plan §4: scrubbing never re-simulates). Over the memory budget, older frames are delta-compressed. Geometry, unlike state, is a cache with LRU eviction and is regenerated deterministically.

## ADR-28 One run spec JSON for app, CLI and bundles
**Status:** Accepted.
**Decision:** A single schema-validated run spec defines a simulation everywhere (`cs_sim_create`, `cropsim run`, run bundles, recording jobs).
**Why:** Reproducibility (Q49) and one parser instead of three.

## ADR-29 ffmpeg: ship an LGPL build, allow an installed copy
**Status:** Accepted (plan Q68 [D]).
**Decision:** Release players include an LGPL win64 ffmpeg with NVENC (nv-codec-headers are MIT) in `ffmpeg/` with licence and source offer; settings and job files may point to another copy. The GPL "full" build on the dev machine is never redistributed.

---

## Risks owned by the software side

| # | Risk | Likelihood / impact | Mitigation | Plan ref |
|---|---|---|---|---|
| SR1 | IL2CPP does not build with VS 2026 / MSVC 14.51 under Unity 6.3 | medium / medium | Try 14.44 toolset; else Mono release players (ADR-15) | R17 |
| SR2 | Non-ASCII path breaks a tool even through the junction | medium / low | ASCII build dirs fallback (ADR-02) | R10 |
| SR3 | Batchmode player does not render, or renders black, on D3D12 | medium / high | D3D11 fallback, explicit render requests, adapter gate, image-sequence fallback; spike S3 | R23 |
| SR4 | UI Toolkit panels not rendered into RenderTexture in batchmode | low / medium | CPU chart rasteriser; Python matplotlib fallback | R24 |
| SR5 | OpenXml stripped or failing under IL2CPP | medium / medium | link.xml, stripping Low; compression-only template fallback; python-docx | R24 |
| SR6 | Function-pointer interop edge cases in IL2CPP | low / high | Spike S1 covers every signature shape we use; generator avoids the known bad ordering | R18 |
| SR7 | Day store memory for long runs with dense root systems | medium / medium | Columnar frames, delta compression, memory budget metrics in CI | R19 |
| SR8 | Interpolated playback too slow because geometry regenerates per frame | medium / medium | Worker-thread double buffering, LOD per tier, fall back to strict daily jumps when the budget is missed | R19 |
| SR9 | Embree static build or ISA dispatch problems inside a DLL loaded by Unity | low / medium | Reference BVH back end (`CROPSIM_WITH_EMBREE=OFF`) | R19 |
| SR10 | Cross-compiler drift in libm breaks golden files | high / low | Per-toolchain goldens, tolerance check across toolchains (§10.2 of the design) | Validation 10 |
| SR11 | Scope growth from the v0.3 "complete option" decisions (S for all crops, 4 scanners, EN+HU, ensembles) | high / high | Wave plan delivers a running tomato slice first; complete options layered later; each WP small | R27 |
| SR12 | Parallel agents collide on shared files | medium / medium | Non-overlapping ownership per WP, globbed modules, separate spike projects, coordinator does merges | |
| SR13 | Unity Hub sign-in lapses during long batch work | low / high | User reopens Hub weekly; batch scripts detect the licence error in the log and stop with a clear message | R16 |
