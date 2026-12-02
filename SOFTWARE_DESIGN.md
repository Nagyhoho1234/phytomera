# CropSim software design

Current Project 1 follow-up: [single-plant structure and SP work packages](docs/SINGLE_PLANT_PLAN.md). Its two-project sequence and new SP packages govern upcoming work; the original design/WP records below remain preserved. This pointer does not mean their original intended modules all exist or that old acceptance tasks must be repeated.


Version 1.0, 2026-12-02. Applies to RESEARCH_PLAN.md v0.3 (final). Companion files: `WORK_PACKAGES.md` (P0 and later waves), `DECISIONS.md` (ADRs, cited here as ADR-nn).

This document fixes the architecture, toolchain, interfaces and conventions that the programmer agents work against. Where it departs from the research plan, the ADR says why. Items marked **[spike]** are design intentions that a Phase 0 spike must prove before production code relies on them.

---

## 0. Summary of the main decisions

| Area | Decision | ADR |
|---|---|---|
| Repository | Monorepo rooted at `E:\Paradicsom_fejlődés\software`, used through the ASCII junction `E:\cropsim` | 01, 02 |
| Core language | C++20, exceptions on inside the core, never across the C ABI | 03 |
| Toolchain | MSVC 14.51 (VS 2026) primary, clang-cl 23 secondary, CMake 4.4 presets, Ninja Multi-Config; VS 18 2026 generator for IDE work | 04 |
| Dependencies | vcpkg manifest mode, triplet `x64-windows-static` (static libs, static CRT), standalone vcpkg at `E:\tools\vcpkg` | 05, 06 |
| Libraries | yaml-cpp, nlohmann-json, json-schema-validator, spdlog/fmt, CLI11, glm, xxHash, Embree 4, LASzip, miniz, tl-expected, Catch2 v3, Tracy (optional) | 07 to 10 |
| Ray casting | Embree 4 (internal tasking, static) as the production back end, plus our own reference BVH for verification and as a fallback | 08 |
| RNG | Own counter-based Philox4x32-10 with keyed streams and own distributions; no `std::` distributions | 11 |
| Validation authority | The C++ core validates templates (JSON Schema draft-07 plus semantic checks). Python validates schema only and checks DOIs | 12 |
| Binaries | `cropsim_core` (static lib), `cropsim_native.dll` (C ABI), `cropsim.exe` (CLI) | 13 |
| Unity | Unity 6.3 LTS (6000.3.28f1), URP 17.3 with Render Graph, D3D12, UI Toolkit, IL2CPP for release builds and Mono for the Editor loop | 14, 15 |
| Native loading | Our own `LoadLibraryW` loader with function-pointer tables, shadow copy in the Editor, so the DLL can be rebuilt without restarting the Editor | 16 |
| Point clouds | `GraphicsBuffer` + `Graphics.RenderPrimitives` procedural splats, eye-dome lighting as a Render Graph pass. Not VFX Graph, not GameObject instancing | 17 |
| Charts | Own UI Toolkit `Painter2D` elements and an engine-free chart model | 18 |
| DOCX | DocumentFormat.OpenXml 3.5.1 (MIT) vendored with `link.xml` **[spike S4]**; fallbacks as in the plan | 19 |
| Recording | URP render requests into RenderTexture, compute pass to NV12, `AsyncGPUReadback`, ffmpeg stdin, NVENC; batchmode player without `-nographics`; GPU adapter gate **[spike S3]** | 20 |
| i18n | Own JSON string tables (EN, HU) shared by UI, DOCX and Python fallback; no Unity Localization package | 21 |
| Coordinate frames | Core: right-handed, Z up, metres. Unity: left-handed, Y up. The core can emit buffers directly in the Unity frame | 22 |
| Data | Crop templates as YAML in `data/crops/<crop>/`, with paramsets and derived variant files beside them | 23 |

---

## 1. Repository layout

The git repository is `E:\Paradicsom_fejlődés\software`. All scripts and build files refer to it through the junction **`E:\cropsim`** (ADR-02), because the real path contains `ő` and `é` and several tools (vcpkg port build systems, IL2CPP, older MSBuild tasks) misbehave on non-ASCII paths. Literature, outputs and the venv stay outside the repository.

```
E:\cropsim\                         (= E:\Paradicsom_fejlődés\software, git root)
├─ SOFTWARE_DESIGN.md  WORK_PACKAGES.md  DECISIONS.md  README.md
├─ CMakeLists.txt  CMakePresets.json  vcpkg.json  vcpkg-configuration.json
├─ .gitignore  .gitattributes  .editorconfig  .clang-format  .clang-tidy
├─ LICENSES\                        third-party licence texts + THIRD_PARTY.md (inventory, R25)
├─ cmake\                           CropsimOptions.cmake, CropsimWarnings.cmake, CropsimModule.cmake,
│                                   EmbedFile.cmake (schema → C++ header), Version.cmake (git describe)
├─ core\                            C++ static library cropsim_core
│  ├─ include\cropsim\<module>\*.hpp     public C++ headers (used by capi, cli, tests)
│  └─ src\<module>\*.cpp  *.hpp          private implementation; one directory per module (§4.1)
├─ capi\                            C ABI → cropsim_native.dll
│  ├─ include\cropsim\cropsim.h         umbrella header, includes the area headers below
│  ├─ include\cropsim\cs_*.h            one header per area: cs_base.h cs_context.h cs_debug.h cs_template.h
│  │                                    cs_sim.h cs_table.h cs_job.h cs_mesh.h cs_lidar.h cs_export.h
│  │                                    (WP-01 creates all of them; unowned ones start as reserved stubs)
│  └─ src\cs_*.cpp                      one source per area
├─ cli\src\                          cropsim.exe; main.cpp + cmd_<name>.cpp (self-registering, §6)
├─ tests\
│  ├─ cpp\<module>\*.cpp               Catch2 unit tests, one dir per core module
│  ├─ capi\*.cpp                       C ABI conformance tests (load the DLL dynamically)
│  ├─ golden\<toolchain>\*.json        determinism golden files (§10.2)
│  └─ data\                            small fixtures (mini templates, analytic LiDAR targets)
├─ data\
│  ├─ schema\                        crop_template.schema.json, run_spec.schema.json, job.schema.json,
│  │                                 scanner.schema.json, environment.schema.json, units.yaml, vocabulary.yaml
│  ├─ crops\<crop>\                  <crop>.yaml (generic template), <crop>.variants.yaml (derived),
│  │                                 paramsets\<name>.yaml (named cultivar sets)
│  ├─ sources\sources.yaml           source registry: id → citation, DOI, map id, PARAMETER_TABLE source_id
│  ├─ environments\                  chamber presets, synthetic-season sites, sample weather CSV
│  ├─ scanners\                      tls_generic.yaml, uav_generic.yaml, gantry_generic.yaml, handheld_generic.yaml
│  ├─ jobs\                          recording job files (JSON)
│  └─ i18n\                          en.json, hu.json (UI + DOCX strings)
├─ tools\py\                         Python package cropsim_tools (pyproject.toml), tests in tools\py\tests
│  └─ cropsim_tools\{template,variants,paramtable,doi,abi,crosscheck,report,lidar}\
├─ tools\dotnet\                     CropSim.Core.Tests (xUnit, net8; compiles the engine-free Unity C# sources)
├─ unity\CropSim\                    the Unity project (Assets, Packages, ProjectSettings)
│  └─ Assets\CropSim\{Native,Core,Runtime,Rendering,Recording,UI,Reports,Editor,Tests}\
├─ spikes\                           P0 throwaway projects; kept for reference, never referenced by builds
│  ├─ native_stub\  unity_recording\  unity_docx\  dotnet_docx\  unity_pointcloud\
├─ scripts\                          PowerShell 5.1 scripts (no pwsh 7 on the machine)
│  ├─ env.ps1  devshell.ps1  bootstrap.ps1  build.ps1  test.ps1  ci.ps1  deploy_native.ps1  wp_worktree.ps1
│  └─ unity\  unity_env.ps1  unity_batch.ps1  unity_build_player.ps1  unity_tests.ps1
├─ docs\                             longer technical notes (file formats, ABI reference), generated ABI docs
└─ out\                              (git-ignored) build\<preset>, install\<preset>, vcpkg_installed, test-results, logs
```

Outside the repository:

| Path | Content |
|---|---|
| `E:\Paradicsom_fejlődés\outputs\{video,stills,clouds,reports,catalogue,runs}` | Large outputs; set by `CROPSIM_OUTPUT_ROOT`, default this path |
| `E:\Paradicsom_fejlődés\literature\` | Literature; read-only for software agents. `PARAMETER_TABLE.csv` is read by `cropsim_tools.paramtable` |
| `E:\Paradicsom_fejlődés\.venv` | Project Python 3.12 venv (has PyYAML, jsonschema, pydantic, laspy+lazrs, open3d, python-docx, numpy, matplotlib) |
| conda env `lpy` | L-Py, for the engine cross-check (validation item 6) |
| `E:\tools\vcpkg` | Standalone vcpkg clone (ADR-06) |
| `E:\tools\ffmpeg-lgpl\` | LGPL ffmpeg build to be shipped with the player (Q68); the installed GPL "full" build on PATH is used for development only |

---

## 2. Toolchain and build

### 2.1 Machine facts (checked 2026-12-02)

| Tool | Location / version | Note |
|---|---|---|
| MSVC | VS 2026 Community 18.11, toolsets 14.51.36231 (default) and 14.44.35207 | Needs the dev shell for Ninja builds |
| clang-cl | `C:\Program Files\LLVM\bin` 23.1.7 (also clang-tidy, clang-format, lld-link) | **Not on PATH**; `scripts\devshell.ps1` prepends it |
| CMake | `C:\Program Files\CMake\bin` 4.4.4 (on machine PATH); generators include `Visual Studio 18 2026`, `Ninja Multi-Config` | Shells started before the install may not see it; scripts use the full path as fallback |
| Ninja | 1.11.1 from VS (dev shell only) | |
| vcpkg | VS-bundled copy exists; we use a standalone clone (ADR-06) | |
| Unity | 6000.3.28f1, Mono and IL2CPP Windows players installed | IL2CPP with MSVC 14.51 is unproven **[spike S1]** |
| ffmpeg | 9.0.1 Gyan full build on PATH, `h264_nvenc`, `hevc_nvenc`, `av1_nvenc` | GPL build: dev use only |
| Python | `.venv` 3.12.6 | |
| git / git-lfs | 2.49 / 3.6.1 | `git lfs install` once per user |

### 2.2 Dev shell

`scripts\devshell.ps1` (dot-sourced by all build scripts) does:

1. `Import-Module "C:\Program Files\Microsoft Visual Studio\18\Community\Common7\Tools\Microsoft.VisualStudio.DevShell.dll"`; `Enter-VsDevShell -VsInstallPath <that root> -SkipAutomaticLocation -DevCmdArguments "-arch=x64 -host_arch=x64"`.
2. Prepends `C:\Program Files\LLVM\bin` and `C:\Program Files\CMake\bin` to `$env:Path`.
3. Sets `$env:VCPKG_ROOT = 'E:\tools\vcpkg'`, `$env:VCPKG_DISABLE_METRICS = '1'`, `$env:CROPSIM_ROOT = 'E:\cropsim'`.
4. Is idempotent (checks `$env:CROPSIM_DEVSHELL`).

`scripts\env.ps1` holds constants only (paths of Unity, ffmpeg, Python, output root) so every script reads them from one place.

### 2.3 CMake

- `cmake_minimum_required(VERSION 3.29...4.4)`; `project(cropsim VERSION 0.1.0 LANGUAGES C CXX)`.
- `CMAKE_CXX_STANDARD 20`, `CMAKE_CXX_EXTENSIONS OFF`, `CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>"` (static CRT, matches `x64-windows-static`; ADR-05).
- `CMAKE_EXPORT_COMPILE_COMMANDS ON` (Ninja presets), used by clang-tidy.
- Each core module directory is compiled by `file(GLOB CONFIGURE_DEPENDS core/src/<module>/*.cpp)` through `cropsim_add_module(<module>)` in `cmake\CropsimModule.cmake`. Several work packages can then add files to different modules with no shared CMake edits (ADR-25). CLI commands and tests are globbed the same way.
- Compile options (in `CropsimWarnings.cmake`):
  - MSVC: `/W4 /permissive- /Zc:__cplusplus /Zc:preprocessor /utf-8 /EHsc /fp:precise /bigobj /MP`, `/WX` in CI presets; warnings 4251 and 4275 are irrelevant (no C++ across the DLL).
  - clang-cl: `/W4 -Wno-c++98-compat /utf-8 /EHsc -ffp-contract=off -fno-fast-math`, plus `-Wshadow -Wconversion` as warnings (not errors) in the first months.
  - Both: no `-ffast-math`/`/fp:fast`. FMA contraction off: MSVC does not contract by default without `/fp:contract`, clang gets `-ffp-contract=off`. This keeps results reproducible (§4.8).
