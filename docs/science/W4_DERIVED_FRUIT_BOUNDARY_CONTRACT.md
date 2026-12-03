# W4-81 derived fruit rate and boundary contract

This is the input, kinetics and event specification for derived-fruit/1. It applies to one modeled fruit under prescribed exchange. The [material contract](W4_DERIVED_FRUIT_MATERIAL_CONTRACT.md) defines species, molar masses, stoichiometry and budget identities. The [machine-readable contract](../../research/wave4/derived_fruit/contracts/boundary_contract.json) records the same input fields, units and operating limits. Admission and numerical verification require their own reviews.

## Evidence and authored choices

The retained A2-012 study identifies sucrose hydrolysis, polymer synthesis and respiratory costs, and exposes contradictions in accepted sucrose ownership, water drying, opening masses and respiratory substrate routing. The source basis is S2 Table S2 (physical supplement p. 6), S1 Protocol S1 (pp. 20–22) and the printed opening and rate code (pp. 23 and 29–33), supplementary to DOI 10.1093/jxb/erag331. The full-fruit reviews document the resulting holds. [Source map](W4_FULL_FRUIT_SOURCE_MAP.md) · [Forcing audit](W4_FULL_FRUIT_FORCING.md) · [Independent review](W4_FULL_FRUIT_HIGH_REVIEW.md) · [Full-fruit handoff](../handoffs/W4_FULL_FRUIT_COMPLETION.md)

V1 uses independently prescribed fluxes, aggregate amount stocks, an authored hydrolysis law, a maintenance-priority rule and an explicit water domain. All coefficients, input envelopes and opening examples below are authored for numerical verification. The Q10 value, reference temperature, allocation, time origin and opening stocks carry no cultivar calibration. The mode omits endogenous hydraulics, turgor, geometry, development and expansion, V27, downstream biochemical pathways and whole-plant coupling. The earlier cohort exposure and original full-fruit gate dispositions apply according to their respective handoffs. [Model-correction handoff](../handoffs/W4_MODEL_CORRECTION.md)

## Request and opening identity

The JSON request has exactly five keys: contract, opening, parameters, forcing and sample_minutes. Contract is the literal derived-fruit/1. Each nested record has exactly the fields in its table. Reject duplicate and unknown keys, missing fields, boolean or string numerics, nonfinite values, a numeric token that overflows binary64 or a nonzero numeric token that converts to zero. The UTF-8 request is at most 4194304 bytes and at most three nested JSON containers, counting the root record. Read numbers as binary64, normalizing signed zero to zero. The resulting binary64 values define the authoritative inputs as exact dyadic rationals. The material contract's authored decimal mass constants are exact rationals for sign, equality and event-order reasoning. Ordinary floating-point evaluation may approximate those constants when its error cannot alter a required certification. Validate the entire request, including future forcing and samples, before accepting any advance or publishing a result.

| Opening key | Quantity per fruit | Inclusive domain |
| --- | --- | --- |
| sucrose_umol | S, µmol sucrose | [0, 1000000] |
| hexose_umol | H, µmol effective hexose | [0, 1000000] |
| repeat_umol | R, µmol glucosyl repeat | [0, 1000000] |
| water_g | W, g free water | [0, 1000] |

These are explicit stocks at elapsed minute zero. Opening cumulative transfers and extents are zero. Derive C, D and FW from the opening inventories using the material contract, as at later times. The request supplies no duplicate opening FW, D, concentration, thermal age, reservoir or reserve. For example, an authored wet opening is S=10, H=4, R=2 µmol and W=0.5 g. The all-zero opening is valid and produces a water-depleted result at minute zero.

| Parameter key | Meaning and units at 20 °C | Inclusive domain |
| --- | --- | --- |
| hydrolysis_per_min | k₀, first-order hydrolysis constant, min⁻¹ | [0, 1] |
| maintenance_umol_per_min | m₀, maintenance oxidation request, µmol hexose/min | [0, 10000] |
| construction_umol_per_min | r₀, construction request, µmol repeat/min | [0, 10000] |
| growth_oxidation_per_repeat | γ, µmol oxidized hexose per µmol constructed repeat, independent of temperature | [0, 10] |

