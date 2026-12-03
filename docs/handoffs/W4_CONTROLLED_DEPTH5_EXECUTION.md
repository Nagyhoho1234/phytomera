# Actual depth-5 controlled experiment on native Windows RAM

## Execution state

All twelve canonical depth-5 trajectories reached DAT 80 and passed the runner's
direct-run validation. The full checkpoint, repeat, continuation, legacy parity
and cross-compiler recipes remain in progress. Independent final audits and
depth-4/5 acceptance classifications are pending. Preliminary native snapshots
must not be treated as a completed refinement report.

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
signed installer. The native Windows RAM disk is allocated as 32 GiB, with a GPT
partition, NTFS and label `CROPSIM_RAM`, mounted as `R:`. Working output is under
`R:/w4-depth5-native-ram-20261203/`. WSL and NVMe are not the working-output route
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

- `native-endpoints-preview.json` and `.csv`: hash-checked direct-run final
  snapshot observations, explicitly preliminary pending complete controls/audits.
- `native-ram-benchmark.json`: measured native RAM sample.
- `backup-status.json`: measured durable-copy progress and its storage limit.
- `evidence/`: verified compressed native archives, original case receipts,
  scenarios, archived validators and execution logs.
- `case-evidence-audits/`: independent per-case custody/replay audit outputs as
  completed case roots become available.
- `finish-campaign.py`: waits for completion, checks final RAM-to-HDD custody,
  merges the source receipts, generates depth-5 results, runs separate equation
  checks, combines hash-pinned depth-1/4/5 source reports, and audits prospective
  refinement arithmetic.

The full matrix is designed to retain 239 valid physical source receipts: 235
canonical receipts plus four independently executed, byte-identical REF
preflights used by the isolated LOD recipes. Interrupted, uncommitted attempts
are recorded separately. Final observed counts and hashes remain pending.

## Validation and remaining work

Tool tests passed: 73 tests and 78 subtests. The new exclusive-lock test verifies
that an observer waits for the current owner. The completed-resume regression
checks that a fully verified case's manifest stays byte-identical. Native runtime
hashes were checked again during execution.

Complete the actual replay recipes and separate source, equation and refinement
audits before reporting final scientific classifications. Retained bytes and
sampled working peaks must come from the completed telemetry, not provisional
archive-ratio estimates. The separate
`W4_DEPTH5_NATIVE_REPLAY_PERFORMANCE.md` documents the observed CPU-heavy native
checkpoint path without claiming an exclusive function-level profile.