- Options: `CROPSIM_WITH_EMBREE` (ON), `CROPSIM_WITH_LASZIP` (ON), `CROPSIM_WITH_TRACY` (OFF), `CROPSIM_ASAN` (OFF), `CROPSIM_WERROR` (OFF; ON in `ci-*`), `CROPSIM_BUILD_TESTS` (ON).
- Versioning: `cmake\Version.cmake` writes `cropsim/version.hpp` from `project(VERSION)` plus `git describe --always --dirty` (git called with `-c safe.directory=*` if needed) and the compiler id. The core version, ABI version, template schema version and git hash end up in every export and manifest.
- Output: `RUNTIME_OUTPUT_DIRECTORY` = `${CMAKE_BINARY_DIR}/bin/$<CONFIG>`. `cmake --install` stages `bin\cropsim.exe`, `bin\cropsim_native.dll`, `bin\cropsim_native.pdb`, `include\cropsim\*.h` and `share\cropsim\data\...` (schema, crops, sources, scanners, i18n) into `out\install\<preset>\<config>`.

### 2.4 Presets (`CMakePresets.json`, schema version 10)

| Configure preset | Generator | Compiler | Needs dev shell | Purpose |
|---|---|---|---|---|
| `msvc` | Ninja Multi-Config | cl | yes | primary everyday build, compile_commands.json |
| `clang` | Ninja Multi-Config | clang-cl (+ link.exe) | yes | secondary compiler, clang-tidy, warnings |
| `msvc-asan` | Ninja Multi-Config | cl `/fsanitize=address` | yes | memory checks (validation item 10) |
| `vs2026` | Visual Studio 18 2026, x64 | cl | no | open in the IDE, debugging the DLL under Unity |
| `ci-msvc`, `ci-clang` | inherit `msvc`/`clang` | | yes | `CROPSIM_WERROR=ON`, used by `scripts\ci.ps1` |

Common hidden base: `binaryDir ${sourceDir}/out/build/${presetName}`, `installDir ${sourceDir}/out/install/${presetName}`, `toolchainFile $env{VCPKG_ROOT}/scripts/buildsystems/vcpkg.cmake`, `VCPKG_TARGET_TRIPLET=x64-windows-static`, `VCPKG_INSTALLED_DIR=${sourceDir}/out/vcpkg_installed` (shared by all presets, so dependencies build once), `VCPKG_MANIFEST_FEATURES` from options.

Build presets: `<configure>-debug`, `<configure>-release`, `<configure>-relwithdebinfo`. Test presets of the same names run CTest with `--output-on-failure` and JUnit output to `out/test-results/<preset>.xml`.

**Release flags.** `/O2 /Ob2 /DNDEBUG` plus `/Zi` with `/DEBUG /OPT:REF /OPT:ICF`, so PDBs always exist (needed for crashes inside Unity). No LTO in the first phases (static vcpkg libs and clang-cl/MSVC mixing).

### 2.5 vcpkg manifest

`vcpkg-configuration.json` pins `default-registry` to the builtin registry at a fixed `baseline` commit, recorded when WP-01 clones vcpkg. `vcpkg.json`:

| Port (version at baseline, 2026-12) | Licence | Use | Features |
|---|---|---|---|
| `yaml-cpp` 0.9.0 | MIT | YAML templates, scenario, scanner and environment files | |
| `nlohmann-json` 3.12.0 | MIT | JSON everywhere (run spec, diagnostics, manifests) | `diagnostics` in Debug |
| `json-schema-validator` 2.4.0 (pboettch) | MIT | JSON Schema **draft-07** validation inside the core | |
| `spdlog` 1.17.0 + `fmt` 12.2.1 | MIT | logging, formatting | spdlog uses external fmt |
| `cli11` 2.7.2 | BSD-3-Clause | CLI parsing | |
| `glm` 1.0.3 | MIT | vector math for geometry (double and float) | |
| `xxhash` 0.8.4 | BSD-2-Clause | state hashes, template hash (XXH3-128) | |
| `embree` (4.x, 4.5.0 in the current port) | Apache-2.0 | LiDAR ray casting | `geometry-triangle`, `geometry-instance`, `filter-function`, `ray-mask`; **not** `tasking-tbb` (internal tasking, no TBB DLL) |
| `laszip` 3.5.0 | Apache-2.0 (relicensed from LGPL in 2022) | LAS 1.4 and LAZ export | |
| `miniz` | MIT | zipped run bundles | |
| `tl-expected` | CC0-1.0 | `Expected<T, Error>` (C++23 `std::expected` not required yet) | |
| `catch2` 3.16.1 | BSL-1.0 | unit tests | feature `tests` |
| `tracy` 0.15 | BSD-3/BSD-2/MIT | optional profiler | feature `profiling` |

Not used: Eigen (MPL-2.0; glm covers our needs), TBB, Boost, OpenSSL, CPlantBox (GPL-3.0), HELIOS++ (GPL/LGPL; external reference tool only), exprtk (we need a tiny expression language only, §4.10).

---

## 3. Units, frames, identifiers

- **Units inside the core:** SI with metres, kilograms, seconds and days, `degC` for temperature, `degC_day` for thermal time, radians internally (degrees in files). The template loader converts every value through `data/schema/units.yaml` (unit symbol → SI factor and offset; `degF_day` → `degC_day` divides by 1.8) and keeps the original value and unit in the provenance record (R8).
- **Frames:** core world frame is right-handed, Z up, origin at the soil surface under the seed, X towards the first scan position by convention. Unity frame is left-handed, Y up. Mapping: `(x, y, z)_core → (x, z, y)_unity`, triangle winding reversed. Mesh and point requests take `cs_frame` (`CS_FRAME_CORE` or `CS_FRAME_UNITY`), so Unity receives buffers it can upload without touching them. Exports (PLY, LAS, OBJ, glTF) are always written in the core frame, except glTF, which is Y-up by specification and converted on write.
- **Identifiers:** `OrganId` is a 32-bit index, dense, assigned in birth order, never reused within a run. `OrganClass` is a 16-bit enum (stem internode, petiole, rachis, leaflet, blade, sheath, root segment, stolon, tuber, flower, petal, anther cone, fruit, kernel, tassel branch, silk, ...). `AxisOrder` is 8-bit. String ids from the template (axis ids, root class ids) are interned to 16-bit ids at load time.

---

## 4. Core library (`cropsim_core`)

### 4.1 Module map

Namespaces follow directories: `cropsim::<module>`.

| Module dir | Responsibility | Depends on |
|---|---|---|
| `foundation` | `Status`, `Error`, `Expected`, logging, versions, hashing, RNG, thread pool, memory budget, file I/O helpers, UTF-8 path helpers | none |
| `units` | Unit table, quantity parsing, conversion | foundation |
| `template` | YAML/JSON loading, schema validation, semantic checks, overrides (scenario options, paramsets), typed `CropTemplate`, template hash, diagnostics | foundation, units |
| `environment` | Chamber presets, synthetic season (sine-fitted daily Tmin/Tmax from site climatology, astronomical day length from latitude and day of year), weather CSV with optional water and N stress indices, `DayWeather` | foundation, units |
| `phenology` | Development clocks (linear, beta, log rate law), daily integration methods, process clock set, BBCH stage machine, triggers, event bus | environment, template |
| `plant` | Organ graph (append-only static descriptors), dynamic per-day state columns, `DayFrame`, day store, interpolation, state hash | foundation |
| `lsystem` | Parametric, stochastic, context-sensitive rewriting engine, small expression language, turtle → organ graph | plant, foundation |
| `organs` | Organ modules: phytomer axis, sympodial unit, compound leaf, grass leaf, root system (CRootBox-style classes), stolon, tuber, cyme/truss, tassel, ear, flower, fruit, management events | plant, phenology, template |
| `models` | Variant implementations F (strict fractal, anchored and free), B (botanical), S (source-sink), the organ-group composite, the `IGrowthModel` interface | organs, lsystem |
| `sim` | `Simulation` (run spec → daily loop → day store), ensemble runner, run bundle read/write | all above |
| `geometry` | Generalised cylinders, leaf surfaces, superellipsoids, flower parts, LOD, instancing table, mesh assembly per day, frame conversion | plant, template |
| `metrics` | Counts, areas, heights, depths, volumes, masses, yield organ stats, box-counting (2D projections and 3D voxels, scale range and R²), lacunarity, Horton-Strahler, Fitter index, time series, ensemble statistics | plant, geometry |
| `lidar` | Scanner models, trajectories, beam sub-rays, ray-cast back ends, returns, intensity, noise, registration error, below-ground modes, plot instancing, point buffers | geometry, foundation |
| `io` | Organ table CSV/JSON, RSML, OBJ, glTF, PLY, LAS/LAZ, CSV clouds, manifest writer | all data producers |

Rule: dependencies only go down this table. `sim` is the only module that knows all others. No module may include Windows headers except `foundation/platform_win.cpp` (Linux build in P10, Q70).

### 4.2 Error handling and logging

- Inside the core, recoverable failures return `Expected<T, Error>`. `Error` = {`ErrorCode code` (maps 1:1 to `cs_status`), `std::string message`, `std::vector<Diagnostic> details`}. `Diagnostic` = {severity, JSON pointer or template path, message key, English message, args}. Diagnostics are what the UI shows for a broken template.
- Exceptions are allowed inside the core (`std::bad_alloc`, contract violations in Debug) and are caught at the C ABI and CLI boundaries.
- Assertions: `CS_ASSERT(cond)` is active in Debug and RelWithDebInfo and logs plus aborts. `CS_CHECK(cond, code, msg)` is always active and returns an `Error`.
- Logging: spdlog with one logger per module (`cropsim.template`, `cropsim.lidar`, ...). Sinks: rotating file (`<log dir>/cropsim_core.log`, 10 MB × 5), stderr in the CLI, and a callback sink for the C ABI. Levels: trace, debug, info, warn, error, critical. The run spec can set per-module levels. Log lines carry the run id (first 8 hex digits of the state seed hash).

### 4.3 Crop template

