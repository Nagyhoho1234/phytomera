# CropSim 1.0.0 release note (B4, 2026-12-04)

| Item | Value |
|---|---|
| Package | `E:\cropsim_e4b4\out\release\CropSim-1.0.0-win64.zip` (not committed) |
| Size | 123,074,648 bytes (117.4 MB, 247 files) |
| SHA-256 | `8291e58f7f47903334c45f02091ff99f086e1835d128ab0a82ea31842d79f3d9` |
| Source | branch commit b648440 on top of main d4a6a67 (E4 re-baseline 45a6ba6), native core stamped 45a6ba64231e, clean tree |
| Player | Unity 6000.3.28f1, IL2CPP, Windows x64, `-batchmode` without `-nographics`; hardware adapter NVIDIA RTX A2000 12GB logged, software adapters refused |
| Video encoder | LGPL ffmpeg 8.1.4 bundled in `ffmpeg\` |
| Model | F, B and S run model version 2 (E4); Y (Vanthoor yield) profiles unchanged at version 1 |

## Gate G1 (`scripts/unity/g1_demo.ps1 -Zip`, unattended, all checks PASS)

- ZIP unpacked, every file matches `SHA256SUMS.txt`.
- Tomato, Y+B, spring greenhouse against cooler greenhouse over the whole season in Hungarian: A 148 d, B 148 d, cumulative harvested yield 6,243.9 g plant-1 against 4,052.0 g plant-1, paired HU DOCX and TSV, H.264 1280x720 video with 300 frames, screenshot.
- Single runs with the architecture model B and a Hungarian DOCX report: tomato (212 days), maize (151), potato (161).
- EN and HU lesson numbers identical.
- Evidence: `out/g1-final/` (`g1/g1_report.json`, DOCX, TSV, video, PNG screenshots, `lessons/` with nine lesson folders and shell PNGs, logs `e4b4_*.log`).

## What changed for users against the B4 prep build

- Temperature and tomato-versus-maize lessons no longer carry "(updating)"; their texts, and the light and topping texts, quote the model version 2 outputs (EN and HU). The topping lesson tops on day 70 (version 2 forms its first truss on day 45).
- Organ inspector accepts an expansion above 100 percent: S leaves carry realised area over the botanical potential.

## Licence

Decision of 2026-12: code Apache-2.0; synthetic dataset, documentation, report pages and figures CC BY 4.0; copyright 2026 Fehér Zsolt Zoltán. Exceptions: DROPS-derived files CC BY-SA 4.0; WOFOST/PCSE parameter data EUPL attribution; bundled LGPL ffmpeg (separate executable, licence text and source pointer); Unity runtime proprietary under Unity's terms; statically linked vcpkg libraries keep their licences.

This 1.0.0 ZIP was built before the licence files existed and does not contain them. The next packaging, 1.0.1, includes `LICENSE`, `NOTICE`, `THIRD_PARTY.md`, `LICENSES/`, `ffmpeg\LICENSE.txt`, `ffmpeg\SOURCE.txt` and `UNITY_NOTICE.txt` (`scripts/package_release.ps1` now adds them).

## Known limits shipped (recorded, not hidden)

- Tomato S seedling assimilates nothing for 10 to 19 days after cotyledon expansion (Track E review 3, N1); fixing it needs a new re-baseline.
- Potato S leaf area is drawn on one stem system (about 3 times the mapped area, N4).
- 89 of 385 plausibility checks fail in version 2 with written reasons (`tests/plausibility/known_failures.py`); the cooler tomato builds a larger canopy than the warmer one (lesson text says so).
- W4 research runtime (`research-native`) is not packaged; the W4 profile is the unvalidated research profile.