Parameters are required per request. Zero explicitly disables its route or cost. An authored nonzero test vector is k₀=0.1, m₀=0.5, r₀=0.2 and γ=0.25 in those units.

## Prescribed exchange

Forcing is an array of 1–1024 constant segments. The first starts at elapsed minute zero and each following segment starts at the preceding end_min. Each end_min is greater than its start by at least 0.000001 min on the binary64 request times. The last end_min is the requested horizon, at most 10000 min. Forcing is right-continuous on the half-open segments [start, end). At the final end only the incoming limit exists. Every segment is required to carry all five forcing channels.

| Segment field | Quantity per fruit | Inclusive domain |
| --- | --- | --- |
| end_min | Elapsed segment end in min | (0, 10000] |
| accepted_sucrose_umol_per_min | J, accepted sucrose influx in µmol/min | [0, 10000] |
| phloem_solvent_g_per_min | P, inward phloem solvent in g/min | [0, 16] |
| xylem_solvent_g_per_min | X, signed xylem solvent exchange in g/min, inward positive | [-16, 16] |
| evaporation_g_per_min | E, outward evaporative solvent in g/min | [0, 16] |
| temperature_c | T, prescribed temperature in °C | [0, 40] |

J is the externally accepted sucrose transaction. It enters S exactly once and derives external carbon and sucrose mass using the material conversion. P carries grams of solvent only. Prescribing J and P independently defines neither a sap concentration nor a total sap flow. J>0 with P=0 is an admissible separately prescribed solute transfer. If reporting total admitted phloem mass, add P and J multiplied by sucrose grams per µmol. X can remove water without a dry-matter transfer. E removes free water. The external oxygen supply and carbon-dioxide vent are available whenever oxidation is realized. Each mole of maintenance or growth oxidation imports six moles O₂ and exports six moles CO₂. There is no gas stock in the module. An externally closed fixture that allows oxidation must explicitly count both the oxygen source and the carbon-dioxide sink inside its larger accounting boundary.

Sample_minutes contains 0–16384 strictly increasing binary64 elapsed times within [0, horizon]. The endpoints and forcing knots are output independently of this list. Output samples cannot change any event, accepted stock or transaction.

## Rate laws and shared donor

On positive-water evolution, put f(T)=2^((T−20)/10), k=f(T)k₀, d_m=f(T)m₀ and d_r=f(T)r₀. Temperature scales rates only. Time remains elapsed minutes. The hydrolysis extent rate is q_h=kS. Define u=2q_h, the hydrolysis supply of effective hexose, and b=d_m+(1+γ)d_r, the full hexose withdrawal request.

At H>0, the available withdrawal rate a=b. At H=0, a=min(b,u). Allocate realized rates from this one donor:

- Maintenance oxidation q_m=min(d_m,a).
- Repeat construction q_r=min(d_r,(a−q_m)/(1+γ)).
- Growth oxidation q_g=γq_r.

When H>0 or u≥b, compute q_m=d_m and q_r=d_r directly. This preserves a small construction request even when its addition to a much larger maintenance rate would be lost in binary64. In other branches, determine the active constraint with a stable or certified comparison if rounding can change the allocation or donor status. The construction pair consumes (1+γ) hexose units per constructed repeat, counting both retained and oxidized hexose. Both glucose and fructose equivalents from hydrolysis enter H and can fund either allocation under the material contract's effective substrate convention. This convention represents a hypothetical net conversion without resolving the intermediate route. It carries no claim of direct fructose polymerization. No incoming sucrose enters H before hydrolysis. R accumulates realized construction and is unavailable as a starvation donor. Construction releases water and both oxidation routes produce water in their declared stoichiometric amounts.

