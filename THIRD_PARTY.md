# Third-party components and data (design section 14)

CropSim itself: code Apache-2.0, dataset/documentation/figures CC BY 4.0, copyright 2026 Fehér Zsolt Zoltán (see `LICENSE`, `NOTICE`).
Third-party licence texts are in `LICENSES/`.

Licence texts of the C++ dependencies are copied from `out\vcpkg_installed\x64-windows-static\share\<port>\copyright`
(files `<port>.copyright.txt` in this directory). All C++ dependencies are linked statically (triplet
`x64-windows-static`), so `cropsim_native.dll` and `cropsim.exe` carry them inside; no third-party DLLs ship.
The project's own code is Apache-2.0 (owner decision, 2026-12).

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
| Boost.Multiprecision and its Boost dependencies (boost-multiprecision, config, math, random, ...) | 1.92.0 | BSL-1.0 | high-precision arithmetic | static (header-only) | `boost.copyright.txt` |
| Catch2 | 3.16.1 | BSL-1.0 | unit tests only | not shipped | `catch2.copyright.txt` |
| Tracy | 0.15 | BSD-3-Clause | optional profiler (feature `profiling`, off) | not shipped, not installed yet | - |

Embree and LASzip are part of the pinned dependency set (vcpkg.json); every port in the installed list
(yaml-cpp, nlohmann-json, json-schema-validator, spdlog, fmt, cli11, glm, xxhash, embree, laszip, miniz, tl-expected,
boost-*, catch2, and the vcpkg helper ports) is covered above.

## Bundled in the Windows release package

| Component | Licence | Use | Distribution and obligations |
|---|---|---|---|
| FFmpeg 8.1.4 LGPL shared build (win64 lgpl shared) | LGPL-3.0 (`LICENSES/ffmpeg-LGPL-3.0.txt`) | off-screen video encoding | unmodified separate `ffmpeg.exe` and DLLs in `ffmpeg\`; licence text ships beside them; source: https://ffmpeg.org/releases/ffmpeg-8.1.4.tar.xz (see `ffmpeg\SOURCE.txt` in the package) |
| Unity 6000.3.28f1 runtime (IL2CPP player) and Unity packages | proprietary, Unity Software terms (Personal licence) and Unity Companion License for packages | Windows front end | included in the player only; not relicensed by Apache-2.0; see `UNITY_NOTICE.txt` in the package |
| DocumentFormat.OpenXml and Framework 3.5.1, System.IO.Packaging 8.0.1 | MIT | DOCX export | managed DLLs in the player |
| Newtonsoft.Json for Unity | MIT | JSON in Unity | managed DLL in the player |

## Data sources and datasets

| Dataset | DOI / source | Licence | Where used / files derived from it |
|---|---|---|---|
| DROPS maize network (Millet et al. 2016) | 10.15454/IASSTN | **CC BY-SA 4.0 (share-alike)** | `data/weather/field/maize/mz_drops_*.csv`, `data/weather/field/cases_maize.json`, `data/params/yield/maize/calibrated/*.yaml`, `examples/yield/wofost/calibration/report.json` and `index.html`. Derived files stay CC BY-SA 4.0 and are not relicensed to CC BY 4.0 or Apache-2.0; keep them separate. |
| Welcker et al. 2022 maize panel | 10.15454/KLD0GH | CC BY 4.0 | `data/weather/field/maize/mz_welcker_*.csv`, `cases_maize.json`, calibration report |
| Raymundo et al. 2018 global potato set (CHIP, AgMIP format) | 10.7910/DVN/4KJ5ME | CC0 1.0 | `data/weather/field/potato/*`, `cases_potato.json` |
| Open-Meteo / Copernicus ERA5 daily weather | https://open-meteo.com | CC BY 4.0 (contains modified Copernicus ERA5 data) | ERA5 gap-filling of field cases and Hungarian scenario weather (`data/weather/field/hungary/*`) |
| Hungarian station series (Debrecen, Martonvasar) | see file headers | CC0 1.0 (station) + CC BY 4.0 (ERA5 fill) | `data/weather/field/hungary/*` |
| HYPRES soil texture-class parameters (Wosten et al. 1999) | 10.1016/S0016-7061(98)00132-3 | published values mapped as parameters, cited per value [M] | `data/params/yield/wofost/soils/*` |
| WOFOST_crop_parameters (wofost72 branch) and PCSE WOFOST 7.2 reference cases | github.com/ajwdewit | EUPL-1.2 attribution: (c) Wageningen Environmental Research, A. de Wit (files state EUPL 1.1 or later) | `data/params/yield/wofost/crop_parameters`, `wofost72/*`, `*/wofost72_*.yaml`; data only, no PCSE source code in the engine |
| SoilGrids | - | not present in this repository | none |
| Pheno4D, TomatoWUR | see `docs/DATASET.md` | evaluation-only; not redistributed | only used offline to measure the domain gap (`tools/dataset/domain_gap.py`); label conventions are imitated, no data or labels are copied |

## Excluded

GPL code (CPlantBox, HELIOS++ linking, GPL ffmpeg builds in distributions).
