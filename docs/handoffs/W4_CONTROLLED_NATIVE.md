# W4 controlled whole-plant native implementation

The `sp/w4-controlled-native` worktree implements the controlled comparison contract from `48fed7c` and the independent admission from `0e4f0bb`. The typed seam is `a6266df`, the initial source is `eeb1dba`, and the current tested candidate is `1ebefa5b59a7a69f8a863a74ece26a0d591f7b5e`. It incorporates the accepted fruit transport checkpoint at main `27f6df45237f5124bd5db9edb5c6d91f044f7f63` through clean merge `b66b1a2`. [Controlled comparison contract](../science/W4_CONTROLLED_COMPARISON_CONTRACT.md) · [Independent admission](W4_CONTROLLED_COMPARISON_ADMISSION.md) · [Usage guide](../science/W4_CONTROLLED_USAGE.md)

The plant transaction now accepts an internal gross selector and an absolute-headroom switch. Both run formats use the same topology validation, opening exports, finite scene, leaf patch response, gross-only maintenance, allocation pool, clocks, shedding and per-prefix ledger checks. The controlled path integrates horizontal incident dose and computes Beer interception from live intrinsic lamina area after management. It keeps both gross estimates, while the selected gross funds the one plant ledger. Absolute headroom uses the existing bounded closing target. The one-ninth root request still uses eligible vegetative shoot demand before funding.

The controlled run format retains the original parsed case and hashes its compact JSON with SHA-256 before translating to the shared plant input. It records source constants and build metadata including the JSON serializer version. Resume validates each replayed record through the committed prefix before calculating later days. All writes use the established atomic bundle writer. The runtime validates the positive-stock day-28 thinning target from the actual prior close. Matched REF/LOD prefix verification and evidence archival are part of the independent comparison matrix.

## Native build and implementer checks

The numerical correction built under MSVC 19.51.36263.0 Release with warnings as errors. Its executable reports clean revision `9cb7428faf2f` and SHA-256 `c538518a16826aa7405acd083276a7d5bc5065a4865c6aff82ff53fc2f9a3bd0`. The pinned ancestry file matched the contract SHA-256. The example's raw-file SHA-256 is `c3ce3e1175a97af110b3502aa01169cfb8647467eff28de7d88cd2873f7f3728`. Its parsed case SHA-256 is `622180321775590d96c1e2e0726798a27707a0ea2a13005d5955ddae507c161c` with nlohmann JSON 3.12.0.

The initial build at `36782ff5eed6` passed 16 normal-CLI day-1 checks across all REF operator pairs at depths 1, 4 and 5, plus all SHA pairs at depth 1. The check derived Beer energy and intercept from exact SI constants in 64-digit decimal arithmetic. It used the smaller quadratic root on each native patch for the leaf-source estimate and the analytic cumulative beta curve for each organ's target and demand. Calculated REF Beer gross was approximately 21.94339735630895 mg CH₂O and SHA gross was half. Total D0 and D1 requests were 72.77200933738352 and 46.70708477468451 mg CH₂O. Every checked organ's request, allocation and realized gain matched the selected gross budget on day 1.

The initial CLI also passed day-0 identity and no-op, byte-identical repeat and split through day 3, and 17 validation failures that preserved an existing destination. At depth 1, each paired REF and LOD prefix matched through day 27. The day-28 fruit DM exports were 1.8452973892626012, 1.544910443214814, 16.519475708901282 and 14.349531557212245 mg for D0S0, D0S1, D1S0 and D1S1 respectively, all with zero reserve export. For REF, SHA and LOD, the controlled D1S1 projection matched the current and accepted old plant-v1 CLIs through day 80 at depth 1. The equality covered all shared daily fields, snapshots and hashes. The old binary reported `503500591124` and SHA-256 `ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc`.

Source review found that multiplying interval hours by the unit conversion before the beam PPFD could round a representable dose to zero. The correction scales all four factors together. An isolated typed check used a vertical beam of 2¹⁰⁰⁰ µmol m⁻² s⁻¹ for 2⁻¹⁰⁷⁴ hours and zero foliage stock. Incident energy matched 3.7099734547195515 × 10⁻²⁶ MJ m⁻² while lamina, interception and gross all stayed exactly zero.

The exact corrected build reproduced the previously recorded day-0 through day-3 example state and diagnostics and the complete depth-1 LOD-D1S1 projection. Its direct and resumed day-3 bundles were byte-identical, with SHA-256 `0a7b86cf0822ccdd0a53c6a7c370a7c6b4ca00667b55fe93be032df202ecf9da`. An input with a duplicate controlled key exited 2 and preserved the existing output file. Attempting to atomically replace an existing directory exited 3, preserved its contents and cleaned its staging file.

