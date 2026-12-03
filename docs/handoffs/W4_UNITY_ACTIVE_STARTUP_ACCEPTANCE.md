# W4-67 ordinary Research startup acceptance

The exact Windows x64 Unity 6000.3.28f1 IL2CPP player built from `061f5130ba568ca0000a20437907ab76367803f0` passed the ordinary first-render gate on 3 December 2026. Windows reported RDP session 2 as active just before and after the launch. The preserved launcher ran the staged player in non-batch mode with `-researchWorkflowCase ordinary-render`, an isolated `-output` folder and `-logFile`. It recorded exit 0 after 5.313 seconds. The pass marker names the same NVIDIA adapter as the player log and the observation. The session receipts record zero Unity or CropSim processes before and after the check. [Launch](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/launch.json>) · [Session and launcher evidence](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/host-and-launch-integrity.json>) · [Pass marker](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/workflow-pass.txt>) · [Player log](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/player.log>)

| Check | Observed value |
|---|---|
| Automatically loaded bundled run | `CTRLPLANT-REF-D1S1`, controlled profile v1, subdivision depth 1 |
| Committed and displayed DAT | 80 |
| Native DAT 80 state hash | `fbf42df2fc7ea9d843a3a95f91468b88` |
| Hardware adapter and API | NVIDIA RTX A2000 12GB, Direct3D 12 |
| Active Unity display rendering dimensions | 1280 × 720 pixels |
| Research viewport and image dimensions | 1160 × 806.25 UI points each |
| Existing plant RenderTexture | 928 × 645 pixels |
| Fraction of target pixels meeting the non-background threshold | 4.76627%, with a gate of more than 1% |

The observation records a visible Research panel, viewport and plant image, a created plant RenderTexture and an unset `panelSettings.targetTexture`. The `ordinary-render` branch returns before the interactive journey. It waits for the production document and automatic load, checks the exact bundled gzip digest, and uses `AsyncGPUReadback` on the existing plant image target. The measured fraction counts pixels whose summed RGB distance from the corner pixel exceeds 30. The player log records the production `ResearchPlantView.RenderIfNeeded()` scheduler drawing DAT 80. The branch sends zero UI actions, issues zero render calls and makes zero target substitutions. The launcher passes no batch or graphics override flags and clears inherited `CROPSIM_` variables for the child process. [Observer source](../../unity/CropSim/Assets/CropSim/Runtime/ResearchWorkflowAcceptanceProbe.cs) · [Preserved launcher](<E:/cropsim_wt/unity-release-build/out/ordinary-passive-player.py>) · [Observation](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/ordinary-startup-observation.json>)

## Independent integrity readback

After the run, the reviewer recomputed the ZIP, player and manifest SHA-256 values and checked all 92 unique ZIP files against the staged and relocated files by digest and length. The 91 payload identities matched the pinned manifest, and the manifest itself matched across the ZIP and both file trees. Independently hashing and decoding the exact observed gzip confirmed its stored and decoded digests, case `CTRLPLANT-REF-D1S1`, controlled profile v1, depth 1 and committed endpoint. The 16-byte native DAT 80 entry matches the observed state hash. The launcher and ZIP hashes also matched the values recorded before and after the run. [Package and source receipt](<E:/cropsim_wt/unity-release-build/out/exact-061f513/ordinary-passive-active-20261203/package-and-source-readback.json>) · [Complete shipping identity](<E:/cropsim_wt/unity-release-build/out/exact-061f513/shipping-identity.json>)

| Artifact | SHA-256 |
|---|---|
| Windows x64 ZIP, 46,154,210 bytes | `2792b7e31de04a54b535ead871c5915a830caeff852e2bccc6ec9d1b84245907` |
| `CropSim.exe` | `7b63833ba48122e485ce9bd7fa5fad3542598c08d9e15d3831273faf1af70dab` |
| `GameAssembly.dll` | `f9eba56f4358518c53bdcc1a95fd8ab156820621a6287ea63caf839eb8af7a20` |
| `PACKAGE_SHA256.json` | `049f60c80303f114794d223edda104b16ebc28ae531deb851798ce310b5309d5` |
| Bundled `ctrlplant-ref-d1s1-dat80-depth1.csrun.gz`, stored | `c5d75d24ae15394bf9718b0a2fa11c3193ed8801d20fa63ae0a06290c5fc5c91` |
| Same bundle, decoded JSON | `b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8` |
| `ordinary-passive-player.py` | `4f5ad3b64309595be998b26bddf438f32ed0a7f04bd6cd3409177e505334b314` |
| `launch.json` | `21085d4c19596698a8393db2d7253daa3f0c76cf2cdf8792158abcb243e8faf9` |
| `host-and-launch-integrity.json` | `5b77dafac7f3f5e10ffccb98186809804d2d4db6412fc56b6c3e40b79695f9e8` |
| `ordinary-startup-observation.json` | `1b55b5d43c708fe49e1db0dca99633652d2e4aff2ea4c8286f581a29b904889f` |
| `workflow-pass.txt` | `1594c620e5e90cb268289bf6fe56cb22cc1e73ee4293ffcea0b08f665970e472` |
| `player.log` | `369e6aac0e13f8991a9c9c3359e12f21ea80eacc40a034f1110da93f96674a12` |
| `package-and-source-readback.json` | `ea1713c081593bc1f82eb6f429897044851355708d6df68c81063e66bf18b849` |

The exact build is the accepted Research download. The earlier failed disconnected-session run remains available with its exit 31 and zero-sized layout evidence. Rollback uses `a18507a98aaed163f0991468e80b6fc3db7d20dc`, whose ZIP independently rehashed to `7745af3b028d591dadfc27028ca5dc6d96699740d4b41f0561f0c2c333e740fb`. The release handoff records the pinned native producer, workload limits and scientific scope. [Current download](../W4_RESEARCH_VIEWER_GUIDE.md) · [Workflow verification and startup history](W4_UNITY_WORKFLOW_ACCEPTANCE.md) · [Release and rollback handoff](W4_UNITY_PROMOTION_RELEASE_HANDOFF.md)
