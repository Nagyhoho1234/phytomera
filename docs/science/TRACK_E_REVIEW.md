# Track E independent scientific review (model version 2: reduced-dm S v2 and architecture v2)

Review date 2026-12-04. Branch `worktree-agent-ac3a54c5413ef10af`, commits 2c05c3d, 95edff6, fbb5074, d107a44, 934381c on top of main 5a9bcdf. Read-only review: no code, template or test was changed. The only new file is this one.

Specification: `docs/science/BASELINE_MODEL_AUDIT.md` §5 (fix plan) and §7 (benchmarks). Provenance flags follow `CLAUDE.md`: [M] mapped, [E] estimate, [D] design, [?] unknown. Every literature check below was made against `literature/PARAMETER_TABLE.csv` and `literature/maps/<id>.md` (map id + one-based physical page).

## 0. Verdict

**Merge after the fixes in §6.** The structural direction is right and much of the parameter provenance is honest. Version 1 is frozen correctly, and the hard anchors hold. However, the headline "346 / 385 (v1: 136)" cannot be presented as independent plausibility agreement:

- **3 parameters are category (c)**: tuned to make a named benchmark pass, with no independent source. **2 more are (c)-suspect.** Together they decide 59 passing benchmarks.
- **144 passing benchmarks are in-sample.** The parameter under test was set from the same source and quantity as the benchmark evidence.
- **8 passing benchmarks pass only under a T16 rule that was changed after the results were seen.** The change was made in the "tuning" commit.

With all three groups removed, **170 of 385** passing benchmarks remain as independent agreement. Four `known_failures` justifications are factually wrong (§4). One audit requirement (P0-5: S leaf area no longer capped by the B potential) was not implemented. As a result, S at nominal light is still identical to B (§5.1).

## 1. Reproduction

- Built CLI `out/build/msvc/bin/Release/cropsim.exe` (built 01:27, after the last core commit 01:25; working tree clean). No rebuild was needed.
- `tests/plausibility/run_benchmarks.py … 2` reproduces **346 / 385** exactly, value for value against the committed `tests/plausibility/reports/after_v2.json`.
- The set of 39 failing keys equals the `KNOWN_FAILURES` keys exactly.
- Sensitivity probes used a review-only wrapper. It sets the same specs plus JSON Pointer `overrides` of single `phenology.simulation` records, and runs the same check functions. It lives in the session scratchpad and is not in the repo.

| Probe (v2 with one change) | Pass | Lost | Gained | Benchmarks that flip |
|---|---|---|---|---|
| none (v2 as committed) | 346 | – | – | – |
| original audit T15/T16 rules (pre-fbb5074) | 338 | 8 | 0 | T16-cool ×5 tomato sets, T16-nominal-merlice, T16-maize, T16-potato-tps |
| `leaf_catchup_until_lai` off | 336 | 10 | 0 | **all T12la** (ratio goes to 0.98–1.00) |
| `reproductive_sink_full_at_lai` off | 345 | 1 | 0 | P5a-tps-S (64.8 → 7.4 g) |
| `anthesis_delay_days` 25 (v1) | 315 | 32 | 1 | T4b ×15, T4c-S ×5, T4a/T5max-merlice, T13la ×3, T14 ×3 |
| `leaf_rank_first_length_fraction` 1 (no ramp) | 331 | 20 | 5 | T4b ×13, T4c-S ×5 |
| `first_leaf_delay_degC_day` 210 (audit value) | 337 | 20 | 11 | T4b ×13, T1@1035-merlice; gains T3@440/690-S |
| `organ_deficit_recovery_per_day` 0 | 326 | 22 | 2 | T15 tomato S ×15, T12dm@d120 ×5, Z5a, Z5b, P5a-tps |
| SLA fixed at the PAR-6 value 333.6 cm² g⁻¹ | 337 | 9 | 0 | T12dm@d120 ×5, Z5a, Z5b, P6b |
| `leaf_senescence_days_with_picking` 80 | 344 | 2 | 0 | T16 nominal/warm rx958 |
| NSC cap off | 346 | 0 | 0 | none (the cap is not load-bearing) |

**Edge clustering.** 26 passing values lie within 3% of a window bound. Examples:

- T4b: 0.237–0.247 against a 0.25 bound, all 13 non-Merlice cases.
- Z5a: 150.3 against 150.
- Z5b: 0.593 against 0.60.
- T1@1035-merlice: 23.7 against 24.
- T11-merlice-B: 499.3 against 500.
- P4-bintje-B/F: 980–1000 against 1000.
- P2b: 45 against 45 for bintje, and 25 against 25 for TPS.

Together with the probes, this is the signature of values steered to the windows.

## 2. Parameter provenance (every record added or changed in `phenology.simulation_v2`, plus new code constants)

(a) source verified: value, units and page match. (b) estimate correctly flagged [E]/[D]. (c) tuned to a benchmark without a source, or justified only by the benchmark's own evidence. "In-sample" marks an (a)/(b) value taken from the same source and quantity as a benchmark. That benchmark is then a consistency check, not independent agreement.

### Tomato (28 records)

