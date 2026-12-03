# W4-81 · Derived fruit material contract

`derived-fruit/1` is an authored single-fruit compartment under prescribed exchange. The four inventory states and the transactions below close its material balance. The boundary contract supplies the realized reaction laws and scenario inputs. The numerical contract supplies event handling, verification fixtures and tolerances. The three contracts together define the candidate for independent admission. [Machine-readable material contract](../../research/wave4/derived_fruit/contracts/material_contract.json) · [Boundary contract](W4_DERIVED_FRUIT_BOUNDARY_CONTRACT.md) · [Numerical contract](W4_DERIVED_FRUIT_NUMERICAL_CONTRACT.md)

## Inventories and mass basis [D]

All amounts refer to one modeled fruit. Time is elapsed minutes from its opening at zero. Use the fixed authored atomic mass basis C = 12.011, H = 1.008 and O = 15.999 in g/mol of atoms. The formula masses follow from those three numbers. Let `m_i = 10^-6 M_i` in g/µmol, where `M_i` is the formula mass in g/mol. Use this same conversion for inventories, transfers and endpoint audits.

| Symbol | State field | Unit | Constituent | Formula | `M_i` (g/mol) |
| --- | --- | --- | --- | --- | --- |
| S | `sucrose_umol` | µmol | Sucrose | C₁₂H₂₂O₁₁ | 342.297 |
| H | `hexose_umol` | µmol | Aggregate free glucose and fructose | C₆H₁₂O₆ | 180.156 |
| R | `repeat_umol` | µmol | Anhydroglucosyl repeat units | C₆H₁₀O₅ | 162.141 |
| W | `water_g` | g | Free H₂O retained by the modeled fruit | H₂O | 18.015 |

O₂ and CO₂ have formula masses 31.998 and 44.009 g/mol, respectively. They cross the boundary as gases without a retained gas inventory in the fruit. The public free-water state uses grams. For molar or elemental bookkeeping its amount is `W/m_W` in µmol.

Hydrolysis yields one glucose and one fructose per sucrose. Both enter H, with each molecule contributing one unit to H. The reduced law treats either isomer as an equally accessible donor to both hexose sinks. For construction it assumes effective isomer conversion to the glucosyl basis as part of the net reaction, with zero separate mass transfer. This is a declared lumped routing assumption. It gives no isomer ratio, isomer-specific rate, or estimate of real fructose incorporation. The repeat inventory counts anhydroglucosyl residues on a repeat-only mass basis. A finite linear glucan described as a chain of these residues would carry an additional H₂O equivalent per chain for the ends. Chain counts, end groups, initiation, branching, activation, degradation and polymer water sorption are outside the representation. Respiratory water and condensation water enter W in full, and hydrolysis water is drawn from W at the stated molar ratio.

For retained carbon in µmol of C atoms and modeled masses in g per fruit, compute

```text
C  = 12 S + 6 H + 6 R
D  = m_S S + m_H H + m_R R
FW = D + W
```

D is the mass of the declared carbohydrate constituents. FW adds their modeled free water. The output fields are `carbon_umol`, `dry_mass_g` and `fresh_mass_g`. Whole-fruit laboratory assays, protein, fat, ash, organic acids and complete wall composition lie outside this representation. The three carbohydrate constituents account for all modeled dry mass.

## Transactions [D]

All reaction extents are nonnegative in µmol of the reaction as written. A realized extent rate has units µmol per fruit per minute. Define `q_h`, `q_r`, `q_m` and `q_g` as realized rates for hydrolysis, repeat construction, maintenance oxidation and growth oxidation.

| Reaction | Net transaction per µmol extent | Donors |
| --- | --- | --- |
| Hydrolysis | S + H₂O → 2 H | S and W |
| Repeat construction | H → R + H₂O | H |
| Maintenance oxidation | H + 6 O₂ → 6 CO₂ + 6 H₂O | H and external O₂ |
| Growth oxidation | H + 6 O₂ → 6 CO₂ + 6 H₂O | H and external O₂ |

Growth and maintenance account for separate realized uses of the same H stock. The growth oxidation extent is additional to the construction extent. Debit the sum of those two H consumptions once each along with maintenance. Unmet demand is a diagnostic without a material transaction. The oxidation environment supplies the oxygen required for the realized extents and removes their CO₂. This gas boundary idealizes aerobic exchange with no modeled oxygen limitation, CO₂ retention, or anaerobic pathway. A sealed oxidation verification fixture must include explicitly accounted O₂ and CO₂ inventories within its larger test boundary. Its opening oxygen must suffice over the test interval.

Use the following accepted boundary rates:

| Symbol | Unit | Meaning |
| --- | --- | --- |
| J | µmol sucrose/min | Prescribed accepted sucrose entering, J ≥ 0 |
| P | g water/min | Prescribed phloem solvent entering, P ≥ 0 |
| X | g water/min | Prescribed signed xylem solvent exchange, positive into the fruit |
| E | g water/min | Prescribed evaporation leaving, E ≥ 0 |
| `j_O2` | µmol O₂/min | O₂ entering, `6(q_m + q_g)` |
| `j_CO2` | µmol CO₂/min | CO₂ leaving, `6(q_m + q_g)` |

