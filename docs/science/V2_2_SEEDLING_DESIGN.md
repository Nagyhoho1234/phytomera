# CropSim v2.2 design memo: tomato S seedling (leaf initiation, finite cotyledons)

Status: DESIGN (planner memo, 2026-12-04). No code. Supersedes the N1 part of the v2.1 candidate
(`worktree-agent-ac995e32760b47df4`, commits `cea5c9c`, `c186ec6`), which failed two independent reviews
(`docs/science/V2_1_REVIEW.md`, `V2_1_REVIEW_2.md` on that branch). N4 (potato stems) is not covered here; the second review
recommends adopting it on its own. v2.2 is built on main, after the N4 decision, with the v2.1 N1 hunk and the record
`seedling_leaf_area_relative_growth_rate_per_day` removed (not stacked).

Read with: `docs/REBASELINE_2026-12.md` (sections 3, 4.1, 9), `docs/science/TRACK_E_REVIEW_3.md` (N1),
`core/src/sim/development_v2.cpp`, `core/src/sim/resources_v2.cpp`, `core/src/sim/geometry.cpp`,
`data/crops/tomato/tomato.yaml` (`phenology.simulation_v2`, `clocks`).

## 0. Summary

- **Diagnosis: confirmed, with one correction.** The missing mechanism is leaf initiation plus a finite cotyledon. The
  correction is that the 270 degCd lag is not wrong. It is applied to the wrong event. tomato-038 counts a leaf only
  once it is at least 5 cm long (map lines 87 and 124; p11 Fig. 6A, "simulated first leaf (>=5 cm) about 270 degCd", L?).
  v2 uses that count time as the birth of the leaf organ and the start of its sink. The leaf really exists, and grows, for
  about seven plastochrons before it reaches 5 cm.
- **Mechanism.** Each true leaf is born at **initiation** on the template `leaf_initiation` clock (3 x the de Koning truss
  rate, tomato-056 p31, p47), from emergence, with base 4 C. It is **counted** (leaf count, truss node, B/F drawing) at
  the unchanged v2 appearance counter, which stays gated by the 270 degCd lag. From initiation, the young leaf is a sink.
  Its potential is the **mapped TOMSIM per-phytomer curve** (Richards, tomato-072 p190, x 2.96/3, p152-153 and p191),
  evaluated on its sigmoid tail before stage 0. The stage starts at s_init = -0.286 at initiation and passes 0 at the
  count (20 C). This keeps the TOMSIM stage at the count equal to v2, which matches TOMSIM's own initial stages
  (tomato-072 p192). The cotyledons keep the finite v2 expansion potential: no sink after expansion, and an area that
  never exceeds the template blade.
- **No new fitted rate.** The A2-006 seedling RGR is no longer a parameter. It becomes a validation check. The Richards tail
  implies a per-leaf potential relative growth of 0.17-0.21 d-1 (0.010-0.013 per degCd, base 4) at 20 C in the uncounted
  window. That covers A2-006 p20 (0.196-0.242 d-1, realised) and tomato-048 p3 (0.16-0.18 d-1 at 22 C, realised). The
  rate follows the fruit-development clock, so it scales with temperature (review 2, item c).
- **Prediction** (planning model, section 3): no zero-assimilation weeks at 16, 20 and 24 C. The cotyledon pair is
  0.6-1.2 cm2, no longer 17-78 cm2. At 270 degCd there are 3-5 true leaves of at least 1 cm. T3 is about like the v2.1
  seedling. T4b/T4c S still fail. T12dm loses its v2.1 gain, because the seedling is light-responsive again.
- **Re-calibration: not required by the mechanism. The [C] basis is still broken.** Counted appearance, truss nodes and
  anthesis days stay identical to v2 (an acceptance test), so `anthesis_delay_days` needs no re-derivation for timing.
  T4b/T4c S fail for the reason v2.1 exposed: a conflict between the T3 source (tomato-038, high light) and the T4 source
  (tomato-072 Table 3, transplants raised at low light). Refitting the delay to T4b/T4c would be calibration against a
  benchmark that does not match the scenario, so it is not allowed. The `[C]` note must be rewritten, and the probe re-run.

## 1. Diagnosis check

### 1.1 What v2 does (code)

- `development_v2.cpp`: the leaf counter `leaf_progress` advances at 3 x FR (`truss_appearance` clock, de Koning
  ln T law) only after `opening.leaf_thermal_time >= first_leaf_delay_degC_day` (270). Leaf n, its internode and (at node
  9, 12, ...) the truss are **created** when the counter passes n. Before that, the only aboveground organs are two
  cotyledons (2.5 x 1.2 cm each, template full blade 3.9 cm2 for the pair).
- `resources_v2.cpp`: a tomato leaf's sink is 2.96/3 x the Richards rate at its stage `o.maturity`, which starts at 0
  at creation. Cotyledon demand is the template expansion increment x reference LMA. It is finite, and ends after
  `cotyledon_expansion_days` (4 reference days = 64 degCd). Root demand is 0.15 x the aboveground demand. So from about
  day 11 to leaf 1 (day 26 at 20 C) the total demand is zero. The free reserve then reaches 30% of 3.2 mg leaf DM, and
  gross assimilation is cut to zero for 10-19 days (T15 x 13, T3@440/690).
