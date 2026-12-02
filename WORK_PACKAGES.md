# Work packages

Current Project 1 follow-up: [single-plant structure and SP work packages](docs/SINGLE_PLANT_PLAN.md). Its two-project sequence and new SP packages govern upcoming work; the original design/WP records below remain preserved. This pointer does not mean their original intended modules all exist or that old acceptance tasks must be repeated.


Version 1.0, 2026-12-02. For Sonnet programmer agents. Read `SOFTWARE_DESIGN.md` (cited as "design §n") and `DECISIONS.md` (ADR-nn) before starting. RESEARCH_PLAN.md v0.3 is the domain reference (cited as "plan §n"). Phase P0 of the plan is covered by waves 1 and 2; later waves are the start of P4 onward.

---

## 0. Rules for every work package

1. **Own only your paths.** Create or edit files only inside the paths listed under *Owns*. If you need a change elsewhere, stop and report it as a blocker. Never edit `RESEARCH_PLAN.md`, anything under `E:\Paradicsom_fejlődés\literature\` or `00_init\`, or the three design documents.
2. **Paths.** Use the junction `E:\cropsim` (= `E:\Paradicsom_fejlődés\software`) in all commands, scripts and configs (ADR-02). If the junction does not exist yet (wave 1 runs in parallel with WP-01), create it yourself with `cmd /c mklink /J E:\cropsim "E:\Paradicsom_fejlődés\software"`; it is idempotent if you check `Test-Path E:\cropsim` first.
3. **Shell.** Scripts must run in Windows PowerShell 5.1 (`powershell.exe`): no `&&`, `||`, `??`, ternary. Start scripts with `Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'`. Return meaningful exit codes.
4. **Git.** In wave 1 only WP-01 runs git (it creates the repository). Other wave-1 WPs do not run git; the coordinator commits their paths. From wave 2 on, each WP works in its own worktree created by `scripts\wp_worktree.ps1` (design §15) and commits only its owned paths on its branch, message prefix as in design §11, ending with the attribution lines given by the coordinator.
5. **System changes.** Do not change system settings, the registry, global git config, user or machine environment variables, or installed software. Allowed: the junction `E:\cropsim`, the vcpkg clone at `E:\tools\vcpkg` (WP-01 only), files under `E:\tools\` that a WP explicitly lists, Unity projects in owned paths, the venv at `E:\Paradicsom_fejlődés\.venv` (pip install of the project package only).
6. **Unity.** Use `C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe`. Always pass `-batchmode -logFile <file>`. Pass `-nographics` only for steps that never render (project creation, script compilation, EditMode tests that do not render). Never open the same Unity project from two processes. If a log contains "No valid Unity Editor license" or "Access token is unavailable" together with a licensing failure, stop and report; the user must reopen Unity Hub.
7. **Licences.** Add no dependency that is not in design §2.5 or §14 without reporting it. No GPL code.
8. **Done means:** every acceptance command below runs and gives the stated result; your final message lists each command with its actual result (abbreviated output), all deviations from the design, open issues, and measured numbers. Spike WPs also write `RESULTS.md` in their owned spike directory (the only Markdown report a WP writes).

**Abbreviations used in commands**

```powershell
$PS1   = 'powershell -NoProfile -ExecutionPolicy Bypass -File'
$PY    = 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe'      # always run with -I when reading data files
$UNITY = 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe'
$FFPROBE = 'ffprobe'                                               # on PATH (Gyan 9.0.1)
```

Size classes: **S** about 1-2 h of agent work and under 600 lines; **M** 2-4 h, 600-1500 lines; **L** 4-6 h, up to 3000 lines. Every WP is sized to fit one agent session.

---

## 1. Wave overview

| Wave | WPs (all WPs in a wave run in parallel) | Depends on | Plan phase |
|---|---|---|---|
| **1** | WP-01 repo + native build skeleton; WP-02 template schema + crop data; WP-03 Unity project + native plug-in spike (S1); WP-04 off-screen recording spike (S3); WP-05 DOCX spike (S4); WP-06 point-cloud spike (S2) | nothing | P0 |
| **2** | WP-07 foundation (RNG, hashing, memory); WP-08 units + template loader + `validate`; WP-09 environment + development clocks; WP-10 plant state + day store; WP-11 Unity integration of the real DLL; WP-12 ABI binding generator; WP-13 engine-free C# core: i18n + DOCX builder | wave 1 (per WP below) | P0 → P3/P4 groundwork |
| **3** | WP-14 stage machine + simulation skeleton + `run`; WP-15 geometry primitives; WP-16 LiDAR v0 core (TLS, analytic targets); WP-17 Unity UI shell; WP-18 L-system engine | wave 2 | P4 |
| **4** | WP-19 tomato variant B minimal; WP-20 C ABI v1 + golden determinism; WP-21 plant mesher + instancing; WP-22 recording module in the product | wave 3 | P4 |
| **5** | WP-23 Unity mesh view + timeline (checkpoint C4); WP-24 metrics v1; WP-25 LiDAR on plants + point-cloud view; WP-26 charts, tables, clipboard | wave 4 | P4/P5 |
| **6+** | Backlog in §6 (variants F and S, mixing, DOCX in app, ensembles, scanners, LAS/LAZ, styles, maize and potato, run bundles, comparison, tiers, packaging, P10) | | P5-P10 |

Within each wave the file ownership lists are disjoint. Unity rule: in wave 1, WP-03, WP-04, WP-05 and WP-06 each own a *different* Unity project. From wave 2 on, only one WP per wave runs Unity on `unity/CropSim` (wave 2: WP-11; wave 3: WP-17; wave 4: WP-22; wave 5: WP-23, with WP-25 and WP-26 testing through dotnet and their own scenes after WP-23 merges, see §5).

---

## 2. Wave 1

### WP-01 Repository skeleton, toolchain, empty core, C ABI DLL, CLI

- **Goal:** a git repository with the layout of design §1, reproducible CMake + vcpkg builds with MSVC and clang-cl, a `cropsim_native.dll` exporting the wave-1 ABI subset (design §5.3), a `cropsim.exe` with `version`, `abi-info` and `selftest`, tests, and the scripts that every later WP uses.
- **Size:** L.
- **Owns:** repository root files (`CMakeLists.txt`, `CMakePresets.json`, `vcpkg.json`, `vcpkg-configuration.json`, `.gitignore`, `.gitattributes`, `.editorconfig`, `.clang-format`, `.clang-tidy`, `README.md`), `LICENSES\`, `cmake\`, `core\`, `capi\`, `cli\`, `tests\cpp\`, `tests\capi\`, `tests\golden\`, `tests\data\.gitkeep`, `scripts\*.ps1` (top level only; **not** `scripts\unity\`), `docs\.gitkeep`, the junction `E:\cropsim`, and `E:\tools\vcpkg`.
- **Inputs:** design §1, §2, §3, §4.1, §4.2, §4.15, §5.1-5.3, §5.5, §6, §10, §11; ADR-01 to ADR-06, ADR-10, ADR-13, ADR-25.
- **Tasks:**
  1. Create the junction if missing. `git init -b main` in `E:\cropsim`; `git lfs install --local`.
  2. Clone vcpkg: `git clone https://github.com/microsoft/vcpkg E:\tools\vcpkg`; run `E:\tools\vcpkg\bootstrap-vcpkg.bat -disableMetrics`. Record `git -C E:\tools\vcpkg rev-parse HEAD` as the `baseline` in `vcpkg-configuration.json`.
  3. Scripts (design §2.2, §10.3, §15): `env.ps1` (constants), `devshell.ps1` (VS dev shell via `Microsoft.VisualStudio.DevShell.dll`, adds LLVM and CMake to PATH, sets `VCPKG_ROOT`, idempotent), `bootstrap.ps1` (checks junction, vcpkg, tools, prints versions; exit 1 on a missing prerequisite), `build.ps1 -Preset msvc|clang|msvc-asan|vs2026 -Config Debug|Release|RelWithDebInfo [-Clean]` (configure, build, install to `out\install\<preset>\<config>`), `test.ps1 -Preset -Config [-Label x] [-UpdateGolden] [-Python] [-DotNet]` (the Python and DotNet switches only run if `tools\py` or `tools\dotnet` exist), `ci.ps1` (design §10.3, skipping stages whose directories do not exist yet), `deploy_native.ps1 -Preset -Config -Target <dir>` (copies DLL and PDB), `wp_worktree.ps1 -Id -Slug` (creates `E:\cropsim_wt\wp<Id>` on branch `wp/<Id>-<Slug>`). Support an optional `$env:CROPSIM_BUILD_SUFFIX` appended to build directories.
  4. CMake per design §2.3-2.4: presets `msvc`, `clang`, `msvc-asan`, `vs2026`, `ci-msvc`, `ci-clang` with build and test presets; `cmake\CropsimModule.cmake` (`cropsim_add_module`, per-directory globbing), `CropsimWarnings.cmake`, `CropsimOptions.cmake`, `EmbedFile.cmake` (file → C++ header with a `constexpr std::string_view`), `Version.cmake`.
  5. `vcpkg.json` with **all** ports of design §2.5 (features `tests`, `profiling`; Embree with the listed features). Building Embree and LASzip now flushes out toolchain and path problems early.
  6. Core module `foundation` (only these files; WP-07 adds others later): `status.hpp/.cpp` (ErrorCode, Error, Diagnostic, Expected alias), `log.hpp/.cpp` (spdlog setup, per-module loggers, callback sink), `version.hpp` (generated), `build_info.hpp/.cpp` (JSON string), `thread_pool.hpp/.cpp` (fixed-size pool, `parallel_for` with fixed chunking, cancellation token), `lease.hpp/.cpp` (reference-counted immutable buffers with 64-bit lease ids, deferred free), `ifs_points.hpp/.cpp` (3D Barnsley-fern-style IFS point generator used by `cs_debug_make_points`; frame conversion per design §3).
  7. C ABI: all area headers of design §1 (unowned ones as reserved stubs with include guards and a comment), umbrella `cropsim.h`, `cs_base/context/debug` implemented exactly as design §5.3, `CS_GUARD` macros, handle validation with magic and generation, thread-local last error.
  8. CLI: `main.cpp`, registrar macro, `cmd_version.cpp`, `cmd_abi_info.cpp`, `cmd_selftest.cpp` (thread pool smoke, IFS points count, build info parse).
  9. Tests: `tests\cpp\foundation\*` (status, thread pool determinism with 1 vs 46 threads, lease lifetime); `tests\capi\abi_conformance.cpp` (loads the DLL by path with `LoadLibraryW`, not linked: version, build info JSON parses, 1000 create/destroy cycles, `cs_debug_make_points` 1 M points with lease release, log callback from a worker thread received, null and foreign handles return error codes, `cs_last_error_message` buffer-too-small protocol); `tests\capi\smoke_ctypes.py` (Python ctypes smoke). Register all in CTest with labels `unit`, `capi`.
  10. `LICENSES\THIRD_PARTY.md` (design §14) with licence texts copied from `out\vcpkg_installed\x64-windows-static\share\<port>\copyright`.
  11. `.gitignore`: `out/`, `**/[Ll]ibrary/`, `**/[Tt]emp/`, `**/[Ll]ogs/`, `**/[Uu]ser[Ss]ettings/`, `**/[Oo]bj/`, `**/[Bb]uild/`, `**/[Bb]uilds/`, Unity-generated project files only (`unity/**/*.csproj`, `unity/**/*.sln`, `spikes/**/*.sln`, and `spikes/unity_*/**/*.csproj`; `spikes/dotnet_docx/*.csproj` stays tracked), `.vs/`, `__pycache__/`, `*.egg-info/`, `.pytest_cache/`, `.ruff_cache/`; keep `tools/dotnet/**/*.csproj` tracked. `.gitattributes`: `* text=auto eol=lf`, `*.ps1 *.bat *.cmd eol=crlf`, LFS rules of design §11, `unityyamlmerge` rules of design §7.1.
  12. Also run one configure from the real path (`E:\Paradicsom_fejlődés\software`) and report whether it works (not an acceptance gate).
  13. First commit: your owned paths plus `SOFTWARE_DESIGN.md`, `WORK_PACKAGES.md`, `DECISIONS.md`.
