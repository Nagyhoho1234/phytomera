# Native backend: implemented state and verification

Current code is a usable production growing-plant slice for tomato, maize and potato. It is not the whole research backlog. Every snapshot declares `simulated_data:true` and `model.status:scientific_approximation`; loaded evidence flags, source identifiers and physical pages remain available in parameter tables and diagnostics. Backend fallback coefficients are explicitly E records with the actual used SI value.

## Implemented

- Embedded Draft7 crop-schema validation plus semantic checks; YAML/JSON input, automatic reference parameter sets, named or explicit UTF8 parameter-file paths, id-selector overrides and scenario options. Invalid dimensions/counts/fractions, unknown options and unsupported modes fail explicitly.
- Philox4x32-10 keyed streams with a published known-answer test; canonical XXH3-128 state/template hashes; immutable daily frames and deterministic incremental runs. History remains available after budget failures, which roll back continuation clocks.
- Crop-specific propagules and botanical architecture: tomato/TPS cotyledons, maize coleoptile, tuber-potato mother tuber; tomato terminal sympodial-unit trusses, maize axillary ears roughly five leaves below the tassel with individual kernels, potato below-ground stolon-tip tubers. Tubers initiate independently from flowering.
- Mapped tomato log-rate/table clocks, separate maize APSIM leaf response and template phase/switch parameters, and potato template-supplied thermal coefficients. Reference calendar emergence/flowering/maturity priors have an explicitly E temperature transformation. Leaf and lifecycle thermal sums have distinct names and metadata.
- Separate actual/reference lifecycle events, repeated ripe tomato harvest, shoot topping/leaf management, crop-specific management termination and a numerical safety stop. Physiological maturity and harvest do not mean organism death. Cold weather can leave maturity unreached when calendar management ends; actual maturity then remains null.
- F root architecture uses a formal parameterized branching L-system: weighted parallel rewriting, stable lineage keys, turtle branch stacks, scaling and symbol budgets. F leaves/shoots use independently keyed bounded dimension variation. Nonselfsimilar reproductive organs retain botanical anchors. Grammar coefficients remain E rather than fitted crop fractal parameters.
- S uses a daily gDM source/sink budget: explicit PAR or a disclosed global-radiation-to-PAR fraction, actual prior photosynthetic area, RUE, maintenance, propagule reserve, stage-dependent allocation quotas and organ dry-matter fractions. The full balance closes through harvest and leaf removal. Allocated matter controls actual leaf area/mesh expansion and fruit/tuber/kernel radius. Main-axis structural anchors remain development-clock geometry; initiated organs may remain unexpanded under starvation. This is a reduced physiological approximation, not calibrated TOMGRO/TOMSIM or a validated yield forecast.
- Six organ-group variant assignments compose F/B architecture and optional whole-plant S carbon feedback. Enabling S for any group activates the disclosed common carbon loop over group demands.
- Chamber, synthetic-season, explicit daily-temperature and validated daily weather CSV inputs. Weather requires consecutive day1..N and temperature; optional radiation/PAR/water/N indices drive daily state. Series and hash are embedded in bundles. Exhaustion fails; cycling requires an explicit option.
- Labelled meshes, core/Unity frame conversion with winding correction, LOD/group masks, immutable leases and interpolation between stored adjacent frames. Typed leased organ, metrics, stage/event and provenance column tables coexist with JSON APIs.
- Deterministic opaque first-hit TLS with a reusable double-precision median-split BVH, independent brute traversal cross-check, range noise/dropout, scientific organ labels, exact central raster ray, soil occlusion and explicit see-through-fiction metadata. Display colors support intensity, height, class and individual organ id.
- OBJ/PLY/glTF2.0 mesh export, hierarchical3D RSML roots, CSV/PLY/LAS1.4PF6/LAZ point export. LAS extra bytes preserve organ id/class/day; metadata identifies simulated local coordinates and synthetic returns. Stream-based writing supports Unicode filenames.
- Standalone v2 bundles contain the resolved template, every stored frame, provenance and continuation state. Loading needs no original template/weather files and does not re-simulate history. Resumed future states match uninterrupted runs.
- Guarded C ABI simulation/scanner/job lifetimes, progress/wait/cancellation, worker-error propagation to caller diagnostics, leased buffers that survive producer destruction, registry-checked handles and tombstones preventing address reuse. Context destruction cancels jobs, joins workers and releases owned allocations. The CLI exposes validate/options/run/metrics/mesh/scan with meaningful exit codes and UTF8 argv/input/output handling.
- Direct CLI startup sets process-only Win32 error mode0x8003 and routes CRT diagnostics to stderr. No registry or machine settings are changed.