- B/F (`carbon_enabled_` false) create the same organs at the same counter. A B/F leaf is born at f = 0.03 of its
  ranked blade length, about 1 cm. **B/F does not initiate leaves before the count.** Their leaf potentials, internode
  elongation (tomato-038 p8, p10 logistic in thermal time since appearance) and senescence all run from the count.

### 1.2 Is the diagnosis right?

| Claim | Verdict | Evidence |
|---|---|---|
| A true-leaf sink is missing between cotyledon expansion and the count of leaf 1 | **Yes.** It is the whole cause of the stall | code above; v2 T15 x 13; the reserve bound binds only because demand is 0 |
| Leaves exist and grow from emergence, well before the 270 degCd count | **Yes** | tomato-038 counts leaves >= 5 cm (map l.87, l.124). A2-006 p4/p20: 3-5 true leaves about 14 d after cotyledon unfolding at 26/20 C (about 270 degCd base 4), so several leaves are visible by the time tomato-038 counts its first. tomato-060 p3: 5.0-5.3 leaves at 21 d. tomato-048 p5 Table 4: primordium initiation 0.61-0.87 d-1 at 22/22 C, against 0.31-0.46 d-1 for leaves passing 30 mm. tomato-072 p25: truss 1 is fixed 10-14 d after cotyledon expansion (Dieleman & Heuvelink), when leaves 1-9 are already initiated |
| The 270 degCd lag is wrong and should go | **No.** It is a count threshold, not a birth time | It is in-sample for T1 (tomato-038 p11). Seven plastochrons x 38.5 degCd (tomato-038 phyllochron) is about 270 degCd, the usual number of unexpanded leaves inside a tomato apex. Removing or shortening it (audit [D] 210) moves leaf count, truss nodes and anthesis in F/B/S |
| The cotyledons need a finite mature size | **Yes, and v2 already has one.** v2.1 broke it | v2 cotyledon pair 1.05 cm2 (carbon-built, seed-limited), inside A2-006 p20 0.91-2.17 cm2 at unfolding. v2.1 gave 17 cm2 (20 C) and 78 cm2 (16 C) |
| A per-day seedling RGR on any organ is a defensible sink | **No** | The per-day rate runs over a thermal-time window, which gives the 16 C artefact (review 2). A2-006 measures a realised, light-limited canopy rate, not a potential |

So the coordinator's diagnosis holds. The refinement: **keep the lag as the count rule, move the birth and the sink to
initiation.** This also answers review 2 (b): leaves are created at initiation and counted once they pass the
tomato-038 visibility threshold.

## 2. Mechanism (tomato, S profile; F/B unchanged)

### 2.1 Leaf initiation (development_v2.cpp, S only)

- New continuation counter `leaf_initiation_progress`, `I(t)`. `I = 0` at emergence. Each day from emergence it adds the
  **same rate expression as v2's counted leaf rate**, 3 x FR(T, A) (`leaf_initiation` clock `factor_of_truss_rate` 3,
  tomato-056 p31; FR = -0.296 + 0.1454 ln T - 0.0010 A, tomato-056 p31/p47; A from the same truss-number expression
  as v2). It is **not gated** by the 270 degCd lag, and it stops under the same conditions as v2 (topping cap, maturity,
  topped shoot, `shoot_cessation_day`, `max_leaf_count`).
- When `floor(I)` passes n, S creates leaf n and its internode as **uncounted** organs (new organ fields
  `counted = false`, `initiation_tt`, `count_tt`). The internode has zero length (a = b = current shoot tip). The leaf
  blade direction and ranked template length are those that v2 computes for rank n (same `angle`, same random keys
  stream 1/2, n), so the counted leaf ends up with exactly the B/F pose.
- **Count.** The v2 counter `leaf_progress` is unchanged, including its 270 degCd gate. When it passes n, uncounted leaf n
  becomes counted (`counted = true`, `count_tt`). From then on S treats it as v2 treats a newly appeared leaf: the
  internode gets the logistic length `l0 = logistic_length(n, 0)`, and elongation and the
  `thermal_age`-based rules (expansion f, senescence, picking) use the thermal age **since the count** (new field, or
  `thermal_age` reset at count with `initiation_tt` kept separately). The truss at node n (n = 9, 12, ...) is created at
  the count, as in v2. `leaf_count` = counted leaves (unchanged metric).
- Under constant temperature, every leaf stays uncounted for L = 270 degCd. This holds by construction (I starts at 0, so
  I and the gated counter use the same rate law and differ by the gate). Under daily weather the two rates are taken at
  different dates, so the uncounted duration varies a little around L. That is accepted and reported.
- B and F: **no change, bit-identical** (decision D1 below). The S topology = the B/F topology plus the uncounted leaves and
  zero-length internodes at the apex. Organ ids in S therefore differ from B/F after emergence. Cross-variant
  comparison must key on (type, rank), not id (acceptance A6).

### 2.2 Sink of a young leaf (resources_v2.cpp)

- Stage. At initiation, `o.maturity = s_init`. It advances every day at the fruit-development rate 1/P_fruit(T) (v2 rule,
  `fruit_period_de_koning` clock, tomato-056 p57), **from initiation**, with no reset at the count.
  s_init = -L / ((T_ref - T_b) x P_fruit(T_ref)) = -270 / (16 x 59) = **-0.286** [D, derived: s = 0 at the count at 20 C].
  At constant 16 C and 24 C the stage at the count is +0.03 and -0.01 (P_fruit clamps at the table ends 17/23 C). That
  is small, and the acceptance criteria report it.