- **Acceptance:**
  ```powershell
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\bootstrap.ps1                         # exit 0, prints cl 19.51, clang 23.1, cmake 4.4, vcpkg, ninja
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\build.ps1 -Preset msvc -Config Release   # exit 0
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\build.ps1 -Preset clang -Config Release  # exit 0, no warnings in our code
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\test.ps1 -Preset msvc -Config Release    # all unit + capi tests pass
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\test.ps1 -Preset clang -Config Release   # all pass
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\build.ps1 -Preset msvc-asan -Config Debug; & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\test.ps1 -Preset msvc-asan -Config Debug   # pass, no ASan report
  E:\cropsim\out\install\msvc\Release\bin\cropsim.exe version --json      # JSON with core_version 0.1.0, abi "0.1", git hash, compiler
  E:\cropsim\out\install\msvc\Release\bin\cropsim.exe selftest            # exit 0
  & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I E:\cropsim\tests\capi\smoke_ctypes.py E:\cropsim\out\install\msvc\Release\bin\cropsim_native.dll   # prints "abi 0.1", "points 1000000 ok", "log callback ok"
  # in a dev shell (. E:\cropsim\scripts\devshell.ps1):
  dumpbin /exports E:\cropsim\out\install\msvc\Release\bin\cropsim_native.dll | findstr /R "cs_"      # exactly the 9 functions of design §5.3
  dumpbin /dependents E:\cropsim\out\install\msvc\Release\bin\cropsim_native.dll                       # no MSVCP140*, VCRUNTIME140*, no third-party DLLs
  git -C E:\cropsim log --oneline -1
  ```

### WP-02 Crop template schema and the three crop data files

