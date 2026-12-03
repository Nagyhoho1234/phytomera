# A2-008 standalone leaf gross source

`a2_008_leaf_source_v1` calculates gross carbohydrate equivalent in mg CH₂O for one day for a supplied leaf or leaf surface patch. Use absorbed photosynthetically active radiation (PAR) and active area that refer to the same surface. The command treats both as constant over the supplied light hours. [Scientific contract](W4_LEAF_SOURCE_CONTRACT.md)

Run the checked-in controlled-light example from the repository root. Set the executable to your build's path. The path below selects the tested MSVC Release binary on this machine.

```powershell
$cropsim = 'E:/cropsim_wt/sp-w4-leaf-tests/out/install/msvc/Release/bin/cropsim.exe'
& $cropsim research-a2-008-leaf-source examples/research/a2_008_leaf_source_v1.json
```

The [example](../../examples/research/a2_008_leaf_source_v1.json) applies the published Twiggy Red response parameters [M] to prescribed light, area, time and a remaining fraction of 1 [D]. It produces about 5,852.58 µmol CO₂, 257.57 mg CO₂ and 175.66 mg CH₂O over the light interval. [Independent arithmetic fixture](../../research/wave4/leaf_source_reference.json) · [Native verification](../handoffs/W4_LEAF_TESTS.md)

## Input and output

Supply all seven fields as JSON numbers in one object.

| Input field | Meaning |
|---|---|
| `absorbed_par_umol_photons_m2_s` | Absorbed photon flux density in µmol photons m⁻² s⁻¹, at least zero |
| `active_area_m2` | Represented active area in m², at least zero |
| `photoperiod_hours` | Number of light hours in the interval, from 0 to 24 |
| `remaining_photosynthesis_fraction` | Fraction of the potential rate remaining after reserve feedback, from 0 to 1 |
| `quantum_efficiency_umol_co2_per_umol_photons` | Low-light slope in µmol CO₂ per µmol photons, from 0 to 1 |
| `convexity` | Dimensionless curvature parameter, from 0 to 1 |
| `saturation_umol_co2_m2_s` | Positive saturation rate in µmol CO₂ m⁻² s⁻¹ |

The JSON result contains the experiment name, provenance, scope and the five native result fields below.

| Output field | Meaning |
|---|---|
| `potential_umol_co2_m2_s` | Gross potential rate at the supplied light in µmol CO₂ m⁻² s⁻¹ |
| `adjusted_umol_co2_m2_s` | Rate after multiplying by the supplied remaining fraction |
| `assimilated_co2_umol` | Adjusted rate integrated over the active area and light hours in µmol CO₂ |
| `assimilated_co2_mg` | Integrated CO₂ equivalent in mg CO₂ |
| `gross_ch2o_mg` | Gross carbohydrate equivalent in mg CH₂O |

Darkness and a zero quantum efficiency yield zero rates and amounts. With zero area or light hours, the two rates still describe the supplied light and remaining fraction, and the interval amounts are zero. Plant-level use sums gross production for the represented organs and subtracts maintenance once over a calendar day. The resulting net growth-available input and separately tracked opening reserve belong to the caller's growth allocation step. [Ownership and interval accounting](W4_LEAF_SOURCE_CONTRACT.md#ownership-and-interval-accounting)

Exit codes are 0 for success, 1 for command usage errors, 2 for invalid JSON, invalid input or nonrepresentable computation, and 3 for input or output I/O errors. Exit 2 writes a diagnostic to stderr and emits no result.

## Native entry point

Include `cropsim/research/a2_008_leaf_source.hpp` and call `cropsim::research::a2_008_leaf_source_v1::evaluate_day` from a target linked to `cropsim_core`. It validates every field before evaluating the light response. Invalid inputs throw `std::invalid_argument`. Overflow and a positive reported value rounded to zero throw `std::overflow_error`. Representable subnormal results are supported.

Positive subnormal outputs near an exact rounding midpoint can differ by one minimum-subnormal unit from an arbitrary-precision evaluation. With light-limited rate three units, saturation rate 15 units and convexity one unit, the reported potential is two units. The exact potential is just above 2.5 units and rounds to three. The interval calculation preserves the scaled rate separately.

Whole-plant coupling requires time-resolved absorbed light and matching active area, plant maintenance and reserve accounting, and independent stock and flux evidence. [Integration acceptance](W4_LEAF_SOURCE_CONTRACT.md#acceptance-before-any-integration)
