# Direct-beam geometry for the W4 research profile

The native `cropsim run` workflow supports a fixed optical scene for the `twiggy-red-leaf-internode` v1 profile. Mode `geometry-resolved-direct` resolves absorbed photosynthetically active radiation (PAR) at each active leaf patch from directional beams, broadband absorptance and opaque occlusion. The combined profile then uses those absorbed values for leaf assimilation, maintenance, reserve and internode growth. This is a fixed-scene single-plant research mode. The production Unity app continues to use its accepted F, B and S models. [Optical contract](W4_LIGHT_GEOMETRY_CONTRACT.md) · [Combined profile](W4_PROFILE_USAGE.md) · [Unity workflow](../SINGLE_PLANT_GUIDE.md)

## Run, save and resume

Run the [two-day synthetic scene](../../examples/research/w4_light_geometry_v1.json) with the verified local MSVC Release CLI. The example uses explicit synthetic coefficients and poses. These commands create a fresh output directory under the current location. Use a writable directory.

```powershell
$cropsim = 'E:/cropsim_wt/sp-w4-light-tests/out/install/msvc/Release/bin/cropsim.exe'
$scene = 'E:/cropsim/examples/research/w4_light_geometry_v1.json'
$out = New-Item -ItemType Directory -Path ('w4-light-' + [guid]::NewGuid().ToString('N'))
$whole = Join-Path $out.FullName 'whole.csrun'
$checkpoint = Join-Path $out.FullName 'checkpoint-day1.csrun'
$resumed = Join-Path $out.FullName 'resumed.csrun'

& $cropsim run $scene --days 2 --hash-every-day --out $whole
if ($LASTEXITCODE -ne 0) { throw 'Full geometry run failed' }
& $cropsim run $scene --days 1 --hash-every-day --out $checkpoint
if ($LASTEXITCODE -ne 0) { throw 'Checkpoint run failed' }
& $cropsim run $checkpoint --days 2 --hash-every-day --out $resumed
if ($LASTEXITCODE -ne 0) { throw 'Checkpoint resume failed' }
Get-FileHash $whole,$resumed
```