**Files.** `data/crops/<crop>/<crop>.yaml` holds the generic template. `paramsets/<name>.yaml` holds named cultivar sets (tomato 'Counter', 'Calypso', 'Merlice'; potato 'Bintje'; maize modern hybrids, as plan §2.2). `<crop>.variants.yaml` holds the derived variant parameter blocks written by the Python derivation step. All are YAML 1.2, UTF-8, LF line endings.

**Schema.** `data/schema/crop_template.schema.json`, JSON Schema draft-07 (the C++ validator supports draft-07 only; Python `jsonschema` uses `Draft7Validator`). `schema_version` follows the plan (`0.3`, then `1.0` at P3). The schema has the blocks of plan §2.2 plus `sources`, `i18n` labels, `scenario_options`, `model_variants`, `biomass`, `optics`, `physiology` (variant S), `management_events` and `stress_response`.

**Value records.** Every numeric or categorical leaf value is a record:

```yaml
phyllochron:
  v: 32.5               # central value in the stated unit (scalar, string, bool or list)
  unit: degC_day        # from units.yaml; "1" for dimensionless, "count" for counts
  min: 29               # optional range
  max: 48
  dist: {type: triangular}     # fixed | uniform | normal{sd} | lognormal{sdlog} | triangular | discrete{p:[...]} | empirical{values:[...]}
  base_temp: {v: 4, unit: degC}  # any nested qualifier is itself a record
  src: [tomato-038]     # ids in sources.yaml; map ids where mapped
  rows: ["tomato-038:p5", "tomato-038:p14"]   # optional pointers into PARAMETER_TABLE.csv (source_id:page)
  conf: M               # evidence flag (below)
  note: "cultivar 'Merlice'; range across cultivars and fits"
```

`conf` uses the plan's v0.3 flags exactly: `M` (read in a mapped paper; needs `src` naming a map id), `L` (located at snippet level; needs `src`), `E` (estimate), `?` (gap; `v` may be null, and the model must use a declared fallback or refuse), `D` (design decision). `PARAMETER_TABLE.csv` confidences `L`, `L?` and `D` (page read, uncertain read, derived) map to `M`, `M` plus `note: uncertain read`, and `M` plus `note: derived: <formula>`. Validation rules: `M` and `L` without `src` fail; `?` with a non-null `v` warns; a `src` id missing from `sources.yaml` fails.

**Labels.** Every user-facing label is `{en: ..., hu: ...}`. Missing `hu` is a warning, and the UI falls back to English.

**Position rules.** Stored as strings in the controlled vocabulary of plan §2.1 (`axillary(main_stem, 1..12)`) and parsed by the loader into a typed `PositionRule`. The grammar is in `data/schema/vocabulary.yaml`, and the Python side uses the same file.

**Override paths.** Scenario options and paramsets override values through **template paths** that address list elements by `id`, not by index: `axes[main_stem].phytomer_count`, `inflorescences[truss].flowers_per_inflorescence`. The loader resolves them to JSON pointers after loading, so reordering a list never breaks an override. An override replaces the whole record and must carry its own `src` and `conf`.

**Load pipeline (core).**

