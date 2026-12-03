# Wave 5 single-plant guide handoff

Worktree `E:/cropsim_wt/sp-w5-guide`, branch `sp/w5-guide`, based on merged application and scenario checkpoint `97f1308d6c0e99cec29f58c3a4d2a6787c046315`. Owned files are `docs/SINGLE_PLANT_GUIDE.md`, `docs/USAGE.md`, `docs/IMPLEMENTATION_STATUS.md`, `README.md`, and this handoff. The guide covers the retained crop/model workflow, independent paired drafts and stored-day playback, per-run organ/scan/report/video controls, two native bundle formats, paired portability, scientific scope, and exact fixture/CLI/player reproduction. The milestone status preserves the earlier verification table. [Guide](../SINGLE_PLANT_GUIDE.md) · [Verification status](../IMPLEMENTATION_STATUS.md)

## Checked against the merged source

Controller, scenario, management, inspector, and comparison labels were read from the merged Unity source. The released UI and .NET sources at `97f1308` match the validated comparison source `f412ea8`. The native core, CLI, ABI and data paths matched `1fa4dd8` in the checked Git diff. The root coordinator manages the HTML roadmap. The user guide links its entry point.

The relative links and Markdown anchors in the four user-facing documents resolved. All six example JSON files have v2 and the exact `18446744073709551615` biological seed, and their template paths resolved. From the worker root, the guide's CLI commands were exercised against the read-only verified executable at `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim.exe`, clean native `1fa4dd8`. The baseline ran, the topped prefix stopped at day 42 and resumed to day 211, metrics CSV and glTF plus binary were nonempty, and a LAZ scan acknowledged the maximum observation seed. The test wrote temporary outputs outside the distributed build paths. No build or Unity process was launched for the documentation assignment.

Repeat the CLI workflow by selecting the explicit `$native` in the [guide](../SINGLE_PLANT_GUIDE.md#reproduce-from-powershell). The probe also used the scanner fields from [usage](../USAGE.md#scans-and-descriptors), with `angular_step_deg: 1` and `observation_seed: 18446744073709551615`. The Python check parsed the exact acknowledgment as an integer. `git diff --check` passed.

## Release status and artifact paths

The `97f1308` managed and EditMode gate passed 34/34 and 29/29 with native `1fa4dd8`. Earlier native and production comparison checks are scoped to their tested commits. The full final Python, packaged player matrices, off-screen capture, performance and release audit are still tracked as pending in the initial guide. Player outputs are `E:/cropsim/out/players/single-plant-release-mono` and `E:/cropsim/out/players/single-plant-release-il2cpp`.

Automatic approval review rejected overwriting the shared `E:/cropsim/out/install/msvc/Release` because that install replacement lacked direct authorization. No writes occurred. The shared developer install remains `585c4c1`. The verified CLI and packaged release DLL use `1fa4dd8`, and reproduction commands select the verified CLI path explicitly.
