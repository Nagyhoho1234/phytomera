# Depth-5 RAM-I/O feasibility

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
