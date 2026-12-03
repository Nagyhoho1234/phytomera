# Depth-5 RAM-I/O feasibility

The native Windows campaign is now complete: all twelve depth-5 cases, 239
physical receipts and the evidence/equation/refinement audits passed. See
`W4_CONTROLLED_DEPTH5_EXECUTION.md` for final measurements and conclusions. RAM
working files peaked at 21.39 GiB; durable campaign storage is 2.57 GiB. The
verified 32 GiB RAM volume has been released. The chronological observations
below preserve what was known at each earlier stage.

## Native Windows execution update

The WSL investigation below was the wrong implementation of the requested native
RAM I/O. Its NVMe recommendation is superseded by the user's explicit native RAM
requirement. Neither WSL nor NVMe is used for the current depth-5 working output.

PassMark OSFMount 3.3.1000 was downloaded from the official site, checked against
SHA-256 `5986bebd3f4954580b5ec910749712e533438a5ef4589c17562f6b07f386cb76`,
and its valid PassMark Authenticode signature was verified before installation.
The elevated installer completed without requiring a restart. A 32 GiB native
RAM disk is mounted as `R:` with NTFS and label `CROPSIM_RAM`.
Physical GPT emulation is used because Python's strict path resolution failed on
OSFMount's logical emulation. The empty logical disk was identity-checked and
replaced before any native experiment output was written.

Setup scripts, installer log, volume identity and mount transcripts are retained
under `out/native-ram-setup-20261203/`. Canonical depth-5 inputs are under
`out/w4-depth5-native-ram-20261203/inputs/`. The actual REF-D1S1 pilot recipe is
running at `R:/w4-depth5-native-ram-20261203/pilot-case/`, using the previously
accepted MSVC and clang binaries. Its per-case monitor enforces a 10 GiB working
budget. The separate `pilot/manifest.json` is an unexecuted full-matrix plan:
its provisional estimate exceeded 10 GiB, so the pilot was launched as a single
case recipe instead. No estimate was presented as measured storage.

The 80-day pilot direct trajectory passed the runner's validation. Eight additional
case workers are running on the native RAM disk, with 6 GiB per-case limits, a
28 GiB global RAM working limit and a 20 GiB available-memory launch gate. The
durable evidence copy has a separate 10 GiB limit. These limits distinguish RAM
scratch from retained HDD evidence; the depth-5 campaign is not represented as a
10 GiB total working-space experiment.

The remaining three queued LOD cases were subsequently started in their own
exclusive case roots as well, bringing the active case recipes to twelve
including the pilot. Their additional job supervisor is recorded under
`parallel-cases/extra-worker-logs/`. The original scheduler later waits for the
exclusive case lock and reuses their unchanged completed manifests. Resuming a
fully completed case now verifies its custody without rewriting its manifest.
This changes orchestration only. The first nine case recipes retain their
original archived validator SHA; the additional three archive the updated
lock-waiting validator SHA. Native executable identities and scientific checks
are unchanged. Both supervisor records remain part of the execution provenance.

A Windows sharing violation during atomic supervisor-status replacement stopped
the first parallel invocation. The supervisor now retries transient sharing
violations and supports resuming existing case receipts. Before resuming, eight
uncommitted scratch files (14,147,169,842 raw bytes) were losslessly archived to E:,
fully decompressed and hash-checked, then removed from their original RAM scratch
paths. They remain explicitly excluded from completed experimental evidence.
The original supervisor record and logs are preserved. No completed receipt was
changed or discarded.

The native RAM 128 MiB filesystem-pattern sample measured 954.85 MiB/s for
write/flush/hash and 1171.15 MiB/s for warm read/hash. This includes hashing and is
not a prediction of campaign runtime. The benchmark record is
`out/w4-depth5-native-ram-20261203/native-ram-benchmark.json`.

