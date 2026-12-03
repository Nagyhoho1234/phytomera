# W4 native research delivery

This delivery packages the independently accepted Windows x64 native CLI and DLL with crop templates, parameter sets, schemas, the source registry, five research scenarios, a legacy RX958 smoke input, third-party notices and portable instructions. Symbols and development headers remain in the verifier install. MSVC `dumpbin /HEADERS`, `/DEPENDENTS` and `/IMPORTS` showed x64 PE files with direct imports of `SHELL32.dll` and `KERNEL32.dll` for the CLI and `KERNEL32.dll` for the DLL. CMake builds this configuration with the static MSVC runtime. [Native acceptance](W4_PLANT_NATIVE_REVIEW.md) · [Verification matrix](W4_PLANT_TESTS.md)

| Identity | Value |
| --- | --- |
| Accepted native source | `eacdaa2788df10fcd69fe3d8251fa84eaa64422b` |
| Clean independently tested MSVC Release build | `503500591124280a19e5a4fe34ea9bf4d273f5d0` |
| Acceptance integration on main | `819999c8962cb6469f49abc65545c1bfcb90f2eb` |
| `cropsim.exe` SHA-256 | `ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc` |
| `cropsim_native.dll` SHA-256 | `e50a90a58e2f80f6dabd22d84514c81dffd106ac7025d1881b7d7001bdb66ae4` |
| Package producer script SHA-256 | `128df6469d531caf8291ab17a22bed723ea96aacf857f388d5f46ed4bbb005d0` |

## Build the package

Run the producer from the repository with Windows PowerShell. Use an existing parent directory and a fresh destination name. Supply ordinary filesystem paths for the install and the output parent. The producer rejects junctions and other reparse points along these paths so an aliased destination cannot write into the verified install. The producer pins both binaries, the accepted installed data inventory and the six supplied inputs. It stages the payload, ZIP and checksums beside the destination, then publishes them together by a directory move. `manifest.json` records the size and SHA-256 of every payload file. The adjacent `SHA256SUMS.txt` records the ZIP and manifest digests.

```powershell
Set-Location 'E:/cropsim_wt/sp-w4-research-package'
& powershell.exe -NoLogo -NoProfile -File scripts/package_w4_research.ps1 `
  -InstallDir 'E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release' `
  -OutputDir 'out/W4 Native Research Delivery'
```

The destination contains `cropsim-w4-research/`, `cropsim-w4-research.zip`, and `SHA256SUMS.txt`. Extract the ZIP and follow its root README. [Portable instructions](../../examples/research/package/README.md)

| Artifact under `out/W4 Native Research Delivery` | SHA-256 |
| --- | --- |
| `cropsim-w4-research.zip` (2,104,817 bytes) | `8758ae89d92e42cfe9280cbaf409cfbd1ed32589c3520fab1e7d44a35b2dc2eb` |
| `cropsim-w4-research/manifest.json` | `9d8156e562cf7152d474eda440721fafaafca4647976265a3241de9e08d876e7` |

## Package verification

Expanded the ZIP with `Expand-Archive -LiteralPath $zip -DestinationPath $moved` under the Windows temporary directory in a directory with spaces. Ran all four PowerShell blocks from the delivered README with Windows system directories on `PATH` and `CROPSIM_*` variables cleared. Both standalone commands and all four run inputs succeeded. The DLL loaded from its relocated path and `cs_abi_version()` returned `1`. The legacy S smoke reached day 42 using the packaged crop data. Its bundle carries environment-specific paths, so the reproducibility digest below applies to the full-plant W4 control.

| Relocated run artifact | SHA-256 |
| --- | --- |
| `plant-whole.csrun` | `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857` |
| `plant-checkpoint-day25.csrun` | `132509192dd67cc8a12187ed14a5c7aa7c66a0de6f115e85d0a02d00304bd8ff` |
| `plant-resumed.csrun` | `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857` |
| `prescribed.csrun` | `6ba7e279b6471bb48f8984ea1faaf9e95ea6dcf0cd7176f19d394276716c64ae` |
| `geometry.csrun` | `156684a7a3f5787c82c6c05e9e3df2d509d109bcd982b8074138f1f953c4319b` |

Checked ZIP CRC and exact coverage of the 43 manifest payloads. Compared each ZIP entry's digest and byte length with its manifest record and expanded copy. The producer rejected an occupied destination, missing EXE, unexpected DLL, modified EXE and modified crop data. The containment regression used a copied install and a Windows junction pointing into that copy. The fixed producer rejected the junction as an output ancestor, rejected an input alias and rejected a destination directly beneath the copied install. Each rejected build preserved its destination and left no staging directory. Invoking the producer itself through a repository junction succeeded with ordinary input and destination paths containing spaces. The canonical install DLL retained SHA-256 `62598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45`. Verification logs and relocated output paths are in the worktree's `out/w4-package-verification/`.

This package delivers the accepted controlled native structural dry matter experiment and its separate standalone and fixed-inventory controls. Its model uses declared forcing and simplified direct-light leaf optics. The twelve CTL cases qualify software behavior. Published-scene reproduction, empirical calibration, twelve BIO cases, fresh yield and fruit sugar physiology remain open. W4-35 Unity promotion and release acceptance remain open. [Full-plant evidence limits](../science/W4_FULL_PLANT_CONTRACT.md#remaining-empirical-and-comparison-gates) · [Native review](W4_PLANT_NATIVE_REVIEW.md)