- Potential. The per-phytomer potential = (2.96/3) x Richards(s), split leaf:stem = 7:3, the stem part to the
  leaf's own internode (all v2). The **only formula change**: `richards_rate` is evaluated for s in [s_init, 1) instead
  of [0, 1). It is the same mapped equation (tomato-072 p190 eqn 5) on its own lower tail [D: domain extension].
  For s well below c (0.278) the rate is close to an exponential in stage. The local relative rate,
  b(-1 + (d/(d-1)) q) with q = e^-u / (1 + e^-u), is 12.6 per unit stage at s = -0.286 and 9.8 at s = 0. That is
  **0.21 to 0.17 d-1 at 20 C (0.013-0.010 per degCd base 4)**, 0.17-0.14 d-1 at 16 C and 0.26-0.20 d-1 at 24 C. At
  initiation the potential of one phytomer is about 0.5 mg d-1 (leaf 0.35); at the count it is 12.9 mg d-1 (v2 value).
- Why the tail and not a new rate. It is mapped (eqn 5). It has no free constant except the origin, which is fixed by
  the mapped lag. It is temperature-scaled by an existing clock. It joins the v2 TOMSIM stage continuously at the count.
  It also reproduces TOMSIM's own stage bookkeeping. With the stage at 0 at the count, the mean stages of units 1/2/3 at
  first anthesis (about 800 degCd at 20 C) are about 0.36 / 0.12 / 0.02. TOMSIM uses 0.38 / 0.25 / 0.13
  (tomato-072 p192, "+-50% hardly changed results"). Starting the stage at 0 at **initiation** instead would give about
  0.65 / 0.41 / 0.31, and 12.9 mg d-1 from the first day on each primordium, which starves the cotyledons (first-review
  failure mode). That option is rejected.
- Validation, not parameters: A2-006 p20 (canopy 0.196-0.242 d-1 over 14 d to 3-5 true leaves, 26/20 C, low light),
  tomato-048 p3 Table 2 (total leaf-area relative increase 0.16-0.18 d-1 at 22/22 C, 0.06-0.11 at 14/14 C). These are
  realised, carbon-limited rates. The per-leaf potential of 0.17-0.21 d-1 is of the same size. The canopy demand grows
  faster, because new leaves keep being initiated. So the seedling is source-limited at 20-24 C and stays light-responsive.

### 2.3 Cotyledons: finite size and lifetime

- Potential: unchanged from v2, the template blade expansion (f from 0.2 to 1 over `cotyledon_expansion_days` 4 x 16 degCd)
  x the reference LMA [E]. The sink ends at the end of expansion. **No other cotyledon sink exists** (the v2.1 record is removed).
- New hard bound [D]: the S cotyledon area never exceeds its template full blade (3.9 cm2 per pair). Carbon x SLA(light) can
  exceed the potential area by up to SLA/(1/LMA_ref) = 1.10 at PAR 6. Any excess goes to the free reserve, not to the area,
  so the mass balance still closes. The expected carbon-built pair is 0.6-1.2 cm2 (seed-limited). Corpus range at
  unfolding: 0.91-2.17 cm2 projected (A2-006 p20). There is no mapped tomato cotyledon mass or area in either PARAMETER_TABLE.
- Lifetime: as v2, the generic thermal leaf lifespan (`leaf_senescence_days` 80, `_with_picking` 200, `leaf_decline_days`
  30, all [E]). No tomato cotyledon lifespan is mapped [?]. Cotyledons are never picked (picking is rank-based on counted
  leaves).
- B/F cotyledons: unchanged (3.9 cm2 template). The gap to the corpus (0.9-2.2 cm2) is recorded as a known B/F
  geometry difference, not fixed here (it would change B/F goldens).

### 2.4 Interactions

| Item | v2.2 behaviour |
|---|---|
| TOMSIM vegetative-unit sink (2.96) | Same ratio and per-phytomer split. The unit now has a pre-count tail. The first-unit 2.5x multiplier (p192) stays unapplied, as in v2 |
| Leaf:stem 7:3 | Unchanged. The stem share of an uncounted leaf is stored on its zero-length internode (S stem DM is carbon, not geometry). At the count the internode takes its v2 geometry. T6 (stem DM per metre) is read from day 100 on, so it is unaffected |
| Root 0.15 rule | Unchanged. 0.15 x (leaf + stem + cotyledon demand), now non-zero throughout. The planning model gives root:shoot 0.15 at all seedling dates (v2.1 first candidate: 6) |
| Reserve cap (30% leaf DM) | Unchanged. Uncounted leaves and cotyledons count as leaf DM. With demand always > 0, the cap cuts assimilation only in sink-limited spells (16 C, PAR 6, predicted R 0.94-1.0 around days 14-21). It never cuts to zero |
| SLA | Unchanged: carbon x SLA(PAR) for uncounted leaves as for all leaves |
| Interception | Every live S leaf and cotyledon area counts, counted or not (they are real, visible leaves under 5 cm) |
| Fruit set (FLPT = 7.1 + 0.37 VW) | Unchanged rule. VW is larger, because the units are heavier at anthesis. More fruits per truss, up to the 10 cap |
| Leaf picking, senescence | Ages from the count (v2 behaviour) [D]. Uncounted leaves are at the top and are never picked |
| Drawing and export (`geometry.cpp`) | **Drawn area must equal exported area.** S `growth` = sqrt(area / full blade) **without the 2x length clamp** for tomato S leaves and cotyledons [D]. If a clamp is kept for display, the excess must be exported as `unplaced_leaf_area_m2` (E5 precedent) and must be zero in the seedling window. Uncounted leaves are drawn at their carbon-built size at the shoot tip |
| Frames, metrics | New v2 frame fields `counted`, `initiation_tt` per leaf, and per day `initiated_leaf_count`, `uncounted_leaf_area_m2`. `leaf_count` keeps its meaning (counted, tomato-038 rule). Dataset/UI label: "leaves >= 5 cm (counted)". Additive only. v1 frames untouched |

