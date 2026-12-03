# Wave 4 reproduction of A2-008 internode potential growth

Eq. 12 reproduces the published parameterized curve for one dwarf tomato internode. The checks establish arithmetic consistency [D]. Reproducing the parameter fit or independently testing the curve against observed internodes requires a mass series with organ thermal ages.

## Source and input

A2-008 is Butturini et al., *in silico Plants* 8, diaf024, issue year 2026, advance publication 22 December 2025, DOI `10.1093/insilicoplants/diaf024` (physical PDF p. 1). The local `literature/addendum-2/accepted/A2-008.pdf` is byte-identical to the named copy in `literature/addendum-2/pdf/`. SHA-256 `399addf05fd1d4e397ef2dae79ee855d8036af880df0250a5afa0a7f34cb4656`. Page numbers below are one-based physical PDF pages.

| Quantity | Value [M] | Source |
|---|---:|---|
| Maximum potential structural dry mass, `Wmax` | 203 mg structural DM | A2-008 p. 5, Table 1 |
| Thermal age at maximum slope, `tm` | 228 °C d | A2-008 p. 5, Table 1 |
| Thermal age at end of potential growth, `te` | 513 °C d | A2-008 p. 5, Table 1 |

The source used Heartbreakers F1 Twiggy Red (p. 9). The parameters for main-stem internodes were fitted using dry mass data for the largest internode, rank 6 at 35 plants m⁻² (pp. 10–11). The values are published model parameters [M]. Equation 12's description uses g structural DM and Table 1 uses mg structural DM. The equation scales linearly with `Wmax`, so 0.203 g or 203 mg gives the same curve expressed in the respective unit.

## Derivation and checks

For organ thermal age `τ`, Eq. 12 (p. 8) gives the cumulative potential structural mass. The bounded check uses `0 ≤ τ ≤ te` and the printed parameter restriction `0 ≤ tm < te`.

```text
W(τ) = Wmax × [1 + (te − τ)/(te − tm)] × (τ/te)^[te/(te − tm)]
x = τ/te, a = te/(te − tm) = 9/5 for this example
W/Wmax = (1 + a − ax)x^a
dW/dτ = (Wmax/te) × a(a + 1)(1 − x)x^(a−1)
d²W/dτ² = (Wmax/te²) × a(a + 1)x^(a−2)[a − 1 − ax]  for 0 < x < 1
```

Substitution gives `W(0)=0` and `W(te)=Wmax`. The first derivative is positive on the interior for this example and tends to zero at both endpoints. Endpoint slopes are the one-sided derivatives from inside the interval [D]. The second derivative changes sign from positive to negative at `x=(a−1)/a`, hence the unique maximum slope is at `τ=tm`. Together these establish that the potential mass is finite, nonnegative and strictly increasing across the closed interval.

| Age (°C d) | Potential mass (mg structural DM) [D] | Slope (mg structural DM per °C d) [D] |
|---:|---:|---:|
| 0 | 0 | 0 |
| 100 | 26.199641174 | 0.434058239 |
| 228 | 94.318633708 | 0.579149505 |
| 240 | 101.263831277 | 0.578002334 |
| 350 | 160.339459228 | 0.466702355 |
| 513 | 203 | 0 |

An independent 60-digit Decimal evaluation used `W = 203(14−9x)(x⁹)^(1/5)/5` and the factored derivative above. The [fixture](../../research/wave4/potential_reference.json) records those reference values. The [checker](../../research/wave4/potential_reproduction.py) evaluates the printed form in binary floating point and compares it against nine mass/slope pairs and five interval differences. It verifies finite, nonnegative, strictly increasing mass on 4,105 points spaced 0.125 °C d apart and finds the unique sampled slope maximum at 228 °C d. Centered differences from mass values, with a probe of ±0.01 °C d, gave a maximum absolute error of approximately 3.956 × 10⁻¹⁰ mg per °C d against the reference interior slopes. These spacings are numerical probes [D].

| Explicit thermal-age interval (°C d) | Potential mass increment (mg structural DM) [D] |
|---|---:|
| 0 → 513 | 203 |
| 228 → 228 | 0 |
| 228 → 229 | 0.579146832573 |
| 228 → 240 | 6.945197569413 |
| 512 → 513 | 0.001941824782 |

A2-008 p. 8 describes mean daily temperature less a 5.7 °C base, while Eq. 13 writes `W(t+1)−W(t)`. The 228 → 229 and 228 → 240 examples are explicit endpoint differences. A daily convention, below-base temperature behavior, and treatment of actual steps crossing the end of growth remain unresolved [?]. For this isolated check, a negative, beyond-end or nonfinite age, or a reversed interval, is unavailable [D]. The checker evaluates age 0 and age 513 directly and rejects outside-domain endpoints even in an interval that begins inside the domain.

## Allometry evidence still needed

Equation 4 on A2-008 p. 5 gives `D = λ wstr^γ`, with length or diameter in m, realized structural dry mass in mg, dimensionless `γ`, and `λ` in m (mg structural DM)⁻ᵞ. A2-008 pp. 9–11 describe organ measurements and the fitted groups. The local main paper, extraction and dossier establish the method and grouping below. Numerical pairs, fitted `λ` and `γ` by group and dimension, and exact group assignments remain unverified [?]. The paper directs readers to Supplementary Table S2 for parameters and S5 for sampling and the ranks measured.

| Component | Evidence in the main paper | Missing for a numerical check [?] |
|---|---|---|
| Main-stem internodes below rank 5 | Length and diameter fits from that group (p. 11) | Matched mass/length and mass/diameter rows, with fitted coefficients for each dimension |
| Main-stem rank 5, main stem above rank 5, and side-branch internodes | The text describes a split below and above rank 5, and explicitly uses the above-rank-5 data for main-stem diameter above rank 5 and for side-branch internodes (p. 11) | Exact assignment of rank 5, explicit mapping for upper-stem length and each branch dimension, matched observations and associated coefficients |
| Petioles, rachis segments and petiolules | Petiole fits pool ranks. Rachis segments and petiolules share the petiole dry-mass-to-diameter conversion by assumption (p. 11) | Matched petiole data and per-dimension coefficients, plus the exact mapping for inherited fits |
| Fruit | Dry mass and diameter from positions 1, 3 and 5 on rank 6 or 7 trusses (p. 11) | Matched fruit records with truss rank and fruit position, fitted diameter coefficients and calibration range |

One same-organ mass and dimension pair with the corresponding fitted coefficients, axis, rank/position, units and calibration range would permit a numerical check of one allometry. Verifying or refitting coefficients needs the underlying paired data and identification of how measured dry mass was put on the structural-DM basis. The rank 6 potential growth fit supplies potential structural mass and does not establish a realized mass-to-dimension observation.

This research fixture supports the isolated Eq. 12 check. The reduced S model continues as the baseline. Numerical allometry, thermal stepping, allocation and reserve ownership, and cultivar transfer depend on the separate evidence gates. [SP-07 scientific gates](../SINGLE_PLANT_SCIENTIFIC_AUDIT.md)
