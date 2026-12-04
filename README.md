# CropSim software

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24813941.svg)](https://doi.org/10.5281/zenodo.24813941)
[![Release](https://img.shields.io/github/v/release/Nagyhoho1234/phytomera?label=release)](https://github.com/Nagyhoho1234/phytomera/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/Nagyhoho1234/phytomera/total)](https://github.com/Nagyhoho1234/phytomera/releases)
[![Code licence: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-blue.svg)](LICENSE)
[![Data licence: CC BY 4.0](https://img.shields.io/badge/data%20%26%20docs-CC%20BY%204.0-lightgrey.svg)](LICENSES/CC-BY-4.0.txt)
[![Cite: CITATION.cff](https://img.shields.io/badge/cite-CITATION.cff-blueviolet.svg)](CITATION.cff)
[![ORCID](https://img.shields.io/badge/ORCID-0009--0007--6659--4197-A6CE39?logo=orcid&logoColor=white)](https://orcid.org/0009-0007-6659-4197)
[![Platform: Windows x64](https://img.shields.io/badge/platform-Windows%20x64-0078D6?logo=windows&logoColor=white)](https://github.com/Nagyhoho1234/phytomera/releases/latest)
[![C++20](https://img.shields.io/badge/C%2B%2B-20-00599C?logo=cplusplus&logoColor=white)](core/)
[![Unity 6](https://img.shields.io/badge/Unity-6000.3-000000?logo=unity&logoColor=white)](unity/)
[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](tools/py/)
[![Last commit](https://img.shields.io/github/last-commit/Nagyhoho1234/phytomera)](https://github.com/Nagyhoho1234/phytomera/commits/main)

Repository: https://github.com/Nagyhoho1234/phytomera. Cite the concept DOI [10.5281/zenodo.24813941](https://doi.org/10.5281/zenodo.24813941) (all versions) or the 1.0.0 version DOI [10.5281/zenodo.24813942](https://doi.org/10.5281/zenodo.24813942); see `CITATION.cff`.

C++20 simulation core, C ABI DLL (`cropsim_native.dll`), CLI (`cropsim.exe`), Unity 6 front end, Python tools.
Architecture: `SOFTWARE_DESIGN.md`; work packages: `WORK_PACKAGES.md`; decisions: `DECISIONS.md`.

Use the [single-plant guide](docs/SINGLE_PLANT_GUIDE.md) to open the verified Windows x64 Mono or IL2CPP package, run tomato, maize or potato, and compare, inspect and save replayable results. The guide links six reproducible RX958 scenarios and gives commands for the verified CLI. [Implementation status](docs/IMPLEMENTATION_STATUS.md) · [Roadmap](docs/roadmap.html)

The repository root is `E:\Paradicsom_fejlődés\software`. Always work through the ASCII junction `E:\cropsim`
(ADR-02): `cmd /c mklink /J E:\cropsim "E:\Paradicsom_fejlődés\software"` if it does not exist.

## Build and test (Windows PowerShell 5.1)

```powershell
$PS1 = 'powershell -NoProfile -ExecutionPolicy Bypass -File'
& powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\bootstrap.ps1                       # check tools
& powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\build.ps1 -Preset msvc -Config Release
& powershell -NoProfile -ExecutionPolicy Bypass -File E:\cropsim\scripts\test.ps1  -Preset msvc -Config Release
```

Presets: `msvc` (reference compiler), `clang` (clang-cl), `msvc-asan`, `vs2026` (IDE), `ci-msvc`, `ci-clang`.
The install tree is `out\install\<preset>\<config>` (`bin\cropsim.exe`, `bin\cropsim_native.dll`, PDBs, headers).
Set `$env:CROPSIM_BUILD_SUFFIX` to get separate build directories (parallel agents).

Dependencies come from vcpkg in manifest mode (`E:\tools\vcpkg`, baseline pinned in `vcpkg-configuration.json`,
triplet `x64-windows-static`). The first configure builds them (Embree takes a while); later builds reuse
`out\vcpkg_installed` and the vcpkg binary cache.

## Scripts

| Script | Purpose |
|---|---|
| `scripts\env.ps1` | constants (paths) |
| `scripts\devshell.ps1` | dot-source: Visual Studio dev shell, LLVM and CMake on PATH, `VCPKG_ROOT` |
| `scripts\bootstrap.ps1` | prerequisite check, prints versions |
| `scripts\build.ps1` | configure, build, install for `-Preset` and `-Config` |
| `scripts\test.ps1` | CTest (`-Label`, `-UpdateGolden`, `-Python`, `-DotNet`) |
| `scripts\ci.ps1` | local CI (format check, msvc + clang build and tests, optional `-Asan`, `-Tidy`) |
| `scripts\deploy_native.ps1` | copy DLL and PDB to a target directory (Unity plug-in folder) |
| `scripts\wp_worktree.ps1` | git worktree `E:\cropsim_wt\wp<Id>` on branch `wp/<Id>-<slug>` |

## Layout notes

- Core modules are directories under `core\src\<module>` and are globbed automatically (ADR-25). CLI commands
  (`cli\src\cmd_<name>.cpp`, macro `CROPSIM_CLI_COMMAND`) and test files are globbed too, so work packages
  add files without editing CMake.
- The C ABI wave-1 subset is frozen (design 5.3). `cs_*.h` headers of unowned areas are reserved stubs.
- Golden files live in `tests\golden\<toolchain>\`; regenerate with `scripts\test.ps1 -UpdateGolden`.

## Licence

Copyright 2026 Fehér Zsolt Zoltán. Code: Apache-2.0 (`LICENSE`, `NOTICE`). Synthetic dataset, documentation, report pages and
figures: CC BY 4.0 (`LICENSES/CC-BY-4.0.txt`). Exceptions: DROPS-derived files stay CC BY-SA 4.0; WOFOST/PCSE parameter data
keeps its EUPL attribution; the bundled LGPL ffmpeg and the proprietary Unity runtime keep their own terms. The full inventory
is `THIRD_PARTY.md`; licence texts are in `LICENSES/`. File-level notes follow the REUSE idea: a directory or file header states
the licence where it differs from the default; source files carry no per-file header.

## Git

- Git LFS is initialised locally (`git lfs install --local`); rules are in `.gitattributes`.
- Unity YAML merge (one-time, local): `git config merge.unityyamlmerge.name "Unity SmartMerge"` and
  `git config merge.unityyamlmerge.driver "'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Data\Tools\UnityYAMLMerge.exe' merge -p %O %B %A %A"`.
- Repositories on the NAS share need `git -c safe.directory='*' <command>` per command (no global exception).