The diagnostic shortfalls are d_m−q_m in µmol hexose/min, d_r−q_r in µmol repeat/min, and γ(d_r−q_r) in µmol hexose/min for growth oxidation. They integrate from zero and do not accrue a retryable substrate debt. Realized oxidation is nonnegative, including under starvation. Every realized allocation contributes to the same material state and accepted-transaction ledger.

With w the grams per µmol of H₂O from the material contract, the four amount equations are

    S' = J − q_h
    H' = 2q_h − q_m − q_r − q_g
    R' = q_r
    W' = P + X − E + w(−q_h + q_r + 6q_m + 6q_g).

The opening state and parameter bounds are input limits. They do not cap evolved stocks. Jointly the declared inputs give f≤4, S≤101000000 µmol, q_h≤404000000 µmol/min and b≤480000 µmol/min. Each cumulative gas exchange is at most 28800000000 µmol. Each gross prescribed solvent transfer has magnitude at most 160000 g. These are conservative arithmetic bounds for wet advancement. In the exact model the positive-time endpoint of each accepted interval has nonnegative stocks. The derivative law does not evaluate kinetics on negative stocks. Use stable summation or a certified higher-precision evaluation for mixed-sign water terms whenever cancellation could change a contact decision. Runtime underflow is harmless only when it cannot alter a required sign, event order or accepted tolerance.

## Hexose exhaustion and segment structure

For local elapsed time s measured from a forcing knot, q_h(s)=J+(kS₀−J)exp(−ks) when k>0. For k=0, q_h=0 and S=S₀+Js. Thus within one segment u is monotone or constant. The same q_h expression is a weighted sum of kS₀ and J with weights exp(−ks) and −expm1(−ks). For stable S and hydrolysis extent evaluation, write z=ks and φ(z)=−expm1(−z)/z with φ(0)=1. Then S=S₀ exp(−z)+Jsφ(z) and Q_h=kS₀sφ(z)+Js(1−φ(z)). Evaluate 1−φ(z) by an equivalent stable series or higher precision near zero. These forms avoid J/k overflow for tiny k and cancellation when reaction extent is small. Let Q_h(s) be the integral of q_h, with Q_h(0)=0. The exact hexose stock on any wet portion of the segment has the equivalent reflected expression

    F(s) = H₀ + 2Q_h(s) − b s
    H(s) = F(s) − min(0, minimum F(v) on 0 ≤ v ≤ s).

The additive term in this mathematical expression represents unmet full withdrawal. The actual fluxes remain the individual assigned extents above. At an empty donor, u<b holds H at zero; u=b leaves H at zero for any interval of equality, and u>b makes H positive immediately. At a continuous upward crossing of u=b, increasing u makes H positive immediately after equality. At an isolated contact with zero, H may be positive on both sides. A switch of forcing changes u and b without changing the state. An H exhaust event takes the exact zero as the start of the empty branch. Approximate small positive H never triggers that branch by an output or stock tolerance.

On a branch of the allocation, all realized rates are constant or affine in exp(−ks). Branch boundaries lie at a forcing knot, hexose contact/release, or the empty-stock threshold u=d_m. Therefore W' is also constant or of the form a₀+a₁exp(−ks) within each branch. The first water contact can be sought by splitting at these boundaries and at any internal zero of W' to certify monotone intervals. An endpoint sign comparison of a whole forcing segment is insufficient. Stationary zero, zero plateaus and right/left endpoint signs require evaluation under this same first-contact definition. This structure allows root isolation and independent verification without assuming a specific time integrator.

## Water exhaustion and output semantics

While W>0, allow signed W' and use the exact derivative above. The first time with W=0 terminates the trajectory with status water_depleted, even for an isolated tangency, at the requested horizon, or at a forcing knot with inward forcing on the unused right side. W=0 at opening terminates at minute zero, even when the prescribed initial forcing would rewet. Water is required for the chosen wet-domain kinetics. The terminal zero is the root of the continuous ledger through that time. A negative trial endpoint cannot be rewritten as a water-zero result. The terminal state uses the solution and extents evaluated at the localized event. The model defines no continuation, artificial inflow, forced reduction in evaporation or water-limited rate after first contact. The status for reaching the horizon while W>0 is completed.

