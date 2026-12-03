# Actual depth-5 controlled experiment on native Windows RAM

## Execution state

All twelve canonical depth-5 trajectories completed through DAT 80. All **239
physical native receipts** passed: 235 canonical receipts plus four exact duplicate
REF preflights from the isolated LOD recipes. The independent evidence, equation
and paired refinement audits passed. No planned native receipts remain.

The paired depth-4/5 report classifies **1,504 of 1,645 quantities as locally
agreeing and 141 as resolution-sensitive**. These are local comparisons under
the previously specified tolerances, not empirical validation or a continuum
error bound. Depths finer than 5 were not executed.

Model parameters, density (35 plants/m²), weather, treatment, initial conditions,
intervention and prospective scientific tolerances were kept fixed. No native
source or executable was changed for this campaign.

## Accepted native runtime

Both binaries report tested revision
`93eee1d7aa49cd5258d836703181a02275f51895`:

| Compiler | Executable | SHA-256 |
|---|---|---|
| `msvc 19.51.36263.0` | `E:/cropsim_wt/sp-w4-controlled-tests/out/install/msvc/Release/bin/cropsim.exe` | `7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508` |
| `clang-cl 23.1.7` | `E:/cropsim_wt/sp-w4-controlled-tests/out/build/clang/bin/Release/cropsim.exe` | `de28e00cc114cfc196b2e7700c226f900e2dfcd5344747861552369895012d88` |

The original base SHA-256 is
`4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083`.
Canonical depth-5 inputs are under
`out/w4-depth5-native-ram-20261203/inputs/`.

## Native RAM placement and bounds

OSFMount 3.3.1000 was installed from its official, hash-checked and correctly
signed installer. The native Windows RAM disk was allocated as 32 GiB, with a GPT
partition, NTFS and label `CROPSIM_RAM`, mounted as `R:`. Working output was under
`R:/w4-depth5-native-ram-20261203/`. WSL and NVMe were not the working-output route
for this experiment. Earlier WSL/NVMe feasibility measurements remain historical
diagnostics and are not represented as native RAM results.

The RAM working-file watchdog uses a 28 GiB global limit and 512 MiB headroom.
The pilot has a 10 GiB per-case limit; other cases have 6 GiB per-case limits.
Available host memory is checked before the original scheduler launches a worker.
Durable campaign evidence on E: has a separate 10 GiB limit. File-length samples
are telemetry rather than an OS filesystem quota, and RAM-disk allocation is
distinct from the measured lengths of files stored on that disk.

The 128 MiB native RAM sample measured 954.85 MiB/s for write/flush/hash and
1171.15 MiB/s for warm read/hash. These are short filesystem-pattern measurements,
not uncached hardware bandwidth or an estimate of complete experiment runtime.

## Scheduling and preserved attempts

The REF-D1S1 direct pilot passed before the additional case recipes started.
Eight case workers then ran alongside the pilot. Three queued LOD cases were
subsequently started in separate, exclusively locked roots so all twelve case
recipes could progress concurrently. The original scheduler later waits for their
locks and reuses their completed, unchanged manifests. The additional supervisor
is retained under `parallel-cases/extra-worker-logs/`.

A transient Windows status-file sharing violation interrupted the first parallel
supervisor. Its record and logs are retained. The corrected supervisor retries
that sharing violation and resumes the completed original receipts. Eight
uncommitted scratch files, totaling 14,147,169,842 raw bytes, were losslessly
archived to E:, recovered and SHA-256 checked before their RAM scratch copies were
removed. Their provenance is under `uncommitted-files/index.json`. Those attempts
are excluded from valid experimental results.

The first nine cases retain their original archived validator SHA-256,
`8d6a0915a02081ecb547b568804e2021d64239dc1a99aeb05ce8ac42d51efede`.
The additional three use validator SHA-256
`f607ee2e35754d99773018f7845347d3c9b42d1387b694aa2dd3923965e90efe`,
whose change is lock waiting and read-only reuse of already completed cases.
Scientific validation, wire reading and native execution semantics were unchanged.

## Evidence and reporting

The durable campaign is `out/w4-depth5-native-ram-20261203/`:

- `native-endpoints-preview.json` and `.csv`: historical preliminary direct-run
  snapshot observations. The final reports supersede these previews.
- `native-ram-benchmark.json`: measured native RAM sample.
- `backup-status.json`: measured durable-copy progress and its storage limit.
- `evidence/`: verified compressed native archives, original case receipts,
  scenarios, archived validators and execution logs.
- `case-evidence-audits/`: all twelve completed independent custody/replay audits.
- `finish-campaign.py`: completed final RAM-to-HDD custody checks, source-receipt
  merging, depth-5 reporting, separate equation checks, combination of the
  hash-pinned depth-1/4/5 source reports, and prospective refinement auditing.

The full matrix is designed to retain 239 valid physical source receipts: 235
canonical receipts plus four independently executed, byte-identical REF
preflights used by the isolated LOD recipes. Interrupted, uncommitted attempts
are recorded separately. The completed aggregate manifest SHA-256 is
`ad5ae19896cc49464cece2b83097b425f59008cb6ac7549bf1a7e542455a3bea`.

## Validation and final results

Tool tests passed: 73 tests and 78 subtests. The new exclusive-lock test verifies
that an observer waits for the current owner. The completed-resume regression
checks that a fully verified case's manifest stays byte-identical. Native runtime
hashes were checked again during execution.

The depth-5 result audit checked 972 daily rows, 2,430 event rows, 564 endpoints
and 1,081 signed contrasts. All twelve repeats, sixty checkpoints, seventy-two
no-ops, sixty continuations, three matched plant-v1 projections and twelve
cross-compiler controls passed. All twelve cross-compiler results had exact
diagnostic records and matching daily biology hashes. The evidence audit covered
all 139 physical archive files; the result audit visited 138 selected archive
paths. The additional physical duplicate preflight is covered by the separate
source audit. There are 135 distinct original bundle hashes.

