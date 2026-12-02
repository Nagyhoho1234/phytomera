# Point cloud renderer verification

Verified 2 December 2026 on Unity 6000.3.28f1, Direct3D12, NVIDIA RTX A2000 12 GB, driver 596.71, through the existing RDP session. This tests the renderer with a synthetic point fixture, not crop-model accuracy or end-to-end TLS scan generation.

The off-screen render path passed for 10 million and 50 million source points at 1920×1080 with EDL enabled. The 10 million image contained 732,473 non-background pixels; the 50 million image contained 739,131. Both PNGs were written. The 50 million fixture generated in 59.1 ms and uploaded in 375.3 ms; its position/packed-point buffer alone is 762 MiB, plus separate metadata buffers. A successful 50 million point frame is a capacity smoke test, not a frame-rate result.

The benchmark completed all 44 configurations, each with 600 measured frames after 40 warm-up frames. It covers 1/2/5/10 million points, all five colour modes, EDL on/off, and 10 million source decimation to 2/5 million display budgets. One render request per frame is synchronized with a one-pixel GPU readback, so the recorded wall interval includes completion of that GPU work. There is no window presentation cost. FrameTimingManager supplied no positive GPU timing samples in this mode; its zero GPU values mean unavailable, not zero GPU cost.

Height-colour results:

| Source points | Display budget | EDL | Mean fps | Wall p95 ms |
|---:|---:|:---:|---:|---:|
|1,000,000|1,000,000|off|281.3|3.73|
|2,000,000|2,000,000|off|184.5|5.61|
|5,000,000|5,000,000|off|90.0|11.30|
|10,000,000|10,000,000|off|48.0|21.06|
|10,000,000|10,000,000|on|47.3|21.42|
|10,000,000|2,000,000|off|165.1|6.24|
|10,000,000|2,000,000|on|160.4|6.40|
|10,000,000|5,000,000|off|83.4|12.21|

`nvidia-smi` whole-device VRAM was 2183 MiB at baseline and 2464 MiB at the 10 million height/off checkpoint, a 281 MiB increase. This is a whole-device observation, not an isolated graphics-allocation counter. Other configuration VRAM fields left at zero were not measured.

Reproduce after `build_player.ps1`:

```powershell
. E:\cropsim\scripts\process_errors.ps1
E:\cropsim\spikes\unity_pointcloud\out\player\PcSpike.exe -batchmode -bench E:\cropsim\out\test-results\pointcloud-benchmark.json -rtbench -logFile E:\cropsim\out\logs\pointcloud_benchmark.log
E:\cropsim\spikes\unity_pointcloud\out\player\PcSpike.exe -batchmode -offscreen E:\cropsim\out\test-results\pointcloud-50m.png -points 50000000 -edl 1 -mode Height -logFile E:\cropsim\out\logs\pointcloud_offscreen_50m.log
```

Machine-readable results and logs are under `out/test-results/pointcloud-benchmark.json` and `out/logs/pointcloud_*`. The source was corrected to avoid `WaitForEndOfFrame` in unattended capture, avoid duplicate off-screen draws and compare pixels against the actual clear colour. Process errors are suppressed at the launcher and diagnostics go to the log.

Remaining renderer checks include measured 50 million point throughput, isolated graphics memory accounting, screen-presented/RDP behaviour and production-app EDL integration. The production renderer already uses the tested splat/decimation implementation, but these benchmark results must not be presented as a complete application or multi-platform sensing performance result.