| Record | Value | Flag | Class | Finding |
|---|---|---|---|---|
| stem_to_leaf_sink_ratio | 3/7 | M | a, in-sample T7 | tomato-072 p33 Fig. 5B 7:3 ✓; tomato-056 p137 ✓. The stem sink is defined as this ratio, so T7 is tautological. |
| root_sink_fraction_of_aboveground_vegetative | 0.15 | M | a | tomato-072 p238 "root sink strength … 15%" ✓ |
| internode_elongation_klen | 0.02 °Cd⁻¹ | M | a (Merlice); transfer for other sets | tomato-038 p8 Table 3 ✓. Merlice exp 1 only, so for calypso/counter/rx958 it should read [E transfer]. |
| internode_elongation_tmlen_degC_day | 116 | M | a, same caveat | tomato-038 p8 Table 3 ✓ (exp 2 gives 110) |
| first_leaf_delay_degC_day | 270 | D | a, in-sample T1–T3 | Mapped row "simulated first leaf appearance about 270 °Cd" (tomato-038 p11 Fig. 6A, L?). Should be [M] (L?), citing that row. The record's derivation note is not that row, and REBASELINE says the value is "bounded by T1". T1/T2/T3 (105 checks) are consistency checks for every tomato set, not only Merlice. |
| assimilation_rue_g_mj | 3.0 | E | a/b | Inside 2.60–4.04 g DM MJ⁻¹ intercepted PAR, tomato-072 p45 Table 2 ✓. Note that the source derived LUE with k = 0.75 from shoot DM; the model uses k = 0.65 and total DM incl. roots. |
| leaf_mass_per_area_dm_g_m2 | 33 | E | b | SLA 300 within tomato-072 p31 300–400 ✓ |
| specific_leaf_area_high_light_cm2_g | 245 | M | a (should be E within M) | Inside 175–250, tomato-072 p31 ✓. A chosen point in a range is [E within M], not [M]. |
| specific_leaf_area_low_light_cm2_g | 400 | M | a | Upper end of 300–400, tomato-072 p31 ✓. Within TOMGRO 0.024–0.075 m² g⁻¹, tomato-017 p5 ✓. |
| sla_par_low / sla_par_high | 3 / 10 MJ m⁻² d⁻¹ | E | b, load-bearing | Unit field says `"1"` (should be MJ m⁻² d⁻¹). The low threshold sits exactly at the T12 contrast PAR. SLA plasticity carries T12dm@d120 (probe). |
| light_extinction_coefficient | 0.65 | E | b | Between 0.58 (tomato-017 p5 ✓) and 0.75 (tomato-072 p45 ✓) |
| ground_area_m2 | 0.4 | M | a | 2.5 pl m⁻², tomato-018 p4 ✓ |
| fruit_set_flowers_intercept / per_g_vegetative | 7.1 / 0.37 | M | a | tomato-056 p53 eqn 3.3.2 ✓ (Calypso, VW 2–8 g). Ineffective in practice: FLPT ≥ 7.1 and the result is capped by `fruit_per_truss` 7, so at 20 °C (PFS 0.972) the flower count never limits fruit number. Source dependence of fruit set comes only from the [E] abortion rule. |
| PFS polynomial 97.2 − 1.70ΔT − 1.174ΔT² (hard-coded, `development_v2.cpp:340`) | – | none | a, but not a record | Value ✓ at **tomato-056 p50** eqn 3.3.1 (the code cites p53, p55). Valid range 17–23 °C; T13 runs at 16 and 24 °C. Needs a template record. |
| fruit_set_sink_satisfaction_full | 0.7 | E | b | – |
| propagule_release_rate_per_day | 0.15 | E transfer | b | maize-009 p4 Table 1 ✓ (maize seed) |
| organ_deficit_recovery_per_day | 0.25 | E | b, **load-bearing, undeclared** | Without it, all 15 tomato T15 checks fail (the seedling freezes during the first-leaf lag), plus T12dm@d120 ×5, Z5a, Z5b and P5a-tps. GRAAL (maize-009 p12 Eqs. 33–34) has no deficit recovery. |
| reserve_pool_max_fraction / min_capacity | 0.3 / 0.05 g | E | b | Not load-bearing for any benchmark. The free pool reaches 63 g (28% of standing DM) at d120; see §5.1. |
| leaf_decline_days | 30 | E | b | v1 hidden constant made explicit ✓ |
| leaf_senescence_days_with_picking | 200 | E | b, load-bearing | Cites tomato-072 p31 (LAI ≈ 3 by picking), which is the T5 evidence (in-sample). It carries T16 nominal/warm rx958. |
| leaf_removal_margin_leaves | 3 | E | b | – |
| root_elongation_degC_day | 300 | E | b | – |
| **anthesis_delay_days** | 12 (v1 25) | E | **c** | REBASELINE §5: "design choices, bounded by … T4a". The only cited evidence is tomato-072 p25 Table 3, which is T4's own evidence. It decides 32 benchmarks (T4b ×15, T4c-S ×5, T4a/T5max-merlice, T13la, T14). The range 6–12 d can be derived from 3–6 leaves × ~2 d per leaf, but it was derived from the benchmark. |
| **leaf_rank_first_length_fraction / leaf_rank_full_size_rank** | 0.3 / 9 | E | **c-suspect** | No source ("pending a mapped tomato rank profile"). It decides T4b ×13 and T4c-S ×5, all passing 1–5% under the 0.25 m² / 16 g bounds. |
| **leaf_catchup_until_lai** | 0.6 | E | **c** | Added in the tuning commit fbb5074. Its only cited support is tomato-018 p4 "LAI elasticity 0.51–0.92", which is the T12la window evidence. Without it, LA(PAR 3)/LA(PAR 6) = 0.98–1.00 and all 10 T12la checks fail. No mechanism source. |

### Maize (24 records)