A successful trace includes a single chronological state row at each of these times that the run reaches: opening, sample, internal forcing knot, positive-to-zero hexose contact (including a grazing contact), end of an interval of exactly empty hexose followed by a positive interval, and actual final time. The u=d_m threshold during starvation has continuous rates and need not create its own trace row. Use distinct marker flags opening, sample, forcing_knot, hexose_zero_contact, hexose_release, horizon and water_depleted. Initial H=0 has the opening marker. A release needs a preceding positive-duration empty interval and positive H arbitrarily close on the committed right. Exact coincidences use one row with the applicable markers. Proximity under a solver tolerance alone does not establish coincidence. Report the localized time in binary64 and preserve established mathematical chronology in row order if distinct times round to the same reported minute. When an event is localized rather than exact, preserve a certified time bracket in the numerical event evidence. A coincident event and sample share a row only when exact equality is established. Changing the sample list does not change advancement or event localization. Water termination takes precedence over any right-side release or forcing; coincident horizon, sample, forcing-knot and incoming hexose contact markers remain eligible.

Each row records time_min in elapsed minutes, S/H/R/W, the derived dry_mass_g, fresh_mass_g and carbon_umol, and cumulative accepted transfers, extents and shortfalls. A cumulative field uses the same name as its matching rate without _per_min. Signed xylem is cumulative net solvent exchange. There is no cumulative temperature. Rate records on the two sides of the row carry the prescribed forcing, the realized extents, external gas rates and the demand shortfall rates. At an interior ordinary sample the sides agree. At an active forcing knot or discontinuous donor contact, compute each side from its actual one-sided trajectory. For example, the incoming side at simultaneous water and hexose exhaustion uses the positive-H branch if H>0 arbitrarily close on the left. The opening has no left rate record, the actual final row has no right rate record, and a dry opening has neither. An omitted side is null. Continuous stocks and cumulative transactions appear once per distinct mathematical time, with no impulse at driver changes. Distinct times that round to the same time_min retain separate chronologically ordered rows.

| Realized, external gas and shortfall rate fields | Units per fruit |
| --- | --- |
| hydrolysis_umol_per_min | µmol sucrose/min |
| repeat_construction_umol_per_min | µmol repeat/min |
| maintenance_oxidation_umol_per_min, growth_oxidation_umol_per_min | µmol hexose/min |
| oxygen_in_umol_per_min, carbon_dioxide_out_umol_per_min | µmol named gas/min, nonnegative |
| unmet_maintenance_umol_per_min, unmet_growth_oxidation_umol_per_min | µmol hexose/min |
| unmet_construction_umol_per_min | µmol repeat/min |

Numerical methods may use trial-only continuation for root isolation, retaining the segment and incoming branch during a bracket evaluation. Trial values contribute no independent accepted transactions. An ambiguous sign, ordering or equality that prevents certifying an accepted outcome within the numerical envelope is a numerical failure.

## Failures and data custody

Malformed requests or out-of-domain values fail before integration. Reject uncertifiable event ordering, invalid computed stock or transfer channels, nonfinite intermediate results and failed numerical checks before committing the affected advance. The solver must recover or retain its last internally accepted state and ledger when a trial fails. The complete result is staged and published atomically only for completed or water_depleted. Validation, late numerical failure or failed publication leaves any prior successful result or artifact intact and publishes no partial success. A numerical failure diagnostic identifies the failed channel or check, the time or time bracket when applicable, and the last internally accepted checkpoint. It is separate from the successful result artifact. A well-formed earlier terminal water event is a successful truncated trace, with integral bounds stopping at its actual event time. Contract admission precedes dynamics implementation. Numerical tolerances and evidence for binary64 verification are pinned by the numerical contract and accepted reference.