### 2.5 Decisions recorded

- D1 [D] Uncounted leaves exist in S only. B/F leaf potentials are defined from the count (the rule T1/T2/T4 B were
  scored on), so F/B stay bit-identical. Alternative considered: zero-area uncounted organs in F/B as well (one topology).
  Rejected because it changes F/B hashes and exports without changing any F/B quantity.
- D2 [D] The initiation counter uses the counted-leaf rate law with I(emergence) = 0, so that the uncounted duration equals
  the mapped lag L. Alternative considered: Paul's seedling initiation rate (tomato-048 p5, about 0.040 primordia per degCd
  base 4, 1.5-1.9x the visible rate) up to truss-1 initiation, then 3 x FR. Not chosen as default: combined with the 270
  degCd count it shortens the counted phyllochron below tomato-038's 38.9 degCd (Fig. 6A) and moves anthesis. It is kept as
  sensitivity S2 (section 6). Consequence of D2: leaf 9 is initiated at about 304 degCd (19 d after emergence at 20 C),
  later than the Dieleman & Heuvelink window of 10-14 d (tomato-072 p25). Disclose this.
- D3 [D] TOMSIM stage origin s_init = -L/((T_ref - T_b) P_fruit(T_ref)) at initiation, no reset at the count;
  `richards_rate` domain [s_init, 1).
- D4 [D] S cotyledon area <= template full blade. The excess carbon stays in the free reserve.
- D5 [D] No display clamp for tomato S leaf area (or the excess is exported, see 2.4).
- D6 [D] Ages for internode elongation, leaf expansion, senescence and picking run from the count.

## 3. Parameters and provenance

No value below was chosen with a benchmark in view. The only new numerical record is derived from mapped values by a [D] rule.

| Record (tomato `simulation_v2`) | Value | Provenance |
|---|---|---|
| `leaf_initiation_from_emergence` (switch) | true | [D] D1-D2; absent = v2 behaviour (maize, potato) |
| leaf initiation rate | 3 x FR(T, A) | [M] tomato-056 p31 ("leaf initiation is three times the truss rate"), p47; existing clock `leaf_initiation` |
| FR coefficients a, b, c | -0.296, 0.1454, -0.0010 | [M] tomato-056 p31, p47 (template). TOMSIM uses a = -0.2903 (tomato-072 p189); the template value is kept |
| base temperature | 4 C | [M] tomato-038 p5 (Table S1, Merlice) |
| count lag L (`first_leaf_delay_degC_day`) | 270 degCd | [M, L?] tomato-038 p11 Fig. 6A, simulated first leaf >= 5 cm. **Reinterpreted [D]** as initiation-to-count for every leaf. Plausibility: 7 plastochrons x 38.5 degCd (tomato-038 p5/p8/p14) |
| `leaf_initiation_stage_offset` s_init | -0.286 | [D derived] -270 / (16 x 59). P_fruit(20 C) = 59 d interpolated from 62/56 d at 19/21 C (tomato-056 p57); T_ref 20 C (`thermal_reference_temp_degC` [D]) |
| Richards a, b, c, d | 0.138 g, 4.34, 0.278, 1.31 | [M] tomato-072 p190 eqn 5. Lower-tail use [D] D3 |
| unit : fruit sink ratio, per phytomer | 2.96, /3 | [M] tomato-072 p152-153, p191 [D split, v2] |
| leaf : stem | 7 : 3 | [M] tomato-072 p33 (tomato-056 p137) |
| root fraction of aboveground vegetative sink | 0.15 | [M] tomato-072 p238 |
| reserve bound | 0.30 of leaf DM | [M] tomato-065 p3; tomato-072 p195 |
| SLA high / low light | 245 [E within M] / 400 [M] cm2 g-1; thresholds 3 / 10 MJ [E] | tomato-072 p31; tomato-017 p5 (unchanged) |
| cotyledon full blade | 2 x 2.5 x 1.2 cm x 0.65 = 3.9 cm2 | [E] template geometry (development_v2.cpp emergence block). Corpus check A2-006 p20: 0.91-2.17 cm2 at unfolding |
| `cotyledon_expansion_days` | 4 (reference days) | [E] (default parameter; add it as an explicit `simulation_v2` record with this note) |
| cotyledon lifespan | generic leaf lifespan | [E]; tomato cotyledon lifespan [?] |
| seed reserve, release | 3 mg; 0.15 d-1 | [E]; [E transfer] maize-009 p4 (unchanged) |