| Record | Value | Flag | Class | Finding |
|---|---|---|---|---|
| propagule_release_rate_per_day | 0.15 | M | a, in-sample Z6a | maize-009 p4 Table 1 seed_supply_rate 0.15 d⁻¹ ✓ (GRAAL also has reserve supply 0.05 d⁻¹, not used) |
| leaf_area_rank_peak_m2 / position / width | 0.0855 / 13.8 / 4.5 | M | a, in-sample Z2b, Z2c | maize-052 p7 Table 3, Eq. 4, ZD958 leaf area 855.0 cm², x0 13.8, a 4.5 ✓ |
| leaf_area_rank_linear_m2_per_rank / until | 9.8e-4 / 4 | M | a, in-sample Z2a | maize-057 p3 Table 1 (AUSIM, 9.8 cm² × rank, leaves 1–4) ✓ |
| leaf_mass_per_area_dm_g_m2 | 36 | M | a | maize-004 p8 ρs 36.1 g m⁻² ✓ |
| specific_leaf_area_high_light_cm2_g | 277 | M | a (derived) | 1/36.1 ✓ |
| specific_leaf_area_low_light_cm2_g | 300 | M | a, but role is [E] | maize-032 p8 "maximum observed in field" 300 ✓. Using it as the low-light end of the ramp is an [E] construction. |
| light_extinction_coefficient | 0.6 | E | b | Between 0.55 and 0.65, maize-032 p7 ✓ |
| ground_area_m2 | 0.127 | M | a | 79,000 pl ha⁻¹, maize-092 p7 ✓ |
| stem_to_leaf_sink_ratio | 1.0 | E | b | No source. Maize S ends with stem DM = leaf DM exactly (30.7 / 30.7 g); maize B has 131 / 31 g. |
| root_sink_fraction | 0.2 | E | b | – |
| internode_elongation_klen / tmlen | 0.02 / 116 | E | b | Tomato Merlice transfer, [?] acknowledged |
| stem_elongation_start_rank / compressed_internode_fraction | 6 / 0.15 | E | b | – |
| organ_deficit_recovery, NSC cap, min capacity, leaf_decline, root_elongation, sla_par thresholds | – | E | b | Recovery is load-bearing for Z5a/Z5b. SLA plasticity is load-bearing for Z5a/Z5b, which pass at 150.3 / 0.593 against 150 / 0.60. |

### Potato (22 records)

| Record | Value | Flag | Class | Finding |
|---|---|---|---|---|
| mother_tuber_supply_end_lai | 0.75 | M | a, in-sample P6 | potato-031 p2 ✓. Implementation bug: not latched; see §5.4. |
| ground_area_m2 | 0.25 | M | a | potato-031 p4 ✓ |
| main_stem_leaf_count | 18 | M | a, in-sample P2a | potato-002 p8 Fig. 3.8 (main stem L1–L18) ✓ |
| specific_leaf_area_high_light_cm2_g | 183 | M | a | potato-010 p7 Table 3, Bintje 30 DAE ✓ |
| specific_leaf_area_low_light_cm2_g | 270 | M | a value, wrong role | potato-031 p3 gives SLA 270 as "conservative across conditions and varieties", not a low-light value. The record note "early-canopy SLA" misstates the source. |
| internode_length_m | 0.02 | D | b, in-sample P1 | Derived from potato-015 p12 and potato-004 p5 main-stem length, which are P1's own evidence |
| sympodial_branch_count | 3 | D | b, see §5.3 | – |
| branch_angle_from_vertical_deg | 35 | E | b | – |
| stem_to_leaf 0.3, root 0.2, klen/tmlen transfer, release 0.15 transfer, leaf_decline, root_elongation, k 0.65, NSC, recovery, SLA thresholds | – | E | b | – |
| **reproductive_sink_full_at_lai** | 1.2 | E | **c** | Added in the tuning commit fbb5074. The code comment cites potato-031 p3 ("LINTUL keeps leaf allocation high until the canopy intercepts light"). The mapped p3 content is RGRL 0.013 until LAI 0.75, SLA 270 and LAI 3 = full cover, with no tuber sink scaling. The record itself cites p2 for the 0.75 threshold only. Without it, P5a-tps-S falls from 64.8 to 7.4 g (window 40–250). |

### Code constants introduced in v2 without a template record (violates audit §5 "every new coefficient gets a record")

- `development_v2.cpp:164-166` young-stem radius 0.25 + 0.75·√(L/Lmax) [E]. It affects B/F stem mass and therefore T4c.
- `:184, :255` branch radius ×0.8.
- `:244` potato branch origin rule "node min(18, firstnode) − 1 − 5j".
- `:251` branch azimuth jitter ±0.15 rad. This uses a new RNG stream 6, which contradicts the header comment "No new random draws". It is deterministic, so it is harmless for golden files, but the comment is wrong.
- `:340` PFS coefficients (see above).
- `:347` 7-day satisfaction window; `:350` minimum one fruit per truss.
- `:427` 2% root-length floor.
- `:443` "ripening" = maturity ≥ 0.5.
- `:454` day→°Cd conversion at 20 °C [D].
- `resources_v2.cpp:38` `structural_fresh_density_g_m3` hidden fallback 1e6 g m⁻³. Audit R8 / §5 asked for an explicit record; there is still none in any template.

### Counts

| | Tomato | Maize | Potato | Total |
|---|---|---|---|---|
| (a) verified source (some in-sample) | 11 | 10 | 5 | 26 |
| (b) estimate correctly flagged | 13 | 14 | 16 | 43 |
| (c) tuned / benchmark-sourced | 2 (`leaf_catchup_until_lai`, `anthesis_delay_days`) | 0 | 1 (`reproductive_sink_full_at_lai`) | **3** |
| (c-suspect) unsourced [E], load-bearing, values at window edge | 2 (`leaf_rank_first_length_fraction`, `leaf_rank_full_size_rank`) | 0 | 0 | **2** |
| new unrecorded code constants | – | – | – | 10 |

## 3. Benchmark integrity

**Windows.** Every numeric window in `plausibility_lib.py` matches audit §7 exactly (T1–T14, Z1–Z6, P1–P6). Scope (F/B/S, S-only) matches §7's last paragraph. The only test-side changes are in fbb5074 (T15/T16).

**T15 / T16 amendments (fbb5074).**

