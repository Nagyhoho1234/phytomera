# Spike S3 results: off-screen recording (WP-04)

Date 2026-12-02. Unity 6000.3.28f1, URP 17.3.0, Mono player, `-batchmode` without `-nographics` in every run.
Machine: Xeon w7-3455, RTX A2000 12 GB, driver 596.71. Session for all runs: **RDP** (`rdp-tcp#0`, `SESSIONNAME=RDP-Tcp#0` in the player log).
Other agents ran Unity imports and builds at the same time, so timings are pessimistic and noisy.

## Verdict

The pipeline of design 7.7 works in a batch-mode player on this machine, with NVENC: render requests into an sRGB RenderTexture, GPU RGBA to NV12 (BT.709 limited, vertical flip),
`AsyncGPUReadback` ring of 6, writer thread, ffmpeg stdin, exact frame counts, GPU gate, UI Toolkit chart into a RenderTexture.

ffmpeg selection (`-ffmpeg <exe>`, else env `CROPSIM_FFMPEG`, else the LGPL build `E:\tools\ffmpeg-lgpl\ffmpeg-n8.1.4-win64-lgpl-shared-8.1\bin\ffmpeg.exe`, else `ffmpeg` on PATH).
**The final runs use the LGPL 8.1.4 build and NVENC works with driver 596.71.** The earlier GPL ffmpeg 9.0.1 (PATH) needs NVENC API 13.1 (driver 610+) and failed the probe on this driver;
the runner then fell back to libx264/libx265 (first pass, superseded; that fallback path is still in the code and was exercised). Lesson for the product: ship an ffmpeg whose nv-codec-headers
match the minimum driver you support, and record that minimum driver version.

## Run table (final, LGPL ffmpeg, NVENC)

| Run | Args | API | Adapter | Encoder (log + ffprobe) | ffprobe codec,res,rate,frames | Pipe fps | End-to-end fps | Exit |
|---|---|---|---|---|---|---|---|---|
| a | 1080p30 nv12, 300 f | Direct3D12 | NVIDIA RTX A2000 12GB (0x10DE) | h264_nvenc (`Lavc62.28.104 h264_nvenc`, probe exit 0) | h264,1920x1080,30/1,300 | 126.9 | 62.9 | 0 |
| b | same, `-force-d3d11` | Direct3D11 | NVIDIA RTX A2000 12GB | h264_nvenc | h264,1920x1080,30/1,300 | 115.3 | 59.0 | 0 |
| c | 4K60 HEVC nv12, 600 f | Direct3D12 | NVIDIA RTX A2000 12GB | hevc_nvenc (`Lavc62.28.104 hevc_nvenc`) | hevc,3840x2160,60/1,600 | 68.7 | 45.7 | 0 |
| d1, d2 | PNG sequence 60 f 1280x720 rgba, twice | Direct3D12 | NVIDIA RTX A2000 12GB | png | 60 files each | about 75 | about 70 | 0 |
| e | `-force-d3d11 -force-driver-type-warp`, png rgba | Direct3D11 | **Microsoft Basic Render Driver (0x1414)** | none | no output | n/a | n/a | **11** |
| f nv12 | 1080p60 nv12, 600 f | Direct3D12 | NVIDIA RTX A2000 12GB | h264_nvenc | h264,1920x1080,60/1,600 | 102.3 | 51.8 | 0 |
| f rgba | 1080p60 rgba (`-vf vflip`), 600 f | Direct3D12 | NVIDIA RTX A2000 12GB | h264_nvenc | h264,1920x1080,60/1,600 | 111.8 | 57.2 | 0 |

"Pipe fps" = frames divided by the time until the last frame was written to ffmpeg's stdin (render + convert + readback + pipe). "End-to-end fps" also includes the ffmpeg
start-up and flush (about 2.4 s for 1080p300, of which most is encoder start and file finalisation). 4K60 HEVC reaches 68.7 fps through the pipe, above real time (60 fps).
Average render-submit cost (render request, compute, readback request) per frame: 1.4 to 3.9 ms; the first frame costs about 200 ms (shader warm-up).
NV12 vs RGBA at 1080p60: 102 vs 112 pipe fps, i.e. no advantage for NV12 at this size on this loaded machine; the pipe and readback are not the limit at 1080p (the encoder start/finish and the load of other jobs dominate).
NV12 moves 1.5 instead of 4 bytes per pixel, which matters more at 4K. The standalone encoder figures reported by the coordinator (273 fps 1080p, 94 fps 4K) are higher than our pipe numbers,
so the loop (one frame per `Update`, render requests, readback) is currently the limit, not NVENC.

Earlier software-encode pass for reference (GPL ffmpeg, libx264/libx265): a 71.7 pipe fps, c 45.9, f nv12 110.7, f rgba 116.8.

Checks on outputs:
- ffprobe frame counts equal the requested counts in every video; frame rate equals the requested value (30/1, 60/1); `yuv420p`, bt709 tags, profile Main.
- (d) the 60 PNGs of d1 and d2 are bit-identical (`Get-FileHash` concatenation equal: **True**) on this GPU and driver.
- Frames are not black: mean luma (YAVG) of frame 150 is 63.8 (a), 63.7 (c), 64.4 (f rgba); frames were also checked visually: the tree is upright and the 20-bit binary frame counter at the lower
  left decodes to the right frame index (checked for several frames), so frame order and the vertical flip (compute flip for NV12, `vflip` for RGBA) are right.
