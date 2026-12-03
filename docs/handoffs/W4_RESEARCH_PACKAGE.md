# W4 native research delivery

This delivery packages the independently accepted Windows x64 native CLI and DLL with crop templates, parameter sets, schemas, the source registry, six research scenarios, a legacy RX958 smoke input, third-party notices and portable instructions. Symbols and development headers remain in the verifier install. MSVC `dumpbin /HEADERS`, `/DEPENDENTS` and `/IMPORTS` showed x64 PE files with direct imports of `SHELL32.dll` and `KERNEL32.dll` for the CLI and `KERNEL32.dll` for the DLL. CMake builds this configuration with the static MSVC runtime. [Native acceptance](W4_PLANT_NATIVE_REVIEW.md) · [Verification matrix](W4_PLANT_TESTS.md)

| Identity | Value |
| --- | --- |
| Accepted native source | `eacdaa2788df10fcd69fe3d8251fa84eaa64422b` |
| Clean independently tested MSVC Release build | `503500591124280a19e5a4fe34ea9bf4d273f5d0` |
| Acceptance integration on main | `819999c8962cb6469f49abc65545c1bfcb90f2eb` |
| `cropsim.exe` SHA-256 | `ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc` |
| `cropsim_native.dll` SHA-256 | `e50a90a58e2f80f6dabd22d84514c81dffd106ac7025d1881b7d7001bdb66ae4` |
| Package producer script SHA-256 | `153ad4164dc0d9e1c10b183a64e6310b4e41585eac501cd004b4a99ed460bab5` |
| Refined scenario integration on main | `9244893201c5c4f969f58bce04be20047f24c177` |
| `w4_reliability_v1.json` SHA-256 | `b231d2afdd27663f25b7734531203e0251c3902ee1c07c761f52a600aebc69a2` |

## Build the package

Run the producer from the repository with Windows PowerShell. Use an existing parent directory and a fresh destination name. Supply ordinary filesystem paths for the install and the output parent. The producer rejects junctions and other reparse points along these paths so an aliased destination cannot write into the verified install. The producer pins both binaries, the accepted installed data inventory and all seven supplied inputs. It stages the payload, ZIP and checksums beside the destination, then publishes them together by a directory move. `manifest.json` records the size and SHA-256 of every payload file. The adjacent `SHA256SUMS.txt` records the ZIP and manifest digests.

```powershell
Set-Location 'E:/cropsim_wt/sp-w4-research-package'
& powershell.exe -NoLogo -NoProfile -File scripts/package_w4_research.ps1 `
  -InstallDir 'E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release' `
  -OutputDir 'out/W4 Native Research And Reliability'
```

The destination contains `cropsim-w4-research/`, `cropsim-w4-research.zip`, and `SHA256SUMS.txt`. Extract the ZIP and follow its root README. [Portable instructions](../../examples/research/package/README.md)

| Artifact under `out/W4 Native Research And Reliability` | SHA-256 |
| --- | --- |
| `cropsim-w4-research.zip` (2,106,860 bytes) | `72e4be283d763d5135d100e89cd88d2058bb44d3e729347a157835647131cb3d` |
| `cropsim-w4-research/manifest.json` | `385f6f8cfc07c428573eba94720d90c5492a06649d9b61af8df683a1b5619a2e` |

## Package verification

Expanded the ZIP with `Expand-Archive -LiteralPath $zip -DestinationPath $moved` under the Windows temporary directory in a directory with spaces. Ran all five PowerShell blocks from the delivered README with Windows system directories on `PATH` and `CROPSIM_*` variables cleared. Both standalone commands and all five run inputs succeeded. The DLL loaded from its relocated path and `cs_abi_version()` returned `1`. The legacy S smoke reached day 42 using the packaged crop data. Its bundle carries environment-specific paths.

| Relocated run artifact | SHA-256 |
| --- | --- |
| `plant-whole.csrun` | `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857` |
| `plant-checkpoint-day25.csrun` | `132509192dd67cc8a12187ed14a5c7aa7c66a0de6f115e85d0a02d00304bd8ff` |
| `plant-resumed.csrun` | `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857` |
| `plant-depth-four.csrun` | `f30aa704374541d7e58a6f69e1e09e3746fca94f4e0988f8d40acea7cb2d5f35` |
| `prescribed.csrun` | `6ba7e279b6471bb48f8984ea1faaf9e95ea6dcf0cd7176f19d394276716c64ae` |
| `geometry.csrun` | `156684a7a3f5787c82c6c05e9e3df2d509d109bcd982b8074138f1f953c4319b` |

Checked ZIP CRC and exact coverage of the 44 manifest payloads. Compared each ZIP entry's digest and byte length with its manifest record and expanded copy. The producer rejected an occupied destination, missing EXE, unexpected DLL, modified EXE and modified crop data. The containment regression used a copied install and a Windows junction pointing into that copy. The fixed producer rejected the junction as an output ancestor, rejected an input alias and rejected a destination directly beneath the copied install. Each rejected build preserved its destination and left no staging directory. Invoking the producer itself through a repository junction succeeded with ordinary input and destination paths containing spaces. The canonical install DLL retained SHA-256 `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`. Verification logs and relocated output paths are in the worktree's `out/w4-package-verification/`.

Depth one preserves the exact software regression. For the refined scenario, depth four differs from depth five by 0.359% in final standing structural mass and 0.416% in final fruit structural mass, taking depth five as the denominator. This comparison describes local numerical sensitivity. Each treatment and comparison requires its own refinement check. [Independent refinement review](W4_RELIABILITY_REVIEW.md)

This package delivers the accepted controlled native structural dry matter experiment and its separate standalone and fixed-inventory controls. Its model uses declared forcing and simplified direct-light leaf optics. The twelve CTL cases qualify software behavior. Published-scene reproduction, empirical calibration, twelve BIO cases, fresh yield and fruit sugar physiology remain open. W4-35 Unity promotion and release acceptance remain open. [Full-plant evidence limits](../science/W4_FULL_PLANT_CONTRACT.md#remaining-empirical-and-comparison-gates) · [Native review](W4_PLANT_NATIVE_REVIEW.md)