- **Goal:** schema v0.3 of the crop template as JSON Schema draft-07, the controlled vocabulary and unit table, the tomato, potato and maize templates transcribed from plan v0.3 with full provenance, a source registry, named paramset stubs, and the Python package skeleton with schema checking and parameter-table evidence lookup.
- **Size:** L.
- **Owns:** `data\schema\` (`crop_template.schema.json`, `vocabulary.yaml`, `units.yaml`), `data\crops\`, `data\sources\`, `tools\py\` (whole Python package, tests and fixtures).
- **Inputs:** plan v0.3 §2.1-2.7 (schema, filled templates, scenario option table, flags), §3.6 (`model_variants`), §4 (clocks: forms, bases, tomato de Koning default and base-4 alternative, maize base 8 vs 10 per process, potato per-process bases, beta parameters), §5.8, §7 item 2 (validation ranges); `literature\PARAMETER_TABLE.csv` (columns include `source_id`, `template_field`, `confidence`, `doi`, `source_citation`); `literature\manifest.csv` (DOIs and titles); `literature\maps\<id>.md`; design §4.3, §8; ADR-07, ADR-12, ADR-23.
- **Tasks:**
  1. Schema: all blocks of plan §2.2 plus `sources`, `scenario_options` (values with `overrides` keyed by template paths, labels `{en, hu}`), `paramsets` index, `model_variants` (`F`, `B`, `S`, status, derived file, fractal modes), `clocks` (per process: form `linear|beta|log_rate|table`, parameters as records), `biomass`, `optics` (reflectance per wavelength 532/905/1064/1550 nm per organ class and soil), `physiology` (variant S placeholders), `stress_response`, `management_events`, `validation_ranges`, `fractal_descriptors_expected`, `render_hints`, `open_questions`. `$defs/record` per design §4.3 (fields `v`, `unit`, `min`, `max`, `dist`, `src`, `rows`, `conf` ∈ {M, L, E, ?, D}, `note`, nested qualifiers). Annotate numeric fields with `x-dimension` (length, time, thermal_time, temperature, count, angle, ratio, area, mass, density, rate).
  2. `vocabulary.yaml`: position-rule grammar (plan §2.1) as EBNF plus allowed enums; `units.yaml`: symbol → dimension, SI factor, offset (include `degF_day` → `degC_day` ÷ 1.8, `cm`, `mm`, `deg`, `d`, `count`, `per_day`, `mm per degC_day`).
  3. Transcribe `data\crops\tomato\tomato.yaml`, `potato\potato.yaml`, `maize\maize.yaml` from plan §2.4-2.6 **without changing any value**. Flags map as: `[M: id pX]` → `conf: M, src: [id], rows: ["id:pX"]`; `[L: Key]` → `conf: L, src: [Key]`; `[E]` → `E`; `[?]` → `?` with `v: null`; `[D]` → `D`. Values with several sources become one record per variant of the value (e.g. potato `sprout_elongation.default` and `.alt`), never merged. Ranges like "5-20" become `min`/`max` with `v` at the midpoint only if the plan gives no default (then `note: "v = midpoint, no default in plan"`).
  4. Scenario options exactly as plan §2.2 table, with Hungarian labels (write proper Hungarian; for example "Növekedési típus", "folytonos növekedésű", "determinált").
  5. `paramsets\`: tomato `counter.yaml`, `calypso.yaml`, `merlice.yaml`; potato `bintje.yaml`; maize `modern_hybrid.yaml`. Each holds `status: stub`, its map ids, and only overrides the plan names explicitly (for example Merlice phyllochron 32.5 at base 4 degC from tomato-038).
  6. `data\sources\sources.yaml`: every `src` key used, with citation, DOI if known (from `manifest.csv` or PARAMETER_TABLE `doi`), map id, class, and `status` (mapped, located, extension source). Short keys of the plan (Gu24, Haverkort15, Purdue, ...) are entries too.
  7. Python package `cropsim_tools` (`pyproject.toml`, hatchling, Python ≥ 3.11, extras `dev` = pytest, ruff, mypy): `template.check` (schema via `jsonschema.Draft7Validator`, source-id resolution, flag rules of design §4.3, override paths resolve, labels have `en`; exit 0 ok, 2 errors, JSON report with `--json`), CLI entry `python -m cropsim_tools.template check <file...>`; `paramtable.load/evidence` (`python -m cropsim_tools.paramtable evidence --crop tomato --template <yaml> --out <csv>`: for each record path, rows whose `template_field` equals or extends it, sorted by source class and confidence).
  8. Tests in `tools\py\tests`: every file in `data\crops` passes; at least 8 negative fixtures (missing `src` on M, unknown source, bad position rule, unknown unit, override to a non-existent path, `requires_pollination` without inflorescence, bad flag, missing `en` label) fail with the expected message; transcription counts (number of `conf: M` records per crop ≥ number of `[M:` tags in that crop's plan section, which the test counts in a copy of the section stored as fixture text).
- **Acceptance:**
  ```powershell
  & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -m pip install -e "E:\cropsim\tools\py[dev]"
  & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -m cropsim_tools.template check E:\cropsim\data\crops\tomato\tomato.yaml E:\cropsim\data\crops\potato\potato.yaml E:\cropsim\data\crops\maize\maize.yaml   # exit 0
  Get-ChildItem E:\cropsim\data\crops\*\paramsets\*.yaml | ForEach-Object { & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -m cropsim_tools.template check --paramset $_.FullName }   # each exit 0
  & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -m pytest E:\cropsim\tools\py\tests -q          # all pass
  & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -m ruff check E:\cropsim\tools\py               # clean
  & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -m cropsim_tools.paramtable evidence --crop tomato --template E:\cropsim\data\crops\tomato\tomato.yaml --out E:\cropsim\out\reports\evidence_tomato.csv   # file with > 100 rows
  ```
  Report: counts of records per flag per crop, and every plan value you could not represent cleanly.

### WP-03 Unity project creation and native plug-in spike (S1)

- **Goal:** the real Unity project `unity\CropSim` created and configured in batch mode, and proof that the native loader design (ADR-16) works in the Editor (including hot reload without restarting), in a Mono player and in an IL2CPP player, with zero-copy buffers and cross-thread log callbacks.
- **Size:** L.
- **Owns:** `unity\CropSim\` (whole project), `spikes\native_stub\` (stub DLL source, build files and `RESULTS.md`), `scripts\unity\`.
- **Inputs:** design §5.3 (the stub must export exactly these signatures), §7.1-7.3, §10.1; ADR-14 to ADR-16.
- **Tasks:**
  1. `scripts\unity\unity_env.ps1` (Unity path, project path), `unity_batch.ps1 -Project -Method [-Args] -Log [-NoGraphics]` (runs Unity, waits, returns Unity's exit code, scans the log for compile errors and licence failures), `unity_build_player.ps1 -Backend Mono|IL2CPP -Out <dir>`, `unity_tests.ps1 -Platform EditMode|PlayMode -Results <xml>`.
  2. Create the project: `& $UNITY -batchmode -nographics -quit -createProject E:\cropsim\unity\CropSim -logFile E:\cropsim\out\logs\unity_create.log`. Write `Packages\manifest.json` with the pins of design §7.1. Add `Assets\CropSim\Editor\ProjectSetup.cs` (`CropSim.Editor.ProjectSetup.Configure`): creates the URP asset and renderer under `Assets\CropSim\Settings\`, assigns them in Graphics and Quality settings, linear colour space, D3D12 then D3D11 for Windows, .NET Standard 2.1, unsafe code, company "CropSim", product "CropSim", Visible Meta Files and Force Text.
  3. Native stub in `spikes\native_stub\`: `CMakeLists.txt` (no vcpkg, static CRT) + `stub.c` + a copy of the §5.3 declarations, built with the `Visual Studio 18 2026` generator into `spikes\native_stub\out\`. A `-DSTUB_TAG=A|B` option changes the `build` field in `cs_build_info` so hot reload can be observed. `cs_debug_make_points` returns points on a sphere; `cs_debug_log(..., 1)` calls back from a `CreateThread` thread.
  4. Assembly `CropSim.Native` (`Assets\CropSim\Native\`): `NativeLibraryLoader` (shadow copy in Editor to `Temp\CropSimNative\`, `LoadLibraryExW`, `GetProcAddress`, `FreeLibrary`), hand-written `NativeApiV0` function-pointer table for the subset, ABI version check, `LogBridge` (static `[MonoPInvokeCallback]` + `ConcurrentQueue`; also try `[UnmanagedCallersOnly]` and record which back ends accept it), lease → `NativeArray<T>` adapter with `AtomicSafetyHandle` in the Editor. Editor menu "CropSim/Reload Native Core". Native directory from env `CROPSIM_NATIVE_DIR`, else EditorPrefs, else `spikes\native_stub\out\bin\Release` for now.
  5. Spike scene `Assets\CropSim\Spikes\NativeSpike.unity` + `NativeSpikeRunner`: loads the DLL, logs build info, gets 1 M points, uploads them zero-copy into a `GraphicsBuffer` and into a `Mesh` (Points topology), draws them with an unlit point shader, triggers 100 worker-thread log calls, measures timings, writes JSON to the path given by `-spikeOut <file>` and quits with exit code 0/1 when running with `-batchmode`.
  6. EditMode tests (`Assets\CropSim\Tests\EditMode\NativeLoaderTests.cs`): load, call, unload, reload 20 times; hot reload: load stub A, overwrite the source DLL with stub B, reload, assert the new build tag, all in one Editor process; lease release; version mismatch path (fake minor bump via a test hook) refuses to bind.
  7. `Assets\CropSim\Editor\BuildScript.cs` (`BuildWindowsPlayer`, args `-backend`, `-out`), with a post-process step that copies `cropsim_native.dll` + `.pdb` into `CropSim_Data\Plugins\x86_64\`. Build Mono and IL2CPP players. If IL2CPP fails with MSVC 14.51, retry with the 14.44 toolset (Unity picks the toolset through vswhere; document what you tried) and record the outcome for ADR-15.
  8. Open the project once through the real path `E:\Paradicsom_fejlődés\software\unity\CropSim` in batch mode and record whether import and IL2CPP work there (information only).
  9. `spikes\native_stub\RESULTS.md`: pass/fail per item, timings (load, 1 M point upload), IL2CPP toolset findings, callback attribute findings, anything that changes ADR-15/16.
- **Acceptance:**
  ```powershell
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\unity\unity_batch.ps1 -Project E:\cropsim\unity\CropSim -Method CropSim.Editor.ProjectSetup.Configure -Log E:\cropsim\out\logs\unity_setup.log -NoGraphics   # exit 0
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\unity\unity_tests.ps1 -Platform EditMode -Results E:\cropsim\out\test-results\unity_editmode_wp03.xml   # all pass, including hot reload
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\unity\unity_build_player.ps1 -Backend Mono   -Out E:\cropsim\out\unity\wp03_mono
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\unity\unity_build_player.ps1 -Backend IL2CPP -Out E:\cropsim\out\unity\wp03_il2cpp
  E:\cropsim\out\unity\wp03_mono\CropSim.exe   -batchmode -spikeOut E:\cropsim\out\logs\s1_mono.json   -logFile E:\cropsim\out\logs\s1_mono.log;   $LASTEXITCODE   # 0
  E:\cropsim\out\unity\wp03_il2cpp\CropSim.exe -batchmode -spikeOut E:\cropsim\out\logs\s1_il2cpp.json -logFile E:\cropsim\out\logs\s1_il2cpp.log; $LASTEXITCODE   # 0 (or documented failure + Mono fallback)
  Get-Content E:\cropsim\out\logs\s1_il2cpp.json   # abi 0.1, points 1000000, log_callbacks_received 100, graphicsDeviceName contains NVIDIA
  ```

### WP-04 Off-screen recording spike (S3)

- **Goal:** prove design §7.7 on this machine: a batch-mode player without `-nographics` renders a URP scene through render requests into a RenderTexture, converts to NV12 on the GPU, reads back asynchronously, pipes to ffmpeg and encodes with NVENC at exact frame counts; logs and gates the graphics adapter; renders a UI Toolkit chart off-screen.
- **Size:** L.
- **Owns:** `spikes\unity_recording\` (its own Unity project `spikes\unity_recording\RecSpike\`, run scripts, `RESULTS.md`).
- **Inputs:** plan §6.7, §7 items 11 and 13; design §7.6-7.7; ADR-14, ADR-20.
- **Tasks:**
  1. Create the project in batch mode (as WP-03 step 2, own minimal setup script with URP, D3D12 + D3D11, linear).
  2. Test scene: a procedurally generated recursive branching tree mesh (built in C#), an emissive material, a Volume with bloom, a moving camera on a deterministic orbit, a frame counter overlay rendered into the image.
  3. `CaptureRunner` exactly per design §7.7 items 2-5: `Update`-driven frame loop, `Time.captureDeltaTime`, `RenderPipeline.SubmitRenderRequest` with `UniversalRenderPipeline.SingleCameraRequest` (check `SupportsRenderRequest`), compute shader RGBA → NV12 BT.709 with vertical flip, `AsyncGPUReadback.RequestIntoNativeArray` ring of 6, writer thread to ffmpeg stdin. No `WaitForEndOfFrame`. Arguments: `-frames N -width W -height H -fps F -codec h264_nvenc|hevc_nvenc|libx264|png -format nv12|rgba -out <path>`.
  4. GPU gate per design §7.7 item 7 (log all `SystemInfo` graphics fields; refuse vendor 0x1414 or "Basic Render" with exit code 11; NVENC probe).
  5. Chart check: a `UIDocument` with `PanelSettings.targetTexture` set to a RenderTexture, a `VisualElement` drawing a sine polyline with `Painter2D`; after 3 frames read it back and save `chart.png`.
  6. Build a Mono player. Runs (all `-batchmode`, never `-nographics`): (a) D3D12 1080p30 H.264 300 frames; (b) the same with `-force-d3d11`; (c) 4K60 HEVC 600 frames for throughput; (d) PNG image sequence 60 frames, twice, to compare hashes; (e) `-force-d3d11 -force-driver-type-warp`, which must be refused with exit 11; (f) RGBA path vs NV12 path throughput. Record the session type (`query session`, console or RDP) for each run.
  7. Write `run_console_test.ps1` for the user to run once from the physical console and once over RDP with a disconnect during the render (plan §7 item 11); document it in `RESULTS.md` as a manual step.
  8. `RESULTS.md`: table of runs with adapter name, API, fps achieved, encode time, frame counts from ffprobe, hash equality for (d), and the batchmode UI Toolkit result.
- **Acceptance:**
  ```powershell
  E:\cropsim\spikes\unity_recording\out\player\RecSpike.exe -batchmode -logFile E:\cropsim\out\logs\s3_a.log -frames 300 -width 1920 -height 1080 -fps 30 -codec h264_nvenc -format nv12 -out E:\cropsim\out\spikes\s3_a.mp4; $LASTEXITCODE    # 0
  ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=codec_name,width,height,r_frame_rate,nb_read_frames -of csv=p=0 E:\cropsim\out\spikes\s3_a.mp4    # h264,1920,1080,30/1,300
  Select-String -Path E:\cropsim\out\logs\s3_a.log -Pattern 'NVIDIA RTX A2000'                                    # found
  E:\cropsim\spikes\unity_recording\out\player\RecSpike.exe -batchmode -force-d3d11 -force-driver-type-warp -logFile E:\cropsim\out\logs\s3_e.log -frames 10 -width 640 -height 360 -fps 30 -codec png -format rgba -out E:\cropsim\out\spikes\s3_e; $LASTEXITCODE   # 11
  # (d) two PNG runs into s3_d1 and s3_d2, then:
  (Get-ChildItem E:\cropsim\out\spikes\s3_d1\*.png | Get-FileHash).Hash -join '' -eq (Get-ChildItem E:\cropsim\out\spikes\s3_d2\*.png | Get-FileHash).Hash -join ''   # True (if False, report the per-pixel max difference)
  Test-Path E:\cropsim\out\spikes\s3_chart.png      # True, and RESULTS.md states its non-background pixel count
  ```

### WP-05 DOCX export spike (S4)

- **Goal:** prove that DocumentFormat.OpenXml 3.5.1 writes a valid DOCX (headings, bilingual text, a table, an embedded PNG, header/footer) in a .NET 8 console, in a Unity Mono player and in a Unity IL2CPP player, and that Hungarian culture formatting works under IL2CPP.
- **Size:** M.
- **Owns:** `spikes\dotnet_docx\` and `spikes\unity_docx\` (Unity project `spikes\unity_docx\DocxSpike\`, `fetch_nuget.ps1`, `packages.lock.json`, `link.xml`, `RESULTS.md`).
- **Inputs:** plan §6.6, Q62; design §7.8; ADR-19, ADR-21.
- **Tasks:**
  1. `fetch_nuget.ps1`: download `documentformat.openxml` 3.5.1, `documentformat.openxml.framework` 3.5.1, `system.io.packaging` 8.0.1 from `https://api.nuget.org/v3-flatcontainer/<id>/<ver>/<id>.<ver>.nupkg` into a new empty directory under `out\nuget\`, verify SHA-512 against `packages.lock.json` (create it on first run and print the hashes), extract `lib\netstandard2.0\*.dll` into the Unity project's `Assets\Plugins\Managed\OpenXml\` with their licence files.
  2. `SpikeDocx.cs` (engine-free, C# 9, netstandard2.1-compatible, one file shared by both projects via a linked file or copy): Heading 1/2 styles, paragraphs in English and Hungarian (`őűáéíóöüú ŐŰ`), a 50-row × 6-column table with header row repeat, a 1200 × 800 PNG generated in code, page header and footer with page numbers, document properties (title, creator "CropSim").
  3. `spikes\dotnet_docx\` net8 console using the NuGet packages directly; validates the result with `OpenXmlValidator` (Office2019) and prints the error count.
  4. Unity project: copy of the builder, `link.xml` preserving the three assemblies, a runner that writes the DOCX to `-out <path>`, runs the validator, formats `1234.5` and a date with `CultureInfo("hu-HU")` and `en-GB` into the document and the log, and exits 0/1. Build Mono and IL2CPP players (managed stripping Low first; then try Medium and report).
  5. Check every produced file with python-docx.
  6. `RESULTS.md`: pass/fail per backend and stripping level, validator errors, file sizes, timings, the formatted strings, link.xml content needed.
- **Acceptance:**
  ```powershell
  dotnet run --project E:\cropsim\spikes\dotnet_docx -- E:\cropsim\out\spikes\s4_dotnet.docx      # prints "validation errors: 0"
  E:\cropsim\spikes\unity_docx\out\mono\DocxSpike.exe   -batchmode -nographics -out E:\cropsim\out\spikes\s4_mono.docx   -logFile E:\cropsim\out\logs\s4_mono.log;   $LASTEXITCODE   # 0
  E:\cropsim\spikes\unity_docx\out\il2cpp\DocxSpike.exe -batchmode -nographics -out E:\cropsim\out\spikes\s4_il2cpp.docx -logFile E:\cropsim\out\logs\s4_il2cpp.log; $LASTEXITCODE   # 0
  & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -c "import docx,sys; [print(p, len(docx.Document(p).tables), len(docx.Document(p).inline_shapes)) for p in sys.argv[1:]]" E:\cropsim\out\spikes\s4_dotnet.docx E:\cropsim\out\spikes\s4_mono.docx E:\cropsim\out\spikes\s4_il2cpp.docx   # each: 1 table, 1 image
  Select-String -Path E:\cropsim\out\logs\s4_il2cpp.log -Pattern 'hu-HU'     # shows "1 234,5" style output (record the exact string)
  ```
  Manual item for the user (listed in `RESULTS.md`): open the three files in Word and confirm there is no repair prompt.

### WP-06 Point-cloud rendering spike (S2)

- **Goal:** prove design §7.5: 1, 2, 5 and 10 million points rendered from a structured `GraphicsBuffer` with procedural splats, colour modes, compute decimation and eye-dome lighting, at the plan's budget (30 fps with 2 M points at 1080p), and rendered off-screen in batch mode.
- **Size:** M.
- **Owns:** `spikes\unity_pointcloud\` (Unity project `spikes\unity_pointcloud\PcSpike\`, scripts, `RESULTS.md`).
- **Inputs:** plan §6.5 (view), §7 item 13; design §7.5; ADR-17.
- **Tasks:**
  1. Create the project (URP, D3D12).
  2. Point source: a Burst job generating N points (3D IFS fern-like plant plus a ground plane with noise) in the 16-byte layout of design §7.5, written into a `NativeArray`, uploaded with `GraphicsBuffer.SetData`.
  3. Renderer: HLSL shader with quad expansion from `SV_VertexID`, round splats, size in pixels or world units; colour modes intensity, height, return number, label, day (keywords + palette texture); `Graphics.RenderPrimitivesIndirect` with indirect args written by a compute pass that keeps a stable random subset per point id to meet a budget.
  4. Eye-dome lighting as a URP `ScriptableRendererFeature` using `RecordRenderGraph`.
  5. Benchmark: windowed player 1920×1080, scripted orbit, 600 frames per point count and colour mode, EDL on and off; measure with `FrameTimingManager` (GPU and CPU frame time) and report mean and 95th percentile.
  6. Off-screen check: in `-batchmode` render 2 M points through a render request into a RenderTexture and save a PNG.
  7. `RESULTS.md`: fps table, VRAM use (`nvidia-smi` before and after), budget verdicts, recommended per-tier budgets.
- **Acceptance:**
  ```powershell
  E:\cropsim\spikes\unity_pointcloud\out\player\PcSpike.exe -screen-width 1920 -screen-height 1080 -screen-fullscreen 0 -bench E:\cropsim\out\spikes\s2_bench.json -logFile E:\cropsim\out\logs\s2_bench.log; $LASTEXITCODE   # 0
  Get-Content E:\cropsim\out\spikes\s2_bench.json      # entries for 1M, 2M, 5M, 10M; 2M with EDL off has mean fps >= 30 (else documented)
  E:\cropsim\spikes\unity_pointcloud\out\player\PcSpike.exe -batchmode -offscreen E:\cropsim\out\spikes\s2_offscreen.png -points 2000000 -logFile E:\cropsim\out\logs\s2_off.log; $LASTEXITCODE   # 0
  Test-Path E:\cropsim\out\spikes\s2_offscreen.png     # True; RESULTS.md gives its non-background pixel count
  ```
  Note: the windowed benchmark needs a session with the hardware GPU (the RDP policy is set). If the session shows "Microsoft Remote Display Adapter" as the device, report the numbers as RDP numbers and list the console run as a manual item.

**Wave 1 parallelism:** all six run at once. WP-01 and WP-02 touch no Unity project; WP-03 to WP-06 each own one Unity project; no two WPs share a path. WP-03 does not wait for WP-01 because it uses the stub DLL that implements the frozen §5.3 subset.

---

## 3. Wave 2

Start after wave 1 is merged (coordinator) and the spike results have been read; ADR-15 to ADR-20 are then set to Accepted or Superseded. Each WP creates its worktree first: `& powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\wp_worktree.ps1 -Id <nn> -Slug <slug>` and works in `E:\cropsim_wt\wp<nn>`. Acceptance commands below use `E:\cropsim`; run them in your worktree path instead.

### WP-07 Foundation: RNG, hashing, memory budget, paths

- **Goal:** design §4.8 RNG and the hashing used by templates and state.
- **Size:** M. **Depends on:** WP-01.
- **Owns:** new files only in `core\include\cropsim\foundation\` and `core\src\foundation\` named `rng.*`, `distributions.*`, `stream_key.*`, `hash.*`, `canonical_json.*`, `memory_budget.*`, `utf8_path.*`, `platform_win.*`; tests `tests\cpp\foundation\{rng,distributions,hash,canonical_json,memory_budget,utf8_path}_test.cpp`.
- **Tasks:** Philox4x32-10 with Random123 known-answer vectors; `StreamKey` hashing (SplitMix64 chain); `Stream` API (`next_u32`, `next_u64`, `uniform01` 53-bit, `uniform(a, b)`, `normal`, `lognormal`, `truncated_normal`, `triangular`, `discrete` (alias table), `poisson_small`); `RngFactory` bound to a run seed; XXH3-128 wrapper `Hash128`; canonical JSON serialiser (sorted keys, shortest round-trip doubles via `std::to_chars`) and its hash; memory budget tracker (atomic counters per category, high-water marks); UTF-8 ↔ wide path helpers isolated in `platform_win.cpp`.
- **Acceptance:** `test.ps1 -Preset msvc -Config Release -Label unit` and the same for `clang`: all pass; tests include KAT, stream independence (adding draws in stream A leaves stream B unchanged), thread-count independence of a parallel fill, distribution moments within 4 standard errors at n = 10⁶, canonical JSON stable under key reordering; benchmark `cropsim_tests "[rng][!benchmark]"` reports ≥ 200 M uniform draws per second per thread (report the actual figure).

### WP-08 Units, template loader, validation, `cropsim validate`

- **Goal:** design §4.3 load pipeline in C++ with the shared schema, plus the CLI and ABI entry points.
- **Size:** L. **Depends on:** WP-01, WP-02, WP-07 (only `canonical_json` and `hash`; if WP-07 is not merged yet, code against the header names in this document and merge after WP-07).
- **Owns:** `core\{include\cropsim,src}\units\`, `core\{include\cropsim,src}\template\`, `cli\src\cmd_validate.cpp`, `cli\src\cmd_options.cpp`, `capi\include\cropsim\cs_template.h`, `capi\src\cs_template.cpp`, `tests\cpp\units\`, `tests\cpp\template\`, `tests\data\templates\`.
- **Tasks:** YAML → JSON with source positions; schema embedded via `EmbedFile.cmake` from `data\schema\crop_template.schema.json`; draft-07 validation; position-rule parser per `vocabulary.yaml`; unit conversion per `units.yaml` keeping originals; override application (paramset → scenario values → ad-hoc) with id-addressed template paths; semantic checks (all examples of plan §2.1 and design §4.3 step 5); typed `CropTemplate` for the fields that tomato variant B needs first (crop, propagule, axes, leaves, inflorescences, yield, phenology, clocks, scenario_options, biomass, optics, validation_ranges), with the rest kept as JSON; template hash over the effective template; diagnostics with line and column. CLI `validate` and `options` per design §6. ABI `cs_template_validate`, `cs_template_options`, `cs_template_hash`.
- **Acceptance:**
  ```powershell
  E:\cropsim\out\install\msvc\Release\bin\cropsim.exe validate E:\cropsim\data\crops\tomato\tomato.yaml --json      # exit 0
  E:\cropsim\out\install\msvc\Release\bin\cropsim.exe validate E:\cropsim\data\crops\potato\potato.yaml --json; E:\cropsim\out\install\msvc\Release\bin\cropsim.exe validate E:\cropsim\data\crops\maize\maize.yaml --json   # exit 0 each
  E:\cropsim\out\install\msvc\Release\bin\cropsim.exe validate E:\cropsim\tests\data\templates\bad_pollination.yaml --json   # exit 2, diagnostic path /yield/requires_pollination
  E:\cropsim\out\install\msvc\Release\bin\cropsim.exe options E:\cropsim\data\crops\tomato\tomato.yaml --json            # lists every option of plan §2.2 for tomato with en and hu labels
  & powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\test.ps1 -Preset msvc -Config Release      # all pass; the C++ and Python validators agree on every fixture (test reads the Python JSON report)
  ```

### WP-09 Environment and development clocks

- **Goal:** design §4.5 and §4.6 (rate functions, integration methods, clock set). Not the stage machine.
- **Size:** M. **Depends on:** WP-01, WP-07.
- **Owns:** `core\{include\cropsim,src}\environment\`, `core\{include\cropsim,src}\phenology\` files `rate_function.*`, `daily_integration.*`, `clock.*`, `clock_set.*`; `data\environments\`; `data\schema\environment.schema.json`; `tests\cpp\environment\`, `tests\cpp\phenology\clock*_test.cpp`.
- **Tasks:** chamber presets (`greenhouse_20C_14h`, `chamber_25C_16h`, `field_cool_12C_15h` and similar), synthetic season (site + sowing date + monthly climatology; include sample sites Gödöllő HU and Wageningen NL with values marked `conf: E`), day length (Forsythe CBM model), weather CSV parser with stress indices and validation; rate functions linear (with optional plateau and ceiling), beta (Yin), log rate law with covariate, table; integration mean, sine (24 hourly points), triangle; `DevelopmentClock` with sub-clocks.
- **Acceptance:** tests pass under both compilers, including: de Koning truss rate at 20 °C gives 7.22 days per truss for truss 1 and 9.21 days for truss 31 (plan §2.6, tomato-056); linear base 8 °C on a constant 20 °C day gives 12 degC_day; sine method equals mean method when Tmin = Tmax; beta rate is 0 at base and ceiling and 1 at optimum; day length at 47.6° N on 21 June is 16.0 ± 0.1 h with the sunrise/sunset definition (p = 0.8333°); weather file with a missing day is rejected with a diagnostic.

### WP-10 Plant state and day store

- **Goal:** design §4.7.
- **Size:** M. **Depends on:** WP-01, WP-07.
- **Owns:** `core\{include\cropsim,src}\plant\`, `tests\cpp\plant\`.
- **Tasks:** `OrganClass`, `OrganGroup` enums (design §3, §4.9); `OrganDescriptor` (static, append-only store with interned axis ids); root and stolon polyline node logs with birth days; `DayFrame` columns; `PlantBuilder` (mutation API used by models during a day) and `PlantView` (read-only day view); `DayStore` (append per day, random access, memory accounting, delta compression of old frames, never evicts); `state_at(day, fraction)` interpolation; state hash per day.
- **Acceptance:** tests pass: random-walk plant of 10⁵ organs over 300 days, all frames retrievable and bit-identical after compression round trip; interpolation endpoints equal the day frames; newborn organs scale from zero; hash changes if any single dynamic value changes and is identical across two builds of the same data; memory report printed; retrieval of a compressed frame < 5 ms (benchmark).

### WP-11 Unity integration of the real DLL

- **Goal:** `unity\CropSim` uses the real `cropsim_native.dll` from WP-01, with all assemblies of design §7.2 created (mostly empty), build script and test scripts in CI.
- **Size:** M. **Depends on:** WP-01, WP-03 (and its RESULTS.md).
- **Owns:** `unity\CropSim\` **except** `Assets\CropSim\Native\Generated\` (WP-12), `Assets\CropSim\Core\I18n\`, `Assets\CropSim\Core\Reports\`, `Assets\Plugins\Managed\OpenXml\` (WP-13); `scripts\unity\`.
- **Tasks:** native directory default → `E:\cropsim\out\install\msvc\RelWithDebInfo\bin`; keep the stub path only for tests; asmdefs for every assembly of design §7.2 with the stated references and `noEngineReferences` for `CropSim.Core`; `Main.unity` and `Capture.unity` empty scenes with a bootstrap component that loads the core and shows build info in a minimal UI Toolkit label; `BuildScript` takes the backend decided by ADR-15; add a player `-selftest` mode (load DLL, 1 M debug points uploaded, 10 frames rendered off-screen, exit 0); extend `scripts\ci.ps1` hook points by placing `scripts\unity\ci_unity.ps1` that `ci.ps1` calls if present.
- **Acceptance:** EditMode tests pass with the real DLL (`unity_tests.ps1 -Platform EditMode`); hot reload test passes after rebuilding the core with `build.ps1 -Preset msvc -Config RelWithDebInfo` while the Editor process stays alive (scripted in the test); release player (backend per ADR-15) `CropSim.exe -batchmode -selftest -logFile ...` exits 0 and logs the NVIDIA adapter.

### WP-12 C ABI binding generator

- **Goal:** generate the C# function-pointer table and struct definitions from the C headers (ADR-16), and verify them without Unity.
- **Size:** M. **Depends on:** WP-01, WP-02 (Python package skeleton), WP-03 (hand-written binding as reference).
- **Owns:** `tools\py\cropsim_tools\abi\` (generator, templates, ctypes binding), `tools\py\tests\test_abi_*.py`, `unity\CropSim\Assets\CropSim\Native\Generated\`, `tools\dotnet\AbiVerify\` (a net8 class library compiling the generated file with `AllowUnsafeBlocks`).
- **Tasks:** run `clang -Xclang -ast-dump=json -fsyntax-only` (from `C:\Program Files\LLVM\bin`) on `capi\include\cropsim\cropsim.h`; map C types to blittable C# types; emit `NativeApi.g.cs` (struct layouts with `[StructLayout(LayoutKind.Sequential)]`, function-pointer fields, a `Bind(Func<string, IntPtr> resolver)` method, ABI constants), avoiding function-pointer-first signatures; emit `cropsim_native.py` ctypes binding; layout test comparing `sizeof`/`offsetof` from a generated C file (compiled with cl) against `Marshal.SizeOf`/`OffsetOf` computed in `AbiVerify`.
- **Acceptance:**
  ```powershell
  & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -m cropsim_tools.abi generate --header E:\cropsim\capi\include\cropsim\cropsim.h --cs E:\cropsim\unity\CropSim\Assets\CropSim\Native\Generated\NativeApi.g.cs --py E:\cropsim\tools\py\cropsim_tools\abi\cropsim_native.py
  dotnet build E:\cropsim\tools\dotnet\AbiVerify -c Release            # 0 errors, 0 warnings
  & 'E:\Paradicsom_fejlődés\.venv\Scripts\python.exe' -I -m pytest E:\cropsim\tools\py\tests -q -k abi      # layout test and ctypes smoke pass
  ```
  Running the generator twice produces byte-identical output.

### WP-13 Engine-free C# core: i18n and DOCX report builder

- **Goal:** productise the WP-05 result: `CropSim.Core.I18n`, the DOCX report builder of design §7.8 with bilingual content and a user-template option, tested by xUnit without Unity.
- **Size:** M. **Depends on:** WP-05 (RESULTS.md and fetch script), WP-02 (i18n labels conventions).
- **Owns:** `data\i18n\` (`en.json`, `hu.json`), `unity\CropSim\Assets\CropSim\Core\I18n\`, `unity\CropSim\Assets\CropSim\Core\Reports\`, `unity\CropSim\Assets\Plugins\Managed\OpenXml\`, `unity\CropSim\Assets\CropSim\link.xml`, `tools\dotnet\CropSim.Core.Tests\`, `scripts\fetch_nuget.ps1` (moved from the spike).
- **Tasks:** string tables with all keys needed by the report and the menus of plan §6.4 (both languages, proper Hungarian); `I18n` loader with fallback to English and key-set check; `ReportModel` (metadata, stage calendar, statistics, comparison, chart image list, provenance rows, references, LiDAR settings) and `DocxReportBuilder` (default template built in; user `.docx`/`.dotx` styles part cloning); "simulated data" statement always present.
- **Acceptance:** `dotnet test E:\cropsim\tools\dotnet\CropSim.Core.Tests -c Release` passes, including: EN and HU reports from the same model validate with 0 `OpenXmlValidator` errors; key sets of `en.json` and `hu.json` are identical; a report using a user template inherits its Heading 1 font. Python check of both files with python-docx as in WP-05.

**Wave 2 parallelism:** WP-07, WP-09, WP-10, WP-11, WP-12, WP-13 start at once. WP-08 starts at once too but merges after WP-07 (it uses two WP-07 headers). Only WP-11 runs Unity on `unity\CropSim`; WP-12 and WP-13 verify through `dotnet`.

---

## 4. Wave 3

### WP-14 Stage machine, event bus, simulation skeleton, `cropsim run`
- **Size:** L. **Depends on:** WP-07 to WP-10.
- **Owns:** `core\…\phenology\` files `stage*`, `event*`, `trigger*`; `core\…\models\` files `organ_group_model.*`, `plant_model.*`, `test_models.*`; `core\…\sim\`; `data\schema\run_spec.schema.json`; `cli\src\cmd_run.cpp`, `cmd_metrics.cpp`; `tests\cpp\sim\`, `tests\cpp\phenology\stage*_test.cpp`, `tests\golden\msvc\`, `tests\golden\clang\` (first golden: a synthetic test model).
- **Content:** design §4.4, §4.6 (stages, triggers, parallel tracks, events), §4.9 interface and daily order, §4.11 `Simulation` without ensembles and bundles; a synthetic "stick plant" test model (one axis, one leaf per phyllochron) to exercise the loop.
- **Acceptance:** `cropsim run tests\data\runs\stick_plant.json --days 120 --hash-every-day --json` is identical across three runs; the golden test passes on both compilers; a run spec with an unknown option fails with exit 2.

### WP-15 Geometry primitives and OBJ export
- **Size:** M. **Depends on:** WP-07.
- **Owns:** `core\…\geometry\` files `cylinder*`, `leaf_surface*`, `superellipsoid*`, `flower_parts*`, `mesh_buffer*`, `frame*`, `lod*`; `core\…\io\obj*`; `tests\cpp\geometry\`.
- **Content:** design §4.12 primitives, vertex format, LOD rules, frame conversion with winding flip.
- **Acceptance:** watertightness and normal-orientation tests; frame conversion test (signed volume keeps its sign after conversion); OBJ of each primitive opens with Python `open3d` (`tools` test) and reports the expected triangle counts per LOD.

### WP-16 LiDAR v0 core: TLS, beams, back ends, analytic targets, PLY
- **Size:** L. **Depends on:** WP-07, WP-15 (mesh buffer type only).
- **Owns:** `core\…\lidar\`, `core\…\io\ply*`, `data\scanners\tls_generic.yaml`, `data\schema\scanner.schema.json`, `tests\cpp\lidar\`, `tests\data\lidar\`.
- **Content:** design §4.14 for the TLS type, sub-ray rings, `range_grouping` returns, intensity, noise, registration error, Embree and reference back ends behind `IRayScene`, PLY writer with header block.
- **Acceptance:** analytic targets of plan §7 item 9 (plane range error < 3 σ of configured noise; intensity ∝ cos θ / r² within 1 %; two planes inside one footprint give two returns at the right ranges; plane edge gives mixed returns); Embree and reference back ends produce identical first-hit triangle ids on 10⁶ random rays against a test mesh (ties broken by primitive id); a scan is identical with 1 and 46 threads; benchmark: 2 M pulses × 7 sub-rays on a 1 M-triangle mesh in < 5 s (report).

### WP-17 Unity UI shell
- **Size:** M. **Depends on:** WP-11, WP-13.
- **Owns:** `unity\CropSim\Assets\CropSim\UI\` and `Assets\CropSim\Runtime\Settings\`.
- **Content:** design §7.4 layout in UXML/USS; menus of plan §6.4 bound to placeholder view models; timeline control (day slider with stage ticks, play, pause, step, speed, loop); language switch EN/HU using `CropSim.Core.I18n`; settings persistence; quality tier switch.
- **Acceptance:** PlayMode test opens `Main.unity`, switches language and checks that every visible label changes; timeline control emits day-changed events at the configured speed; no missing i18n keys reported.

### WP-18 L-system engine
- **Size:** L. **Depends on:** WP-07, WP-10.
- **Owns:** `core\…\lsystem\`, `tests\cpp\lsystem\`, `tests\data\lsystems\`.
- **Content:** design §4.10 (modules, productions with context and probability, expression bytecode, derivation, turtle → organ graph).
- **Acceptance:** ABOP reference systems (Koch curve string lengths, a bracketed plant at depth n) give the published string lengths and symbol counts; stochastic systems are reproducible per seed and stream; derivation of 10⁶ modules < 200 ms (report).

**Parallelism:** WP-14, WP-15, WP-16, WP-17, WP-18 in parallel; WP-16 merges after WP-15.

---

## 5. Waves 4 and 5 (summaries; each is detailed by the coordinator before dispatch)

| WP | Goal | Owns | Depends on | Size |
|---|---|---|---|---|
| WP-19 Tomato variant B minimal | Indeterminate greenhouse tomato on the de Koning clock: phytomer axis, sympodial units (3 leaves + truss), compound leaf (11-leaflet template, tomato-013), truss with flowers, fruit set and sigmoid fruit growth with colour states, side-shoot removal | `core\…\organs\{phytomer,sympodial,compound_leaf,truss,flower,fruit,management}*`, `core\…\models\botanical*`, `tests\cpp\organs\`, `tests\golden\*\tomato_B_seed42_200d.json` | WP-14, WP-08, WP-09, WP-18 | L |
| WP-20 C ABI v1 and determinism suite | `cs_sim.h`, `cs_table.h`, `cs_job.h` implemented; ABI version 1.0; DLL vs CLI hash equality; 1000 create/destroy under ASan; regenerated bindings | `capi\include\cropsim\cs_{sim,table,job}.h`, `capi\src\cs_{sim,table,job}.cpp`, `tests\capi\` (new files) | WP-14, WP-12 | M |
| WP-21 Plant mesher and instancing | Organ graph + day state → mesh per LOD, submeshes per material class, instancing table, `cs_mesh.h`, OBJ/glTF export of a day | `core\…\geometry\plant_mesher*`, `instancing*`, `core\…\io\gltf*`, `capi\…\cs_mesh.*`, `cli\src\cmd_mesh.cpp` | WP-15, WP-19 (stick plant suffices to start) | L |
| WP-22 Recording module in the product | Port the S3 spike into `CropSim.Recording` + `Capture.unity`, job schema, GPU gate, segments, manifest, progress JSONL | `unity\CropSim\Assets\CropSim\Recording\`, `data\schema\job.schema.json`, `data\jobs\` | WP-04, WP-11 | L |
| WP-23 Mesh view and timeline wired to the core (checkpoint C4) | `SimulationController`, async runs, mesh upload per day and interpolated playback, realistic style, soil modes, camera rig | `unity\CropSim\Assets\CropSim\Runtime\` (except `Settings\`), `Assets\CropSim\Rendering\Styles\Realistic\` | WP-17, WP-20, WP-21 | L |
| WP-24 Metrics v1 | Counts, leaf area, height, depth, volumes, masses (geometry-derived, labelled potential), box counting 2D/3D with scale range and offsets, Horton-Strahler, validator against template ranges | `core\…\metrics\`, `tests\cpp\metrics\` | WP-21 | L |
| WP-25 LiDAR on plants and point-cloud view | Scene from the plant mesh, `cs_lidar.h`, scans as jobs, display buffer, point-cloud renderer and EDL ported from S2, below-ground mode `none` | `core\…\lidar\plant_scene*`, `capi\…\cs_lidar.*`, `cli\src\cmd_scan.cpp`, `unity\CropSim\Assets\CropSim\Rendering\PointCloud\` | WP-16, WP-21, WP-06, WP-23 merged | L |
| WP-26 Charts, tables, clipboard | `ChartModel`, Painter2D elements, `MultiColumnListView` tables over `cs_table_view`, TSV copy, chart images to clipboard and to PNG off-screen | `unity\CropSim\Assets\CropSim\Core\Charts\`, `Assets\CropSim\UI\Charts\`, `Assets\CropSim\UI\Tables\`, `Assets\CropSim\Runtime\Clipboard\` | WP-17, WP-20, WP-24 | L |

Unity scheduling: in wave 4 only WP-22 runs Unity on the main project. In wave 5, WP-23 runs first; WP-25 and WP-26 develop their Unity parts in their own worktrees (separate `Library`), so they may run Unity at the same time as WP-23 without sharing a project folder, and merge after WP-23.

---

## 6. Backlog for waves 6+ (plan phases P5-P10)

Each item becomes one or more WPs of size M or L when its wave is planned.

| Item | Plan ref | Notes |
|---|---|---|
| Variant F anchored and free modes for tomato, fit residuals from `variants.yaml` | §3.6, Q50 | needs WP-18; Python `variants` derivation WP alongside |
| Variant S for tomato (reduced TOMGRO/TOMSIM carbon loop), stress indices | §3.6, Q14, Q5 | |
| Per-organ-group variant mixing in UI and exports | Q51 | |
| All tomato scenario options (determinate *sp*, field bush, direct-seeded, management events, fruit types, harvest) | §2.2, Q37-Q41 | |
| DOCX report in the app with off-screen chart images | §6.6, Q62 | WP-13 + WP-26 |
| Ensembles (30 seeds), seed bands, statistics tables | Q13 | `cs_ensemble_*` |
| Comparison mode, linked timeline, split viewport | Q52 | |
| Run bundles save/load | Q49 | core + `view.json` |
| UAV, gantry and handheld scanners; wavelengths; below-ground modes see-through and excavated; plot instancing; waveform-peak returns; time-series scans | §6.5, Q54-Q60 | |
| LAS 1.4 PF6 extra bytes and LAZ (LASzip), CSV, export headers | Q59 | |
| Four style presets, underground inset, split above/below view, open husks | Q9, Q15, Q35 | |
| Quality tiers and integrated-graphics budgets | Q46 | |
| Maize modules (grass leaf, tassel, ear and kernels, root whorls, tillers, second ear, pollination) and variants F, B, S | §3.3, P7 | maize first in P7 |
| Potato modules (sprouting, stolons, tubers, mother tuber, TPS seedling, hilling, berries) and variants | §3.2, P7 | |
| Python: variant derivation, stick figure, DOI checks, L-Py and HELIOS++ cross-checks, matplotlib/python-docx fallbacks | §6.8, §7 items 6 and 9 | |
| Recording presets 1080p/4K, 30/60, H.264/HEVC, image-sequence master, camera paths, stage holds | Q65 | |
| Packaging: standalone build pipeline, LGPL ffmpeg in the player folder, licence inventory check, versioned release folder | Q44, Q66, Q68, Q69 | |
| Validation and catalogue tooling: assertions report, plausibility report, fractal atlas | §7, D6, D8 | |
| P10: sunflower blind fill test, Linux core build preset (gcc/clang), desktop VR view via OpenXR | §8 P10, Q25, Q70 | |
