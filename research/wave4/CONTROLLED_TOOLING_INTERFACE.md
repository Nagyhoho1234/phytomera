# Controlled tooling interface v1

Frozen before implementation, 2026-12-03. Coordinator baseline: main a5ee0f5.
Standard library Python; no native execution is authorized in this assignment.

## Ownership

A owns controlled_cases.py, controlled_tests/test_cases.py and W4_CONTROLLED_CASES_TOOLING.md.
B owns controlled_runner.py, controlled_tests/test_runner.py and W4_CONTROLLED_RUNNER_TOOLING.md.
C owns controlled_report.py, controlled_tests/test_report.py and W4_CONTROLLED_REPORT_TOOLING.md.
Coordinator owns this file, CONTROLLED_TOOLING_README.md and W4_CONTROLLED_TOOLING.md.
All code/test paths above are under research/wave4; handoffs are under docs/handoffs.
Additional fixture files, if required, are reserved exclusively under controlled_tests/fixtures_a,
controlled_tests/fixtures_b or controlled_tests/fixtures_c for their corresponding worker.
No package initializer or shared production changes.

## Actual depth-1 execution extension

The host execution prompt authorizes one serial native slot using the pinned
accepted MSVC/clang executables from W4_CONTROLLED_VERIFIED_RUNTIME.md. B retains
runner/runner-test ownership for measured storage telemetry and a resumable pilot
phase. A additionally owns controlled_tests/fixtures_a/execution_audit.py and
docs/handoffs/W4_CONTROLLED_EXECUTION_EVIDENCE_AUDIT.md. C additionally owns
controlled_tests/fixtures_c/execution_results_audit.py and
docs/handoffs/W4_CONTROLLED_EXECUTION_RESULTS_AUDIT.md. Coordinator owns
docs/handoffs/W4_CONTROLLED_EXECUTION.md and the final execution/report artifacts
under a new ignored out directory. Independent auditors must not launch native jobs.

`--pilot-first` freezes the full twelve-case depth-1 plan with REF-D1S1 preflight
and its complete recipe first. `--stop-after-pilot` is an execution-only stop;
`--resume --pilot-first` verifies and reuses the pilot receipts. Overall matrix
status stays inconclusive at a valid pilot stop. `pilot_status` records the gate.
Receipt and manifest `telemetry` add `sampled_peak_scratch_bytes`,
`sampled_peak_total_bytes`, `sample_count`, `elapsed_seconds` and exact retained
archive/evidence bytes. Manifest `last_invocation_elapsed_seconds` separates the
latest invocation from cumulative runner time. Stable retained-evidence bytes
exclude the mutable manifest and run lock. Sample peaks include completed-output
and compression/restore boundary observations and preserve prior maxima on resume;
they do not guarantee capture of every transient native write.

## Depth-4 execution extension

The user authorizes depth 4 as the finer, nonmaximum resolution; no depth-5 native
job is authorized by this extension. Preserve the 10 GiB budget, accepted binaries,
canonical plant density and all scientific tolerances. B may generalize resumable
pilot ordering to a full matrix at one canonical depth. C owns descriptive 1-to-4
comparisons and visible measured-depth tables in its report; missing depth 5 still
makes every prospective 4/5 decision inconclusive. A and C retain their audit-source
ownership and additionally own docs/handoffs/W4_CONTROLLED_DEPTH4_EVIDENCE_AUDIT.md
and docs/handoffs/W4_CONTROLLED_DEPTH4_RESULTS_AUDIT.md respectively. Coordinator
owns docs/handoffs/W4_CONTROLLED_DEPTH4_EXECUTION.md and fresh ignored artifacts at
out/w4-depth4-execution-20261203. Auditors may use the low-level streaming parser
as a wire reader while keeping independent identity and numerical equations.

The user's subsequent CPU-utilization instruction authorizes concurrent independent
native cases, superseding the earlier one-process execution policy for this depth-4
campaign. B additionally owns parallel_execution/parallel_cases.py and its tests;
C owns parallel_execution/merge_reports.py and its tests, both under research/wave4.
The supervisor enforces one global monitored 10 GiB campaign budget with headroom,
and each case retains its own immutable receipts and archives. Aggregation records
original manifest/receipt hashes and per-receipt artifact roots; it must not rewrite
the original evidence or hide redundant REF preflights. The existing REF-D1S1 pilot
is retained and reused. No depth-5 execution is authorized.

## RAM-I/O feasibility follow-up

The user subsequently requested depth-5 RAM-I/O feasibility. Coordinator owns
docs/handoffs/W4_DEPTH5_RAM_IO_FEASIBILITY.md and ignored probe artifacts under
out/w4-ram-io-probe-20261203. One real canonical depth-5 DAT-1 control is allowed
to verify native filesystem compatibility; it is not an 80-day experiment or a
completed matrix/refinement operand. Preserve accepted binaries and scientific
parameters. No new filesystem driver or machine-wide configuration is installed.

## Case manifest (controlled-cases-1)