- (e) The adapter gate refused the software adapter: with `-force-driver-type-warp` Unity created D3D11 on WARP ("Microsoft Basic Render Driver", vendor 0x1414), the player logged the reason
  and exited with code 11. No output was created. `-force-driver-type-warp` is honoured by this Unity version.
- GPU gate in all normal runs: `graphicsDeviceName=NVIDIA RTX A2000 12GB`, vendor 0x10DE, `Direct3D12 [level 12.2]` (or Direct3D11 with `-force-d3d11`), 12110 MB, plus the `nvidia-smi` line.
  The RDP session received the NVIDIA adapter, not "Microsoft Remote Display Adapter", so the hardware-GPU RDP policy works.
- Each output has a `*.manifest.json` with adapter, ffmpeg executable and arguments, ffmpeg exit code, throughput and SHA-256.

## Batch-mode UI Toolkit chart

A `UIDocument` with `PanelSettings.targetTexture` = RenderTexture (800x400) and a `VisualElement` drawing a grid and a sine polyline with `Painter2D` renders correctly in a batch-mode player
without `-nographics`. Output: `E:\cropsim\out\spikes\s3_chart.png` (checked visually). Non-background pixels (differing from the corner pixel 79,86,105 by more than 12 summed channel units): **17960 of 320000**.
The clear colour passes through the sRGB render target (set 20,24,36 gives 79,86,105), so a product chart panel needs an sRGB-aware background colour. The panel needs the default runtime theme
(`PanelSettings.themeStyleSheet`), which the setup script assigns. The CPU-rasteriser fallback of design 7.4 is not needed.

## Findings relevant to ADR-14 and ADR-20

- Render requests work with a **disabled** `Camera` (`UniversalAdditionalCameraData`, `SingleCameraRequest`, `SupportsRenderRequest` true), including bloom, FXAA and soft shadows. No `WaitForEndOfFrame` anywhere.
- D3D12 (default) and D3D11 both work in batch mode; D3D12 prints a harmless "d3d12: failed to query info queue interface" line.
- `Time.captureDeltaTime = 1/fps` does not throttle the loop (renders run at 100+ fps); output timing comes from ffmpeg's `-r` input rate, so the file frame rate is independent of render speed.
- `AsyncGPUReadback.RequestIntoNativeArray` works from a `GraphicsBuffer` (NV12) and from a `RenderTexture` (RGBA) in batch mode; one source buffer reused every frame is safe.
- RenderTexture rows come out bottom-up; the compute pass flips (`_Flip=1`), the RGBA path uses `-vf vflip`.
- A `R8G8B8A8_SRGB` target is read as linear by `Texture2D.Load`; the compute pass applies the sRGB transfer before the BT.709 matrix (`_Encode=1`).
- NVENC probe and fallback work as designed (ADR-20); chain `*_nvenc` to `libx264` / `libx265`.
- Possible throughput improvement for the product (not needed for the spike): more than one frame per `Update` or a larger ring, since NVENC alone can do about 273 fps at 1080p.

## Deviations from the work package

- Frame counter overlay is a 20-bit binary block strip (instead of text, which needs a font asset) at the lower left, as geometry parented to the capture camera.
- PNG output goes through ffmpeg (`-c:v png`, image2 muxer) from the rgba readback instead of `ImageConversion` on a worker thread; deterministic and simpler.
- Chart output defaults to `s3_chart.png` next to the `-out` path (the acceptance command has no `-chart` argument); `-chart <path>` and `-nochart` exist.
- Default ffmpeg is the LGPL build (coordinator instruction), not PATH. Extra arguments: `-ffmpeg <exe>`, `-adapterPolicy allow_software`, `-fakeAdapterName <name>` (test hook), `-flip 0|1`.
- The Setup script uses `EditorSettings.externalVersionControl` (obsolete warning only).

## Files

- Project: `E:\cropsim\spikes\unity_recording\RecSpike\` (code in `Assets\RecSpike\Runtime\`, setup in `Assets\RecSpike\Editor\RecSpikeSetup.cs`, compute shader `Assets\Resources\Nv12.compute`).
- `build_player.ps1` (configure + Mono build into `out\player\`), `run_spike.ps1` (runs a to f; `-Runs a,b,...`), `run_console_test.ps1` (manual).
- Logs: `E:\cropsim\out\logs\s3_*.log`; outputs `E:\cropsim\out\spikes\s3_*`.

## Manual steps for the user

Plan section 7 item 11: run `powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\spikes\unity_recording\run_console_test.ps1 -Label console` once at the physical console, and once over RDP
with `-Label rdp`, disconnecting the RDP window (not logging off) for about a minute during the render (1800 frames). Compare: exit code 0, equal frame counts, NVIDIA adapter in `s3_manual_<label>.log`, and the
combined PNG hash printed at the end (equal between sessions). If the RDP disconnect loses the device, report the exit code and log; resumable segments are product work (design 7.7 item 9).