1. *Maize/potato liveness and smoothness stop at the single harvest.* Legitimate. Audit §7 already ends T15 at "maturity / shoot cessation", and a determinate crop's season ends at harvest. However, it hides a lifecycle defect: after harvest, TPS S regrows leaves (leaf DM 14 → 26 g, LA 0.17 → 0.27 m², d150–180) and the plant is not terminated.
2. *Stop at "live LA < 15% of peak".* Weak. The 15% threshold was set after the results were seen, and it leaves exactly three bintje windows failing (then xfailed). It should be an event (physiological maturity / haulm-senescence onset), not a tuned fraction.
3. *The 3× rise rule applies only when the canopy exceeds 0.25 m².* The direction is legitimate: the audit's fixed "after day 60" does not scale with temperature, and a 16 °C seedling is still exponential at d60 (LA 0.01 → 0.06 m²). The implementation is not: 0.25 m² is LAI 0.63 for tomato, 1.0 for potato and **2.0 for maize**, so it exempts almost the whole maize canopy build-up. It also flips 6 tomato checks; REBASELINE describes it only as a maize/potato refinement.

Net: **8 checks pass only under the amended rules**. The amendment must be rewritten crop-consistently (LAI- or thermal-time-based) in audit §7 as a dated [D] amendment, and those 8 must be reported separately.

**`known_failures.py`.** Of the 39 xfails:

- T3@440/690-S, T4c, T7@d150-rx958, T9-rx958, T13dm, T13la-merlice and P4-bintje-S are reasonable as written.
  - T3: note that the 270 °Cd choice is what causes the T3@440 S failure. With 210 they pass, but T4b and T1-merlice fail.
  - T13dm: the sign is genuinely opposite to TOMSIM. Keep it as a real disagreement, not a "test artifact". TOMSIM starts from transplants at first anthesis, so redefine T13 for seed-started runs before re-testing, and record that as pre-registered.
- The remaining four are factually wrong; see §4.

`pytest.xfail` is non-strict. A known failure that starts passing shows as XPASS and does not fail the run, so "any change in their status is visible" is only partly true. Use `strict=True` via `pytest.mark.xfail`.

**Claims.** Both the report (`examples/plausibility/report/index.html`: "Unjustified failures: 0") and the audit status note present 346/385 without separating in-sample, tuned-dependent and post-hoc-rule passes. Per the provenance rule, the accounting is:

| Group | Passing checks |
|---|---|
| in-sample: parameter set from the benchmark's own source and quantity (T1, T2, T3, T4a, T7, Z2a–c, Z6a, P1, P2a, P6a/b) | 144 |
| dependent on a (c) parameter (T12la ×10, T4b ×13, P5a-tps-S) | 24 |
| pass only under the post-hoc T16 rule | 8 |
| **remaining independent agreement** | **170 / 385** (v1 on the same basis is lower still; the before/after contrast stays valid as a bug-fix demonstration) |

## 4. `known_failures` justifications that are wrong

1. **T5min-rx958 (F/B/S).** It says the reference "is not run with the leaf-picking option, so its leaves senesce thermally". That is false. `management_events[leaf_removal]` is enabled by default (`tomato.yaml:759`), and rx958 `removed_dry_g` rises to 42 g. The real cause: truss-linked picking (`development_v2.cpp:437-452`) strips every leaf below "lowest ripening truss − 3". A topped plant then keeps only the top leaves (LA 0.25 m², frozen from d195 with a 37.7 g unallocated reserve). This may be a defensible end-of-season practice, but the text must say so.
2. **P4-tps_reference (F/B/S).** It says TPS "is a single main stem of 25 leaves". That is false under v2: TPS uses the same 18-leaf main stem plus three sympodial branches and reaches 45 leaves (d150). The 25 is the leaf count at 72 DAE.
3. **T16-potato-bintje-S.** It says "no mapped stepwise-versus-gradual senescence function [?]". That is false. potato-002 p8 Fig. 3.8 maps Bintje leaf lifespan by rank (32–103 d, rising with rank to L12 and then ~100 d), and maize-057 maps FSEN thermal-time senescence. Using the rank lifespans would spread haulm senescence. The [?] flag should be removed and the item reopened.
4. **T4c (B/F).** It says "reducing the structural densities would alter the frozen v1 mass bookkeeping". That is false. `simulation_v2` records apply only to version 2, as the branch itself does for tomato LMA, which affects B/F. The real driver is the unrecorded `structural_fresh_density_g_m3` 1e6 fallback plus the young-radius rule.

## 5. Science of the structural fixes

### 5.1 S is still bounded by the B potential (audit R5 / P0-5 not implemented)

P0-5 required that S leaf area be "no longer capped by B potential area". `resources_v2.cpp:161, 167` still sets `area = min(potential_area, …)`, and fruit/kernel sinks still use the B potential mass. At nominal light (20 °C, 6 MJ PAR), S equals B:

| Run | S | B |
|---|---|---|
| Tomato calypso, LA at d90 / d120 / d211 (m²) | 0.834 / 1.429 / 1.215 | 0.835 / 1.430 / 1.215 |
| Tomato calypso, cumulative fruit DM (g) | 497.9 | 497.9 |
| Maize kernel DM (g) | 101.6 | 102.0 |

Production above the sink demand piles up in the free pool: 63 g at d120, about 28% of standing DM, held at the NSC cap. Production beyond the cap is discarded. In other words, the S tomato is sink-limited at 6 MJ PAR. That contradicts the source-limited behaviour of a 7-fruit-per-truss crop that motivated P0-4 (TOMSIM vegetative unit = 2.96× one fruit sink, tomato-072 p152, p191, which is not used).

The light response that T12 measures therefore does not come from a source/sink structure. It comes from:

- the catch-up cut-off (`leaf_catchup_until_lai`, (c));
- the deficit-recovery rate [E];
- SLA plasticity [E thresholds].

The probes show that removing the first gives LA ratio 1.00, and removing SLA plasticity together with the SLA level gives DM ratio 0.14, the v1 bistability. This is the main scientific gap. Fix it as specified: a fruit potential growth rate from a mapped potential (de Koning tomato-056 / TOMSIM tomato-072), the vegetative sink from the 2.96 ratio, and S leaf area from carbon × SLA, not capped by the B blade.

