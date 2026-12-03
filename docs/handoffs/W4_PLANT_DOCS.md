# W4-37 full-plant usage and status handoff

The [usage guide](../science/W4_PLANT_USAGE.md) covers the tagged native scenario, the controlled example, save and resume, opening management, per-tissue accounting, optical assumptions and prescribed replay. The [native handoff](W4_PLANT_NATIVE.md) keeps the source developer checks distinct from independent verification. The [implementation status](../IMPLEMENTATION_STATUS.md) keeps Unity production, earlier native research profiles and publication-evidence acquisition in their recorded scopes.

## Documentation smoke check

On docs base `b8f22b8`, source `eacdaa2788df10fcd69fe3d8251fa84eaa64422b` merged with main context `58f836354b5f9cc12ce484515873de63126bf6e9), I executed the exact usage-guide commands. The CLI at `E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release/bin/cropsim.exe` reported clean `503500591124`, MSVC 19.51.36263.0 Release, CropSim 0.1.0 and ABI 0.1.

| Artifact | SHA-256 |
|---|---|
| Checked-in `examples/research/w4_plant_v1.json` | `4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083` |
| Isolated `cropsim.exe` | `ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc` |
| Isolated `cropsim_native.dll` | `e50a90a58e2f80f6dabd22d84514c81dffd106ac7025d1881b7d7001bdb66ae4` |
| Complete and day-25-resumed example bundles | `52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857` |

The whole and resumed outputs are byte-identical. A prescribed replay reconstructed from the six documented input fields reproduced all snapshots, day ledgers, hashes and closing state. Separate scenarios thinned fruit 34 on day 28 and harvested fruit 34 on day 66. Each recorded a positive structural export equal to the prior attached stock and retained the removed identity. Local outputs are under `out/w4-plant-724a801c5f2f42aa8bdc7c8845f73ff2`. The guide command transcript is under `out/w4-plant-docs-17c525a7e9c74b3d8e3569bc21cf64bc`. The documentation smoke used the existing test install. The final matrix was recorded in `870d535e5e81f638e84727e1353941f2d3485c39` and the independent review accepted the corrected native scope and all twelve CTLs in `802ee91594a3fbb14787a2d653c6aa8127d4c36a`. Source, tests and review were integrated on main at `819999c8962cb6469f49abc65545c1bfcb90f2eb` before the docs commit. This documentation revision changes four Markdown files. [Independent matrix](W4_PLANT_TESTS.md) · [Final native review](W4_PLANT_NATIVE_REVIEW.md)