Validation-only sources (diagnostic report, section 5; no windows):

| Source | Quantity | Use |
|---|---|---|
| A2-006 p4, p20 (evidence brief, adoption check pending) | 3-5 true leaves and canopy 0.91-2.17 -> 15.9-72.6 cm2 over 14 d from cotyledon unfolding, 26/20 C; RGR 0.196-0.242 d-1 | leaves >= 1 cm and canopy area at 270 degCd; cotyledon pair size |
| tomato-048 p3 Table 2; p5 Table 4 | leaf-area relative increase 0.16-0.18 d-1 (22/22 C), 0.06-0.11 (14/14 C); primordium initiation 0.61-0.87 vs visible 0.31-0.46 d-1 (22 C) | seedling RGR at 16/24 C; uncounted stock vs Paul |
| tomato-060 p3 Table 1 | 5.0-5.3 leaves, largest leaf 12.8-15.3 cm, at 21 d (plug seedlings) | leaf number and size, day 21 |
| tomato-053 p4 Table 3 | leaf DM 234 mg at 30 d after sowing (16 C minimum) | seedling mass, cool case |
| tomato-072 p25 | truss 1 fixed 10-14 d after cotyledon expansion | leaf-9 initiation date (D2 disclosure) |
| tomato-072 p191-192 | unit growth starts about 3 weeks before its truss; stages 0.38/0.25/0.13 at first anthesis | stage bookkeeping (section 2.2) |

## 4. Predicted effects

### 4.1 Planning model

A 150-line toy of the S seedling budget (scratch only, not committed). It uses the same supply, cotyledon, TOMSIM, root,
reserve and SLA rules as `resources_v2.cpp`, with no fruits and no senescence. Checked against v2 at 20 C, PAR 6: 15 zero
days (code: 14), T3@440 0.031 g (code: 0.048), T3@690 0.95 g (code: 1.35). **The toy is low by a factor of 0.6-0.7.** Its
v2.2 numbers below are planning estimates with about +-50% uncertainty, not results.

| Run (calypso-like) | Zero-assimilation days | Cotyledon pair (cm2) | At 270 degCd: leaves initiated / >= 1 cm / counted | At 270 degCd: DM (mg), LA (cm2) | DM at 440 / 690 / 800 degCd (g) | Seedling R (d14-21) |
|---|---|---|---|---|---|---|
| v2, 20 C, PAR 6 | 15 | 0.72 | 0 / 0 / 0 | 3.6, 0.7 | 0.03 / 0.95 / 3.3 | 0 (stalled) |
| v2.2, 20 C, PAR 6 | 1 | 0.66 | 7 / 5 / 0 | 64, 13 | 0.67 / 9.9 / 18.3 | 0.42-0.48 |
| v2.2, 20 C, PAR 3 | 1 | 0.65 | 7 / 3 / 0 | 20, 5 | 0.09 / 0.73 / 1.6 | 0.07-0.11 |
| v2.2, 16 C, PAR 6 | 1 | 1.20 | 7 / 6 / 0 | 190, 40 | 1.9 / 16.8 / 31.6 | 0.94-1.0 |
| v2.2, 24 C, PAR 6 | 1 | 0.62 | 6 / 3-4 / 0 | 26-33, 6-7 | 0.18 / 2.8 / 7.7 | 0.25 |

The planning model reproduces review 2 (a) without a cap doing the work: the cotyledons stay at their seed-limited size, and
the true leaves carry the growth. Largest leaf at day 21 after emergence: about 5 cm in the toy, against 12.8-15.3 cm
in tomato-060. That source used hot greenhouse days, and the template leaf area/length^2 of 0.41 is high for a compound
leaf. Report it, do not fix it. The 16 C seedling is bigger per degCd (more light-days per degCd) and becomes briefly
sink-limited. The 78 cm2 cotyledon artefact cannot occur.

### 4.2 Benchmarks (S unless stated; F/B identical to v2 by construction)