### 5.2 Fixes that are sound and correctly sourced

- **Gradual seed-reserve release.** 0.15 d⁻¹ (maize-009 p4 ✓), kept in a separate pool; conservation holds (C1 passes for all S runs).
- **Net LUE without a maintenance term.** LINTUL convention (potato-031 p5; tomato-072 p45) ✓. This removes the respiration trap: maize S now grows (aboveground 150 g, HI 0.59).
- **Common supply/demand ratio R applied to every sink.** maize-009 p12 Eqs. 33–34 ✓. The 25% deficit recovery is an addition with no GRAAL counterpart [E].
- **Thermal-time ontogeny.** Logistic internodes (tomato-038 p8, p10 ✓) and a first-leaf lag of 270 °Cd (tomato-038 p11 ✓). Merlice height at 440 / 560 / 1035 °Cd now falls in the window.
- **Maize leaf profile.** maize-052 p7 and maize-057 p3 ✓.
- **Thermal-time leaf lifespan.** Days × (20 − Tbase) [D].
- **Water/N stress on production only.** No source for the removed development effects ✓. T14 ratio 0.61 ≈ multiplier 0.6, as audit §7 predicted.
- **Cotyledons counted in `leaf_area_m2`** (P2-1) ✓.

### 5.3 Potato architecture

potato-002 p8 Fig. 3.8 maps the order as successive sympodia: the main stem L1–18, then 2nd-level L19–23, 3rd-level L24–29 and 4th-level L30–32, for 32–38 leaves per stem system at about 74 DAE. v2 instead:

