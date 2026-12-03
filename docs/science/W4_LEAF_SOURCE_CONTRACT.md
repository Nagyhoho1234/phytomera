# Twiggy Red leaf gross source, v1 candidate

The published leaf equation and carbohydrate conversion support a standalone native research primitive for prescribed absorbed PAR. The experiment evaluates one leaf or a declared leaf surface patch for one day. It receives the fraction of potential photosynthesis remaining after reserve feedback. Its output is a gross carbohydrate equivalent in mg CH₂O for the interval.

## Physical PDF evidence

[M] identifies a published model value or equation in its source setting. [D] identifies a chosen numerical, accounting or test convention. [?] identifies an unavailable or unresolved input. Page numbers count physical PDF pages from one.

| Source | Evidence |
|---|---|
| A2-008, `diaf024` p. 5 Table 1, p. 6 Table 2 and Eq. 5 | `alpha = 0.06`, `theta = 0.7` and `P_sat = 27` µmol CO₂ m⁻² s⁻¹ [M]. Table 1 uses dashes for the units of `alpha` and `theta`. The µmol CO₂ per µmol photons basis for `alpha` follows from the rate and light definitions in Eq. 5 [D]. Eq. 5 uses absorbed PAR at the organ and gives a non-rectangular hyperbola. Table 2 names individual leaf area in m². Physical p. 10 describes a rank-3 mature-leaf gas-exchange fit on three plants, with light steps from 2000 to 0 µmol photons m⁻² s⁻¹. The paper gives the fitted parameters and methods. Paired input/output observations and a validated incident-to-absorbed mapping for those measurements are still needed to check the fit independently [?]. |
| A2-008, `diaf024` supplement Table S2 pp. 7–8 (printed 48–49) | S2 confirms the three leaf response parameters, CO₂ molar mass of 44,010 mg mol⁻¹ and conversion of 0.682 mg CH₂O per mg CO₂ [M]. It also gives 20% of plant dry mass as the nominal buffer scale and feedback thresholds 0.7 and 1.3 of that scale [M]. |
| A2-008, `diaf024` p. 7 Eqs. 6–11 and `diag030` supplement p. 3 Table S1, pp. 4–5 Eqs. 8–13 | The follow-up explicitly gives leaf organ factor 1, organ absorbed PAR, a dimensionless feedback multiplier, the persistent buffer in mg CH₂O and the plant-level maintenance floor [M]. The follow-up clarifies that the gross conversion uses 3600 s h⁻¹ and the numerical factor 10⁻³ with molar mass in g mol⁻¹. The earlier Eq. 9 displayed hours and mg mol⁻¹ without explicit numerical conversions. |
| `diag030` pp. 4–5, supplement p. 11 Table S4 | The later simulation uses an optical scene and nominal 230 µmol photons m⁻² s⁻¹ at rockwool cube height, 16 h light, 12/9/79% blue/green/red PAR plus 2% far-red, 22/19 °C day/night and 800 ppm CO₂ during light [M]. Table S4 is 80-DAT cumulative simulated assimilation per ground area across all leaves, with reference values 39.3/43.0/45.4/46.8 mol CO₂ m⁻² at 35/50/65/80 plants m⁻². These conditions and outcomes constrain a later whole-run comparison. Daily leaf absorbed-PAR, active area, gross source, net input and opening reserve by plant remain unavailable [?]. |
| Riyanto (2024), WUR report pp. 7–8 and 15–17 | The first experiment supplied incident-light steps 450–0 µmol photons m⁻² s⁻¹ at 800 µmol mol⁻¹ CO₂. Eq. 1 uses incident PAR and subtracts fitted `R_d`. Table 4's Twiggy cultivar row gives `alpha = 0.07 ± 0.01`, `theta = 0.86 ± 0.06`, `R_d = 1.54 ± 0.54` and `A_max = 15.00 ± 6.52`, with CO₂ rates per m² per s. P. 16 proposes 0.069 and 0.839 for that report's model and states that its crop respiration is modeled separately. The methods page counts ranks 3/5/7 from the bottom while the results label ranks 4/6/8. This related gas-exchange evidence has its own protocol and coefficients. Direct absorbed-PAR comparison requires matched leaf observations, absorption and area conventions, net/gross correction, and rank reconciliation [?]. |