## ABI details

`cs_sim_run_to(sim,-1)` runs to management/safety termination. `cs_sim_last_day` gives the safety ceiling; `cs_sim_current_day` gives the latest stored frame. Snapshot `lifecycle.planned_terminal_day` gives the configured endpoint; `physiological_maturity_day` is the actual reached date and `reference_physiological_maturity_day` is the prior. JSON buffer `needed` includes NUL.

Meshes use32-byte position/normal/RGBA/organ-id vertices in metres. Core coordinates are right-handed Z-up; Unity frame1 swapsY/Z and flips winding. Leases remain valid until release, even after the simulation/scanner is destroyed; context destruction invalidates its leases. Typed columns are F64 or UTF8 pointer arrays with documented stride.

Point classes are stable constants in`cs_lidar.h`:0soil/unknown,1stem,2leaf,3root,4flower,5fruit,6tuber,7kernel,8ear,9stolon,10seed,11cotyledon,12tassel,13coleoptile,14inflorescence,15mother tuber. Soil has individual organ id0. LAS standard classification is separate from the exact scientific class extra byte field.

Weather usage: `environment:{mode:"weather_file",weather_file:"absolute/path.csv"}`. CSV columns: `day,temperature_degC` plus optional `date,radiation_mj_m2_day,par_mj_m2_day,water_stress,nitrogen_stress`. Dates are metadata; day indexing is explicit.

## Verification

Build/test commands run from the isolated ASCII worktree with the project development shell and process error-dialog suppression. Dependencies use the existing approved vcpkg installation; no new dependency was introduced.

```powershell
. E:\cropsim\scripts\process_errors.ps1
. .\scripts\devshell.ps1
Set-Location E:\cropsim_wt\core-completion
cmake --build --preset msvc-release
ctest --test-dir out/build/msvc -C Release --output-on-failure -j4
cmake --build --preset clang-release
ctest --test-dir out/build/clang -C Release --output-on-failure -j4
cmake --build --preset msvc-asan-relwithdebinfo
ctest --test-dir out/build/msvc-asan -C RelWithDebInfo --output-on-failure -j4
```

Final matrix: **MSVC Release78/78passed1.42s; Clang Release78/78passed1.38s; MSVC AddressSanitizer76/76passed33.11s**. No sanitizer errors. A final unused-variable warning was removed without behavior changes. ctypes and the Python Unicode subprocess are intentionally excluded under ASAN because an instrumented DLL cannot load into the uninstrumented Python process.

Tests cover RNG known answer, clocks/units, crop schema/provenance, invalid inputs, UTF8 template/cultivar and actual Unicode argv paths, immutable/history determinism, distinct lifecycle endpoints, temperature-sensitive actual events, repeated ripe harvest, organ anchors/propagules, formal L-system scaling/lineage/budget, source-sink conservation and light/dark morphology, weather and bundle relocation/resume, memory failures, mesh coordinates/winding/labels/interpolation, exact triangle/BVH/raster hits, noisy TLS/classes, typed table lease lifetime, stale handles, asynchronous errors/cancellation/teardown and export records.

Independent laspy readback verified both LAS and compressed LAZ version1.4PF6 with exact full organ ids/classes/days and coordinates within1e-8. Prior integrated matrix73/73MSVC,73/73Clang and71/71ASAN passed without sanitizer errors. The earlier sanitizer-only async timeout was fixed by caching immutable parameter/clock lookups.

## Remaining research/backlog scope

Not implemented: fitted fractal residuals/free fractal placement; detailed calibrated photosynthesis/transport/organ-demand models; mechanistic water/nitrogen/soil and photoperiod coupling; full crop bud-fate/pollination/senescence mechanics; compressed day history and a single aggregate memory allocator for every context allocation; asynchronous mesh generation/instanced batches; native ensemble/comparison ABI; production Embree/binned-SAH traversal; beam divergence/sub-rays/multiple returns/waveforms/wavelength optics; UAV/gantry/handheld/plot scanning and excavated-root transforms. The scanner is TLS first-hit, and its limits are exported explicitly. The day budget currently preserves frames and fails transactionally rather than compressing them. S main-axis geometry and all E scenario priors require future calibration/validation before scientific yield use.


