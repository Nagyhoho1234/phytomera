# W4-67 active-session ordinary startup verification

**Passed on 3 December 2026.** The exact staged Windows x64 IL2CPP player from `061f5130ba568ca0000a20437907ab76367803f0` launched in active Windows RDP session 2 at 18:35:16 UTC. It automatically loaded the bundled depth-1 `CTRLPLANT-REF-D1S1`, displayed its committed DAT 80, wrote `workflow-pass.txt` and exited 0 after 5.313 seconds. Windows reported session 2 active immediately before and after the launch. The earlier disconnected-session observation remains available. [Launch](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/launch.json>) · [Pass marker](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/workflow-pass.txt>) · [Session and process readback](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/host-and-launch-integrity.json>) · [Earlier observation](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive/ordinary-startup-observation.json>)

Unity reported a 1920 × 1080 main display and 1280 × 720 rendering dimensions. The visible plant viewport measured 1160 × 806.25 UI points at 0.8 pixels per point. The production viewport rendered DAT 80 to its existing 928 × 645 texture using Direct3D12 on the NVIDIA RTX A2000 12GB. The passive `AsyncGPUReadback` measured 4.76627% non-background pixels, above the 1% gate. The observer made no UI inputs, render calls, target substitutions or desktop captures. The player log includes a D3D12 info-queue query diagnostic (`0x80004002`) and records the successful hardware render. [Observation](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/ordinary-startup-observation.json>) · [Player log](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/player.log>)

The ZIP and launcher hashes matched before and after. After the launch, all 92 unique ZIP members matched the staged and relocated trees by SHA-256 and length, including the manifest. The loaded source was `examples/research/ctrlplant-ref-d1s1-dat80-depth1.csrun.gz` under the exact staged player. Byte readback confirmed its case, subdivision depth, DAT 80 and both digests. The observed state hash `fbf42df2fc7ea9d843a3a95f91468b88` matches the native DAT 80 hash bytes. No Unity or CropSim process was present before or after the launch. [Player](<E:/cropsim_wt/unity-release-build/out/exact-061f513/stage/CropSim-Research/CropSim.exe>) · [ZIP](<E:/cropsim_wt/unity-release-build/out/exact-061f513/CropSim-Research-Windows-x64.zip>) · [Readback receipt](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/package-and-source-readback.json>)

| Artifact | SHA-256 |
|---|---|
| Windows x64 ZIP, 46,154,210 bytes | `2792b7e31de04a54b535ead871c5915a830caeff852e2bccc6ec9d1b84245907` |
| Staged `CropSim.exe` | `7b63833ba48122e485ce9bd7fa5fad3542598c08d9e15d3831273faf1af70dab` |
| Staged `GameAssembly.dll` | `f9eba56f4358518c53bdcc1a95fd8ab156820621a6287ea63caf839eb8af7a20` |
| Package manifest, 91 payload files | `049f60c80303f114794d223edda104b16ebc28ae531deb851798ce310b5309d5` |
| Bundled source, stored gzip | `c5d75d24ae15394bf9718b0a2fa11c3193ed8801d20fa63ae0a06290c5fc5c91` |
| Bundled source, decoded payload | `b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8` |
| Passive launcher | `4f5ad3b64309595be998b26bddf438f32ed0a7f04bd6cd3409177e505334b314` |
| Observation JSON | `1b55b5d43c708fe49e1db0dca99633652d2e4aff2ea4c8286f581a29b904889f` |
| Package and source readback JSON | `ea1713c081593bc1f82eb6f429897044851355708d6df68c81063e66bf18b849` |

The preserved launcher ran the ordinary windowed player with its process-scoped Windows error-dialog suppression. The recorded command used `ordinary-passive-active-20261203` as a fresh evidence suffix. Any future run requires its own unused suffix. [Launcher](<E:/cropsim_wt/unity-release-build/out/ordinary-passive-player.py>) · [Acceptance procedure](W4_UNITY_WORKFLOW_ACCEPTANCE.md)

```powershell
$release = 'E:/cropsim_wt/unity-release-build/out/exact-061f513'
$launcher = 'E:/cropsim_wt/unity-release-build/out/ordinary-passive-player.py'
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
& $python $launcher $release ordinary-passive-active-20261203
```