| Check (category) | v2 | v2.1 reworked | v2.2 predicted | Why |
|---|---|---|---|---|
| T15 nominal/cool/warm x 13 (independent, no literature number) | fail | pass | **pass** | Demand > 0 every day; only the emergence day has no assimilation |
| T3@440 / @690 x 5 (in-sample) | 0.05 / 1.35 g fail | 0.67 / 9.4 g pass | **pass likely** (0.5-1.5 / 7-20 g) | Same order as v2.1; partition now 61% leaf, 26% stem, 13% root instead of 87% cotyledon. Lower leaf-area ratio, but source-limited growth, not capped |
| T3@1035 (in-sample) | 42.9 pass | 61.6 pass | pass (45-90 g) | Window 25-150 |
| T1, T2, T4a (in-sample / [C]) | pass | pass | **unchanged** | Count clock, truss nodes and internode geometry identical to v2 (acceptance A4) |
| T4b S x 5 ([C]) | pass (0.075-0.111 m2) | fail (0.37-0.39) | **fail** (0.25-0.45 m2) | Bigger plant at an unchanged anthesis day. T3/T4 source conflict (section 4.3) |
| T4c S x 5 ([C]) | pass (3.7-5.5 g) | fail (18-19 g) | **fail** (12-25 g) | As T4b |
| T8a (independent) | pass (0.13) | pass | pass | Root share at anthesis set by the 0.15 rule |
| T8b S x 5 (independent, literature) | pass 0.092 | 3 fail at 0.1004 | **edge, 0.095-0.105** | Larger vegetative crop after the first harvest. Both are already 1.5-2.5x the 4-6% literature value (tomato-072 p115/p134; tomato-056 p16). Not a meaningful signal |
| T12dm@d120 / @end x 10 (independent, literature; flagged for redefinition) | 2 / 10 | 9 / 10 | **likely about 2 / 10** (ratio about 0.2-0.35 at d120) | The seedling is source-limited and light-responsive again (toy: PAR 3 / PAR 6 = 0.13 at 440 degCd). The v2.1 gain came from a light-insensitive capped sink (review 2 section 4) |
| T12la (independent) | pass | pass | probably pass, may weaken | Peak LA ratio |
| T13dm x 5 (independent, literature) | fail 1.57-1.85 | fail 1.73-1.96 | **improves, may pass** (<= 1.5) | v2 stalled the 16 C seedling longest (20 days in the toy). v2.2 removes the stall, and the 16 C seedling gains most |
| T13la (independent) | mostly pass | pass | pass | |
| T14 x 5 (independent, no literature number) | fail 0.30 | pass | **probably fail again** | The stress multiplier now compounds through a source-limited seedling |
| T5max, T11 (independent) | fail | fail, further out | fail, about as v2.1 | Sink-limited young crop (TOMSIM unit, SLA, RUE-LAI); not addressed here |
| T9, T10 | pass | pass | pass expected; re-probe T9 | More fruits per truss (larger VW) |
| T16 nominal/warm | fail | partial pass | re-measure | Smooth pre-count growth; the canopy-phase rise rule is unchanged |
| maize, potato (all) | | | **bit-identical** | Out of scope (section 7) |

Counts (predicted, literature-backed independent, T14-T16 excluded): with T12dm **106-111 / 140** (v2 109, v2.1 113);
without T12dm **104-109 / 130** (v2 107, v2.1 104); without T12dm and C1, report as well. The honest expectation is that
v2.2 roughly returns to the v2 literature-backed count. The gain is structural (T15, T3, a real seedling), not in
literature-backed agreement. Calibrated: about 32-34 / 54, pending the probe.

### 4.3 Anthesis delay [C]: re-derive or not?

- v2.2 does not move counted appearance, truss creation, the flowering-day gate or the inflorescence age. **The first
  anthesis day is identical to v2** (calypso day 57 = 800 degCd, merlice day 55). This is acceptance test A4 at 16/20/24 C,
  for all five parameter sets. T4a (leaf number at anthesis), the timing benchmark the 12 d was meant to match, is unchanged.
- T4b/T4c S fail because the plant is heavier at that day. Review 2 showed this is a conflict between sources: the merlice
  trajectory (tomato-038 p11, LED + CO2: 14.8 g at 690 degCd) against tomato-072 Table 3 (p25: 1.42-8.21 g, transplants
  raised in winter at low light, 35-70 d from sowing). The harness runs both at PAR 6 MJ m-2 d-1. In that environment no
  anthesis delay passes T3 and T4c together without moving anthesis below the T4a range. **A refit against T4b/T4c would
  be a [C] value chosen to pass a benchmark that does not match the scenario. Do not do it.**
- Required in v2.2:
  1. Rewrite the `anthesis_delay_days` note. It was [C] against T4a/T4b/T4c. Since v2.1/v2.2, T4b/T4c S no longer pass.
     The value is retained, not refitted. It is supported by T4a only, plus the days-to-first-anthesis check below.
  2. Re-run `tests/plausibility/probe_calibration.py` and update `CALIBRATED_KEYS` from its output. Do not edit the list by hand.
  3. Add a **pre-registered timing check**, recorded before the run, as a report line (not a window change): days from
     sowing to first anthesis at the nominal scenario against tomato-060 p3 (39.0-44.4 d from germination),
     tomato-028 p4 (57-62 d) and tomato-072 p25 (35-70 d after sowing). v2 = 57 d, inside.
- Separate decision (not v2.2): redefine T4b/T4c on a scenario that matches tomato-072 Table 3 raising (winter light, 35-70
  d), pre-registered like T12dm. **Re-calibration becomes unavoidable only if T4b/T4c are to count as calibrated passes
  again.** Then the delay must be re-derived against timing (T4a plus the check above), never against mass.

## 5. Implementation brief (Sonnet)

### 5.1 Branch and owned paths

Branch `track-e/v22-seedling` from main after the N4 decision. Do not branch from `worktree-agent-ac995e32760b47df4`. Build
through the ASCII junction (`E:\cropsim` or `C:\cropsim_work\...`), Release, `msvc` preset, rule 8 (no dialogs, logs in
`out/logs/v22_*.log`).