[A2-008 article and supplement](https://doi.org/10.1093/insilicoplants/diaf024) · [Follow-up article and supplement](https://doi.org/10.1093/insilicoplants/diag030) · [Riyanto report](https://edepot.wur.nl/683247)

## Calculation and proposed C++ interface [D]

In the opt-in native research target, use the identifier `a2_008_leaf_source_v1` and the namespace `cropsim::research::a2_008_leaf_source_v1`. All fields are binary64 values in the named units. Pass all numerical response parameters explicitly. A named fixture supplies the published values.

```cpp
struct LeafInput {
    double absorbed_par_umol_photons_m2_s;
    double active_area_m2;
    double photoperiod_hours;
    double remaining_photosynthesis_fraction;
    double quantum_efficiency_umol_co2_per_umol_photons;
    double convexity;
    double saturation_umol_co2_m2_s;
};

struct LeafResult {
    double potential_umol_co2_m2_s;
    double adjusted_umol_co2_m2_s;
    double assimilated_co2_umol;
    double assimilated_co2_mg;
    double gross_ch2o_mg;
};

LeafResult evaluate_day(const LeafInput& input);
```

Let `I` be the supplied absorbed photon flux density, `S` the matching active area, `h` the hours of light during the day, and `q` the remaining fraction. `I` and `S` share a declared area convention. For the controlled cases, `S` counts each represented leaf blade patch once. Treat light and area as constant on that area during the lit interval. An external caller with heterogeneous light can sum separate non-overlapping patch or time interval results. Applying the nonlinear response to incident, above-canopy or cube-height PPFD, or to an averaged absorbed flux before the calculation, changes the interpretation. An area from geometry and the denominator of its local absorbed photon flux must describe the same surface.

Let `x = alpha × I` and `s = P_sat`. The unadjusted leaf rate `P_T` is the smaller root of `theta × P_T² − (x+s) × P_T + x×s = 0` [M for the printed response, D for this equivalent polynomial]. For a stable evaluation, `lo = min(x,s)`, `hi = max(x,s)`, `r = lo/hi`, with

```text
P_T = lo / ((1 + r + hypot(1 − r, 2 × sqrt((1 − theta) × r))) / 2)
P   = q × P_T
U   = P × S × h × 3600                  µmol CO₂ per interval
C   = U × 0.044010                      mg CO₂ per interval
G   = C × 0.682                         mg CH₂O per interval
```

The scaled discriminant comes from `(x−s)² + 4(1−theta)xs`. This form avoids low-light subtraction and squaring or multiplying unscaled rate terms. When `x=0`, return exactly zero potential. The designed endpoints `theta=0` and `theta=1` give `lo/(1+r)` and `lo`, respectively. Keep the rounded potential within `[0,lo]`. For `0 < theta < 1` and positive coefficients, the exact response is increasing in `I`, with initial slope `alpha` and high-light limit `s`. The remaining fraction multiplies the response. Apply it after the hyperbola. Zero area or zero photoperiod gives zero interval amounts while rates still describe the supplied light. Complete inhibition gives zero adjusted rate and zero amounts. `0.044010` mg CO₂ per µmol follows either from `44,010 mg mol⁻¹ × 10⁻⁶ mol µmol⁻¹` or from `44.010 g mol⁻¹ × 10⁻³` with the same resulting units. `G` is a carbohydrate equivalent and uses no structural-DM or elemental-carbon factor.

Require finite inputs, `I,S ≥ 0`, `0 ≤ h ≤ 24`, `q,alpha,theta ∈ [0,1]`, and `s > 0`. Validate before zero handling. Throw `std::invalid_argument` for invalid input. Throw `std::overflow_error` for overflow or positive reported values rounded to zero. This includes a computed zero from `alpha × I` when both inputs are positive, since the potential rate is bounded by that product. Representable subnormals are allowed. Use scaled multiplication for interval amounts so that intermediate products do not overflow or underflow when the reported result fits. Each interval amount is computed from its formula using shared factors, with its unit conversion included before the final floating-point range check. When a physical zero factor makes an amount zero, return zero directly. Return the result by value and preserve deterministic order when a caller sums leaf amounts.

## Ownership and interval accounting

The primitive operates on externally supplied `q`. Where the plant adapter implements Eq. 9 from the follow-up, it should read opening reserve `B0` and an explicitly defined positive reference capacity `C_buf` once before the day’s source calculation [D]. With the published thresholds [M], use `q=1` for `B0 ≤ 0.7 C_buf`, `q=0` for `B0 ≥ 1.3 C_buf`, and `q=(1.3 C_buf−B0)/(0.6 C_buf)` in between. The source formula uses a capacity scale. Any product-specific zero-capacity policy, hard reserve cap or overflow flux needs its own evidence or explicit contract. The original paper describes 20% of total plant dry mass. The adapter still needs a defined opening mass basis, reserve reporting convention and corresponding independent trace before deriving `C_buf` from its own state [?]. The same `q` applies to all patches under that day's opening plant state.

At plant scope, sum the represented organs’ gross amounts `G_i` for the one day and compute or prescribe requested plant maintenance `M_req` as mg CH₂O over that same calendar day. Integrate a published daily maintenance rate over one elapsed day. Photosynthetic light hours belong to the assimilation conversion. For the published floor, `N=max(0,ΣG_i−M_req)` [M] and `M_paid=min(ΣG_i,M_req)`, `M_unpaid=M_req−M_paid` are equivalent bookkeeping diagnostics [D]. `ΣG_i=M_paid+N`. In a future bounded comparison, pass `N` and `B0` separately to the existing internode kernel. That kernel owns the addition `B0+N` and withdrawal for growth. The published floor leaves maintenance shortfall unpaid in this arithmetic, so a dark day with positive `B0` can still supply its growth allocation. The leaf primitive owns gross production. The plant adapter owns the maintenance debit exactly once. That pairing also requires an explicit treatment of non-foliar assimilation, root and fruit competition, reserve reporting, and removal/export when the scope grows beyond the represented leaves and internodes. [Internode contract](W4_RESOLVED_CONTRACT.md)

## Acceptance before any integration

Use the [independent arithmetic fixture](../../research/wave4/leaf_source_reference.json), calculated from the printed smaller root with Decimal arithmetic. Its forcing, area, time and multiplier inputs are explicit diagnostic choices [D] and its named response and conversion parameters come from the paper [M]. Verify the five result fields independently. For zeros require exact zero. For positive fixture outputs require relative error at most `2e-13` for normal values, including the very small cancellation case. The controls include the right-hand initial slope, high-light limit, `theta=0/1`, completely dark leaf, zero area/photoperiod and zero remaining fraction. Check area and time proportionality, patch addition at equal light and nonlinear response at different light, unit closure, finite inputs, finite representable results and failure before return. The separate accounting examples cover maintenance fully paid, exact exhaustion, a maintenance shortfall and a dark day with opening reserve.

For a future adapter check [D], use `exact_conversion_control` with `G=1.08053352` mg CH₂O, `M_req=0.08053352` mg CH₂O and `B0=2` mg CH₂O. This gives `N=1` mg CH₂O and 3 mg CH₂O available to the first internode of the admitted internode contract's quadratic control (`Wmax=8` mg, `k=1`, `tm=0`, `te=2`, `S0=0` mg, `τ0=0`, `Tmean=6.7°C`). With that internode alone, demand is 6 mg CH₂O, realized growth is 3 mg structural DM and closing reserve is zero. This exercises the handoff with one maintenance debit and one addition of opening reserve.

This admission candidate covers C++ arithmetic and interface behavior. Whole-plant source coupling remains gated on a defined common absorbed-PAR/active-area basis, an optical scene or calibrated replacement tied to time-resolved leaf/organ inputs, independent absorbed-light and plant stock/flux checks, a single net/maintenance owner, and an independently supported cultivar/profile mapping. Exact reproduction of either published dwarf run additionally requires run-linked initialization, model revision and coefficients, scene geometry/optical inputs and reference traces. Neither project crop defaults nor the existing dry-matter comparator uses this source candidate.
