# Independent native leaf-source review

The [admitted contract](../science/W4_LEAF_SOURCE_CONTRACT.md) is `ff4c8595d33dbb0e3c80414814b4ca15bf96f70a`. The review covers one leaf or non-overlapping patch under prescribed absorbed PAR, active area, remaining photosynthesis fraction and light duration. It tests gross CO₂ assimilation and carbohydrate-equivalent production. It makes no claim to infer absorbed PAR or physiological inhibition from incident light.

## Independent numerical controls

- **Response and units.** The physical rate solves the smaller-root quadratic on the interval from zero to the lesser of light-limited and saturating rates. I used 180-digit Decimal arithmetic and 400 bisections as a separate oracle. The calculation applies the remaining fraction once, integrates seconds and area once, then uses 0.044010 mg CO₂ per µmol and 0.682 mg CH₂O per mg CO₂. Convexity 1 gives the exact limiting minimum, providing controls independent of the quadratic solver.
- **Range.** With convexity, quantum efficiency and remaining fraction all 1, equal PAR and saturation of 10³⁰⁰, area 10³⁰⁰ and light duration 10⁻³⁰⁶ h, the interval assimilation is approximately 3.6 × 10²⁹⁷ µmol CO₂. Computing rate times area first would overflow. Equal PAR and saturation of 10⁻¹⁶⁶, area 10⁻¹⁵⁹ and 24 hours instead give about 8.64 × 10⁻³²¹ µmol CO₂. This and both converted masses remain representable subnormals despite underflow of the unscaled rate–area product.
- **Rounding at published output boundaries.** With PAR equal to the smallest positive binary64 number, efficiency 0.75, convexity/saturation/remaining fraction/duration all 1 and area 2¹⁰⁰⁰ m², the reported rate rounds to the smallest subnormal. Interval assimilation from the underlying factors is `0.75 × 3600 × 2⁻⁷⁴ = 1.4293680984916318 × 10⁻¹⁹` µmol CO₂, a normal double. Feeding the rounded rate back into the integral would overstate the result by one third. This precommit finding was sent to the implementation and independent test owners. The deliberately extreme input is a representation test.
- **Flux ownership.** The leaf owns gross production. In the handoff control the test caller subtracts requested maintenance once and forwards the net amount and opening reserve separately to the existing internode kernel. A dark patch yields zero gross source and an empty active area yields zero interval amount even in bright light. The caller still owns plant state, and the internode kernel owns its reserve debit.

## Code and corrected boundary behavior

The explicit research CLI reads seven named numerical inputs and returns five outputs with experiment identification, provenance and limitations. All fields are validated before the first physical zero shortcut. The public C++ function returns by value. Errors from caller input or arithmetic give exit 2, file I/O gives 3 and incorrect command use gives 1. The source change adds the research implementation, header, CLI, example and documentation. No existing profile, standard simulation command, C ABI surface or serialization schema requires a change.

Candidate `7597cd7e156ecf232905d6e3cc9a2751a17a240e` retained scaled products and the low part of floating-point multiplication. The independent verifier then found representable leaf rates that the candidate rejected when the hyperbola denominator rounded to 2. Correction `46e4592adcff4aef5011b128b7de862d8035a0f4` supersedes this candidate. The code compensates the ratio, evaluates a rationalized denominator and carries its low part through division. It preserves the direction of a strictly positive curvature correction at a representability tie.

I ran two independent checks on the corrected MSVC binary.

- Across 59 cases, the maximum relative difference against the 180-digit bisection oracle for normal outputs was `2.20e-16` rounded up. Subnormal outputs in this check matched the oracle's binary64 values. The cases include a nonzero light-limited product just above a subnormal midpoint, both ways to amplify a subnormal rate through area and true zero or required range-error cases.
- For the potential and adjusted lower range boundaries, I used exact rational arithmetic on the binary64 inputs. With the smallest positive binary64 number `m`, the threshold for a remaining fraction `q>0` is `z=m/(2q)`. If `z` is below the smaller light or saturation rate, the sign of `x*s−(x+s)*z+theta*z*z` determines which side of that threshold the smaller root occupies. All 112 cases agreed on success or rejection, including 64 representable results and 48 required rejections. For `x=s=m` the harmonic endpoint gives exactly half a subnormal and rejects. Positive convexity as small as `m` moves the result above that threshold. The controls also resolve opposite sides of the endpoint using neighboring binary64 efficiencies near one third.

The independent verifier found one precision limit for a positive subnormal. With `x=3m`, `s=15m` and `theta=m`, the exact potential lies just above `2.5m`. The command reports `2m` and a correctly rounded binary64 result would be `3m`. This is one subnormal spacing. The frozen contract specifies an accuracy threshold for normal fixture outputs and checks representability and zero handling. The implementation meets those checks. Applications that require correctly rounded positive subnormals throughout the domain would need a stronger numerical guarantee.

## Acceptance and compatibility

**Accept the standalone native leaf-source experiment at `46e4592adcff4aef5011b128b7de862d8035a0f4`.** The independent verification tree at `f0739721c9944bf0e1026df1828357894dc1626f` has identical core, CLI, project data, root build configuration and example content. The [verifier handoff](W4_LEAF_TESTS.md) at `11645ff93042c1c5109b832594ba2f78ad5678f8` adds the evidence record only. I checked the following logs and verified the installed MSVC executable SHA-256, `162552fcf25b2c898c05a126a83beae928b2e22f04989b0d05fb3d2aeb373275`.

| Independent verification | Result |
|---|---|
| MSVC and clang-cl Release with warnings as errors | 135 of 135 CTest cases passed in each build |
| Targeted MSVC AddressSanitizer Debug | 15 of 15 leaf and internode cases passed, no sanitizer finding |
| Focused native assertions | All 1,036 passed in each of the three configurations |
| Selected Python tests using the installed Release binary | 112 passed, zero skipped. Coverage includes leaf and internode CLIs, generated ABI checks, all 27 retained crop/variant combinations and 1,572 frozen legacy daily hashes |
| Independent source fixture checker | Five outputs in 19 cases, 2,001 monotonic samples, scaling, conversion, floor controls and range checks passed |

These results support prescribed-light gross source calculations and the single-maintenance-debit test composition. A whole-plant application still needs an absorbed-light and area basis for each contributing surface, daily plant stock and flux ownership, and cultivar-specific evidence. Existing S and RX958 outputs retain their previous scientific interpretation.