1. Read YAML (yaml-cpp) or JSON; convert to `nlohmann::json`, keeping line and column per node in a side table for diagnostics.
2. Validate against the embedded schema (the schema file is compiled into the DLL by `cmake\EmbedFile.cmake`, so the app needs no data directory to validate).
3. Resolve `sources`, intern ids, parse position rules.
4. Apply overrides in a fixed order: generic template → paramset → scenario option values (in the template's declared option order) → run-spec ad-hoc overrides (developer use, flagged in every export).
5. Semantic checks (plan §2.1 examples and more): yield location consistent with its bearer; every inflorescence attached by a valid rule; `requires_pollination` points at an inflorescence; node ranges within phytomer counts; units dimensionally correct for the field (the schema annotates each field with its dimension); stage triggers refer to existing modules and events; scenario option values only touch existing paths; `model_variants` entries have their derived blocks.
6. Unit normalisation to SI.
7. Build the typed `CropTemplate` (immutable, shared by all simulations of that template, `std::shared_ptr<const CropTemplate>`).
8. Template hash = XXH3-128 over the canonical JSON (sorted keys, normalised numbers) of the **effective** template after step 4. It goes into every export.

**Python side.** `cropsim_tools.template` checks the schema only (shared schema file), cross-checks `src` ids, DOIs (Crossref and OpenAlex, generic User-Agent, no e-mail; plan Q18) and matches records to `PARAMETER_TABLE.csv` rows by its `template_field` column. Semantic validation is delegated to `cropsim validate --json` (ADR-12).

### 4.4 Run spec and scenario

A **run spec** (JSON, `data/schema/run_spec.schema.json`) fully determines a simulation. It is the input to `cs_sim_create`, to `cropsim run` and to run bundles.

```json
{
  "run_spec_version": 1,
  "template": {"path": "data/crops/tomato/tomato.yaml"},
  "paramset": "generic",
  "scenario": {"growth_habit": "indeterminate", "growing_system": "greenhouse_trellised",
               "propagation": "transplanted", "truss_limit": 7, "fruit_type": "round", "harvest": "remove_ripe",
               "management": {"side_shoot_removal": true, "leaf_removal": true, "truss_pruning": false, "topping": false},
               "plant_context": "in_stand"},
  "environment": {"source": "chamber", "preset": "greenhouse_20C_14h"},
  "clocks": {"tomato.default": "de_koning_lnT", "daily_integration": "sine"},
  "model": {"default": "B", "groups": {"roots": "F"}, "fractal_mode": "anchored"},
  "seed": 42,
  "run_length": {"until": "senescence_complete", "max_days": 400},
  "outputs": {"geometry_lod_max": 0},
  "log_levels": {"default": "info"}
}
```

The template may also be given inline (`{"inline": {...}}`) or by hash from a run bundle. Option ids and values are the template's own (`scenario_options[].id`). The loader rejects unknown options.

### 4.5 Environment

- `ChamberPreset`: constant Tmin, Tmax, day length, optional light (PAR, for variant S).
- `SyntheticSeason`: site (latitude, longitude, elevation), sowing date, monthly climatology of Tmin/Tmax/radiation, interpolated by a periodic spline. Day length from the astronomical formula (Forsythe et al. 1995 CBM model) with a civil-twilight setting.
- `WeatherFile`: CSV with header `date,tmin_c,tmax_c[,day_length_h][,rad_mj_m2][,water_stress][,n_stress]`. Stress indices in [0, 1], 1 = no stress. They scale expansion (all variants) and assimilation (variant S) through `stress_response` in the template. No soil water balance (non-goal).
- Output per day: `DayWeather {date, doy, tmin, tmax, tmean, day_length_h, radiation?, water_stress, n_stress}`.

### 4.6 Phenology: clocks, stages, events

**Rate functions** (`phenology/rate_function.hpp`), each `double rate(double T, const RateContext&)` per unit time, integrated per day:

| Form | Parameters | Notes |
|---|---|---|
| `LinearAboveBase` | `t_base`, optional `t_opt` plateau, optional `t_ceiling` (linear decline to zero) | thermal time; default for potato and maize processes |
| `Beta` (Yin et al. 1995) | `t_base`, `t_opt`, `t_ceiling`, shape `c` | potato-074 parameters |
| `LogRateLaw` | `a + b·ln(T) + c·X`, with covariate `X` (for example truss number A) and lower clamp 0 | de Koning: `FR = -0.296 + 0.1454 ln T - 0.0010 A` |
| `Table` | piecewise-linear table | fallback for odd published forms |

**Daily integration methods:** `mean` (rate at (Tmin+Tmax)/2), `sine` (24 hourly temperatures from a single sine between Tmin and Tmax, rate averaged), `triangle`. The method is part of the run spec and stored in every export (plan §4).

**Process clocks.** A `ClockSet` holds one `DevelopmentClock` per process named in the template (`tomato.truss_appearance`, `tomato.leaf_initiation`, `tomato.fruit_growth`, `maize.leaf_appearance`, `potato.sprout`, ...). Each clock keeps its accumulated state, its rate function, and optional per-instance sub-clocks (each tomato truss has its own fruit-growth clock). Clocks advance once per day, before triggers.

**Stage machine.** Stages from `phenology.stages`: BBCH code, alias codes, trigger (`thermal_time`, `development_fraction`, `leaf_number`, `organ_count`, `photoperiod`, `event`, `day`), `modules_on`, `modules_off`. Several tracks may run in parallel (potato tubers next to flowering; tomato per-truss 3-digit codes). The stage calendar (stage → first day) is recorded.

**Events.** A typed event bus: `StageReached`, `OrganCreated`, `OrganRemoved` (management), `Pollinated`, `TuberInduced`, `Harvested`, `RunEndRequested`. Modules subscribe; events raised on day d are delivered on day d in raise order (deterministic).

### 4.7 Plant state, day store, interpolation

- **Static organ descriptors** (append-only, created at organ birth, never changed): id, class, parent id, attachment (node index, side, phyllotactic angle, insertion angle), axis id and order, birth day, organ-group (shoot, leaves, inflorescence, roots, storage, fruit), variant tag (F/B/S), shape parameters (record of floats from the organ module), RNG key. A removed organ gets a death day, not a deletion.
- **Dynamic state**, per day, columnar (`DayFrame`): for organs alive that day, `length`, `width_or_diameter`, `bend_angle`, `azimuth_offset`, `maturity` (0..1, drives colour state), `mass_dry`, `flags` (alive, senescent, harvested, pollinated). Root and stolon polylines are append-only node lists with birth day per node, so a day's root system is a prefix of each list.
- **Day store:** all `DayFrame`s of the run are kept (plan §4: scrubbing never re-simulates). Memory is tracked. If a run exceeds its budget (default 4 GB per simulation, set in the context), frames older than the current window are delta-compressed against the previous frame (XOR of float bits + zero-run encoding). Decompression stays below a few ms per day. Never evicted.
- **Interpolation (Q47):** `state_at(d + f)` blends dynamic columns of days d and d+1 linearly. Organs born on d+1 start at size zero at f = 0; organs removed on d+1 shrink or fade by flag. Geometry generation takes this blended state, so interpolation needs no special geometry code. Charts and tables use whole days only.
- **State hash:** XXH3-128 over the static descriptors and the day's dynamic columns in canonical order. It is computed per day and recorded in the time series, giving determinism tests and golden files (§10.2).

### 4.8 Deterministic randomness

- Generator: **Philox4x32-10** (Salmon et al. 2011), own implementation (~100 lines), checked against the Random123 known-answer vectors in unit tests.
- **Keyed streams:** `Stream s = rng.stream(StreamKey{run_seed, module_tag, entity_id})`. The key is hashed (SplitMix64 chain) into the Philox key; the counter holds (day, draw index). Each module, organ and pulse therefore draws from its own stream. Adding a module, changing thread scheduling or reordering organ processing does not shift other draws (plan §4, determinism).
- **Distributions:** own implementations (uniform double from 53 bits, normal by Box-Muller with cached pair, lognormal, triangular, truncated normal by rejection with a fixed cap, discrete by alias table, Poisson by inversion for small means). `std::` distributions are banned (their output differs between MSVC STL and other libraries).
- **Reproducibility contract:** bit-identical results for the same binary, run spec and template hash. Across MSVC and clang-cl, topology (organ ids, classes, parents, birth days, counts) must be identical and continuous state must agree within 1e-9 relative. Differences come only from libm (`log`, `sin`, `cos`, `exp`, `pow`). Golden files are therefore stored per toolchain (§10.2).

### 4.9 Model variants (F, B, S), organ groups, anchors

```cpp
namespace cropsim::models {
enum class Variant : uint8_t { F, B, S };
enum class FractalMode : uint8_t { Anchored, Free };
enum class OrganGroup : uint8_t { Shoot, Leaves, Inflorescence, Roots, Storage, Fruit, Count };

struct ModelContext {               // read-only per run
  const template_::CropTemplate& tpl;
  const VariantParams& params;      // from <crop>.variants.yaml for this variant
  FractalMode fractal_mode;
  foundation::RngFactory& rng;
};

class IOrganGroupModel {            // one per organ group; a plant may mix variants per group (Q51)
 public:
  virtual ~IOrganGroupModel() = default;
  virtual Variant variant() const = 0;
  virtual OrganGroup group() const = 0;
  virtual void initialise(const ModelContext&, plant::PlantBuilder&) = 0;
  virtual void step(const DayContext&, plant::PlantBuilder&, phenology::EventBus&) = 0;
  virtual void demand(const DayContext&, const plant::PlantView&, CarbonDemand&) const {}   // used by S
  virtual void apply_allocation(const CarbonAllocation&, plant::PlantBuilder&) {}          // used by S
};

class PlantModel {                  // composite; owned by Simulation
 public:
  static Expected<PlantModel> build(const ModelContext&, const VariantAssignment&);
  void step(const DayContext&, plant::PlantBuilder&, phenology::EventBus&);   // fixed group order
};
}
```

- **Order within a day:** environment → clocks → stage triggers → events of yesterday's management → each organ group `step` in fixed order (Shoot, Leaves, Inflorescence, Fruit, Storage, Roots) → if any group runs S: carbon loop (assimilation from leaf area and light, maintenance respiration, sink demands, allocation) → `apply_allocation` → state commit → metrics → state hash.
- **Variant B** uses the organ modules (§4.10) with template distributions.
- **Variant F** uses the L-system engine with productions from `<crop>.variants.yaml`. Anchored mode: yield organs and inflorescences are placed by the template's position rules and counts, and the self-similar rule fills the rest. Free mode: no anchors, labelled `free_fractal` in every export (Q50). Organs that are not self-similar (maize culm, kernel lattice) report the trivial dimension instead of invented recursion. Sub-variant F2 (IFS attractor point sets) produces point-set "organs" that the geometry module renders as points; they are excluded from LiDAR unless meshed.
- **Variant S** wraps B per crop with a carbon module: reduced TOMGRO/TOMSIM for tomato (tomato-056, tomato-072), LINTUL-POTATO balance for potato (potato-032, potato-033), GreenLab for maize (shared-050). Light interception is a big-leaf Beer-Lambert estimate from leaf area per ground area in the in-stand context, or a voxel shading estimate for the isolated context (later). Mass becomes carbon-balanced. F and B mass stays geometry-derived and labelled "potential" (R29).
- **Mixed plants:** `VariantAssignment {default, per_group overrides}`. Groups communicate only through the plant graph and events. Exports mark mixed plants (plan §3.6).

### 4.10 L-system engine and organ modules

- **Modules:** symbols with up to 8 double parameters, stored as a flat array of `{symbol id, param offset, param count}`.
- **Productions:** `pred : cond -> succ` with probability, left and right context (with an ignore set), parameter expressions. The expression language is our own: arithmetic, comparison, `&&`, `||`, `min`, `max`, `exp`, `log`, `sin`, `cos`, `sqrt`, `pow`, `clamp`, `rand_uniform(a, b)`, `rand_normal(m, s)` on the module's stream, plus named template constants. It is parsed by a Pratt parser and compiled to a small stack bytecode.
- **Derivation** is parallel rewriting per step. The step count comes from the clock schedule (variant F: derivation depth rises with thermal time). Timed growth inside a step uses dynamic state, not re-derivation.
- **Turtle interpretation** produces organ graph nodes, not geometry. Variants F and B therefore share geometry, LiDAR and metrics.
- **Organ modules (variant B)** are C++ classes with an `OrganModule` interface (`on_enable`, `step`, `on_event`). The `solanum` set (compound leaf, sympodial shoot rule, cymose inflorescence, five-part flower, berry, adventitious rooting) is shared by tomato and potato with different parameters (Q42). The registry maps template module names to factories, and the template's `modules_on/off` switch them.

### 4.11 Simulation, ensembles, run bundles

- `Simulation::create(run_spec, ctx)` → load template (cached by path + mtime + hash) → build environment and clocks → build `PlantModel` → day 0.
- `run_to(day)` advances, filling the day store. `run_until(predicate)` handles senescence-complete, truss limit, stage or `max_days`.
- **Ensembles:** `Ensemble::run(run_spec, seeds)` runs N simulations in parallel on the context's thread pool (one simulation per task, each single-threaded inside), keeps their metric time series only (not geometry), and computes per-day mean, sd, min, max, n and the 5/50/95 % quantiles. 30 seeds is the default (Q13). The canonical seed for the hero video is `run_spec.seed`.
- **Run bundle** (`*.csrun` directory, or `*.csrun.zip` via miniz): `manifest.json` (run spec, effective template hash, core and ABI versions, git hash, compiler, seed, date, state hash of the last day), `template.effective.json`, `organs.static.bin`, `frames.bin` (chunked DayFrames, own format documented in `docs/formats/run_bundle.md`), `metrics.csv`, `stages.csv`, optional `view.json` (Unity view, style and camera, written by C#), optional `ensemble.csv`. Loading verifies the template hash and either uses the stored frames or re-simulates and checks the final state hash.

### 4.12 Geometry

- **Primitives:** generalised cylinders along polylines with parallel-transport frames (stems, petioles, rachises, roots, stolons, silks), with radius from dynamic state and tip taper; leaf surfaces from outlines (Gielis superformula, spline, lobed outline from the tomato-013 11-leaflet template) or width functions (grass blades, Prévot), with midrib curvature and margin undulation; superellipsoids (fruits, tubers, kernels); flower parts (petal surfaces, anther cone, sepals) only at LOD0 (Q26).
- **LOD:** LOD0 full detail (floral organs, leaf lobes, 12-16 sides per cylinder); LOD1 (6-8 sides, simplified outlines, no petals); LOD2 (4 sides, leaflets as quads, kernels as instancing only). The quality tiers (Q46) map to LOD sets: workstation 0/1, integrated graphics 1/2.
- **Instancing table:** repeated organs (kernels, flowers, fruits at the same shape class, berries, tubers) are emitted as `(prototype mesh id, float3x4 transform, organ id)`. Unity draws them with `Graphics.RenderMeshIndirect`. Leaves are regular meshes because their shapes vary.
- **Vertex format** (40 bytes; matches a Unity `VertexAttributeDescriptor[]` one to one):

| Offset | Attribute | Type | Unity attribute |
|---|---|---|---|
| 0 | position | float32 × 3 | Position |
| 12 | normal | float32 × 3 | Normal |
| 24 | uv | float32 × 2 | TexCoord0 |
| 32 | organ index, packed (class:10, order:4, maturity:8, flags:10) | uint32 × 2 | TexCoord1 (UInt32 × 2) |

- **Submeshes** per material class (stem, leaf, root, flower, fruit, tuber, kernel, soil-contact). Styles (§7.6) map material classes to materials.
- Geometry is generated per (day or fractional day, LOD, frame) on worker threads, cached in an LRU by memory budget, and handed out through leased buffers (§5.4).
- **Soil:** a ground disc mesh with a cutaway mask parameter. Display modes (opaque with cutaway, glass, off) are Unity material choices. The LiDAR below-ground modes use their own logic (§4.14).

### 4.13 Metrics and statistics

- **Per day (time series table):** organ counts by class, leaf area, plant height, rooting depth and lateral spread, stem length, volume and dry mass by organ group, yield organ count, size distribution and mass, thermal time per clock, BBCH stage, stress indices, box-counting dimensions (shoot and roots; 2D projections on XZ, YZ and XY, 3D voxels) with scale range, R² and grid-offset spread (Bouda et al. 2016), lacunarity, Horton-Strahler bifurcation and length ratios, Fitter topological index, and for variant F the analytic similarity dimension `ln N / ln(1/r)` with the fit residual.
- **Box counting:** box sizes from 2 × the finest organ diameter up to the plant extent, geometric series with ratio 2^(1/4). Regression on the linear range is chosen by maximal R² with at least 1 decade (settings from shared-040 and shared-063). Ten random grid offsets give the mean and spread. Point-cloud input uses the same code path (D_box_lidar).
- **Statistics:** per run and across seeds: mean, sd, min, max, n, quantiles. Values at named stages and at the end. The variant comparison table (plan §3.6) is produced in the core, so the CLI and the app give identical numbers.
- **Validation hooks:** template assertions (plan §7 item 1) and plausibility ranges (read from the template's `validation_ranges`, which the Python tooling fills from `PARAMETER_TABLE.csv` rows tagged `validation_ranges`) are evaluated by `metrics::Validator` and reported as a table.

### 4.14 LiDAR simulator

**Scanner models** (`data/scanners/*.yaml`, `scanner.schema.json`):

| Type | Platform and deflection | Key parameters |
|---|---|---|
| `tls` | Tripod at positions, spherical raster (azimuth × elevation steps) over a region of interest | positions[], height, angular step, FOV, PRF |
| `uav` | Straight-line trajectory (multiple legs), line scanner with oscillating or rotating deflection | altitude, speed, legs, PRF, scan angle, scan frequency |
| `gantry` | Linear rail at close range, nadir line scanner | rail start/end, height, speed, PRF, line FOV |
| `handheld` | Walked path (spline around the plant) with a rotating head; trajectory noise | path, speed, head rotation, trajectory jitter sd |

Common: wavelength (532, 905, 1064, 1550 nm), beam divergence (1/e²), sub-ray rings `beam_sample_quality` (HELIOS++ scheme: central ray plus ⌊2πi⌋ rays on ring i, Gaussian power weights `exp(-2r²/w²)`), range accuracy sd, angular jitter sd, dropout probability, detection threshold, max returns, range resolution, return detection method, registration error sd (translation, rotation) per position.

**Pipeline per pulse:**

1. Generate pulse origin and direction from platform and deflector state at pulse time t, add angular jitter, and generate the sub-ray directions inside the divergence cone.
2. Cast each sub-ray to its **first hit** (opaque Lambertian surfaces; HELIOS++ semantics: multiple returns come from different sub-rays hitting at different ranges). The hit records range, triangle id → organ id, class, axis order, incidence cosine and material reflectance at the scanner wavelength (template `optics`, linearly interpolated over wavelength; the soil has its own entry).
3. Return detection, two methods:
   - `range_grouping` (plan §6.5 default): sort sub-ray hits by range; split groups at gaps > range resolution; group power = Σ w_k · ρ_k · cos θ_k / r_k²; groups under the detection threshold dropped; up to `max_returns`.
   - `waveform_peaks` (HELIOS++-like, more faithful): each sub-ray adds a pulse shape `P(t) = I (t/τ)² e^{-t/τ}` (τ = pulse length / 1.75) into a binned waveform; returns are local maxima above threshold. The waveform is internal only (no full-waveform export, plan non-goal).
4. Return position is at the group's power-weighted mean range along the central ray, plus Gaussian range noise; the label is the dominant organ (highest power share), with the mixed-label fraction stored.
5. Intensity: power scaled to 16-bit with a per-scanner gain; the formula and constants go in the export header.
6. Per-position rigid registration error, if enabled, is applied to all points of that position.

**Ray-cast back ends** (`lidar/raycaster.hpp`):

```cpp
class IRayScene {
 public:
  virtual ~IRayScene() = default;
  virtual void intersect_first(std::span<const Ray> rays, std::span<Hit> hits) const = 0;   // thread-safe
};
std::unique_ptr<IRayScene> make_embree_scene(const SceneGeometry&, const RayOptions&);    // production
std::unique_ptr<IRayScene> make_reference_scene(const SceneGeometry&);                    // own binned-SAH BVH, double precision
```

Embree scenes use `RTC_SCENE_FLAG_ROBUST`, `RTC_BUILD_QUALITY_HIGH` and one instance per plant (plot mode). Ties at equal t are broken by the smaller primitive id in both back ends, so results agree. The reference back end is used by the analytic-target tests and by `--raycaster reference`.

**Below-ground modes (Q56):** `none` (soil surface is an occluder, below-ground organs not in the scene), `see_through` (soil removed, roots and tubers in the scene, every point flagged `fiction=1`), `excavated` (plant lifted by a set height with roots hanging, soil removed).

**Plot instancing (Q57):** a plot of N × M plants, each its own simulation with seed `base_seed + k`, placed on a jittered grid. Only the target plant keeps full labels; neighbours are labelled with their plot index.

**Parallelism and determinism:** pulses are processed in fixed blocks of 4096 on the thread pool. Noise uses the stream keyed by (scan seed, position, pulse index), so results do not depend on thread count. Output order is by pulse index.

**Point record** (core, 48 bytes): `double x, y, z; float intensity; uint8 return_number, number_of_returns, scanner_id, flags; float scan_angle; double gps_time; uint32 organ_id; uint16 organ_class; uint8 axis_order; uint8 mixed_fraction_q; uint16 day`. The display buffer for Unity is separate (§7.5): `float3 position (Unity frame) + uint32 packed attribute` = 16 bytes.

**Exports:** PLY binary little-endian with all attributes as properties; LAS 1.4 point format 6 with extra bytes (organ_id u32, organ_class u16, axis_order u8, day u16, mixed_fraction u8, fiction u8) and a WKT-free local CRS note; LAZ through LASzip; CSV for clouds under 1 M points. Every file carries a header block (PLY comments, LAS VLR with JSON) holding the scanner configuration, the run manifest and the limits statement (plan §6.5). Time series: one file per day plus an index JSON.

### 4.15 Threading inside the core

- One `ThreadPool` per `cs_context` (default `hardware_concurrency() - 2`, here 46 threads; configurable). Work-stealing deques; `parallel_for` with fixed chunking so results never depend on the thread count.
- Embree uses its internal tasking. We call `rtcCommitScene` from inside a pool task (allowed with internal tasking) and limit Embree's threads through the device config `threads=N`.
- A `Simulation` is single-threaded in its daily step. Geometry generation, LiDAR scans, box counting and ensembles use the pool.
- Long operations run as `Job`s with progress (0..1), cancellation token and completion status.

---

## 5. C ABI (`cropsim_native.dll`)

### 5.1 Rules

- Pure C11 headers, `extern "C"`, `CS_API` = `__declspec(dllexport/dllimport)`, `CS_CALL` = `__cdecl` (x64 has one convention; the macro keeps it explicit for the C# function pointer type).
- All functions return `cs_status` (`typedef int32_t cs_status;`), except `cs_abi_version`, `cs_build_info`, `*_destroy` and `cs_lease_release` (`void` or a plain value).
- **No C++ types, no exceptions, no ownership transfer of CRT memory.** Every exported function body is wrapped in `CS_GUARD_BEGIN/END`, which catches everything, maps it to a status and stores the message in a thread-local last-error buffer.
- **Opaque handles:** `cs_context`, `cs_sim`, `cs_scan`, `cs_job`, `cs_ensemble`. Handles carry a magic number and generation; a stale or foreign handle returns `CS_E_INVALID_HANDLE`, not a crash (validation item 10).
- **Extensible structs:** every input and output struct starts with `uint32_t struct_size`; the core accepts smaller sizes from older callers and fills only what fits.
- **Strings:** UTF-8, null-terminated, borrowed for the call. Strings returned by the core come through caller buffers (`char* buf, size_t cap, size_t* needed`) or as leased buffers.
- **Versioning:** `cs_abi_version()` returns `(major << 16) | minor`. The C# loader requires an equal major and core minor ≥ binding minor. ABI 0.x may break freely until P4; from ABI 1.0 (P4) only additive changes within a major. `cs_build_info()` returns a static JSON string (core version, ABI version, schema versions, git hash, compiler, build type, enabled features).

### 5.2 Status codes

`CS_OK 0`, `CS_E_INVALID_ARGUMENT 1`, `CS_E_INVALID_HANDLE 2`, `CS_E_VALIDATION 3` (details via `cs_get_diagnostics`), `CS_E_IO 4`, `CS_E_NOT_FOUND 5`, `CS_E_OUT_OF_RANGE 6`, `CS_E_BUSY 7`, `CS_E_CANCELLED 8`, `CS_E_VERSION_MISMATCH 9`, `CS_E_OUT_OF_MEMORY 10`, `CS_E_NOT_IMPLEMENTED 11`, `CS_E_BUFFER_TOO_SMALL 12`, `CS_E_INTERNAL 99`.

### 5.3 Wave-1 subset (frozen now; implemented by WP-01 and mirrored by the WP-03 stub)

```c
/* cs_base.h */
typedef int32_t cs_status;
#define CS_ABI_VERSION_MAJOR 0
#define CS_ABI_VERSION_MINOR 1
CS_API uint32_t    CS_CALL cs_abi_version(void);
CS_API const char* CS_CALL cs_build_info(void);                       /* static JSON, never freed */
CS_API cs_status   CS_CALL cs_last_error_message(char* buf, size_t cap, size_t* needed);

/* cs_context.h */
typedef struct cs_context cs_context;
typedef void (CS_CALL *cs_log_fn)(void* user, int32_t level, const char* logger, const char* message);
typedef struct cs_context_desc {
  uint32_t struct_size;
  uint32_t worker_threads;       /* 0 = default */
  const char* log_dir;           /* UTF-8, may be NULL */
  int32_t log_level;             /* 0 trace .. 5 critical */
  uint64_t memory_budget_bytes;  /* 0 = default */
} cs_context_desc;
CS_API cs_status CS_CALL cs_context_create(const cs_context_desc* desc, cs_context** out);
CS_API void      CS_CALL cs_context_destroy(cs_context* ctx);          /* joins all threads */
CS_API cs_status CS_CALL cs_set_log_callback(cs_context* ctx, cs_log_fn fn, void* user);

/* cs_debug.h : spike support, kept as a permanent test hook */
typedef struct cs_buffer_view {
  uint32_t struct_size;
  uint32_t element_size;         /* bytes per element */
  uint64_t element_count;
  const void* data;              /* valid until cs_lease_release(lease) */
  uint64_t lease;
} cs_buffer_view;
typedef struct cs_point_xyzc { float x, y, z; uint32_t rgba; } cs_point_xyzc;     /* 16 bytes */
CS_API cs_status CS_CALL cs_debug_make_points(cs_context* ctx, uint64_t count, uint64_t seed,
                                              int32_t frame, cs_buffer_view* out); /* points on a fractal fern-like IFS */
CS_API cs_status CS_CALL cs_debug_log(cs_context* ctx, int32_t level, const char* message, int32_t from_worker_thread);
CS_API void      CS_CALL cs_lease_release(cs_context* ctx, uint64_t lease);
```

`cs_debug_log(..., from_worker_thread=1)` raises the log callback from a pool thread; the spike uses it to prove that callbacks from foreign threads are safe in Mono and IL2CPP.

### 5.4 Full ABI shape (later waves; names fixed now, details per WP)

| Header | Functions |
|---|---|
| `cs_template.h` | `cs_template_validate(ctx, path_or_json, diag_buf, cap, needed)` (diagnostics JSON), `cs_template_options(ctx, path, paramset, json_buf, cap, needed)` (scenario options, paramsets, variants and labels for the UI), `cs_template_hash(ctx, path, run_spec_json, uint8_t out[16])` |
| `cs_sim.h` | `cs_sim_create(ctx, run_spec_json, &sim)`, `cs_sim_destroy`, `cs_sim_run_to(sim, day)`, `cs_sim_run_to_async(sim, day, &job)`, `cs_sim_current_day`, `cs_sim_last_day`, `cs_sim_state_hash(sim, day, uint8_t out[16])`, `cs_sim_get_diagnostics(sim, buf, cap, needed)` |
| `cs_table.h` | Generic column tables: `cs_table_view {struct_size, row_count, column_count, const cs_column* columns, lease}`, `cs_column {name, unit, type, stride, data}`. Calls: `cs_sim_organ_table(sim, day, &view)`, `cs_sim_metrics_table(sim, &view)`, `cs_sim_stage_table`, `cs_sim_parameter_table` (value, unit, src, conf, note, localised label), `cs_compare_table(sims[], n, &view)` |
| `cs_mesh.h` | `cs_mesh_request {struct_size, day, fraction, lod, frame, organ_group_mask, flags}`, `cs_mesh_view {struct_size, vertex_count, index_count, const void* vertices, const uint32_t* indices, submesh_count, const cs_submesh* submeshes, batch_count, const cs_instance_batch* batches, bounds[6], lease}`; `cs_sim_get_mesh(sim, &req, &view)`, `cs_sim_get_mesh_async` |
| `cs_lidar.h` | `cs_scan_create(ctx, scanner_yaml_or_json, &scan)`, `cs_scan_run(scan, sim, day, below_ground_mode, &job)`, `cs_scan_points(scan, &buffer_view)` (core record), `cs_scan_display_points(scan, frame, colour_mode, &buffer_view)` (16-byte display record), `cs_scan_stats` |
| `cs_job.h` | `cs_job_progress(job, &p)`, `cs_job_wait(job, timeout_ms)`, `cs_job_cancel`, `cs_job_status`, `cs_job_destroy` |
| `cs_export.h` | `cs_export_cloud(scan, path, format)`, `cs_export_mesh(sim, &req, path, format)`, `cs_export_organs(sim, day, path, format)`, `cs_export_rsml`, `cs_bundle_save(sim, path, view_json)`, `cs_bundle_load(ctx, path, &sim)`, `cs_ensemble_run(ctx, run_spec_json, seeds, n, &ensemble_job)`, `cs_ensemble_table` |

**Buffer leases (zero copy).** Every view returned by the core points into immutable, reference-counted core memory and carries a lease id. The memory stays valid until `cs_lease_release`, even if the day cache evicts the geometry or the simulation is destroyed meanwhile (destroying a sim with open leases defers the free). Unity wraps leased memory in `NativeArray<T>` without copying (§7.3).

### 5.5 Threading contract

- `cs_context` functions are thread-safe.
- A `cs_sim` is **thread-compatible**: calls on one sim must not overlap; overlapping calls return `CS_E_BUSY` (a try-lock, never a deadlock or a crash). Different sims can be used from different threads at once.
- Async calls return a `cs_job`; the caller polls from any thread. Unity polls on the main thread once per frame.
- The log callback may fire on any thread, including pool threads, and must not call back into the core. Unity's side only enqueues into a lock-free queue (§7.3).
- `cs_context_destroy` cancels jobs, waits for them and joins all threads, so the loader can call `FreeLibrary` safely afterwards.

---

## 6. Command-line tool (`cropsim.exe`)

Links `cropsim_core` statically. Subcommands are self-registering: each `cli/src/cmd_<name>.cpp` defines `CROPSIM_CLI_COMMAND(name, setup_fn, run_fn)`, which adds a static registrar. CLI sources are compiled directly into the executable, so the linker does not drop the registrars (ADR-25).

| Command | Purpose |
|---|---|
| `cropsim version [--json]` | versions, ABI, features, git hash |
| `cropsim abi-info --json` | the same data as `cs_build_info` (WP-01) |
| `cropsim validate <template> [--paramset p] [--json]` | full validation; exit code 0 ok, 2 validation errors |
| `cropsim options <template> --json` | scenario options and labels |
| `cropsim run <run_spec.json> [--days N] [--out bundle.csrun] [--hash-every-day]` | run a simulation |
| `cropsim ensemble <run_spec.json> --seeds 30 [--out ensemble.csv]` | ensemble statistics |
| `cropsim compare <a.json> <b.json> ...` | variant or scenario comparison table |
| `cropsim mesh <bundle> --day D [--lod L] --format obj\|gltf --out f` | geometry export (also the Blender fallback input) |
| `cropsim scan <bundle> --day D --scanner tls_generic.yaml [--below none] --format ply\|las\|laz\|csv --out f` | LiDAR scan and export |
| `cropsim metrics <bundle> [--csv f]` | time-series table |
| `cropsim selftest` | built-in quick checks (RNG KAT, analytic LiDAR plane, tiny template) |

Global flags: `--log-level`, `--log-file`, `--threads`, `--json` (machine output on stdout; human messages on stderr). Exit codes: 0 ok, 1 usage, 2 validation, 3 I/O, 4 runtime error, 5 internal.

---

## 7. Unity application

### 7.1 Project setup

- Unity **6000.3.28f1**, project at `E:\cropsim\unity\CropSim`, created in batchmode (`-createProject`) and configured by an editor script (`CropSim.Editor.ProjectSetup.Configure`, run with `-executeMethod`), so the setup is reproducible.
- **Render pipeline: URP** (com.unity.render-pipelines.universal 17.3.x, built into this Editor). HDRP was rejected: heavier on a 12 GB card, slower in batch renders, and the sci-fi styles need emission, bloom, fresnel and transparency, which URP covers. URP in Unity 6.3 uses Render Graph; custom passes (eye-dome lighting, hologram scanlines, NV12 conversion) are written as `ScriptableRendererFeature` with `RecordRenderGraph` (ADR-14).
- **Graphics API:** D3D12 first (Unity 6.1+ default for new Windows projects), D3D11 second in the API list. The recorder spike tests both; `-force-d3d11` remains a command-line fallback (R23).
- **Scripting:** API compatibility level .NET Standard 2.1. Mono for the Editor; **IL2CPP** for release players (ADR-15) if spike S1 confirms that Unity 6.3 IL2CPP builds with the installed MSVC (14.51 default, 14.44 present); otherwise Mono players. `Allow 'unsafe' code` ON in assemblies that need it.
- **Color space** linear; HDR on; MSAA 4× in the interactive view, off for capture (TAA or FXAA per style).
- **Packages** (pinned in `Packages/manifest.json`, all from this Editor's built-in or bundled set): URP 17.3, `com.unity.inputsystem` 1.20.1, `com.unity.collections` 2.7.1, `com.unity.mathematics` 1.3.3, `com.unity.burst` 1.8.31, `com.unity.test-framework`, `com.unity.test-framework.performance` 3.5.0, `com.unity.nuget.newtonsoft-json` 3.2.2, `com.unity.ide.visualstudio` 2.0.26, `com.unity.recorder` 5.1.7 (Editor-only previews, never in the production path). Optional later: `com.unity.xr.openxr` (desktop VR extension, P10).
- **Version control settings:** Visible Meta Files, Force Text serialisation; `.gitattributes` marks `*.unity *.prefab *.asset *.mat *.meta` as `merge=unityyamlmerge`, and `README.md` explains the one-time `git config merge.unityyamlmerge.driver` setup with Unity's `UnityYAMLMerge.exe`.

### 7.2 Assemblies (`Assets/CropSim/*/*.asmdef`)

| Assembly | Engine refs | Unsafe | Content |
|---|---|---|---|
| `CropSim.Native` | yes (Unity.Collections) | yes | Library loader, function-pointer table (generated `NativeApi.g.cs`), handle wrappers (`SafeHandle`-like structs), lease → `NativeArray` adapters, log bridge |
| `CropSim.Core` | **no** (`noEngineReferences: true`) | no | Engine-free C#: run spec and job models (Newtonsoft), run bundle view settings, i18n tables, chart model, table model + TSV formatting, statistics view models, DOCX builder (OpenXml) |
| `CropSim.Runtime` | yes | yes | `SimulationController`, day/timeline state, mesh upload, instancing, comparison mode, camera rigs, quality tiers |
| `CropSim.Rendering` | yes | yes | Styles (materials, Volume profiles), point-cloud renderer, EDL feature, hologram and scan features, soil display modes |
| `CropSim.Recording` | yes | yes | Off-screen capture, NV12 compute pass, readback queue, ffmpeg process pipe, job runner, GPU gate, manifest writer |
| `CropSim.UI` | yes | no | UI Toolkit: UXML/USS, menus, timeline, chart elements (Painter2D), tables (MultiColumnListView), clipboard (TSV and images) |
| `CropSim.Reports` | yes | no | Glue from app state to `CropSim.Core` DOCX builder; chart images via the off-screen path |
| `CropSim.Editor` | Editor only | | Project setup, build scripts (`BuildScript.BuildWindowsPlayer`), native deploy and reload menu, test runners |
| `CropSim.Tests.EditMode`, `CropSim.Tests.PlayMode` | test | | Unity tests |

### 7.3 Native interop

- **Loader (ADR-16).** No `[DllImport("cropsim_native")]` anywhere, so Unity never locks the plug-in. `NativeLibraryLoader` calls `kernel32!LoadLibraryExW` and `GetProcAddress` (through `[DllImport("kernel32")]`, which is always loaded) and fills a struct of `delegate* unmanaged[Cdecl]<...>` function pointers, generated from the C headers by `tools/py/cropsim_tools/abi/gen_csharp.py` (clang `-Xclang -ast-dump=json`).
  - Editor: the DLL is taken from `CROPSIM_NATIVE_DIR` or EditorPrefs (default `E:\cropsim\out\install\msvc\RelWithDebInfo\bin`), copied to `Temp/CropSimNative/cropsim_native_<hash>.dll` (with the PDB) and loaded from there. Menu **CropSim → Reload Native Core** and domain-reload hooks destroy all contexts, call `FreeLibrary` and load the newest build. No Editor restart (R18).
  - Player: `CropSim_Data/Plugins/x86_64/cropsim_native.dll`, copied by the build post-processor; same loader, no shadow copy.
  - After loading, the ABI version is checked; on a mismatch nothing else is called and the UI shows the error.
- **IL2CPP caveat:** function-pointer calls into native code work under IL2CPP; a known bug concerns delegates whose *first* parameter is an unmanaged function pointer, so signatures avoid that ordering **[spike S1]**.
- **Callbacks:** the log callback is a `static` method with `[MonoPInvokeCallback(typeof(LogFn))]` passed through `Marshal.GetFunctionPointerForDelegate` with the delegate held in a static field (works on Mono and IL2CPP). `[UnmanagedCallersOnly]` is tried in the spike and adopted only if both back ends accept it. The callback copies the message into a `ConcurrentQueue`, which the main thread drains into `Debug.Log*` and the app log.
- **Zero copy:** `cs_buffer_view` / `cs_mesh_view` memory is wrapped with `NativeArrayUnsafeUtility.ConvertExistingDataToNativeArray<T>(ptr, count, Allocator.None)`, with an `AtomicSafetyHandle` in the Editor. Uploads: `Mesh.SetVertexBufferParams` + `SetVertexBufferData(NativeArray)` + `SetIndexBufferData` + `SetSubMeshes` (with `MeshUpdateFlags.DontValidateIndices | DontRecalculateBounds`, bounds from the view), or `GraphicsBuffer.SetData(NativeArray)` for points and instance transforms. Leases are released right after the upload. In the Editor a lease tracker logs leaks.
- **Threading:** core calls that may take more than about 2 ms (run, mesh generation, scans, ensembles) go through async jobs; the main thread polls `cs_job_progress` once per frame and does the uploads. Exactly one `cs_context` per app domain lifetime.

### 7.4 Application structure and UI

- **Scenes:** `Main.unity` (interactive), `Capture.unity` (batchmode jobs; no UI document, only capture rigs). Both share the runtime prefabs.
- **UI Toolkit** layout: top menu bar (Crop, Scenario, Model, View, Settings, Timeline, Data, Record), left inspector panel (contextual options generated from `cs_template_options`), central 3D viewport, bottom timeline (day slider with BBCH ticks, play, pause, step, speed, jump to stage, loop), right data dock (charts, tables, statistics) that can be undocked to full width.
- **Menus** follow plan §6.4 exactly, including comparison mode (two sims, split viewport with linked timeline, Q52), quality tier, language, anchored/free fractal and per-organ-group variant selection.
- **Tables:** `MultiColumnListView` bound to `cs_table_view` columns (virtualised; organ tables may reach 10⁵ rows), sorting and filtering in C# over column indices.
- **Clipboard:** TSV via `GUIUtility.systemCopyBuffer` (header row, invariant decimal point by default, option for Hungarian decimal comma). Chart images: `user32!OpenClipboard/SetClipboardData` with `CF_DIBV5` and the registered "PNG" format (Q63), behind an `IClipboardImage` interface.
- **Charts (ADR-18):** engine-free `ChartModel` (series, axes, units, bands, markers for BBCH stages, overlays of variants, scenarios, seed bands) in `CropSim.Core`; UI Toolkit elements `LineChartElement`, `BandChartElement`, `BarChartElement`, `ScatterElement` draw with `Painter2D` (`generateVisualContent`). For DOCX and stills, the same elements are rendered off-screen in a panel whose `PanelSettings.targetTexture` is a RenderTexture **[spike S3 also checks this in a batchmode player]**. If that fails in batchmode, a CPU rasteriser of `ChartModel` (anti-aliased lines into a `Texture2D`) is the fallback.
- **i18n (ADR-21):** `data/i18n/en.json` and `hu.json` (flat key → string, ICU-style `{0}` placeholders, simple plural keys `key.one`/`key.other`), loaded by `CropSim.Core.I18n`. They are copied into `StreamingAssets/i18n` at build time. Template labels come from the template's `{en, hu}` records. Number and date formatting uses `CultureInfo("hu-HU")` or `en-GB` **[check under IL2CPP in WP-05]**. A test asserts identical key sets in both files.

### 7.5 Point-cloud rendering (ADR-17)

- **Data:** a `GraphicsBuffer` (Structured, stride 16): `float3 position` (Unity frame) + `uint packed` (intensity 16 bit | return number 3 | number of returns 3 | class 10), filled zero-copy from `cs_scan_display_points`. A second optional buffer holds per-point RGBA for "colour by day/label" modes. 10 M points = 160 MB, well inside 12 GB.
- **Draw:** `Graphics.RenderPrimitives(RenderParams, MeshTopology.Triangles, 6 * visibleCount)` with a shader that expands each point to a camera-facing quad from `SV_VertexID / 6`, sized in world units or pixels, round splats by `clip`. Colour modes (intensity, height, return number, organ label, day) are shader keywords with a palette texture.
- **Decimation and budgets:** a compute pass builds a visible index list by per-point hash LOD (stable random subset by point id) to meet the tier's point budget (workstation 10 M, integrated graphics 2 M) and writes the indirect args for `RenderPrimitivesIndirect`. Export always uses the full cloud.
- **Eye-dome lighting** (as in CloudCompare and Potree) as a Render Graph pass reading depth; optional, on by default for the "scan" style.
- **Why not VFX Graph:** capacity is set per system, point data passes through textures or graphics buffers with extra plumbing, and batch rendering of VFX in a headless player adds risk. **Why not GameObjects or mesh instancing:** millions of instances are far beyond the per-instance overhead budget.
- Spike S2 (WP-06) measures 1, 2, 5 and 10 M points at 1080p against the 30 fps budget for 2 M points (plan §7 item 13).

### 7.6 Styles (four presets, Q9)

A style is a ScriptableObject `StylePreset` holding: material per material class (stem, leaf, root, flower, fruit, tuber, kernel, soil), URP Volume profile (bloom, tonemapping, colour adjustments, vignette, chromatic aberration, film grain), background (gradient or HDRI), renderer features on/off, point-cloud colour mode, overlay settings. Presets: **realistic** (Lit materials, soft shadows, neutral tonemapping), **hologram** (unlit fresnel rim + scanline renderer feature, additive blending, cyan palette, bloom), **bioluminescent** (dark scene, emissive veins driven by organ age from the vertex attribute, strong bloom), **scan** (point-cloud or wireframe look with EDL, height-ramp colours, grid floor). Styles change only materials, light and overlays, never geometry (R11). "Recursive ornament" on non-self-similar organs (Q50) is a style-only overlay, excluded from metrics and LiDAR.

### 7.7 Off-screen recording pipeline (ADR-20)

1. **Job file** (`data/schema/job.schema.json`): run spec or bundle path, style, camera path (keyframes with Catmull-Rom interpolation, or orbit parameters), day range, days per second, holds at stages, interpolation on/off, resolution, frame rate, codec preset, overlays (stage label, day, chart inset), outputs (video, stills at listed days, point-cloud renders, chart images, DOCX), ffmpeg path, adapter policy.
2. **Driver:** `CaptureJobRunner` in `Capture.unity`. It does **not** use `WaitForEndOfFrame` (not dependable in batch mode). Each `Update` renders frame k: set simulation state (day + fraction via core interpolation), camera pose and style; set `Time.captureDeltaTime = 1 / fps`; render the capture camera with `RenderPipeline.SubmitRenderRequest(camera, new UniversalRenderPipeline.SingleCameraRequest { destination = rt })` after checking `RenderPipeline.SupportsRenderRequest`.
3. **Conversion:** a compute shader converts the RGBA RenderTexture to NV12 (BT.709, limited range, vertical flip included) into a `GraphicsBuffer`, which cuts readback bandwidth to 1.5 bytes per pixel and lets NVENC take frames without swscale. An RGBA path stays for image sequences and as a fallback.
4. **Readback:** `AsyncGPUReadback.RequestIntoNativeArray` into a ring of pinned buffers (default 6). The queue is ordered and bounded: frame k+6 is not rendered until frame k is written.
5. **Encoding:** `System.Diagnostics.Process` starts ffmpeg with stdin redirected: `ffmpeg -hide_banner -y -f rawvideo -pix_fmt nv12 -s WxH -r FPS -i - -c:v h264_nvenc -preset p5 -rc vbr -cq 19 -b:v 0 -pix_fmt yuv420p -movflags +faststart out.mp4` (HEVC preset analogous; image-sequence master writes PNG or EXR through `ImageConversion` on a worker thread). Writes go through a dedicated writer thread with a `BufferedStream`; stderr is captured into the job log.
6. **Batch mode:** `CropSim.exe -batchmode -job <file> -logFile <log> [-force-d3d12|-force-d3d11] [-force-device-index N]`, **without `-nographics`**. Exit codes: 0 ok, 10 bad job, 11 software adapter refused, 12 ffmpeg missing or failed, 13 render failure, 14 cancelled. The interactive app's "Export video" writes the job file and starts this process in the background, showing progress parsed from the job log (JSON lines).
7. **GPU gate:** at start, log `SystemInfo.graphicsDeviceName`, `graphicsDeviceVendorID`, `graphicsDeviceType`, `graphicsMemorySize`, `graphicsDeviceVersion`, plus `nvidia-smi --query-gpu=name,driver_version --format=csv` if present. Refuse to run (exit 11) if the vendor is 0x1414 (Microsoft), the name contains "Basic Render", or the device type is Null, unless `adapter_policy: allow_software`. Also probe NVENC once (`ffmpeg -f lavfi -i nullsrc=s=256x256 -frames:v 1 -c:v h264_nvenc -f null -`) and fall back to `libx264`/image sequence per the job's encoder policy.
8. **Manifest:** sidecar JSON per output: job file copy, run manifest (template hash, versions, seed), adapter info, encoder and arguments, frame count, duration, SHA-256 of the output.
9. **Resume:** frames are pure functions of k. Image-sequence jobs resume at the first missing frame; video jobs are written in segments of N seconds (`-f segment`) and concatenated at the end, so a device loss costs at most one segment.
10. **ffmpeg distribution (Q68):** an LGPL build (for example the BtbN `win64-lgpl` build, which includes NVENC via the MIT-licensed nv-codec-headers) is placed in `CropSim_Data/../ffmpeg/` by the build script, with its licence and source offer. The job or settings may point to another installed copy. The development machine's GPL "full" build is never shipped.

### 7.8 DOCX export (ADR-19)

- `CropSim.Core.Reports.DocxReportBuilder` uses **DocumentFormat.OpenXml 3.5.1** (netstandard2.0, MIT), its dependency **DocumentFormat.OpenXml.Framework 3.5.1** and **System.IO.Packaging 8.0.1**. The DLLs are vendored into `Assets/Plugins/Managed/OpenXml/` by a pinned download script (nuget.org flat container, SHA-512 checked), with licences in `LICENSES/`.
- `Assets/CropSim/link.xml` preserves `DocumentFormat.OpenXml`, `DocumentFormat.OpenXml.Framework` and `System.IO.Packaging` fully (IL2CPP stripping, R24) **[spike S4 decides whether stripping level Low plus link.xml is enough]**.
- **Content (Q62):** title page and metadata (crop, scenario, paramset, variant assignment, seed or ensemble, versions, template hash, date), "simulated data" statement, stage calendar table, statistics table (mean, sd, min, max, n at stages and end), variant comparison, charts (PNG from the off-screen path, 300 dpi equivalent), parameter provenance table (value, unit, src, conf), references (from `sources.yaml`), LiDAR scan settings when a scan exists. Language EN or HU from the i18n tables. The default template is built in; a user `.docx`/`.dotx` template can supply styles (its styles part is cloned).
- **Fallbacks (plan §6.6):** (1) a template DOCX filled through `System.IO.Compression` only; (2) `cropsim_tools.report` with python-docx from the exported CSV/JSON/PNG files.

### 7.9 Settings, run bundles, logging on the C# side

- **App settings:** `%USERPROFILE%\AppData\LocalLow\<company>\CropSim\settings.json` (language, tier, ffmpeg path, output root, last run). Defaults from `StreamingAssets/defaults.json`.
- **Run bundle (Q49):** the core writes the simulation part; C# adds `view.json` (style, camera, soil mode, colour mode, overlays, comparison layout, selected organ groups, timeline position). "Open bundle" restores everything.
- **Logging:** `CropSim.Runtime.Log` wraps `Debug.unityLogger` and also writes `logs/cropsim_app_<date>.log`. Batch jobs additionally write JSON-lines progress (`{"t":..., "frame":k, "of":n, "fps":..., "stage":...}`) to `<job>.progress.jsonl`.

---

## 8. Python tooling (`tools/py`, package `cropsim_tools`)

- `pyproject.toml` (hatchling), Python ≥ 3.11, installed editable into `E:\Paradicsom_fejlődés\.venv` (`pip install -e tools/py[dev]`). Dev extras: pytest, ruff, mypy.
- Subpackages:
  - `template`: schema check (`Draft7Validator` on the shared schema), source id checks, YAML round-trip lint (key order, record shape), stick-figure drawing (matplotlib, plan §2.3 step 3), and `validate` that calls `cropsim validate --json` when the CLI exists.
  - `paramtable`: loader for `literature/PARAMETER_TABLE.csv` (12,707 rows), lookup by `template_field`, crop, variant tag and source class; produces evidence candidates for template records and fills `validation_ranges`.
  - `doi`: Crossref and OpenAlex existence checks with a generic User-Agent and no e-mail (Q18), cached in `out/cache/doi.json`.
  - `variants`: derivation of `<crop>.variants.yaml` (F fits with residuals, B pass-through, S physiology blocks).
  - `abi`: C header → C# binding generator, ABI conformance checks, and a ctypes binding `cropsim_tools.abi.native` used by Python tests.
  - `crosscheck`: L-Py engine cross-check (runs in conda env `lpy` as a subprocess), HELIOS++ LiDAR cross-check (conda-forge `helios` in its own env, external program only).
  - `report`: python-docx DOCX fallback, matplotlib chart fallback.
  - `lidar`: laspy/lazrs and open3d readers for checking exported clouds.

---

## 9. Configuration and file formats (summary)

| File | Format | Schema | Owner module |
|---|---|---|---|
| Crop template, paramset, variants | YAML | `crop_template.schema.json` (+ `variants` sub-schema) | core `template`, Python `template` |
| Source registry | YAML | inside crop schema `$defs/source` | Python, core |
| Run spec | JSON | `run_spec.schema.json` | core `sim` |
| Environment preset, site, weather | YAML, CSV | `environment.schema.json` | core `environment` |
| Scanner | YAML | `scanner.schema.json` | core `lidar` |
| Recording job | JSON | `job.schema.json` | Unity `Recording` |
| Run bundle | directory or zip | `docs/formats/run_bundle.md` | core `sim`, Unity `Runtime` |
| i18n | JSON | key-set test | Unity, Python fallback |
| Output manifest | JSON | `manifest.schema.json` | all exporters |

All JSON Schemas are draft-07, live in `data/schema`, and have tests in both C++ and Python that validate every file in `data/`.

---

## 10. Testing strategy

### 10.1 Layers

| Layer | Tool | Where | Runs in |
|---|---|---|---|
| C++ unit tests | Catch2 v3, one test executable `cropsim_tests` with tags per module (`[rng]`, `[template]`, ...) | `tests/cpp/<module>` | `ctest --preset msvc-release` and `clang-release` |
| C ABI conformance | Catch2 executable that loads `cropsim_native.dll` with `LoadLibrary` (not linked) | `tests/capi` | ctest |
| Determinism golden files | `cropsim run --hash-every-day` vs `tests/golden/<toolchain>/<case>.json`; cross-toolchain tolerance check | `tests/golden` | ctest label `golden` |
| Sanitizers | `msvc-asan` preset runs unit + ABI tests | | `scripts\ci.ps1 -Asan` |
| Static analysis | clang-tidy on `compile_commands.json` from the `clang` preset | | `scripts\ci.ps1 -Tidy` |
| Python | pytest (schema, data files, paramtable, ABI ctypes smoke, binding generator) | `tools/py/tests` | `scripts\test.ps1 -Python` |
| Engine-free C# | xUnit project `tools/dotnet/CropSim.Core.Tests` (net8) that compiles the `CropSim.Core` sources directly (linked files), so DOCX, i18n, TSV and chart-model code is tested without starting Unity | `tools/dotnet` | `dotnet test` from `scripts\test.ps1 -DotNet` |
| Unity EditMode | Unity Test Framework (Core: TSV, i18n, ChartModel, DOCX builder; Native: load, version, leases) | `Assets/CropSim/Tests/EditMode` | `scripts\unity\unity_tests.ps1 -Platform EditMode` |
| Unity PlayMode | UTF in a player-like loop (mesh upload, point cloud draw, off-screen capture of 30 frames into an image sequence) | `Assets/CropSim/Tests/PlayMode` | `-Platform PlayMode` |
| Player smoke | build Mono and IL2CPP players, run `-batchmode -selftest` (loads DLL, renders 10 frames off-screen, writes DOCX) | | `scripts\unity\unity_build_player.ps1` + run |
| Performance | Catch2 benchmarks (`[!benchmark]`) and Unity Performance Testing for budgets of plan §7 item 13 | | `scripts\ci.ps1 -Perf` (reported, not gating until P4) |

### 10.2 Determinism and golden files

- Golden cases: `tomato_B_seed42_200d`, later one per crop × variant × key scenario. Each golden JSON holds per-day state hash, organ count, stage and five key metrics.
- Same toolchain: hashes must match exactly. A deliberate model change regenerates goldens with `scripts\test.ps1 -UpdateGolden`, and the diff is committed with a reason in the commit message.
- Cross toolchain: MSVC vs clang-cl, topology equal and metrics within 1e-9 relative (§4.8).
- DLL vs CLI: the ABI test runs the same run spec through `cs_sim_*` and compares day hashes with the CLI's (validation item 10). Repeated create/destroy 1000× under ASan with leak check; invalid templates return `CS_E_VALIDATION`.

### 10.3 Local CI

`scripts\ci.ps1` (PowerShell 5.1) runs, in order and stopping at the first failure: format check (clang-format `--dry-run -Werror`), configure + build `ci-msvc` Release, unit + ABI + golden tests, build `ci-clang` Release + tests, optional ASan and clang-tidy, Python tests, Unity EditMode tests, optional PlayMode and player smoke. It writes JUnit XML to `out/test-results/` and a summary to `out/logs/ci_<timestamp>.md`. Unity steps run with `-batchmode` and **without** `-nographics` for anything that renders.

---

## 11. Coding conventions

**C++**
- `.clang-format`: based on LLVM, `ColumnLimit: 110`, `IndentWidth: 2`, `PointerAlignment: Left`, include blocks regrouped (std, third party, cropsim).
- Naming: namespaces and files `snake_case`; types and enums `PascalCase`; functions, variables and enumerators `snake_case`; members `snake_case_` (trailing underscore); constants `k_snake_case`; macros `CS_UPPER`.
- `#pragma once`; public headers in `core/include/cropsim/<module>/`; no `using namespace` in headers; `std::span`, `std::string_view` for non-owning parameters; `final` on leaf classes; no raw `new`/`delete`; RAII everywhere.
- No globals except the logger registry and the context's thread pool; no singletons in models; all randomness through keyed streams; no wall-clock reads in model code.
- Floating point: double for state and geometry generation, float only in output buffers.
- Every template-derived constant in code must cite its template path in a comment; numeric literals for biology are banned outside the template (plan §1 rule).
- `.clang-tidy`: `bugprone-*`, `performance-*`, `modernize-*` (minus trailing return types), `readability-identifier-naming` per the rules above, `cppcoreguidelines-pro-type-member-init`.

**C ABI**: `cs_` prefix, `snake_case`, structs `cs_xxx` with `struct_size` first, enums as `#define` or `typedef int32_t`, Doxygen comment on every function stating thread safety and buffer lifetime.

**C#**: .NET naming (`PascalCase` public, `_camelCase` private fields), file-scoped namespaces `CropSim.<Assembly>`, nullable annotations on in `CropSim.Core`, no LINQ in per-frame code, `.editorconfig` with analyser severities, unsafe code only in `Native`, `Rendering`, `Recording`, `Runtime`.

**Python**: ruff (lint and format, line length 110), type hints everywhere, `mypy --strict` on `cropsim_tools`, pytest with `-I`-safe imports (scripts never run from data directories).

**Scripts**: PowerShell 5.1 compatible (no `&&`, `??`, ternaries), `Set-StrictMode -Version Latest`, `$ErrorActionPreference = 'Stop'`, explicit exit codes, ASCII junction paths, all paths quoted.

**Git**: conventional commit prefixes (`core:`, `capi:`, `cli:`, `unity:`, `data:`, `tools:`, `docs:`, `build:`), one work package per branch `wp/<id>-<slug>`, merged to `main` by the coordinator. LFS for `*.png *.jpg *.exr *.psd *.fbx *.blend *.mp4 *.mov *.las *.laz *.ply *.dll *.pdb` under `unity/` and `tests/data/large/` (rules in `.gitattributes`).

---

## 12. Logging and diagnostics (summary)

| Component | Destination | Format |
|---|---|---|
| Core | rotating file per context, callback to host, stderr in CLI | `[time] [level] [logger] [run] message` |
| CLI | stderr (human), stdout (`--json` machine output), optional `--log-file` | |
| Unity app | Unity log + `logs/cropsim_app_<date>.log` | text |
| Batch jobs | `-logFile` player log + `<job>.progress.jsonl` + manifest | JSON lines |
| CI | `out/logs/ci_<timestamp>.md`, JUnit XML | |

Crash diagnostics: PDBs for every build; the player has `-crash-report-folder`; the core installs no crash handler of its own (Unity's handles crashes inside the player); the CLI writes a minidump through `MiniDumpWriteDump` in Release builds.

---

## 13. Performance budgets (plan §7 item 13) and where they are measured

| Budget | Measured by |
|---|---|
| Full cycle of one plant in < 2 s | `cropsim run` benchmark, golden case timing |
| Change of day shown in < 50 ms | PlayMode performance test (mesh generation + upload) |
| Mesh view 60 fps at 1080p | PlayMode perf test, realistic style, tomato day 150 |
| Point cloud 30 fps with 2 M points | WP-06 spike, then PlayMode perf test |
| TLS scan of one plant in < 5 s | Catch2 benchmark `[lidar][!benchmark]` |
| Off-screen 1080p at ≥ 30 fps | WP-04 spike, then batch job timing in the manifest |

---

## 14. Licence inventory (R25, Q69)

`LICENSES/THIRD_PARTY.md` lists every dependency with version, licence, use and how it is distributed. Current set: yaml-cpp (MIT), nlohmann-json (MIT), json-schema-validator (MIT), spdlog (MIT), fmt (MIT), CLI11 (BSD-3-Clause), glm (MIT), xxHash (BSD-2-Clause), Embree (Apache-2.0), LASzip (Apache-2.0), miniz (MIT), tl-expected (CC0-1.0), Catch2 (BSL-1.0, tests only), Tracy (BSD-3, optional, not shipped), DocumentFormat.OpenXml + Framework (MIT), System.IO.Packaging (MIT), Newtonsoft.Json for Unity (MIT), ffmpeg LGPL build (LGPL-2.1+, separate executable, source offer). Unity packages fall under the Unity Companion License. Excluded: GPL code (CPlantBox, HELIOS++ linking, GPL ffmpeg builds in distributions). The project's own code is kept release-ready under a permissive licence (MIT proposed, the user decides).

---

## 15. Parallel development rules

- **Ownership:** every work package owns an explicit list of files and directories (WORK_PACKAGES.md). No WP edits a path it does not own. Shared files (`vcpkg.json`, `CMakePresets.json`, the umbrella header, `Packages/manifest.json`) change only through their owner or the coordinator between waves.
- **Worktrees from wave 2 on:** `scripts\wp_worktree.ps1 -Id 07 -Slug foundation` creates `E:\cropsim_wt\wp07` on branch `wp/07-foundation` from `main`. A half-written module in one WP then cannot break another WP's build (all modules are globbed into one library). The vcpkg binary cache (`%LOCALAPPDATA%\vcpkg\archives`) makes dependency restore in a new worktree take about a minute.
- **Unity:** at most one agent opens a given Unity project at a time (the `Library` folder is locked). Each worktree has its own `Library`. Engine-free C# is tested with `dotnet test` so it needs no Unity instance.
- **Merging:** the coordinator merges WP branches into `main` at the end of a wave, in the order listed in WORK_PACKAGES.md, and runs `scripts\ci.ps1` after each merge.

---

## 16. Traceability to RESEARCH_PLAN v0.3

| Plan item (v0.3) | Where in this design | First WP |
|---|---|---|
| Template schema, records, flags M/L/E/?/D, scenario options incl. paramsets, labels | §4.3, ADR-23 | WP-02, WP-08 |
| Three clock forms per process (linear, beta, ln(T) rate law; tomato default de Koning) and integration methods | §4.6 | WP-09 |
| Variants F (anchored and free), B, S for all crops; per-organ-group mixing | §4.9, ADR-24 | WP-14, WP-20, later F/S WPs |
| Day cache, scrubbing without re-simulation, interpolation by default with strict jumps | §4.7, ADR-27 | WP-10 |
| Environment: chamber, synthetic season, weather file with water and N stress indices | §4.5 | WP-09 |
| 30-seed ensembles, seed bands | §4.11, §4.13 | ensemble WP (wave 6) |
| LiDAR: TLS, UAV, gantry, handheld; 532/905/1064/1550 nm; three below-ground modes; plot instancing; registration error; PLY, LAS 1.4, LAZ, CSV; time series | §4.14 | WP-16, later LiDAR WPs |
| Four style presets; soil modes; underground inset and split view; open husks | §7.6, §7.4 | styles WP (wave 6) |
| EN and HU interface and DOCX | §7.4, §7.8, ADR-21 | WP-13, WP-17 |
| Clipboard TSV and chart images | §7.4 | charts/tables WP (wave 5) |
| DOCX with provenance, references, user template | §7.8 | WP-05, WP-13 |
| Off-screen recording, presets 1080p/4K, 30/60 fps, H.264/HEVC, image-sequence master, resumable, GPU check | §7.7, ADR-20 | WP-04, recording WP (wave 4) |
| ffmpeg LGPL bundled plus configurable path | §7.7 item 10, ADR-29 | packaging WP (wave 7) |
| Quality tiers (workstation, integrated graphics) | §4.12, §7.5 | Unity view WPs |
| Standalone Windows build and Unity project | §7.1, §10.1 | WP-03, packaging WP |
| Blind fourth crop (sunflower), Linux core build, desktop VR (P10) | template-driven core (§4.3, §4.10); no Windows headers outside `foundation/platform_win.cpp` (§4.1); OpenXR noted (§7.1) | P10 WPs |
| Validation items 1-13 | §4.13, §10, §13 | throughout |

---

## 17. Open technical points resolved by the Phase 0 spikes

| Point | Spike / WP | Fallback if it fails |
|---|---|---|
| Shadow-copy loader and function pointers in Editor, Mono player and IL2CPP player; log callbacks from worker threads | S1 / WP-03 | `[DllImport]` with an Editor restart to reload; Mono-only players |
| IL2CPP build with MSVC 14.51 (VS 2026) or 14.44 | S1 / WP-03 | Mono release players |
| Non-ASCII project path vs junction for vcpkg, CMake, Unity, IL2CPP | WP-01, WP-03 | always work through `E:\cropsim` |
| Batchmode player renders through URP render requests on D3D12 and D3D11; NVENC via stdin; adapter logged; UI Toolkit panel → RenderTexture in batchmode | S3 / WP-04 | `-force-d3d11`; image sequence + offline encode; CPU chart rasteriser |
| OpenXml in Mono and IL2CPP players, stripping | S4 / WP-05 | template fill with `System.IO.Compression`; python-docx |
| 1-10 M points at budget | S2 / WP-06 | lower budgets per tier; compute rasterisation of points as a later option |
