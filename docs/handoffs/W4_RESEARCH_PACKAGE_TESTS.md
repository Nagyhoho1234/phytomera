# Independent W4 native package verification

The Windows x64 package carries the accepted MSVC Release CLI and DLL from clean native build `503500591124280a19e5a4fe34ea9bf4d273f5d0` and production source `eacdaa2788df10fcd69fe3d8251fa84eaa64422b`. The verifier exercised the actual producer and delivered ZIP, checked binaries against the accepted install and used a separate temporary directory for relocation. [Native matrix](W4_PLANT_TESTS.md) · [Producer handoff](W4_RESEARCH_PACKAGE.md)

| Item | Tested identity |
| --- | --- |
| Producer candidate | `2ffd3f9b1b279c52b2adae5fce4f66612b6b1b11` |
| Integrated verifier revision | `dfcf235155da8772ed1aa48ac44810dcf6c805ab` |
| Producer script SHA-256 | `153ad4164dc0d9e1c10b183a64e6310b4e41585eac501cd004b4a99ed460bab5` |
| `cropsim-w4-research.zip`, 2,106,860 bytes | `72e4be283d763d5135d100e89cd88d2058bb44d3e729347a157835647131cb3d` |
| `cropsim-w4-research/manifest.json` | `385f6f8cfc07c428573eba94720d90c5492a06649d9b61af8df683a1b5619a2e` |
| `cropsim.exe` | `ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc` |
| `cropsim_native.dll` | `e50a90a58e2f80f6dabd22d84514c81dffd106ac7025d1881b7d7001bdb66ae4` |

## Results

The packaging suite passed 12 tests in 27.38 seconds. Two builds from an accepted-install copy and the supplied delivery produced byte-identical ZIP, manifest and checksums. ZIP CRC passed. Every one of the 44 manifest files matched the extracted copy, unpacked delivery and original accepted install or repository input by relative path, byte length and SHA-256. The payload includes both x64 PE binaries, all pinned installed crop data, provenance inputs and schemas, the notices, portable instructions, six research scenarios and the legacy smoke input. The verified binary version reports `503500591124` and the relocated DLL reports `cs_abi_version() == 1`.

The runtime check extracted the supplied ZIP under Windows Temp into a fresh path with spaces. It ran from a separate working directory with only Windows system directories on `PATH` and `CROPSIM_*` variables removed. Both standalone sources, both fixed-inventory profiles and the legacy relative-template command ran successfully. The legacy smoke reached day 42 using the packaged crop data. The depth-one whole-plant run and the resume from day 25 produced identical 80-day bundle bytes, SHA-256 `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857`. The packaged depth-four scenario produced the expected 80-day bundle, SHA-256 `f30aa704374541d7e58a6f69e1e09e3746fca94f4e0988f8d40acea7cb2d5f35`.

The verifier reproduced a Windows junction path that caused candidate `449e9c8` to publish inside a disposable input install despite its lexical output guard. The corrected producer rejects reparse-point ancestors. The permanent regressions cover both argument directions, including a normal child directory beneath the output junction. Other negative cases cover occupied destinations, lexical descendants, missing and extra DLLs, modified EXE, modified or extra installed data, and a modified example after staging begins. Failed attempts preserve existing output and remove their temporary stages.

The depth-one run is the byte-level regression control. The depth-four input records a measured local spatial-refinement choice for this controlled scenario. The package delivers modeled structural dry matter and the existing CTL software controls. W4-35 Unity promotion, twelve BIO cases and empirical calibration remain open. [Refinement evidence](../science/W4_RELIABILITY_CONTROLS.md)

## Reproduction

Build neither native target for this check. Select the previously verified install and the package directory containing its ZIP and checksums. The test can also use its own independently generated archive if the artifact override is omitted.

```powershell
Set-Location 'E:/cropsim_wt/sp-w4-package-tests'
. ./scripts/env.ps1
$env:CROPSIM_W4_PACKAGE_INSTALL = 'E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release'
$env:CROPSIM_W4_PACKAGE_ARTIFACT = 'E:/cropsim_wt/sp-w4-research-package/out/W4 Native Research And Reliability'
& $script:PythonExe -I -m pytest tools/py/tests/test_w4_research_package.py -q -rs `
  --junitxml out/w4-package-tests/final.xml
```

The final and superseded logs, JUnit output and recorded package digests are under `E:/cropsim_wt/sp-w4-package-tests/out/w4-package-tests`.