| Owned | Change |
|---|---|
| `core/include/cropsim/sim/simulation.hpp` (`struct Organ`), continuation state | fields `counted`, `initiation_tt`, `count_tt`; continuation `leaf_initiation_progress`. Defaults keep v1/v2 behaviour |
| `core/src/sim/development_v2.cpp` | section 2.1: S-only initiation counter and uncounted organs, count-time hand-over, ages from count, zero-length uncounted internodes; header comment |
| `core/src/sim/resources_v2.cpp` | section 2.2: s_init at initiation, Richards domain [s_init, 1), cotyledon area bound D4, display rule D5; header comment |
| `core/src/sim/state.cpp` (or wherever v2 frame fields are written) | additive frame and metric fields (2.4) |
| `data/crops/tomato/tomato.yaml` `phenology.simulation_v2` | new records (section 3) with full notes; rewrite the `first_leaf_delay_degC_day` note (count lag, D2) and the `anthesis_delay_days` note (4.3); explicit `cotyledon_expansion_days`; remove the v2.1 record if present |
| `tests/cpp/sim/test_seedling_v22.cpp` (new) | A1-A9 |
| `tests/plausibility/seedling_report.py` (new), `plausibility_lib.py` (report fields only), `known_failures.py` | diagnostics; failures/xfails with sourced reasons; **no window changes** |
| `tests/data/single_plant/baseline/daily-hashes-msvc-v2.2-candidate.json` | candidate hashes, status "candidate, not adopted" |
| `docs/REBASELINE_2026-12.md` section 10 | change log, counts, probe, seedling report |

Not owned: v1 code and goldens, the promoted v2 goldens, maize/potato templates, `core/models/**`, W4 kernels, Unity, dataset.

### 5.2 Tests to add (`test_seedling_v22.cpp`, plus pytest where noted)

Runs: tomato calypso and merlice S at 16, 20 and 24 C x PAR 3 and 6, plus the nominal season run.

- **A1 Liveness.** Days with `assimilated_dry_g` increment = 0 after emergence: at most 1 (the emergence day), in every run.
- **A2 Finite cotyledons.** Pair area <= 3.9 cm2 (template full blade) on every day. Cotyledon dry mass non-decreasing
  only until expansion ends (64 degCd), then constant except for senescence. At 16 C explicitly (the review 2 case):
  pair area <= 3.9 cm2 and no growth after 64 degCd. Report the pair against A2-006 0.91-2.17 cm2 (diagnostic).
- **A3 Drawn = exported.** For every tomato S leaf and cotyledon, every day: `growth^2 x full blade = area` within 1e-9
  relative (or the exported `unplaced_leaf_area_m2` equals the difference, and is 0 from emergence to first anthesis).
  Sum over the plant = `live_leaf_area`. At 16, 20 and 24 C.
- **A4 Timing identity.** For each paramset and 16/20/24 C: `leaf_count`, the day of each `truss_initiation` and `anthesis`
  event, and `flowering_day` equal the v2 S run and the v2.2 B run.
- **A5 B/F identity.** Tomato F/B, maize F/B/S and potato F/B/S daily hashes equal the promoted files (pytest
  `test_model_version_2_golden_hashes`). Only tomato S may change.
- **A6 Pose identity.** At days 30, 60 and 120, every counted S leaf has the same insertion point and blade direction
  (within 1e-9 m) as the B leaf of the same rank. Match on (type, rank), not id.
- **A7 Uncounted organs.** Uncounted internodes have zero length. At constant 20 C every leaf's uncounted duration is
  270 degCd +- one day's thermal time. Stage at the count is within +-0.05 of 0 at 16, 20 and 24 C.
- **A8 Conservation and determinism.** Closure identity within 1e-12 in every S run; two runs with the same seed are
  byte-identical.
- **A9 Root partition.** Root:shoot between 0.10 and 0.20 on every day from emergence to first anthesis (the mapped
  0.15 rule; guards against a self-feeding root).

`seedling_report.py` (report, no pass/fail): at 270 degCd and at days 14, 21 and 30 after emergence, for 16/20/24 C and
PAR 3/6. Columns: cotyledon area, leaves initiated, leaves >= 1 cm and >= 5 cm (length from area via the template
shape), counted leaves, largest leaf length, true-leaf area, drawn vs exported area, R, free reserve, zero-assimilation
days, root:shoot, stage at count. Corpus columns as in section 3.

### 5.3 Golden and candidate handling

1. Code and template first, on a clean commit. Then `capture_baseline_v2.py <exe> --output
   daily-hashes-msvc-v2.2-candidate.json` from that clean commit (`git_dirty` false). Fix the script so that a candidate
   file says `"status": "candidate, not adopted"` (review 2, section 4).
2. Expected diff against the promoted file: tomato S only (all five paramsets in the suite; one golden series). Anything
   else is a bug.
3. Promoted v2 (or v2 + N4) and v1 goldens are not touched. `test_model_version_2_golden_hashes` fails for exactly tomato S
   until adoption.
4. Adoption is a separate re-baseline entry: promote, update the test, write the release note, and regenerate the tomato
   dataset only then.

### 5.4 Reporting (REBASELINE section 10)

Lead with the literature-backed independent count, then: **with and without T12dm**, without C1, full independent,
in-sample, calibrated (after the probe), all checks. Give a flip table against v2 and against v2.1. Disclose the
seedling report at 16/20/24 C, D2 (leaf-9 initiation later than tomato-072 p25), the toy-vs-code differences and
sensitivities S1-S3 (section 6). State any T12dm or T14 gain or loss, with its cause.

### 5.5 Acceptance criteria for the independent review

Pass requires all of:

1. A1-A9 pass (A2 and A3 at 16 C explicitly). ctest, template check (0 errors/warnings), pytest with only the expected
   tomato-S golden failures, plausibility suite with strict xfails and no XPASS.