- creates three parallel branches leaving nodes 16, 11 and 6, and distributes leaves round-robin;
- keeps `max_leaf_count` 45 (P2b = 45 at the window's upper edge);
- places the inflorescence at node 17, below the 18th main-stem leaf. The terminal inflorescence should cap the main stem.

Height (0.52 m) is now plausible. The topology is [D], not a representation of the mapped sympodial sequence. potato-002 p8 also maps leaf area by rank (L1 ≈ 1 cm² up to L12–14 ≈ 350 cm²), which v2 does not use: every potato leaf has the same size.

### 5.4 Defects

1. **Mother-tuber supply is not latched.** `resources_v2.cpp:67-69` re-tests LAI every day. When the canopy senesces below LAI 0.75 at the end of the season, supply resumes: bintje seed pool 1.83 g → 0.06 g during d140–160. potato-031 p2 has supply stop once. Latch it in the continuation state.
2. **Post-harvest regrowth (TPS S).** After the single harvest, leaf DM keeps growing (d150–180). The season end should terminate growth (CLAUDE.md rule 9).
3. **Frozen live canopy after topping.** rx958 S keeps 0.25 m² of live leaves, a 37.7 g free pool and zero growth from d195 onward. Production is discarded because there is no sink. With no respiration in the net-LUE profile, the pool never declines. Acceptable only as a documented limitation.

### 5.5 Hard anchors (verified on v2 B bundles, day 120 / 100)

- **Tomato:** inflorescences at main-axis nodes 9, 12, 15, …, 30 (every third leaf after node 9), attached at the stem tip of their node. Fruits stay attached through elongation (organs are translated with the parent tip) ✓.
- **Maize:** ear at node 15, tassel at node 20, leaf count 20, so the ear is five leaves below the tassel ✓.
- **Potato:** 12 tubers, each on a stolon tip at −0.15 m ✓. The main-stem inflorescence is at node 17 (see §5.3).

## 6. Required changes before merge

1. **Category (c) parameters.** Change `leaf_catchup_until_lai`, `anthesis_delay_days` (tomato) and `reproductive_sink_full_at_lai` (potato) to flag [C] (or [E] plus a `calibrated_against` field). Name the benchmark in the record: T12la; T4a/T4b; P5a-tps. Remove the misleading citations: tomato-018 p4 as a mechanism source; potato-031 p3 in the `resources_v2.cpp:93-94` comment. Do the same for `leaf_rank_first_length_fraction` / `leaf_rank_full_size_rank` (T4b, T4c).
2. **Reporting.** In `plausibility_lib.py`, tag each check `independent`, `in_sample` (with the shared source) or `calibrated` (with the parameter). The JSON report, `examples/plausibility/report/index.html`, `docs/REBASELINE_2026-12.md` §4 and the status note in `BASELINE_MODEL_AUDIT.md` must state the independent count (170 / 385 on this review's classification), not only 346 / 385. Remove "Unjustified failures: 0" or qualify it.
3. **T16 amendment.** Replace the absolute 0.25 m² and the 15%-of-peak cut-offs with crop-consistent, pre-declared rules: LAI-based (e.g. LAI > 0.5) or thermal-time-based for the rise rule, and an event (maturity / harvest / haulm-death onset) for the end. Record the change in audit §7 as a dated [D] amendment with its reason. Report the 8 checks that depend on it separately.
4. **Correct the four wrong justifications** in `known_failures.py` (§4): T5min-rx958, P4-tps, T16-potato-bintje (drop [?], cite potato-002 p8), and T4c. Make the xfails strict.
5. **Provenance fixes.**
   - `first_leaf_delay_degC_day`: set [M] (L?) and cite the tomato-038 p11 Fig. 6A "about 270 °Cd" row.
   - klen/tmlen: mark [E transfer] for the non-Merlice sets.
   - SLA 245: [E within M].
   - Potato SLA 270: rewrite the role note.
   - PFS: cite tomato-056 **p50** eqn 3.3.1 and make it template records.
   - Add records for the 10 new code constants in §2, including `structural_fresh_density_g_m3`.
   - Fix the `sla_par_*` unit field.
6. **Latch the mother-tuber supply stop** (§5.4.1). Add a guard test: seed pool non-increasing in supply after the latch.
7. **Document the S ≡ B limitation** (§5.1) in REBASELINE §3 as an open deviation from audit P0-5, and keep the "Cooler versus warmer" and "Tomato versus maize" lessons on hold (audit P2-2) until it is fixed. Making S genuinely carbon-limited (fruit potential growth rate from a mapped potential, vegetative sink from tomato-072 p152/p191, leaf area not capped by B) can be a follow-up track. Its absence must not be described as fixed.

Items 1–5 are documentation, flag and test-definition changes. Item 6 is a two-line code fix plus a test. Item 7 is documentation now and science work later. No golden file is affected by items 1–5 or 7. Item 6 changes the v2 candidate hashes for potato S only.

## 7. Non-blocking observations

- `test_paramtable.py` and `test_run_spec_contract.py` are reported as failing already at 5a9bcdf (REBASELINE §6). This review did not re-verify them.
- Maize S aboveground DM (150 g) is half of the Hybrid-Maize simulation value (305–325 g, maize-092 p7) at 6 MJ PAR. That PAR is low for field maize, so Z5a is light-dependent and passes only at its bound.
- potato-031 p5 gives LUE 1.25 g MJ⁻¹ of **global** radiation (≈ 2.5–2.7 g MJ⁻¹ PAR). The unchanged potato RUE 2.35 [E] lies just below that and could be reflagged [E near M].

## Follow-up review, 2026-12-04

Scope: commits 5cc88d1, bb8c865 and a3e1ce0 on top of 30206ea (which equals 934381c for `data/crops`). Checked against §6 above and against the coordinator's additional requirements (P0-5 as a genuine source/sink model, effective source-dependent fruit set, potato successive sympodia, the two guard bugs). Read-only: the only change is this section.

### F.0 Verdict

**Not acceptable yet. One coordinator requirement is unmet but described as done (F1). Every other item is either done or needs only a small fix (F2–F7).** If the coordinator explicitly defers the mapped sink potentials to a follow-up track and the F1(b) documentation alternative is applied, the verdict becomes "merge after the small fixes F2–F7".

### F.1 Reproduction

- `cropsim.exe` in `out/` was older than `resources_v2.cpp` (built 01:56, source changed 02:02). I rebuilt it with 4 threads in the existing `out/build/msvc` through the U: subst that was already present (not created or removed by me). Only build artifacts changed.
- Plausibility: v2 gives **333 / 385** and v1 gives **144 / 385**. Both match `after_v2.json` and `before_v1_final_rules.json` value for value.
- ctest: **232 / 232**.
- pytest (`tools/py/tests` + `tests`, with `CROPSIM_NATIVE_EXE`): **769 passed, 12 skipped, 52 xfailed**, no XPASS and no failure.
- The xfails are strict (`strict=True`, `raises=pytest.fail.Exception`). The 52 failing keys are exactly the `KNOWN_FAILURES` keys.
- v2 candidate hashes: two fresh captures are identical to each other and to the committed `daily-hashes-msvc-v2-candidate.json` (deterministic).
- The file's software stamp reads `30206ea054cb-dirty`, so it was captured from an uncommitted tree (F7).
- v1:
  - `daily-hashes-msvc.json` is unchanged against main 388704b, and its test passes.
  - Every core change outside `*_v2.cpp` is gated on `model_version_ >= 2`.
  - `core/models/yield/**`, `core/models/coupling/**` and W4 are unchanged against main.

### F.2 Coordinator requirements

| Requirement | State | Evidence |
|---|---|---|
| Tuned catch-up rules removed | Done | `leaf_catchup_until_lai`, `organ_deficit_recovery_per_day` (all three crops) and `reproductive_sink_full_at_lai` were deleted. `recovery` defaults to 0 (`resources_v2.cpp:110`). |
| Surplus to reserves, nothing discarded | Done | The NSC cap is gone. `assimilated += gross` and `reserve = available − allocated + seed_pool` (`resources_v2.cpp:199-201`). The mass-balance residual `assimilated + seed₀ − (standing + harvested + removed + reserve)` is ≤ 2.4e-12 g on every day of all 29 S series. |
| Half-light response emerges from source limitation | Done, with a caveat | T12la passes 10/10 without catch-up. Restoring a 0.25 d⁻¹ recovery collapses the LA ratio to 0.94–1.00. It still depends on the SLA plasticity thresholds (3 and 10 MJ m⁻² d⁻¹ [E]; the low threshold equals the T12 PAR). With a fixed SLA, T12la@d120 ×5 and T12dm@end ×2 fail. "No tuned parameter" is accurate. "Depends only on mapped values" would not be. |
| **S not capped by B's potentials** | **Not done (F1)** | See below. |
| Effective source-dependent fruit set (tomato-056 p50/p53) | Done | PFS coefficients are records citing p50 ✓ (97.2/−1.70/−1.174, 17–23 °C ✓). FLPT 7.1 + 0.37 VW comes from p53 ✓. The cap is 10 fruits (p187 "circa 10" ✓), no longer `fruit_per_truss` 7. Fruit counts on calypso S at d100: 53 at PAR 6 against 28 at PAR 3, and 59 at 24 °C against 24 at 16 °C. Lowering the cap to 7 would *gain* 7 passes, which is evidence against tuning. |
| Potato successive sympodia, 32–38 leaves | Done | Levels 18 + 5 + 6 + 3 [M] (potato-002 p8 rows ✓) + 6 [E], `max_leaf_count` 38 [M] (p8 "38 leaves at about 74 DAE" ✓). Each level continues from the tip of the previous stem. The inflorescence now caps the main stem at node 18 (verified on the bintje/TPS B bundles; stem 19's parent is stem 18). |
| Mother-tuber supply latch | Done | `seed_supply_ended` is latched and serialized (`state.cpp`). The guard test passes. |
| No growth after the single harvest | Done | Early return in `resources_v2.cpp:53-60`. The guard covers potato ×2 and maize. Side effect: the S canopy is *frozen green* after harvest (TPS S live LA stays at 0.269 m² while B senesces to 0.087 m²). Non-blocking. |

**F1 detail: S is still bounded by the B potentials.**

- Leaf sink demand is the increment of the B blade's `potential_area` divided by SLA (`resources_v2.cpp:130`). Realized area is `area += give·SLA` and then `min(area, potential_area)` (`:185, :191`). An S leaf can therefore never exceed the B blade.
- The fruit sink is the increment of `fruit_mass_g · smoothstep(maturity)` (`development_v2.cpp:524`). For tomato, `fruit_mass_g` is 75 g [E], whose own note says "Commercial 50–95 g proxy; not potential fruit mass".
- The audit's P0-4/P0-5 basis was not implemented: the fruit potential growth rate from a mapped potential, and the vegetative unit at 2.96× one fruit (tomato-072 p152, p191). tomato-056 p187 maps "fruit FW at half potential ≈ 80 g", which puts the 75 g proxy well below the potential.

Consequences at nominal light (20 °C, 6 MJ PAR):

1. **Tomato S leaf area converges on B.** Calypso S/B is 1.403 / 1.430 m² at d120 and 1.290 / 1.290 m² at d150.
2. **Assimilate piles up without limit in the free reserve.** This reserve is excluded from `dry_biomass_g` and from the benchmarks' `total_dm`.

| Run (end of run) | Reserve (g) | Standing DM (g) | Reserve / standing |
|---|---|---|---|
| rx958 20 °C | 252 | 38 | 6.6 |
| rx958 24 °C | 291 | 36 | 8.2 |
| calypso 16 °C | 292 | 201 | 1.5 |
| calypso_long_cycle 24 °C | 261 | 94 | 2.8 |
| TPS S | 75 | 27 | 2.8 |

A non-structural pool several times the plant's structural mass is not physiological.

The source/sink *mechanics* are sound: R = supply/demand, permanent shortfall, and carry-over of the surplus. But the requirement "not capped by B's potentials" is not met. `REBASELINE_2026-12.md` §3 and the audit status note ("P0-5 … is implemented as a genuine source/sink budget") overstate it.

### F.3 First-review §6 items

| §6 item | State |
|---|---|
| 1 [C] parameters | `anthesis_delay_days` and the leaf-rank ramp carry "[C] calibrated against T4a/T4b/T4c" in the note, with conf E (the schema has no C flag; REBASELINE §3 says so). That is acceptable. The two other (c) parameters were removed, and the misleading citations went with them. |
| 2 Reporting | Category tags are present in the JSON, the report (table 1b), REBASELINE §4 and the audit note. "Unjustified failures: 0" is gone. **But** the headline in the report and in the audit note still opens with 333 / 385 and only then gives the independent count (F5). The tagging misses three groups (F2). |
| 3 T15/T16 amendment | Recorded as **Amendment A1 (2026-12-04, [D])** in audit §7 with its reasons. The 15%-of-peak and 0.25 m² cut-offs are gone. The season end is the maturity/harvest event, and the rise rule uses LAI ≥ 0.5. T15 is back to the audit table text (assimilation only). That is legitimate: the table at audit line 152 names only `assimilated_dry_g`. 27 v2 checks are flagged `amended_rule_dependent`, computed by re-evaluating under the original rules, and are reported separately. One mismatch: the code keeps `d > 60` **and** LAI ≥ 0.5 (`plausibility_lib.py` smoothness), while A1 says the LAI rule *replaces* "after d60" (F6). |
| 4 Wrong justifications / strict xfail | The four corrections are in, and the xfails are strict. Three new or remaining factual errors are listed in F.6. |
| 5 Provenance | Done: `first_leaf_delay` [M, L?] with the tomato-038 p11 row; klen/tmlen [E transfer]; SLA 245 [E within M]; potato SLA 270 and maize SLA 300 [M value, E role]; PFS at p50; the `sla_par_*` unit `MJ_per_m2_day` (schema and units.yaml extended); records for young radius, branch radius, root floor, ripening maturity, reference temperature, `structural_fresh_density_g_cm3`, fruit-set window and minimum. The three-branch origin rule and the RNG stream 6 jitter were removed, so the header comment is now true. Still unrecorded: the golden-angle constant `2.399963` in the sympodium azimuth (`development_v2.cpp`) (F7). New role issue: see F4. |
| 6 Latch | Done, with a guard test. |
| 7 Document S ≡ B | Replaced by a claim that P0-5 is implemented. See F1. |

### F.4 Parameter diff against 934381c (and therefore against main for `simulation_v2`)

- **Removed:**
  - All three crops: catch-up/recovery, the NSC cap and its minimum.
  - Potato: `reproductive_sink_full_at_lai` and `sympodial_branch_count`.
- **Flag or note changes only, no value changes:** `first_leaf_delay` (D→M), klen/tmlen (M→E transfer), SLA 245 (M→E), maize SLA 300 and potato SLA 270 (M→E role), `anthesis_delay_days` and the rank ramp ([C] note), and the `sla_par_*` unit.
- **New values:**
  - **(a) Sourced and verified against `PARAMETER_TABLE.csv`:** PFS ×6 (tomato-056 p50), fruit cap 10 (p187, p53 7.8–10.1), potato levels 5/6/3 and `max_leaf_count` 38 (potato-002 p8), `harvest_index_target` 0.75 (potato-031 p4, "HI linear in thermal time from 0 at tuber initiation" ✓; role issue in F4).
  - **(b) [E] or [D]:** young radius 0.25, branch radius 0.8, root floor 0.02, ripening 0.5, fruit-set window 7 d, minimum 1 fruit, reference 20 °C [D], density 1.0 g cm⁻³ [D], potato level 4 = 6 [E], `storage_sink_ramp_degC_day` 2000 [E].
  - **(c):** none new.
- **Sensitivity probes** (review-only wrapper that copies `data/crops` and edits one `simulation_v2` record):
  - storage ramp 1000/1500/2500: 0 flips.
  - potato level 4 = 0: 0 flips.
  - `harvest_index_target` off: 1 flip (P4-bintje-S 980 → 1220).
  - fruit cap 7: +7.
  - `anthesis_delay_days` 6: +9 / −2.
  - None of the new [E] values is load-bearing in the direction of passing, so no new tuning was found.

### F.5 Evidence-category spot check (all 47 check ids reviewed; sources from `plausibility_lib.py` and template rows)

**Correct:**

- T1, T2, T3, T7, Z2a–c, Z6a, P1, P2a, P6a/b: in-sample.
- T4a–c: calibrated.
- Independent: T6, T8a/b, T9, T11 (all but Merlice-B), T12la/dm, T13dm, T14, T15/T16, Z1, Z3–Z5, Z6b, P3, P4, P5a/b, C1.

**Mis-tagged as independent (all passing):**

| Checks | Should be | Reason |
|---|---|---|
| P2b ×6 | in_sample | `max_leaf_count` 38 and levels 5/6/3 come from potato-002 p8, the same source and quantity as P2b ("32–38 leaves per stem system"). Bintje passes at exactly 38. TPS passes at exactly 25, the window's lower edge. |
| T10 ×10 | in_sample | DM per fruit = `fruit_mass_g` 75 (tomato-056 **p165**) × DMC 0.056. T10's evidence is tomato-056 **p165** harvested fruit DW 2.6–5.4 g. |
| T13la-calypso, -calypso_long_cycle, -counter; T5max-merlice F/B/S; T11-merlice-B (7) | calibrated | All flip when `anthesis_delay_days` is set to its v1 value of 25 (probe). T11-merlice-B (499.3 against 500) also flips with no rank ramp and with delay 6. |

**Borderline (not counted):** T16-nominal/warm-rx958-S depend on `leaf_senescence_days_with_picking` 200 (setting it to 80 flips them), which cites tomato-072 p31, the T5 evidence.

**Corrected accounting (v2):**

| Group | Passing checks |
|---|---|
| independent | **147** (not 170) |
| independent and not dependent on amendment A1 | **120** (not 143) |
| in-sample | 146 |
| calibrated | 40 |

### F.6 `known_failures` justifications that are wrong or incomplete

1. **T5min-rx958 (F/B/S) and T9-rx958-S** say the plant is "topped at day 91". That is false. The 10th truss is initiated on d112, the leaf count rises to 38 by d120, and the S run has no topping event before `management_termination` on d211.
2. **T13dm (all tomato S)** blames only fast thermal development against a temperature-independent RUE. The ratio on the benchmark's `total_dm` is 3.0–3.2. Counting the reserve it is 1.66–1.74, which equals the assimilation ratio. Half of the excess is assimilate banked, but not counted, by the sink-limited 16 °C plant (F1). The sign disagreement with TOMSIM remains real at 1.7 > 1.5.
3. **P3-tps-S and P5a-tps-S** attribute part of the shortfall to "the harvest-index ramp". The ramp at 1000–2500 °Cd, and removing the HI cap altogether, change neither value. Drop that clause.

### F.7 Hard anchors (v2 B bundles, d120 tomato / d100 maize and potato)

- Tomato: inflorescences at main-axis nodes 9, 12, …, 36 (every third leaf), and every fruit's parent is an inflorescence ✓.
- Maize: ear at node 15, tassel at node 20, 20 leaves, so the ear is five leaves below the tassel ✓.
- Potato (bintje and TPS): 12 tubers, all on stolon tips at z = −0.15 m. The terminal inflorescence is on main-stem node 18 ✓ (fixes §5.3).

### F.8 Remaining required fixes

**F1 (not small).** Do one of the following:

- **(a) Meet P0-5 as the coordinator required.** S sink strengths must come from mapped potentials, not from the B geometry:
  - a fruit potential growth rate from a mapped potential (tomato-056 / tomato-072; p187 suggests about 160 g FW potential against the 75 g proxy);
  - the vegetative unit at 2.96× one fruit (tomato-072 p152, p191);
  - no `min(area, potential_area)` cap on growing S leaves.

  Then re-run and re-tag.
- **(b) If the coordinator defers (a):** correct `REBASELINE_2026-12.md` §3/§5, the audit status note and the `resources_v2.cpp` header so they state that S organs are bounded by the B potentials by construction. Record it as an open deviation from P0-5, and keep the P2-2 lessons on hold.

In both cases, make the reserve visible: report reserve / standing DM in the report and state the unbounded-reserve limitation, or add a mapped NSC capacity together with a declared fate of the surplus.

**F2.** Re-tag P2b → in_sample (potato-002 p8) and T10 → in_sample (tomato-056 p165). Tag T13la ×3, T5max-merlice ×3 and T11-merlice-B as calibrated (dependent on `anthesis_delay_days`). Update the counts everywhere (REBASELINE §4, audit note, report 1b, `after_v2.json`).

**F3.** Correct the three justifications in F.6.

**F4.** `harvest_index_target`: mark it [M value, E role]. LINTUL's HI is a cumulative tuber / total ratio (potato-031 p4). Using it as a cap on the *daily* tuber share is a model construction. Reword the `resources_v2.cpp` comment to match.

**F5.** Put the independent count first in the report headline and the audit status note. Make 333 / 385 the secondary figure.

**F6.** Bring the T16 rise-rule code and amendment A1 into agreement: either drop `d > 60` or state both conditions in A1.

**F7.** Add a [D] record (or a named constant with its flag) for the golden-angle sympodium azimuth. Regenerate the v2 candidate hashes from a clean committed build so the stamp is not `-dirty`. The hashes themselves are unchanged.

**Non-blocking:**

- The S canopy stays frozen green after the single harvest and after rx958's last truss.
- T12la relies on [E] SLA–PAR thresholds.
- Versioned specs without `model_profile` default to v2. This is pre-existing and was accepted in the first review.
