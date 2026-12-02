# Wave 2 native geometry handoff

Branch `sp/w2-geometry`, worktree `E:/cropsim_wt/sp-w2-geometry`. Implementation and test commit `ed45c82c81819d9739b9f91a7acda6bdb792012e`, built clean with MSVC 19.51.36263.0 Release and ABI 0.1. Owned files in that commit are `core/src/sim/geometry.cpp`, `tests/cpp/sim/test_organ_geometry.cpp`, and `docs/SINGLE_PLANT_GEOMETRY.md`. This handoff is a documentation-only follow-up. Integration review remains with the coordinator.

## Geometry and contract

Tomato leaf meshes retain four lateral blade pairs and a terminal blade at all four LODs. The realized rachis length follows the stored growth fraction. The one-sided blade area follows the stored leaf or cotyledon area. Petiole, rachis, blade layout and lobing, and decorative petals and pedicels are design geometry [D]. The current tomato template reports reference leaf dimensions, senescence age and fruit radius as estimates [E]. The placements and scalar inputs come from the committed state. One existing flower can be drawn as five petals; each fruit in its parent truss has its own ID and sphere with the stored radius, pose, and maturity-based color. The renderer reads the existing senescence threshold, colors attached senescent foliage, and excludes removed and harvested organs. Opening geometry persists until a fractional interval reaches a removal or harvest boundary. Maize and potato retain their existing fixed-day geometric primitives. S retains its gDM accounting and all crop parameter records.

OBJ groups, PLY vertex properties and glTF triangle ranges carry exact IDs and class codes using the existing mapping. TLS and point formats use the same mapping. Mesh measurement and synthetic scan returns depend on the surface tessellation. Geometry reads use immutable committed snapshots. The C++ checks compare full bundles, opening snapshots and parameter-bearing diagnostics before and after mesh requests, and check matching geometry after bundle reopen. [Geometry and tolerances](../SINGLE_PLANT_GEOMETRY.md)

## Verification

| Check | Result |
|---|---|
| Isolated MSVC Release configure, compile, install and CTest | Exit 0, 107/107 native, ABI and CLI cases. Includes five new geometry cases. CLI provenance reports `ed45c82c8181` and `git_dirty: false`. |
| Frozen Python baseline against the installed worker CLI | 34 passed. All 27 crop/parameter-set/variant combinations retained, all 1,572 frozen day hashes matched, and legacy checkpoints resumed. |
| ID readback | C++ parses actual OBJ group names, PLY ID/class fields, and glTF JSON plus binary indices. It checks full `uint32_t` IDs including `4000000007`, class codes, triangle order and an empty glTF scene. A real tomato TLS scan is checked against committed IDs. |
| Independent exported PLY measurements | On day 95 for each of F, B and S and every LOD, recomputed one-sided triangle areas from the exported vertices. Maximum absolute per-organ error `6.24e-9 m²`, maximum relative error `0.00362%`. Native acceptance allows `2e-8 m²` absolute or `0.01%` relative. |
| Fruit body measurement | Sampled one fruit per variant in day-95 PLY. Maximum sampled radius extent error `2.40e-8 m` against a `2e-7 m` allowance. Lowest sampled volume ratios for LOD 0–3 were `0.9717723`, `0.9374057`, `0.8909611`, `0.7684681` of analytical sphere volume. Native maximum deficits are 3.0%, 6.5%, 11.2% and 23.5%. Volume error comes from inscribed tessellation and increases as triangles are removed. |

The compiled artifact was built before this handoff. Unity presentation, the merged v2 management path and integrated compiler/sanitizer runs belong to their respective integration checks. The native geometry tests exercise legacy leaf removal and harvest; the geometry also consumes the same retained flags in the versioned graph.

## Commands and logs

Run the following from the worker worktree with PowerShell profiles disabled. `devshell.ps1` sources the process-scoped Windows error suppression through `env.ps1`. The build consumed the existing vcpkg prefix with installation disabled.

```powershell
. ./scripts/devshell.ps1
$env:CROPSIM_ROOT = (Get-Location).Path
$env:CROPSIM_LITERATURE = Join-Path $script:ProjectRoot 'literature'
$env:CROPSIM_PYTHON = $script:PythonExe
cmake -S . -B ./out/build/msvc -G 'Ninja Multi-Config' '-DCMAKE_C_COMPILER=cl' '-DCMAKE_CXX_COMPILER=cl' '-DCMAKE_TOOLCHAIN_FILE=E:/tools/vcpkg/scripts/buildsystems/vcpkg.cmake' '-DVCPKG_TARGET_TRIPLET=x64-windows-static' '-DVCPKG_HOST_TRIPLET=x64-windows' '-DVCPKG_INSTALLED_DIR=E:/cropsim/out/vcpkg_installed' '-DVCPKG_MANIFEST_INSTALL=OFF'
cmake --build ./out/build/msvc --config Release --parallel 10
cmake --install ./out/build/msvc --config Release --prefix ./out/install/msvc/Release
./out/install/msvc/Release/bin/cropsim.exe version --json
ctest --test-dir ./out/build/msvc -C Release --parallel 8 --output-on-failure --no-tests=error
$env:CROPSIM_NATIVE_EXE = Join-Path $env:CROPSIM_ROOT 'out/install/msvc/Release/bin/cropsim.exe'
& $script:PythonExe -I -X utf8 -c "import sys, pytest; sys.path.insert(0, 'tools/py'); raise SystemExit(pytest.main(['tools/py/tests/test_single_plant_baseline.py', '-v']))"
```

For the export probe, the installed CLI generated the generic tomato template at seed 42, day 95, once for each F, B and S variant using `run <spec> --days 95 --out <bundle>`. It reopened each bundle and exported using `mesh <bundle> --day 95 --lod <0..3> --format ply --out <mesh>`. The measurement script read the exported PLY coordinates, labels and index triples with NumPy. It counted co-indexed reverse windings once for leaf area and integrated signed tetrahedron volumes for the fruit body vertices at the stored radius.

Log directory `E:/cropsim_wt/sp-w2-geometry/out/logs/sp-w2-geometry`. Final CLI, build, install and CTest evidence uses the `exact-` prefix with CTest and pytest XML. The export probe results are in `exact-export-measurements.log`.

## Release correction for glTF sidecar URIs

Commit `bb94cd9ef79903044afa0044d63de7155978c95a` percent-encodes the UTF-8 bytes of the sidecar basename in `buffers[0].uri`. The literal `.bin` filename keeps the original stem. On the prior CLI, Python's `urllib.parse.urlsplit` read the portion after `#` as a fragment. The remaining URI path did not identify the written sidecar. See `uri-prior-export.log`.

The isolated MSVC Release configure, compile, install and CTest commands above completed with exit 0. The installed CLI reported clean `bb94cd9ef799`, and all 108 native, ABI and CLI cases passed. The new C++ case exports a filename with spaces, `#`, `%`, and two non-ASCII characters, decodes its URI independently with `std::from_chars`, opens the resolved `.bin`, and checks its byte length, positions, normals, and indices. The ordinary `ids.bin` reference is checked separately. See `uri-version.json`, `uri-ctest.log`, and `uri-ctest.xml`.

A separate Python probe ran the installed CLI with `mesh <tomato-spec> --day 30 --format gltf --out <path>` under both naming patterns. Splitting and decoding the emitted URI identified the expected sidecar in each case, and the 96,720-byte files matched byte for byte. See `uri-roundtrip.log`.
