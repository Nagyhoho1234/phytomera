# Depth-5 native checkpoint performance observation

The campaign subsequently completed with all 239 native receipts and separate
audits passing; final results are in `W4_CONTROLLED_DEPTH5_EXECUTION.md`. The
observations below remain interim profiling observations rather than final
process durations. Source inspection was checked against the tested commit, not
inferred from the later worktree HEAD.

Native Windows RAM I/O is active on the 32 GiB OSFMount NTFS volume `R:`.
All twelve canonical depth-5 direct trajectories reached DAT 80 and passed the
runner's direct-receipt validation. The longer checkpoint/replay controls are
still running; this note does not claim matrix or refinement acceptance.

## Measured observation

The REF-D1S1 direct process took 22.9845624 seconds; its complete receipt,
including archival and validation, took 91.4507546 seconds. Its repeat process
took 21.3119420 seconds, and its receipt took 132.7930689 seconds.
At DAT 27, a no-op restore process took 126.4198161 seconds; a DAT-27-to-80
continuation process took 155.7100506 seconds.

During the pilot ripening no-op restore, PID 61220 accumulated 716.25 seconds of
user CPU and had approximately 4.624 GiB resident memory. Windows process I/O
counters recorded exactly 1,295,785,453 bytes read, equal to the full input-file
size, with zero output bytes at that observation. The input was
`R:/w4-depth5-native-ram-20261203/pilot-case/runs/CTRLPLANT-REF-D1S1-depth-5--ripening-noop/attempt-1fdda0ce830845e1a50a2b474ec848aa/checkpoint.input.csrun`.
These are live observations, not the final process duration. Available host RAM
remained over 44 GiB during subsequent inspection. The short native RAM
write/flush/hash sample measured 954.85 MiB/s.

## Source inspection, without changing the accepted native build

The tested source worktree is `E:/cropsim_wt/sp-w4-controlled-tests`, tested
revision `93eee1d7aa49cd5258d836703181a02275f51895`.

`core/src/sim/w4_controlled_io.cpp:273` implements `resume_to` by calling
`detail::run_checked` and comparing the committed history. Its callback compares
snapshots, daily biology hashes, complete diagnostic records and closing state.
`equal_record` at line 33 compares `actual.dump()` with `expected.dump()`, so
the large optical records are serialized for comparison. The CLI then serializes
the resulting output bundle again.

This establishes a CPU-heavy replay/serialization path worth profiling next.
It does not establish a percentage attribution to a particular function: no
native CPU stack profile was captured. The entire input having been read while
user CPU continued to accumulate separates this observed phase from HDD transfer
latency. RAM I/O cannot remove the required native replay work.

A future native optimization must preserve the existing exact comparison
semantics, including numeric representation and signed zero where applicable.
Simply replacing canonical serialized comparison with permissive numeric equality
could weaken the accepted contract. No native sources or binaries were changed
for this experiment.

Interim receipt timing data is retained under
`out/w4-depth5-native-ram-20261203/timing-observation.json`; the native I/O sample
is `native-ram-benchmark.json` in that directory. Final accepted conclusions still
depend on the completed source, equation and refinement audits.
