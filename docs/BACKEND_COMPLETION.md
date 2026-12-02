# Native backend completion evidence

The production core now provides YAML/JSON crop loading with the embedded Draft7 schema and evidence checks, cultivar and scenario overrides, Philox4x32-10 keyed randomness, canonical XXH3-128 hashes, crop-specific daily clocks, immutable historical daily state, botanical tomato/maize/potato organ topology, managed lifecycle and harvest events, meshes, reference TLS scans, JSON metrics/provenance, OBJ/PLY/CSV exports, replay bundles, CLI commands and guarded C ABI access including jobs and leases.

## Scientific meaning

All three variants currently remain **scientific approximations**, explicitly disclosed in snapshot `model` and diagnostics. B generates botanical phytomers from declared template parameters. F currently modifies dimensions with independently keyed stochastic variation while preserving crop anchors; it is not a fitted formal fractal model. S adds a reduced intercepted-radiation/RUE source/sink budget; it is not a full calibrated TOMGRO/TOMSIM implementation. Outputs are simulated data and are not validated yield predictions. Backend fallback coefficients are retained as E records in diagnostics; loaded records preserve sources and physical pages.

Maturity is an event, harvest is an event, management termination ends the represented season, and max_days is only a numerical safety guard. Indeterminate tomato has no single whole-plant maturity date; fruit cohorts ripen independently and can be harvested repeatedly. Maize ears are axillary, about five leaves below the tassel; individual kernels fill after silking. Potato tubers terminate below-ground stolons. Tomato fruit parent organs are terminal sympodial-unit trusses. Stored frames never change during later steps.

## API contract

`cs_sim_run_to(sim,-1)` runs to the management/safety endpoint. `cs_sim_last_day` gives the safety ceiling; `cs_sim_current_day` gives the latest stored frame. Snapshot `lifecycle.planned_terminal_day` gives the configured endpoint and `stop_reason` distinguishes management from safety. JSON APIs use caller buffers, with needed including the trailing NUL. Meshes use32-byte position/normal/RGBA/organ-id vertices and context-owned immutable leases. Coordinates are metres, core right-handed Z-up; frame1 swapsY/Z and flips triangle winding for Unity. Leases survive producer destruction until release (context destruction invalidates all its leases).

Async simulation jobs support progress, wait, cancellation and status. Context destruction cancels jobs, joins its workers and invalidates owned objects. Handles are registry checked before dereference; tombstones prevent simulation/job/scan pointer reuse. Invalid/unknown handles and inputs return status errors. Scans support opaque first-hit triangle TLS, deterministic range noise/dropout, labels and explicit see-through-fiction metadata. Excavated mode, multiple beam returns and wavelength-resolved optics are not implemented.

## Verification

2026-12-02 initial integrated MSVC Release build and CTest: **59/59 passed**,1.66s wall time. Tests include Philox known answer, clocks/units, crop schema and provenance, malformed input, immutable state, deterministic incremental runs, three distinct lifecycle endpoints, repeated harvest, cultivar override selectors, temperature/water effects, botanical yield anchors, mesh indices/frame conversion/labels, exact triangle intersections, deterministic noisy TLS, parsable export records, C ABI handle/buffer protocols, retained mesh/scan leases, async completion and context teardown. Cross-compiler and AddressSanitizer results will be appended after execution.

## Remaining planned capabilities

This delivers a usable growing-plant slice, not all research backlog. Formal fitted fractal rewriting and per-organ model mixing, detailed carbon/organ demand calibration, full weather/soil coupling, compressed day store and memory-budget enforcement, interpolated meshes, packed generic column tables, glTF/RSML/LAS/LAZ, Embree/BVH acceleration, beam divergence/multiple returns/waveforms, UAV/gantry/handheld/plot scanning, full stress/management mechanics and ensemble ABI remain to implement. Replay bundles currently store run specification, provenance and last day and reconstruct deterministically; they do not contain a standalone compressed state archive. The CLI exposes validate/options/run/metrics/mesh/scan; errors preserve nonzero exit codes. Unsupported export/scanner modes fail explicitly.