Generator emits manifest.json with schema_version="controlled-cases-1", base_file_sha256,
base_revision, synthetic=false, and cases (list). Each descriptor has case_id,
depth (integer), input_path (POSIX relative to manifest directory), input_raw_sha256,
demand_rule, source_rule. A case is identified scientifically by case_id; the numerical
identity additionally includes depth, input bytes and actual build. Generator API:
generate_cases(base_path, output_root, case_ids=None, depths=(1,4,5)) -> manifest dict.
CLI: --base PATH --out NEW_ROOT [--cases ID ...] [--depths 1 4 5].
Do not equate Python JSON encoding with the native parsed-object digest.
Case input paths are `<case_id>/depth-<depth>.json`. Cases exposes
`verify_native_scenario_digest(input_path, native_scenario_json, expected_digest)`:
compare embedded content with numeric types preserved, then hash the native-emitted
scenario token text after stripping only insignificant whitespace. This uses native
serializer lexemes; it is not an independent Python float serializer. The
`verify-native --input PATH --bundle DAY0_BUNDLE` CLI provides a bounded day-zero check.

## Receipt (controlled-run-receipt-1)

Each immutable receipt is a JSON object with schema_version="controlled-run-receipt-1",
run_id, synthetic (boolean), case_id, depth, input_raw_sha256, case_sha256
(native digest or null), build (object: executable_sha256, source_revision, compiler,
plus available native metadata), mode, target_day, committed_day (integer or null),
status (planned/running/completed/failed/interrupted), validation
(object: status pending/valid/invalid/inconclusive, checks list), errors (list of
objects with code and message), artifacts (object keyed by role; values have path,
sha256, size_bytes). Paths are POSIX relative to the experiment root; reject escape
or unsafe aliasing. Process details include command, exit_code, elapsed_seconds,
stdout/stderr artifact roles. Completion alone never implies validation.

New bundle artifacts may additionally declare `compression="gzip"`, `raw_sha256`
and `raw_size_bytes`. Stored SHA/size identify the archive file; raw SHA/size
identify the complete original bytes and govern same-build byte equality. Verified
archives live at `archives/<raw_sha256>.csrun.gz`; identical results share that
object, including between bundle/checkpoint roles. Conflicting metadata is invalid.
`verify_bundle_archive(path, artifact)` verifies both identities;
`restore_bundle_archive(path, artifact, new_destination)` retrieves original bytes
without clobbering. `iter_bundle` transparently streams raw or gzip input. Existing
raw receipts remain report-readable; execution resumes require the same validator.

Manifest schema_version="controlled-experiment-1" has synthetic, build, cases
(original descriptors), runs (receipt relative paths or planned run descriptors).
Runner API plan_experiment(input_root, cases=None, depths=None, **options) -> dict;
CLI --input-root PATH --out NEW_ROOT [--exe PATH --source-revision REV --compiler NAME]
[--cases ID ...] [--depths 1 4 5] [--dry-run]. Resume is explicit --resume and must
rehash artifacts and enforce case/build identity. Native acceptance remains external.
The runner defaults to depth 1 only when no depths are supplied. Fine depths remain
explicit. The default experiment disk budget is 10 GiB (`--max-disk-gb 10`);
plans report retained compressed and temporary scratch estimates separately.
Compression estimates are provisional, not guaranteed measured sizes. Native writes
are monitored with a safety margin; budget exhaustion leaves incomplete evidence
inconclusive and preserves existing archives. Only the current attempt's new raw
staging/restore files are converted or released after verified archival/retrieval.
Runner exposes `iter_bundle(path, raw_fields=())`, yielding `(field, index, value)`
for each root value and one day/snapshot/hash record at a time (index is null for
scalar root fields). Native indent-2 bundles stream; small compact fixtures have a
separate enforced input-size bound. A raw field yields original JSON token bytes.
The optional `_fields=set()` collector records every root field, including empty
arrays, so validators can enforce the exact envelope at day zero.
Receipt validation identifies its scope; process/identity success alone is not
an accounting audit or complete scientific acceptance.

## Report

Report CLI: --manifest EXPERIMENT_MANIFEST --out NEW_ROOT.
Read receipt paths from runs, verify artifacts, extract one bundle at a time.
Native bundle schema is the staged controlled-run-1, not a fictional summary.
In that schema biological daily hashes are JSON arrays of sixteen uint8 values
(`std::array<uint8_t,16>`), and optical `child_path` is a uint32 scalar.
Report may expose an explicit synthetic fixture API but labels every synthetic result.
Failed integrity/accounting/preflight/replay is invalid; missing evidence is
inconclusive. Missing values remain null, never zero. Full-bundle checks and synthetic
summary arithmetic checks have separate coverage. Report output: standalone HTML,
CSV and JSON; 23 signed contrasts per estimand/depth and exact contract refinement.

## Integration rule

Workers can propose additive interface amendments through messages; coordinator edits
this file and informs all workers. No silent divergent schemas. Each worker reads
the full assignment and scientific contracts and cross-reviews another worker's
interface and negative tests without editing the other worker's files.
