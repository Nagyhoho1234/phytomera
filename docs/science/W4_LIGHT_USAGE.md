# Direct-beam geometry for the W4 research profile

The existing `cropsim run` workflow supports a fixed optical scene for the `twiggy-red-leaf-internode` v1 profile. Mode `geometry-resolved-direct` generates absorbed photosynthetically active radiation (PAR) at each active leaf patch from directional beams and opaque occlusion. The combined profile then uses those resolved rows for leaf CO₂ assimilation, maintenance, reserve and internode growth. [Optical contract](W4_LIGHT_GEOMETRY_CONTRACT.md) · [Combined profile](W4_PROFILE_USAGE.md)

Run the [two-day synthetic scene](../../examples/research/w4_light_geometry_v1.json) from the repository root with a built CLI. The example uses explicit prescribed coefficients and poses.

```powershell
$cropsim = './out/build/msvc/bin/Release/cropsim.exe'
$scene = 'examples/research/w4_light_geometry_v1.json'
& $cropsim run $scene --hash-every-day --out w4-light-whole.json
& $cropsim run $scene --days 1 --hash-every-day --out w4-light-prefix.json
& $cropsim run w4-light-prefix.json --days 2 --hash-every-day --out w4-light-resumed.json
```

In the example, the upper leaf has two vertically stacked facets and shades half the lower leaf. The lower facet of the upper leaf is itself shaded. At the start of day two, deactivation removes both upper facets from the light calculation. Daily gross carbohydrate rises from about 0.54027 to 1.08053 mg CH₂O, and internode allocation rises from about 0.59027 to 1.03053 mg CH₂O under the supplied maintenance and reserve.

## Scene and beam fields

| Input | Meaning |
|---|---|
| `config.light_mode` | `geometry-resolved-direct` |
| `light_scene.subdivision_depth` | Fixed centroid sampling depth. Each facet supplies 4 raised to this depth patches. |
| `light_scene.laminae` | Leaf and facet IDs, three `a_m`, `b_m`, `c_m` vertices in native z-up coordinates, and broadband `par_absorptance` from zero to one. Each vector is a three-number array. |
| `light_scene.blockers` | Fixed opaque facets identified by `blocker_id` and three vertices on the same coordinate basis |
| `days[].intervals[].beams` | Simultaneous directional beams with nonzero `toward_light` vectors and `normal_par_umol_photons_m2_s` on planes perpendicular to their respective beams |

Supply one physical lamina face for both incidence sides. The derived area of each patch is the one-sided area used for photon density and assimilation. Every active lamina can also intercept light, including a lamina with zero absorptance. The geometry-mode initial record derives its source registry from the scene. The daily opening event can deactivate a whole source leaf, removing its receiver patches and its shadow. The scene and patch mapping otherwise stay fixed for the horizon.

The bundle retains the original scene and beam forcing, the provider version, resolution and patch mapping in `light_geometry`, the initial source registry, and each day's resolved PAR and assimilation rows. Resume recomputes and compares the mapping and accepted day records before extension. To prepare a prescribed-mode crossover, use the initial source registry without the active flags and replace each interval's beams with its resolved `leaf_id`, `patch_id` and `absorbed_par_umol_photons_m2_s` rows. Keep forcing times, internodes and opening stocks, and update the provenance and `light_mode` to describe the prescribed replay.

V1 supports up to 4,096 base facets and blockers, subdivision depth eight, one million patches and 16 million patch-interval/beam work units. Hit resolution is 64 binary64 machine epsilons times the scene's largest axis-aligned extent. Optical edge tests use a scene-length bound at that resolution. Use reference separations above that scale. Exactly tangent beams contribute zero. A beam whose normalized direction would lose a nonzero component causes a range error before the run commits. Centroid sampling approximates partial shadows. For the diagnostic 0.7 m² illuminated rectangle control, depths 3 and 5 give 0.6875 and 0.703125 m². [Numerical conventions and scope](W4_LIGHT_GEOMETRY_CONTRACT.md#direct-light-and-source-calculation)