`--days` selects the day to reach and defaults to the final day of the embedded scenario. A scenario can also emit its initial state with `--days 0`. On resume, the target ranges from the committed day through the supplied forcing horizon. The CLI writes the selected snapshot to stdout and saves a `cropsim-w4-run-1` bundle to the file specified by `--out`. Resume reconstructs the optical mapping and verifies the stored prefix, including the resolved PAR rows, before continuing. The uninterrupted and resumed example bundles both have SHA-256 `e90a2daff09cf6101b5d9553016429eee3f2fb5e18e4438c8bc8a640caa18702` on the tested executable. [Verified executable and example](../handoffs/W4_LIGHT_TESTS.md#verified-example-and-binary-identity)

The upper leaf has two vertically stacked facets and shades half the lower leaf. The top facet has zero absorptance and still blocks direct light. At the start of day two, deactivation removes both upper facets as receivers and blockers. The lower leaf's illuminated area doubles. Daily gross carbohydrate rises from about 0.54027 to 1.08053 mg CH₂O. Internode allocation rises from about 0.59027 to 1.03053 mg CH₂O under the supplied maintenance and opening reserve.

## Scene and beam fields

| Input | Meaning |
|---|---|
| `config.light_mode` | `geometry-resolved-direct` |
| `light_scene.subdivision_depth` | Fixed centroid sampling depth. Each lamina facet supplies 4 raised to this depth equally sized patches. |
| `light_scene.laminae` | Positive `leaf_id`, unique `facet_id` within the leaf, `a_m`, `b_m`, `c_m` vertices in native z-up coordinates, and broadband `par_absorptance` in [0,1]. Each vertex is a three-number array in metres. |
| `light_scene.blockers` | Fixed opaque facets identified by unique `blocker_id` and three vertices on the same coordinate basis. |
| `days[].intervals[].beams` | Simultaneous directional beams with nonzero `toward_light` vectors and `normal_par_umol_photons_m2_s` incident on planes perpendicular to their respective beams. |
| `days[].deactivate_leaf_ids` | Source leaves removed from the receiver and blocker sets before that day's first interval. The event persists through the remaining horizon. |

Use one physical triangle for both sides of each lamina facet. Leaf and internode IDs share a positive biological ID space. Facet and blocker IDs are unsigned 32-bit integers. The profile derives the patch registry and one-sided active areas from those facets. The geometry-mode scenario omits `initial.source_leaves` and supplies fixed blockers explicitly. Each beam's incident photon flux density is multiplied by the absolute cosine of incidence, visibility, and the receiving lamina's absorptance. The result is absorbed PAR per square metre of one-sided leaf area. All simultaneous beam contributions are summed for each patch and interval. The coordinator evaluates the nonlinear leaf response on that local sum and integrates it over the patch area and duration. It then sums gross CH₂O and applies plant maintenance once before pool and growth allocation. Averaging irradiance across bright and shaded patches or across intervals can change the calculated assimilation. [Source equation and accounting](W4_LEAF_SOURCE_CONTRACT.md) · [Combined profile and diagnostics](W4_PROFILE_USAGE.md)

## Inspect the saved run and replay its absorbed light

The bundle stores scene, original beam forcing and provenance under `scenario`. Provider version, hit resolution, leaf and patch IDs, facet IDs, child paths and active areas are under `light_geometry`. Resolved PAR and assimilation rows are under `days[].intervals[].patches`. The current leaf registry and activity are also in `closing_state.source_leaves`. A prescribed-mode replay uses `light_geometry.patches` to reconstruct the initial source leaves, retaining every original patch's ID and area. In each interval copy only `leaf_id`, `patch_id`, and `absorbed_par_umol_photons_m2_s` from the saved resolved rows. Use the same times, deactivations, response parameters, internodes and opening stocks. Change `config.light_mode` to `prescribed-absorbed`, replace beam arrays with patch arrays, omit `light_scene`, and update provenance to identify the resolved source. The verification directory contains the ready-to-run prescribed input for this example. [Prescribed schema](W4_PROFILE_USAGE.md#inputs-and-result-units) · [Verified replay example](../handoffs/W4_LIGHT_TESTS.md#verified-example-and-binary-identity)

The prescribed replay matches the geometry run's daily snapshots, diagnostics, closing state and biological hashes. The saved bundles carry different source scenarios and optical provenance.

## Limits and scientific interpretation

The initial scene supports up to 4,096 lamina and blocker triangles combined, subdivision depth 8, and one million patches. The daily work cap is 16 million patch/beam combinations summed over intervals. For this cap, count at least one patch and at least one beam per interval. Zero-area, duplicate and overlapping coplanar facets are invalid. The optical hit resolution is 64 binary64 machine epsilons times the scene's largest axis-aligned extent, in metres. Use physical gaps larger than this resolution for interpreted visibility. Exactly tangent beams contribute zero. A finite input whose beam normalization loses a nonzero component, or whose computation exceeds the supported numerical range, produces an explicit error. An invalid or nonrepresentable computation preserves any existing output file.

Centroid visibility approximates partial shadows. For an analytic 0.7 m² exposed area, depths 3 and 5 resolve 0.6875 and 0.703125 m². Record the sampling depth alongside results. Published leaf reflectance and transmittance measurements provide optical context, and the synthetic scene uses an explicit broadband coefficient. Matching the author runs requires their run-linked geometry, numerical spectral optics, initialization and daily traces. Full-plant coupling is in progress under W4-37. [Optical evidence and acceptance controls](W4_LIGHT_GEOMETRY_CONTRACT.md) · [Independent acceptance](../handoffs/W4_LIGHT_NATIVE_REVIEW.md)