Verified immutable archives are being copied to E: while execution continues;
completed case roots are copied with original receipts and validator source.
`backup-status.json` records measured durable bytes. The finishing script waits
for all twelve completed case roots and the completed supervisor, verifies the
final RAM-to-HDD copy, merges the original receipts, runs the depth-5 report and
the separate equation audit, combines the hash-pinned depth-1/4/5 reports, and
checks the prospective refinement arithmetic separately. A per-case independent
evidence audit also checks all physical source receipts, including duplicate
REF preflights. No full-matrix result or convergence decision is claimed until
these actual checks finish.

Official CLI documentation: https://www.osforensics.com/tools/OSFMount-Users-Guide.pdf

## Earlier feasibility investigation (superseded placement recommendation)

The machine has 127.24 GiB physical memory; 90.68 GiB was free during inspection.
E: is the 10 TB external USB HDD and C: is the 4 TB NVMe SSD, with about 342 GiB
free. No general-purpose Windows RAM-disk driver was installed. An existing Ubuntu
WSL environment exposes a 31.21 GiB `/dev/shm` tmpfs, accessible from Windows as
`\\wsl.localhost\Ubuntu\dev\shm`.

## Actual I/O checks

A Windows process created, flushed, atomically renamed, read and hash-verified files
on that RAM-backed filesystem. A live Linux helper was necessary: the first short
probe disappeared when the otherwise-idle WSL environment shut down. The later
probe kept its own helper alive until verified durable output was preserved, then
released only that helper. No WSL shutdown, swap setting or system configuration
was changed.

The same 128 MiB sample was written with flush/fsync and verified at all locations:

| Location | Write + fsync + hashing | Warm read + hashing |
|---|---:|---:|
| WSL RAM filesystem through the Windows bridge | 42.18 MiB/s | 19.83 MiB/s |
| E: HDD | 98.70 MiB/s | 628.98 MiB/s |
| C: NVMe SSD | 598.90 MiB/s | 531.63 MiB/s |

These are one short filesystem-pattern measurement, including hashing, rather than
uncached hardware bandwidth or a prediction of matrix elapsed time. The local read
results include cache effects. The important observation is that the available
Windows-to-WSL bridge negates the speed advantage of the underlying RAM filesystem.
It is a poor choice for the accepted Windows executable's heavy scratch I/O.

## Real depth-5 native compatibility control

The accepted MSVC executable (SHA-256
`7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508`,
tested revision `93eee1d7aa49cd5258d836703181a02275f51895`) ran canonical
REF-D1S1 at depth 5 through **DAT 1**, writing its native bundle directly to tmpfs
through the Windows UNC path. It exited 0 in 0.2209359 s. The complete bundle was
7,372,440 bytes, SHA-256
`8a41cc4e5a73820be0940165e86b4b586101fc9b6621ef9e3a0ce0f1c13d81b9`.

Independent Python source/material accounting passed through DAT 1, with selected
gross 24.661130904039517 mg CH2O. The identical native run on C: NVMe exited 0 in
0.1153712 s and produced byte-identical complete output. These tiny timings are
compatibility observations, not an 80-day performance benchmark.

The RAM output was losslessly gzipped to E: (169,620 bytes) and its recovered
SHA-256 was checked before the keepalive helper was released. Actual process,
input, stdout/stderr, benchmark and independent-check records are retained under
`out/w4-ram-io-probe-20261203/`, including `comparison-verified.json`,
`native-process.json`, `day1-independent-check.json` and `depth5-day1-ram.csrun.gz`.

## Recommended execution placement

There is enough RAM for bounded depth-5 scratch, but a fast native Windows RAM
filesystem would require another filesystem driver. The existing WSL RAM route is
slower than even E: for this test. The readily available faster route is **C: NVMe
scratch, with verified compressed evidence copied to E:**. Windows can also cache
the hot files in available memory. A RAM-disk installation is a separate system
change and was not performed.

No full 80-day depth-5 trajectory or twelve-case depth-5 matrix was run in this
feasibility check. Depth-4/5 endpoint and contrast classifications remain pending;
the one-day control does not establish convergence. Native binaries, model
parameters, plant density and scientific tolerances were unchanged.
