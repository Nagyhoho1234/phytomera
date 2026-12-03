# Wave 4 reproduction of A2-008 internode potential growth

Eq. 12 reproduces the published parameterized curve for one dwarf tomato internode. The checks establish arithmetic consistency [D]. Reproducing the parameter fit or independently testing the curve against observed internodes requires a mass series with organ thermal ages.

## Source and input

A2-008 is Butturini et al., *in silico Plants* 8, diaf024, issue year 2026, advance publication 22 December 2025, DOI `10.1093/insilicoplants/diaf024` (physical PDF p. 1). The local `literature/addendum-2/accepted/A2-008.pdf` is byte-identical to the named copy in `literature/addendum-2/pdf/`. SHA-256 `399addf05fd1d4e397ef2dae79ee855d8036af880df0250a5afa0a7f34cb4656`. Page numbers below are one-based physical PDF pages. The supplied companion `diaf024_supplementary_data.pdf` is 18 pages, SHA-256 `e8d4132ba7724d4749cd3117f6d224f6eb32c3b0b78591c3281ed56f53e88d44`. Its cross-references and Table S2 entries agree with the main paper. Supplement page citations specify the file and give the printed folio when it differs.

| Quantity | Value [M] | Source |
|---|---:|---|
| Maximum potential structural dry mass, `Wmax` | 203 mg structural DM | A2-008 p. 5, Table 1 and supplement p. 3, Table S2 |
| Thermal age at maximum slope, `tm` | 228 °C d | A2-008 p. 5, Table 1 and supplement p. 3, Table S2 |
| Thermal age at end of potential growth, `te` | 513 °C d | A2-008 p. 5, Table 1 and supplement p. 3, Table S2 |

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

## Allometry evidence after supplement review

Equation 4 on A2-008 p. 5 gives `D = λ wstr^γ`, with length or diameter in m and structural dry mass in mg. In that dimensional form, `γ` is dimensionless and `λ` carries m (mg structural DM)⁻ᵞ. Supplement Table S2 (physical p. 3, printed p. 44) supplies the following numeric values [M]. All six unit cells show a dash. The supplement gives no input/output normalization for the numeric `λ` values.

| Supplement label | λ [M] | γ [M] |
|---|---:|---:|
| Internode length, no rank qualifier | 5.07 | 0.24 |
| Internode length, rank greater than 5 | 12.85 | 0.21 |
| Internode width, no rank qualifier | 4.85 | 0.11 |

The main paper (p. 11) describes length and diameter fits for main-stem internodes below rank 5. It describes using data above rank 5 for diameter above rank 5 and for side-branch internodes. Table S2 explicitly identifies the upper-rank length pair. The exact rule at rank 5, the assignment of the one printed width pair to the stated diameter groups, and the length and diameter routing for side branches remain unverified [?]. A2-008 p. 11 also describes pooled-rank petiole fits, assumed reuse of the petiole dry-mass-to-diameter conversion for rachis segments and petiolules, and fruit dry-mass-to-diameter calibration using positions 1, 3 and 5 from rank 6 or 7 trusses. The reviewed Table S2 gives no fitted Eq. 4 pairs for those additional organs.

| Supplement item | What it provides | Evidence still needed [?] |
|---|---|---|
| Table S3, physical p. 8 (printed p. 49) | A sample seedling MTG with initial masses and thermal ages. The rank 1 and 2 internode entries use a maximum of 177, whereas Table S2's general internode example uses 203. | A same-organ realized mass and dimension pair with units. Initial state entries do not give dimensions or a rank 6 potential-mass time series. |
| Table S5, physical p. 10 (printed p. 51) | A schedule of measurement types by week after transplanting, including images and segment dry mass. | Actual linked organ observations by axis, rank, time, mass and dimension. |
| Figure S9, physical p. 16 (printed p. 57) | Observed means and standard deviations for rank 3 and rank 5 internode length in mm by days after transplanting at 35 and 65 plants m⁻². | Mass measurements for the same organs and a documented relationship between the plotted mm and fitted coefficient units. |
| Figure S10, physical p. 16 (printed p. 57) | Measured versus simulated ripe fruit dry mass in mg by density. | Matched fruit diameter and structural-DM inputs for Eq. 4. |

The independent reviewer traced one candidate convention by static inspection of the local archive snapshot `2d727a3364f87392b3f8b74d8ff7127cc5090c3a`. In that snapshot the dimension equation uses structural plus minimum-pool mass in mg and divides the dimensional result by 1,000 for metres. It assigns rank 5 on the main axis to the first length pair, rank above 5 on the main axis and first-order branches to the second pair, and shares the width pair. The static architectural path also derives dry biomass by inverting the length fit, so such reconstructed pairs cannot serve as independent measurements. This identifies a convention for that snapshot. Its agreement with the publication's fitted mass basis and exact release remains unverified. Archive members `model/input/dynamic_input/base_plant_dynamic_50.csv` lines 20–25, `model/param/auxiliary_tools_and_charts.rgg` lines 74–79, and `model/organs.rgg` lines 449–458 and 483–494. [Independent validation handoff](../handoffs/W4_VALIDATION.md)

Numerical allometry remains held pending a declared mass/dimension basis for the tabulated coefficients, exact fit routing and at least one independently reported same-organ realized structural mass and dimension pair within the supported calibration range. The rank 6 mass-by-thermal-age series used to fit Eq. 12 remains unavailable in the supplied paper and supplement. The verified Eq. 12 results continue to establish the arithmetic of the published 203 mg example [D].

The reduced S model continues as the baseline. Thermal stepping, allocation and reserve ownership, and cultivar transfer depend on the separate evidence gates. [SP-07 scientific gates](../SINGLE_PLANT_SCIENTIFIC_AUDIT.md)
