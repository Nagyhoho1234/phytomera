# Independent review of native W4 direct light

**Accept W4-28 native source `892618bca0ef94506ca5740606131c2b0efa3f1c` with independent verification on `56ad19894b24e9ba2d541818e0b7adf5f20cb1a4`.** The fixed-scene provider supplies absorbed PAR to the existing native combined profile. The tests below establish numerical and replay behavior for the declared direct-beam, opaque-visibility model. [Geometry contract](../science/W4_LIGHT_GEOMETRY_CONTRACT.md) · [Native usage](../science/W4_LIGHT_USAGE.md)

## Verification matrix

| Exact combined build | Observed result |
|---|---|
| MSVC Release with warnings as errors | 156 of 156 CTest cases passed |
| clang-cl Release with warnings as errors | 156 of 156 CTest cases passed |
| MSVC AddressSanitizer Debug, targeted native and CLI coverage | 47 of 47 CTest cases passed |
| Focused geometry, profile and kernel cases in each configuration | All 17,049 assertions in 34 cases passed |
| Full Python suite | 420 of 420 passed, zero skips or errors |

I inspected the three CTest XML suites, the focused assertion logs, the Python JUnit suite and the independent analytic fixtures. The 27 named crop/parameter/variant cases include nine frozen runs with all 1,572 daily snapshot hashes. At day 50, all six mesh and scanner PLY files for tomato F/B/S were byte-identical to their prior accepted counterparts. The DLL retained all 93 export names and ordinals, including the 45 `cs_` names. The prescribed twin matched the previous accepted build's trajectory and hashes. The corresponding logs are in `E:/cropsim_wt/sp-w4-light-tests/out/logs/w4-light-tests/`. [Native tests](../../tests/cpp/sim/test_w4_light_geometry.cpp) · [CLI replay and failure coverage](../../tests/capi/w4_light_geometry_cli.py) · [Analytic fixtures](../../tests/data/single_plant/wave4/light_geometry/analytic-expected.json)

For the two-day geometry example, every cut at day 0, 1 or 2 resumed to byte-identical output. Its full bundle SHA-256 on the accepted MSVC build was `e90a2daff09cf6101b5d9553016429eee3f2fb5e18e4438c8bc8a640caa18702`. Replaying the resolved local PAR in prescribed mode gave identical snapshots, daily diagnostics and biological hashes. The three-day stacked fixture separately exercised every cut and the all-leaves-inactive case. Modified stored mappings, resolved rows and inconsistent scene forcing failed before replacing the output. The checkpoint verifies the stored prefix relative to its embedded scenario.

## Findings on the initial implementation

The first implementation, `5dfbaa2022245b87af6c14a020ffc12bba16e2d3`, required corrections. I inspected the changes from `c73ad7f`, the geometry and combined-profile contracts, the native adapter, the geometry reader and replay logic, and the independent geometric, nonlinear and CLI tests. I reproduced the findings below against the installed MSVC Release executable from combined revision `9c230286aa9df4e13eb9d4a07d15a332e0de4d1f`, SHA-256 `d9277bfbb70d49e7a70de08ebedde4aa3cfcdec1eeec27f57d5814a0aef3a3dc`. [Geometry contract](../science/W4_LIGHT_GEOMETRY_CONTRACT.md) · [Combined profile](../science/W4_PROFILE_INTEGRATION_CONTRACT.md) · [Prior profile review](W4_PROFILE_NATIVE_REVIEW.md)

| Input to the installed CLI | Required result | Original result |
|---|---|---|
| Collinear facet with vertices (0,0,0), (1,2,3), (3,6,9) | Reject the zero-area facet | Accepted one patch of 5.585701844806365 × 10⁻¹⁶ m² |
| Collinear facet on x=3y with A=(−3,−1,0), B=101 × 2⁻⁵² (3,1,0), C=1003 × 2⁻⁵² (3,1,0) | Reject the zero-area facet | Accepted one patch of 2.498001805407381 × 10⁻¹⁶ m² |
| Facet (0,0,0), (4,7,9), (−3,4,8) and a beam along (4,7,9), normal PPFD 100, absorptance 1 | Zero absorbed PAR at tangency | 1.1102230246251565 × 10⁻¹⁴ µmol photons m⁻² s⁻¹ |
| Vertical ray from the origin to the midpoint of the blocker edge joining (−0.8,−0.66,1) and (0.8,0.66,1). The third blocker vertex is (0.5999847412109376,0.4950152587890625,1) | Zero direct PAR along the blocked ray | 100 µmol photons m⁻² s⁻¹ |
| Horizontal 1 m² patch, absorptance 1, direction (2⁵⁵⁰,0,2⁻⁵⁵⁰) and normal PPFD 2¹⁰²⁰ | Resolved PAR rounds to 2⁻⁸⁰. An unsupported intermediate requires explicit rejection. | Accepted zero PAR |

For the edge case the receiver vertices are (−1,−1,0), (1,0,0) and (0,1,0). Its centroid is exactly the origin. The blocker altitude exceeds 10⁻⁵ m and the ray meets its edge at z=1 m. For the second collinear case, the two closest vertices are separated by about 6.3 × 10⁻¹³ m, more than fourteen times the recorded scene resolution. The implementation and independent test owners received the input values.

## Independent cross-check

I generated fifteen tilted receiver facets and twenty tilted opaque triangles with deterministic dyadic coordinates, subdivided each receiver into four children, and queried six directions from each child centroid. A separate Python oracle formed exact rational centroids and compared exact signed half-line intersections against every other base facet. All 360 patch/direction pairs matched on the original binary. All 72 blocked samples returned exactly zero. The largest relative discrepancy in nonzero PAR was 2.56 × 10⁻¹⁴, rounded up. The script and generated input are in `E:/cropsim_wt/sp-w4-light-review/out/review/`.