P measures solvent mass. The phloem contributions to mass are exactly `P + m_S J`. J is the sole external carbon input. There is no separate sap-mass transfer. Temperature is prescribed and affects only the rate laws defined in the companion contract. Solvent rates can produce signed net drying. State feasibility uses the declared donor and event rules. Clipping a stock or adding a balancing exchange would change these transactions.

The inventory derivatives in elapsed minutes are

```text
S' = J - q_h
H' = 2 q_h - q_r - q_m - q_g
R' = q_r
W' = P + X - E + m_W (-q_h + q_r + 6 q_m + 6 q_g)
```

In the admitted domain the stocks, extents and admitted boundary transfers must be finite. The opening state consists of four independently provided nonnegative inventories. Opening C, D and FW are projections of those inventories. Reaction dynamics run while W is positive. First contact with W = 0, including an exactly dry opening, is a terminal event under the boundary and numerical contracts. This volume-free material layer uses the supplied inventories directly.

## Endpoint audits [D]

For any audit interval `[a,b]`, write `Δz = z(b) − z(a)`. Let `B_J,B_P,B_X,B_E,B_O2,B_CO2` denote the signed or directed integrals of their respective boundary rates in the table. Let `ξ_h,ξ_r,ξ_m,ξ_g` denote the integrated reaction extents. Obtain the actual stock changes from the two accepted endpoint states. Obtain transfers and extents from independent quadrature or a separate analytic calculation and compare with reported cumulatives. Form these expected changes without integrating a balance residual:

```text
ΔS_expected  = B_J - ξ_h
ΔH_expected  = 2 ξ_h - ξ_r - ξ_m - ξ_g
ΔR_expected  = ξ_r
ΔC_expected  = 12 B_J - B_CO2
ΔW_expected  = B_P + B_X - B_E + m_W (-ξ_h + ξ_r + 6 ξ_m + 6 ξ_g)
ΔD_expected  = m_S B_J + m_W (ξ_h - ξ_r) - m_H (ξ_m + ξ_g)
ΔFW_expected = m_S B_J + B_P + B_X - B_E + m_O2 B_O2 - m_CO2 B_CO2
B_O2_expected  = 6 (ξ_m + ξ_g)
B_CO2_expected = 6 (ξ_m + ξ_g)
```

Inspect each difference of actual minus expected over each forcing/event interval and from opening to selected checkpoints. The FW audit uses external transfers only. The internal water terms can change D and W with no FW change in a sealed non-oxidizing fixture. In a sealed oxidation fixture with net uptake `B_O2` and venting `B_CO2` across the fruit surface, the auxiliary stocks change by `−B_O2` and `+B_CO2`. Then `FW + m_O2 O₂_stock + m_CO2 CO₂_stock` and `C + CO₂_stock` are invariant when every other boundary transfer is zero.

One-µmol transaction checks (masses in µg):

| Isolated turnover | ΔS, ΔH, ΔR (µmol) | ΔW | ΔD | ΔFW | ΔC (µmol C) |
| --- | --- | ---: | ---: | ---: | ---: |
| Hydrolysis | −1, +2, 0 | −18.015 | +18.015 | 0 | 0 |
| Repeat construction | 0, −1, +1 | +18.015 | −18.015 | 0 | 0 |
| Either oxidation | 0, −1, 0 | +108.090 | −180.156 | −72.066 | −6 |

Each oxidation in the table imports 191.988 µg O₂ and exports 264.054 µg CO₂. In a sealed hydrolysis followed by two repeat constructions, the net change per µmol sucrose turned over is `ΔS = −1, ΔH = 0, ΔR = +2, ΔW = +18.015 µg`, with C and FW conserved. When construction consumes its hexose donor and incurs `γ` µmol of growth oxidation per µmol repeat, its coupled change per µmol repeat is `ΔR = +1, ΔD = −(18.015 + 180.156 γ) µg`, `ΔW = (18.015 + 108.090 γ) µg` and `ΔFW = −72.066 γ µg`. Repeat accumulation and modeled dry-mass change are separate outputs. Material admission checks each reaction against all three atom counts, its eligible donors and these analytic endpoint expectations. Executable verification must also test time-dependent trajectories and event cases under the separate numerical gate.

## Provenance and claim boundary

The fixed mass basis, species definitions, formulas, reduced routing and boundary are authored design choices [D]. Rate coefficients and synthetic opening and forcing values carry their own [D] provenance in the companion contracts or fixtures. There are no mapped physiological parameters in this material contract. The retained A2-012 work establishes why a separate amount-based scope is needed. Its source map locates the FBP V27 term without a rate or destination at supplement p. 6, and the independent review identifies a mismatch between the glycolysis residual and the separate fat/protein derivative on supplement p. 33. Those locators are background evidence. This version excludes V27, downstream biochemistry, endogenous hydraulics and turgor, cell expansion, cultivar inference and whole-plant coupling. Numerical closure covers the named reduced inventories and boundaries. A2-012 reconstruction and empirical validation require separate evidence and admission. [Source map](W4_FULL_FRUIT_SOURCE_MAP.md) · [Held material contract](W4_FULL_FRUIT_MATERIAL_CONTRACT.md) · [Independent high review](W4_FULL_FRUIT_HIGH_REVIEW.md) · [Earlier reference design](W4_FULL_FRUIT_REFERENCE_DESIGN.md)