### Reproduction and evidence

The numerical-correction build and smoke used PowerShell with profiles disabled. The project dev shell applies process-scoped crash dialog suppression. Commands ran from the controlled worktree at clean revision `9cb7428`, using the existing dependency prefix with manifest installation disabled.

```powershell
. ./scripts/devshell.ps1
$build = 'out/build/msvc-controlled'
$configuration = @(
  '-S', '.', '-B', $build, '-G', 'Ninja Multi-Config'
  '-DCMAKE_C_COMPILER=cl', '-DCMAKE_CXX_COMPILER=cl'
  '-DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake'
  '-DVCPKG_TARGET_TRIPLET=x64-windows-static', '-DVCPKG_HOST_TRIPLET=x64-windows'
  '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed', '-DVCPKG_MANIFEST_INSTALL=OFF'
  '-DCROPSIM_BUILD_TESTS=OFF', '-DCROPSIM_WERROR=ON'
)
cmake @configuration
if ($LASTEXITCODE -ne 0) { throw 'Controlled configuration failed' }
cmake --build $build --config Release --target cropsim --parallel 10
if ($LASTEXITCODE -ne 0) { throw 'Controlled build failed' }
& $script:PythonExe -u -I -X utf8 out/logs/w4-controlled-native-final/smoke-final.py
if ($LASTEXITCODE -ne 0) { throw 'Controlled smoke checks failed' }
```

Logs and generated run evidence remain in the native worktree `E:/cropsim_wt/sp-w4-controlled-native`. The final smoke script compares its output to the archived initial results in that same worktree. The scripts record the precise CLI command, exit code and per-command stdout and stderr.

| Evidence path under the worktree | SHA-256 |
|---|---|
| `out/logs/w4-controlled-native/smoke.py` | `8cd465f812e5c4c9d92ea6f1955693d1feea594357c0f99ec8a42606190c2e7d` |
| `out/logs/w4-controlled-native/smoke.log` | `38f7a2100ad798feaacc6ac962ed5878786704887aff50789200adcedbfda5a3` |
| `out/logs/w4-controlled-native-integrated/scale-dose.cpp` | `0b549ee06f59f124da25f05cbba886d887302e05214a91a13f11ca3f3d34488a` |
| `out/logs/w4-controlled-native-integrated/scale-dose.stdout` | `47696c6a182f305342da6ca989ce7f6ed07dd95fed2fd617f4f6ffc3c3dd472a` |
| `out/logs/w4-controlled-native-final/smoke-final.py` | `812ed3a06fd53d53fb617a4ba0ff7e63df7164e7a897358510f3dfcbd63f393d` |
| `out/logs/w4-controlled-native-final/smoke.log` | `13690ee4b272d397261f4588a3fd728cc324b0694a93ccf44e98f9bad30eb2ba` |

### Strict JSON correction

The independent CLI suite exposed a lexer case where a raw NUL after a valid document was treated as end of input. The W4 reader now checks the original input bytes for every recognized W4 format. The existing malformed-input fallback and duplicate-member check still apply. The corrected build reports clean source `1ebefa5b59a7` and executable SHA-256 `155ea67d6d8ec9d8824a5401dde15c3fbe3488e54afccef52c97c1df8315a12a`, built with the same MSVC configuration above.

All seven methods from independent CLI suite `0fc591b` passed against that binary in 27.485 seconds. The focused boundary check also rejected bare NUL and whitespace followed by NUL and junk for each W4 profile, plant and controlled scenario and run format. Each rejection exited 2 with empty stdout and preserved destination bytes. Valid file and inline inputs passed, escaped U+0000 survived a permitted provenance round trip, and the non-W4 weather checkpoint with trailing NUL retained its previous behavior.

The exact build and test receipts are under `out/logs/w4-controlled-native-strict-json`. The `independent-cli.log` SHA-256 is `98086229ea9cb202127765de983ecfb05d485ece0e0fb367ad07f8d5d3695126`. The `smoke-json-boundary.log` SHA-256 is `c9faeec03f6638fd52524faecb45af6c6e58170727040a21c701d7c08ff72d3d`.

Source review `3b2dd27` accepted the dose correction for independent verification. The remaining typed equation and material checks and integrated toolchain tests are under independent verification. The full depth-4/5 scientific matrix and signed refinement verdicts require separate execution and review.