## Profile and geometry ownership

The optical provider assigns one physical area to each base facet and divides it among its immutable patches in corner A, corner B, corner C, centre order. It retains facet and child identifiers. The native tomato adapter uses the double-precision LOD 0 blade sections and checks the summed area against the structural organ area. The renderer still emits both windings for display. The optical query excludes its receiving base primitive and filters deactivated leaf IDs from both receivers and interceptors. Fixed blockers remain opaque. The scanner wrapper keeps its own determinant, minimum distance, edge, range and tie rules.

For each active patch in each interval, the optical provider sums simultaneous direct beams. The coordinator evaluates the established nonlinear CO₂ response at that resolved PAR density, applies one-sided area and duration, and settles maintenance, reserve and allocation through the accepted combined profile. Geometry-mode input tracks the original scene and beams under required provenance, and its mapping and per-day resolved rows are present in the bundle. Prefix replay recomputes the stored diagnostics and mapping. The geometry-mode JSON shape and the existing prescribed-mode shape each reject fields of the other mode.

The accepted scope of the underlying contract is fixed one-sided lamina geometry, explicit broadband absorptance, direct directional light and opaque blockers. Centroid classification approximates partial shade at the recorded depth. The scenario fixes the optical scene and uses explicit opening deactivation. Published-run reproduction, spectral scattering, leaf expansion and whole-plant yield require further inputs or model work.


## Findings on the corrected optical predicates

The first correction, `e24ca787f1241993bb3d33781360ce3e87acbc11`, passed the two collinearity controls as receivers and blockers in four vertex orders. Sixteen invalid day-zero CLI invocations preserved an existing destination byte for byte. It returned exact zero for both tangent directions, retained positive irradiance for the four adjoining one-ULP directions and distinguished the exact blocker edge from samples on either side. It also rejected an unrepresentable nonzero normalized beam component. Against the 360-ray oracle its worst relative error fell to 4.45 × 10⁻¹⁶, rounded up.

A separate grazing control uses receiver (0,−1,−1), (0,1,0), (0,0,1), ray (1,0,h), and an opaque face (0.5,−0.5,h), (1.5,−0.5,h), (1,0.5,h) with h=2⁻⁴⁷. The origin-to-light ray crosses the blocker interior at (1,0,h). Its physical travel distance is approximately one metre. The initial candidate incorrectly returned full irradiance. The correction returned zero.

Two additional numerical controls identified remaining work on that first correction.

- With A=(0,0,0), B=(4,7,9), C=(2.500001,1.3,1.00001029) and direction B+(0,0,2⁻³⁰), the scalar triple product is exactly (4Cᵧ−7Cₓ)2⁻³⁰ for the binary64 inputs. With absorptance 1 and normal beam PPFD 100, the observed PAR was 4.175049452875341 × 10⁻⁹. The independent value is 4.175040434339673 × 10⁻⁹. The relative discrepancy was 2.16 × 10⁻⁶ and increased to 0.0366 at an offset of 2⁻⁴⁴. The adaptive dot product needed to protect relative magnitude throughout the near-tangent range.
- For one horizontal patch of unit absorptance, an overhead beam with PPFD 1 plus 32,768 overhead beams at 2⁻⁵³ have an exactly representable sum of 1+2⁻³⁸. Listing the bright beam first yielded 1.0, while listing it last produced the correct 1.000000000003638. The exact result is independent of beam order. This fixture uses 32,769 of the 16 million allowed patch/beam work units.

## Independent checks on the final executable

My final CLI checks used the clean MSVC Release verifier build `56ad19894b24e9ba2d541818e0b7adf5f20cb1a4`. Its core, CLI, C ABI and example tree match source `892618bca0ef94506ca5740606131c2b0efa3f1c`. The executable SHA-256 is `5431fdf425804251bccd8e1bc7f418ac7688c10b248edac34f079fe8182323ca` and the installed DLL SHA-256 is `3f7e65467123426df3e4a64d2b199943136942d73cf6f0def09800773bb1722c`.

- All 360 comparisons against the exact-rational visibility oracle passed with 72 fully blocked patches and a maximum nonzero relative error of 4.45 × 10⁻¹⁶, rounded up. All sixteen collinear receiver/blocker permutations failed atomically. Exact tangency, adjacent positive incidence on both sides, the interior/edge/exterior controls and the distant grazing intercept passed. The unrepresentable beam normalization produced a day-specific error.
- I ran 98 near-tangent directions with signed offsets ±2⁻¹ through ±2⁻⁴⁹ against the independent scalar triple product. The largest relative discrepancy was 1.48 × 10⁻¹⁴, rounded up. Both orders of the 32,769 simultaneous beams produced exactly 1+2⁻³⁸.
- The one-hour strip fixture resolved 80 µmol photons m⁻² s⁻¹ on the bright patches and zero on the shaded patches. At depths 3 and 5, integration gave 0.6875 and 0.703125 m² exposed, respectively, and 198,000 and 202,500 µmol photons absorbed. The exact geometric exposed area is 0.7 m² and the depth-5 error is 0.003125 m². The fixture measures photon absorption. The subsequent nonlinear conversion reports its CO₂ and carbohydrate amounts separately.
- A five-day potato run loading a scenario-relative template produced identical stdout and all six biological hashes on the prior accepted prescribed-profile executable and this build. The relative-template fixture, scripts and bundles are in `E:/cropsim_wt/sp-w4-light-review/out/review/`.