2. Every new record has a source map id and physical page, or [E]/[D] with reasoning. The value notes contain no
   benchmark-driven wording. `anthesis_delay_days` and `first_leaf_delay_degC_day` notes rewritten (4.3, D2).
3. No benchmark window changed. No [C] value changed. Probe re-run and `CALIBRATED_KEYS` updated from its output.
4. Cotyledon pair at 16/20/24 C <= 3.9 cm2. True-leaf area > cotyledon area by 270 degCd at 20 C, PAR 6.
5. Sensitivity S1 (L = 210 vs 270, s_init re-derived) and S2 (Paul initiation) reported. No pass/fail outcome may depend
   on choosing between the S1 values if the report claims robustness.
6. Counts reported as in 5.4, reproduced by the reviewer from a clean build.

## 6. Risks and fallbacks

| Risk | Signal | Response |
|---|---|---|
| The pre-count tail competes with cotyledon expansion, and the pair falls below the A2-006 range (toy: 0.66 against 0.72 cm2 in v2, -8%) | pair < 0.9 cm2 at 20 C | Fallback F1 [D]: the propagule release serves the cotyledon demand first (epigeal cotyledon expansion is reserve-fed), then the common pool. No new number |
| The Richards tail is used outside TOMSIM's validated domain (TOMSIM starts at anthesis, p192) | reviewer objection | It is a [D] domain extension of a mapped curve. The consistency checks (p192 stages; A2-006 and tomato-048 RGR) are the evidence. If rejected: F2, the LINTUL-type juvenile exponential sink, r = 0.012 per degCd ([E transfer] potato-033 p40 Table 2.3, Eq. 2.4; tomato support A2-006 LR about 0.0124 at base 4). It is distributed over uncounted leaves by age, with TOMSIM taking over at the count. Its cost: sink-limited at PAR 6, near light-insensitive (the v2.1 T12 issue) |
| Seedling too large or too small against T3 | T3@440/690 outside the window | Do not tune. Report S1 (L 210, the audit [D] value) as a pre-registered sensitivity. If T3 still fails, list it as a known failure with this memo's reasons |
| 16 C seedling sink-limited for one to two weeks (reserve at bound) | R = 1, reserve at 30% | Accepted physiology (cold sink limitation). T15 must still pass. Report it |
| S organ ids differ from B/F | consumers keyed by id (Unity comparison, dataset) | A6 keys on rank. Check the Unity comparison and the dataset join keys before adoption. Label uncounted leaves in exports |
| Weather-driven runs: the uncounted duration and stage at the count drift from 270 degCd / 0 | A7 report under the scenario pack | Accepted [D]. Report the range |
| Unclamped S leaves become very long in the drawing (sink-limited young crop, T5max) | max `growth` > 2 | Draw them truthfully (D5), or export the unplaced area. Never let drawn and exported disagree silently |
| T12dm, T14 regress against v2.1 | counts | Expected and explained (4.2). T12dm redefinition is a separate pre-registered decision |
| Fruit set rises (heavier units) and shifts T9-T11 | flips | Report. No change to the fruit-set rule |
| The structural fix still leaves literature-backed checks failing (T4b/c, T5max, T11, T12dm, T8b edge) | counts | They stay strict xfails with written sources. **Fallback F3 if the mechanism itself fails review:** S-only mass-conserving apical pool (review 2 option) with the same Richards-tail sink, whose DM and area pass to leaves 1..n at the count and count for interception. It avoids the organ-id change but carries no rank information before the count |

## 7. Scope: tomato only

- Maize and potato templates have no `first_leaf_delay_degC_day`, so `opt(...)` = 0, and leaves are created, and are sinks,
  from emergence. Maize uses the mapped blade rank profile (maize-052 p7, maize-057 p3) from leaf 1. Potato uses the
  rank-area profile (potato-002 p8) plus the latched mother tuber (potato-031 p2). TPS has cotyledons ([E], same v2 rule)
  and leaves from emergence on its phyllochron. None has a window without a leaf sink. Their S failures are elsewhere:
  maize Z5b (harvest index); potato T15/T16 bintje (haulm senescence before maturity); TPS P3/P4/P5a (Bintje tuber-initiation
  prior on a 0.7 mg seedling).
- The mechanism switches on only with `leaf_initiation_from_emergence` and needs the TOMSIM records. That is tomato only by
  construction. D4 (cotyledon area <= blade) is in shared code, so A5 requires TPS bit-identical. If D4 ever binds for TPS,
  restrict it to tomato and say so.
- Recommendation: no maize/potato change in v2.2. The TPS seedling deserves its own review item (tuber-initiation prior),
  not this mechanism.

## 8. Sources cited (map id, physical page)

tomato-038 p5, p8, p10, p11 (Fig. 6A); tomato-056 p31, p47, p57, p137; tomato-072 p25, p31, p33, p115, p134, p152-153,
p189-192, p195, p238; tomato-065 p3; tomato-017 p5; tomato-048 p3 (Table 2), p5 (Table 4); tomato-060 p3 (Table 1);
tomato-053 p4 (Table 3); tomato-028 p4; tomato-056 p16; A2-006 p4, p20 (evidence brief, adoption check pending);
potato-033 p40 (fallback F2 only); maize-009 p4.