Measured physical archive sizes total 2,282,622,959 compressed bytes and
102,067,481,824 expanded bytes, including the duplicate physical preflights. The
RAM working-file peak was **22,967,941,235 bytes (21.39 GiB)**. The complete durable
campaign occupied **2.57 GiB**, including quarantine, audit caches and reports,
within its 10 GiB persistent limit. Native RAM allocation was 32 GiB; it was
released after a final independent SHA-256 check matched 1,024 RAM files to their
durable copies. The reproducible 128 MiB benchmark sample was also identity-checked
before release. The release record is under `out/native-ram-setup-20261203/`.

All twelve fruit attached-plus-removed dry-mass endpoints pass the prospective
cell tolerance; the largest relative change is about 0.42%. The 141 sensitive
quantities comprise 138 contrasts and three cells. The sensitive cells are the
LOD-D0S0 attached leaf mass and its cumulative leaf/total shedding exports.
Two reported contrast sign reversals describe the same leaf-shedding effect,
reported as leaf and total exported mass: LOD D at S0 changes from
−29.2973627 mg at depth 4 to +2.0783363 mg at depth 5. They are not two independent
biological phenomena. Eight cases have changed discrete event histories, covering
eleven changed event identities/dates. Local endpoint agreement does not establish
whole-trajectory agreement.

| Case (CTRLPLANT- prefix omitted) | Fruit DM depth 4, mg/plant | Fruit DM depth 5, mg/plant |
|---|---:|---:|
| REF-D0S0 | 8054.265408 | 8054.265408 |
| REF-D0S1 | 9364.064353 | 9343.864643 |
| REF-D1S0 | 9149.147459 | 9160.706598 |
| REF-D1S1 | 8336.163462 | 8301.614002 |
| SHA-D0S0 | 1082.039995 | 1082.039995 |
| SHA-D0S1 | 817.123575 | 816.723037 |
| SHA-D1S0 | 1369.253565 | 1368.463900 |
| SHA-D1S1 | 958.914305 | 959.541963 |
| LOD-D0S0 | 8067.806139 | 8068.535476 |
| LOD-D0S1 | 9669.738212 | 9651.221111 |
| LOD-D1S0 | 9294.756559 | 9294.756559 |
| LOD-D1S1 | 8599.003105 | 8568.846888 |

The final reports are `report/index.html` (depth 5) and
`refinement-report/index.html` (hash-pinned depths 1, 4 and 5). The paired report
SHA-256 is `7ebf1dacca8befb591144daed1fe3af772c25d7cdb9cc36af23a113eca1eea07`.
`evidence-audit.json`, `independent-audit.json`, `refinement-audit.json` and
`execution-summary-final.json` record the separate checks. The standalone depth-5
audit correctly leaves its own missing depth-4 pairs unresolved; the separate
paired report and refinement audit resolve those comparisons using the archived
depth-4 evidence.

`resource-audit.json` reconciles all physical storage and supervisor measurements.
`execution-code-manifest.json` pins the retained final orchestration/audit source
snapshots; its SHA-256 is
`a9391730a97ba50613c204ca127fb53856c192331e3f2a47c89f5aae04b7d1d7`.
No task-owned processes or orphaned multiprocessing workers remained at cleanup.

## Parallel verification and audit provenance

Twelve independent trajectory workers, sixteen primary bundle-audit workers and
twenty-four archive-inspection workers ran ahead of the remaining native replays.
A five-second host sample during the trajectory/bundle audit stage measured
99.3% CPU with 34.3 GiB available memory. This was a phase measurement, not sustained
whole-campaign utilization: the resumed native supervisor recorded 38.18% mean
host CPU and a 100% peak. Its 6,211.078-second duration and the additional case
supervisor's 5,039.938 seconds overlap and must not be added as wall time.

Final publication reused the completed audits only after matching native raw and
stored archive hashes, scenario hashes, cached-result hashes and auditor source
identity. Original numerical audit sources are preserved in the cache folders.
The subsequent depth-5 HTML fix changed presentation only; AST comparisons verify
that the cached numerical implementation is unchanged outside the renderer or
export checker. Final custody checks still verify the durable files and complete
recipe gates. Reuse is explicitly disclosed in the final report/audit metadata.

The faster chunked native wire reader was checked against the original reader on
all 94 emitted records of a real DAT-27 depth-5 preflight: exact daily bytes and
strict parsed-value identity matched. `wire-reader-equivalence.json` pins that
check and both source hashes. This affects audit I/O, not accepted native binaries
or equations. The independent optical audit takes native absorbed PAR as input;
it is not a second radiative-transfer engine.

Audit checks caught omitted nested input manifests in the initial durable copy
and transient Windows file-sharing errors. The copy filter was corrected, all
1,024 source files were matched by SHA-256, and the affected custody checks were
rerun successfully. Failed audit outputs are retained outside the accepted case
audits. The final mirror uses a measured retained-byte counter rather than
rescanning the HDD tree before every small file.

An adaptive host-memory monitor recorded twenty native pause/resume pairs during
large allocations, with every paused process resumed. No native jobs remained
paused at completion. Its minimum observed available memory was 15,414,861,824
bytes, within the explicitly dated monitor scope; its thresholds are soft process
scheduling guards, not an OS memory quota. Pauses affect wall time, not simulation
state. The separate `W4_DEPTH5_NATIVE_REPLAY_PERFORMANCE.md` documents the observed
CPU-heavy native checkpoint path without claiming a function-level CPU profile.
