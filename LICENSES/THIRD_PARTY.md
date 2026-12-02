# Third-party software (design section 14)

Licence texts of the C++ dependencies are copied from `out\vcpkg_installed\x64-windows-static\share\<port>\copyright`
(files `<port>.copyright.txt` in this directory). All C++ dependencies are linked statically (triplet
`x64-windows-static`), so `cropsim_native.dll` and `cropsim.exe` carry them inside; no third-party DLLs ship.
The project's own code is kept release-ready under a permissive licence (MIT proposed, the owner decides).

## C++ core, C ABI, CLI (vcpkg, baseline in `vcpkg-configuration.json`)

| Component | Version | Licence | Use | Distribution | Text |
|---|---|---|---|---|---|
| yaml-cpp | 0.9.0 | MIT | YAML templates, scenarios | static, linked in | `yaml-cpp.copyright.txt` |
| nlohmann-json | 3.12.0 | MIT | JSON everywhere | static (header-only) | `nlohmann-json.copyright.txt` |
| json-schema-validator (pboettch) | 2.4.0 | MIT | JSON Schema draft-07 validation | static | `json-schema-validator.copyright.txt` |
| spdlog | 1.17.0 | MIT | logging | static | `spdlog.copyright.txt` |
| fmt | 12.2.1 | MIT | formatting | static | `fmt.copyright.txt` |
| CLI11 | 2.7.2 | BSD-3-Clause | CLI parsing | static (header-only) | `cli11.copyright.txt` |
| glm | 1.0.3 | MIT | vector math | static (header-only) | `glm.copyright.txt` |
| xxHash | 0.8.4 | BSD-2-Clause | state and template hashes | static | `xxhash.copyright.txt` |
| Embree | 4.5.0 | Apache-2.0 | LiDAR ray casting (internal tasking, no TBB) | static | `embree.copyright.txt` |
| LASzip | 3.5.0 | Apache-2.0 | LAS and LAZ export | static | `laszip.copyright.txt` |
| miniz | 3.1.2 | MIT | zipped run bundles | static | `miniz.copyright.txt` |
| tl-expected | 1.3.1 | CC0-1.0 | `Expected<T, Error>` | static (header-only) | `tl-expected.copyright.txt` |
| Catch2 | 3.16.1 | BSL-1.0 | unit tests only | not shipped | `catch2.copyright.txt` |
| Tracy | 0.15 | BSD-3-Clause | optional profiler (feature `profiling`, off) | not shipped, not installed yet | - |

Embree and LASzip are installed and found by CMake but not yet linked into a target (first used by the
LiDAR work packages); they are listed because they are part of the pinned dependency set.

## Added by other work packages (inventory completed when they merge)

DocumentFormat.OpenXml and Framework 3.5.1 (MIT), System.IO.Packaging 8.0.1 (MIT), Newtonsoft.Json for Unity (MIT),
ffmpeg LGPL build (LGPL-2.1+, separate executable, source offer), Unity packages (Unity Companion License).

## Excluded

GPL code (CPlantBox, HELIOS++ linking, GPL ffmpeg builds in distributions).
