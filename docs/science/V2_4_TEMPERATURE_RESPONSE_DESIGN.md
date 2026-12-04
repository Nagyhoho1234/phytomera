# CropSim v2.4 design memo: temperature response of the tomato S seedling

Status: DESIGN (planner memo, 2026-12-04). Analysis and design only; no code. Builds on v2.2 (`V2_2_SEEDLING_DESIGN.md`,
`V2_2_REVIEW.md` section 2, `docs/REBASELINE_2026-12.md` section 10). Diagnostic runs: installed `cropsim.exe` (git `e91a91d`,
clean Release, v2.2 behaviour: its 16/20 C seedling values equal REBASELINE section 10 to the printed digits). Scratch scripts and
data: `C:/cropsim_work/temp16/` (`drive.py`, `drive2.py`, `analyse.py`, `maint.py`, `extra.py`, `results.json`, `summary.json`;
not committed). Logs: `out/logs/temp16_*.log`. 63 runs, 8 workers, process-scoped `SetErrorMode(0x8003)`, no failures.

Run set-up (all runs): tomato S, chamber, constant temperature, ground 0.4 m2, seed 42, 140 d, calypso unless named. "DM" is the
T3 metric (structural `dry_biomass_g` at day = emergence + tt / (T - 4)). Ratios "16/20" compare equal thermal time since
emergence (base 4 C, tomato-038 p5), i.e. growth **per degCd**. Variant mechanisms were emulated with run-spec overrides of existing
records at constant temperature, which is algebraically the same as the proposed temperature functions at that temperature.

## 0. Summary

- **Mechanism (Q1).** Yes, the primary cause is the one suspected: assimilation per day **and** organ sink per day are
  temperature-independent in S, while development and the benchmark clock run in degCd. The 16 C plant gets 1.33x more
  light-days per degCd and the excess compounds exponentially. At PAR 3 (source-limited) this alone gives 16/20 DM ratios of
  3.4 / 6.3 / 5.4 at 440 / 690 / 1035 degCd. At PAR 6 the cool plant hits its per-day TOMSIM sink limit (sink satisfaction
  R = 1 on 41 days; the reserve bound cuts 39% of potential assimilation up to 690 degCd). The vegetative stage clock is clamped at
  P_fruit(17 C) = 72 d below 17 C, so the clamp then sets the excess: 2.40 / 1.70 / 1.48. Maintenance Q10 is **absent by design**
  (net RUE), and its absence is not the cause, because adding it **raises** the 16/20 ratio. A photosynthesis temperature term
  is not the cause either: TOMGRO's PGRED is 1 over 12-28 C, and the canopy optimum is flat. The initiation law is not a cause
  (initiation per degCd at 16/20 is 1.02; it reproduces Paul's 14 C visible-leaf rates). The missing literature process is the
  **SLA (LAR) temperature response**. The cool seedling builds as much leaf area per gram as a warm one, so it intercepts more
  light per degCd.
- **Sources (Q2).** tomato-048 (Paul 1984) says DM per degCd is **higher** in the cold, not equal. Its harvest windows sit at the
  same thermal time since emergence (545 vs 544 degCd). There, 14/14 vs 22/22 C seedlings carry 2.08-2.56x the leaf DM but only
  0.84-1.15x the leaf area (p3 Table 1, Fig. 1; p4 Table 3). Log-interpolated to 16 vs 20 C: **DM 1.44-1.60, leaf area 0.92-1.07,
  SLA 0.65**. Per day, leaf-area RGR is 0.39-0.58x per genotype (p3 Table 2), which interpolates to 0.62-0.76. tomato-070 p3-4: the low-T RGR
  loss works through LAR/SLA, NAR is unaffected, and crop photosynthesis is hardly affected. So the v2.2 artefact is mainly
  **leaf area** per degCd (2.40x vs about 1.0x), plus DM per degCd that is too high at 440 degCd and at low light.
- **Fix (Q3).** (F1) SLA of new leaf tissue x TOMGRO temperature factor ST(20)/ST(T), ST = 1 + 0.085 (24 - T) (tomato-017 p3-5),
  normalised at the 20 C reference. (F2) The fruit/vegetative-unit development period table is extended from 17-23 C to 14-26 C,
  linear in rate. The extension reproduces Adams 2001 (94.8 d at 14 C, 41.5 d at 26 C; M02 p56, p74). No photosynthesis
  temperature term. No absolute sink factor. Maintenance Q10 is deferred (formulation problem, wrong sign for this artefact;
  section 3.6).
- **Predicted effect** (emulated, calypso). 16/20 DM per degCd at 440/690/1035: PAR 6 2.40/1.70/1.48 -> **1.65/1.34/1.33**;
  PAR 3 3.42/6.31/5.40 -> **1.42/1.66/1.83**. Leaf area 16/20: 2.40/1.70 -> 1.31/1.07 (PAR 6), 3.39/6.30 -> 1.13/1.32 (PAR 3).
  Per-day RGR 16:20:24 goes from 0.178:0.205:0.205 to 0.167:0.205:0.261. All 20 C runs and all 9 golden series are
  **bit-identical** (every golden case runs at constant 20 C). ILA headline: 0 flips. Anthesis and the [C] `anthesis_delay_days`:
  unaffected. Risk: T13la (model_sensitivity) flips pass -> fail in about 4 of 5 paramsets, and T13dm stays fail.

## 1. Q1: mechanism, quantified

### 1.1 What the code does (v2.2)

| Process | Code | Temperature dependence |
|---|---|---|
| Net assimilation | `resources_v2.cpp` 109-112: PAR x ground x (1 - e^(-k LA/ground)) x RUE 3.0 x stress | **none** (net RUE, tomato-072 p45) |
| Maintenance respiration | absent; `respired_dry_g` = 0 (header lines 6-7) | none |
| Growth respiration | absent (in net RUE) | none |
| SLA of new tissue | 245-400 cm2 g-1 by PAR only (lines 128-137) | **none** |
| Vegetative-unit sink | 2.96/3 x Richards(stage) g d-1 per phytomer (line 204) | per day: none; stage advances 1/P_fruit(T) per day (`development_v2.cpp` 601-607, 655-660) |
| P_fruit(T) | clock `fruit_period_de_koning`, table 17/19/21/23 C -> 72/62/56/49 d, clamped outside (`config.cpp` 509-515) | clamped below 17 C and above 23 C |
| Leaf initiation | 3 x FR(T), FR = -0.296 + 0.1454 ln T (tomato-056 p31, p47) | ln T; per degCd 1.02 (16 C) / 1 / 0.95 (24 C) |
| Reserve bound | 30% of leaf DM, cuts assimilation when sinks are full (lines 321-335) | indirect: binds when the plant is sink-limited |

### 1.2 Decomposition (16/20 and 24/20 ratios at equal degCd; calypso)

| Run | DM 16/20 @440 / @690 / @1035 | LA 16/20 @440 / @690 | DM 24/20 @440 / @690 / @1035 | per-day RGR 16 : 20 : 24 | 16 C: R=1 days, cut days, asm/potential to 690 |
|---|---|---|---|---|---|
| v2.2, PAR 6 | **2.40 / 1.70 / 1.48** | 2.40 / 1.70 | 0.32 / 0.37 / 0.62 | 0.178 : 0.205 : 0.205 | 41, 32, 0.61 |
| v2.2, PAR 3 | **3.42 / 6.31 / 5.40** | 3.39 / 6.30 | 0.49 / 0.33 / 0.22 | 0.131 : 0.130 : 0.129 | 1, 0, 1.00 |
| (1) equal light per degCd (PAR 4.5/6/7.5), SLA fixed 334 | 1.23 / 1.55 / 1.45 | 1.23 / 1.55 | 0.86 / 0.70 / 0.68 | 0.160 : 0.205 : 0.249 | 13, 3, 0.95 |
| (2) P_fruit table extended 14-26 C (PAR 6) | 1.92 / 1.37 / 1.33 | 1.92 / 1.37 | 0.32 / 0.37 / 0.65 | 0.172 : 0.205 : 0.205 | 48, 35, 0.60 |
| (2) same, PAR 3 | 3.42 / 6.31 / 5.38 | | | | |
| (3) photosynthesis: LUE(T) 1 - 0.0013 (T - 25)^2 (tomato-040 p4 eq 12) | 2.37 / 1.70 / 1.48 | 2.36 / 1.70 | 0.37 / 0.45 / 0.64 | 0.177 : 0.205 : 0.211 | 34, 26, 0.66 |
| (4) absolute sink: TOMGRO Fn(T) (tomato-072 p216 eqn 2) | 2.06 / 1.45 / 1.26 | 2.06 / 1.45 | 0.32 / 0.37 / 0.69 | 0.174 : 0.205 : 0.205 | 51, 34, 0.60 |
| (4b) absolute sink: Vanthoor h_T24 x g_T24 (M02 p255-256) | 1.31 / 0.92 / 0.79 | 1.31 / 0.92 | 0.32 / 0.37 / 0.46 | 0.161 : 0.205 : 0.205 | 51, 45, 0.57 |
| (5) SLA: TOMGRO ST(20)/ST(T) (tomato-017 p3-5), PAR 6 | 1.72 / 1.64 / 1.47 | 1.37 / 1.31 | 0.99 / 0.71 / 0.68 | 0.169 : 0.205 : 0.256 | 19, 11, 0.81 |
| (5) same, PAR 3 | 1.42 / 1.66 / 1.85 | 1.13 / 1.32 | 1.15 / 1.27 / 1.27 | 0.107 : 0.130 : 0.169 | 1, 0, 1.00 |
| **(5)+(2) proposed, PAR 6** | **1.65 / 1.34 / 1.33** | **1.31 / 1.07** | 1.11 / 0.83 / 0.74 | 0.167 : 0.205 : 0.261 | 24, 15, 0.77 |
| **(5)+(2) proposed, PAR 3** | **1.42 / 1.66 / 1.83** | **1.13 / 1.32** | 1.15 / 1.27 / 1.27 | 0.107 : 0.130 : 0.169 | 1, 0, 1.00 |

Maintenance Q10 (not runnable without code; analytic estimate on the v2.2 organ masses, `maint.py`): TOMSIM coefficients leaf
0.03, stem 0.015, root and fruit 0.01 g CH2O g-1 d-1 at 25 C, Q10 2, ASR 1.39 (tomato-072 p236 Table 1). Correction relative to the
20 C net RUE: the RGR changes by +0.0029 d-1 at 16 C and -0.0038 d-1 at 24 C. DM at 440 / 690 / 1035 degCd: 16 C x1.02-1.12 /
1.03-1.19 / 1.05-1.29; 24 C x0.98-0.92 / 0.98-0.87 / 0.97-0.82. The low end of each range is the linear bound; the high end is
the bound with full exponential compounding. **The sign makes the seedling artefact worse.**

### 1.3 Answers

1. **Light-days per degCd (the suspected cause): primary.** Under source limitation (PAR 3) the per-day RGR is equal at
   16/20/24 C (0.131/0.130/0.129). The 16 C plant spends 36.7 d instead of 27.5 d to reach 440 degCd, and the ratio explodes to
   3.4-6.3. Holding light per degCd equal removes 76% of the log-excess at 440 degCd at PAR 6.
2. **Per-day sink plus the P_fruit clamp: secondary, but dominant once the cool plant is sink-limited** (PAR 6, 690-1035
   degCd). The TOMSIM unit sink is a per-day rate at a stage. Below 17 C the stage clock runs at the 17 C rate, so per degCd the
   16 C unit gets 1.33 x 72/59 = 1.09x stage and 1.33x days. Extending the table removes 26 / 40 / 26% of the log-excess at PAR 6
   and nothing at PAR 3.
3. **Maintenance Q10: missing by design, not the cause.** Adding it moves the ratio the wrong way (+2 to +12% at 440 degCd).
4. **Photosynthesis temperature: not the cause.** TOMGRO PGRED = 1.00 at 12, 15, 21 and 28 C (tomato-017 p7 Table 3).
   tomato-070 p4 says crop photosynthesis is hardly affected by sub-optimal T. The quadratic LUE(T) changes the 440 degCd ratio by
   only 1% at PAR 6, because the 16 C plant is sink-limited there.
5. **Absolute sink temperature (Fn, Vanthoor): would help, but is not supported for this model.** See 3.3.
6. **Initiation law: not a cause.** Per degCd, 3 x FR is 0.0268 / 0.0262 / 0.0249 leaves at 16 / 20 / 24 C. At 14 C the law
   gives 0.26 leaves d-1, against Paul's visible-leaf rates of 0.26-0.30 (exp. 1) and 0.18-0.23 (exp. 2) at 14/14 C
   (tomato-048 p5 Table 4). The extrapolation below 17 C is therefore supported.
7. **Missing SLA(T): the process the literature names**, and the only candidate that moves leaf area per degCd towards the
   observed value (section 2). It also reverses the 24 C side: v2.2 makes the warm seedling too *small* per degCd (DM 24/20 =
   0.32 at 440 degCd).

## 2. Q2: what the sources say

| Source (map, physical page) | Quantity | Value | Use |
|---|---|---|---|
| tomato-048 p3 Table 1 | leaf DM, regime mean level (ln-scale, 5 harvests) | 22/22 C 0.21 g; 22/14 0.76 g; 14/14 0.47 g; genotype % of mean: 22/22 125/105/114/67, 14/14 122/119/154/45 (Sonatine/Radio/Stupicke Polni/IVT F7) | DM per degCd |
| tomato-048 p3 Table 1 | total leaf area, regime mean level | 142 / 363 / 132 cm2; % 22/22 123/101/114/70, 14/14 117/123/145/48 | leaf area per degCd, SLA |
| tomato-048 p3 Fig. 1 (page image) | harvest days after sowing | 22/22: 29, 33, 36, 41, 50 (mean 37.8); 14/14: 56, 63, 69, 76, 98 (mean 72.4); 22/14: about 43-63 | aligns the regimes in thermal time |
| tomato-048 p4 Table 3 | sowing to emergence | 22/22 7.5 d; 14/14 17.2 / 18.1 / 15.1 / 21.8 d | thermal time since emergence |
| tomato-048 p3 Table 2 | relative rate of leaf-area increase l (per day) | 22/22 0.161-0.182; 22/14 0.099-0.125; 14/14 0.062-0.106 | per-day RGR |
| tomato-048 p5 Table 4 | visible (30 mm) leaf rate; primordium initiation | 14/14 0.26-0.30 (exp. 1), 0.18-0.23 (exp. 2) vs 22/22 0.31-0.46 / 0.33-0.48 leaves d-1; initiation 0.40-0.54 vs 0.61-0.87 | initiation law check |
| tomato-070 p3 Table I, p4 (review; secondary) | RGR at sub-optimal T | RGR lower at lower mean/night T, mainly through lower LAR (lower SLA: thicker leaves, larger cells, more starch); NAR unaffected by night T; LWR slightly higher at low T | mechanism |
| tomato-070 p3 (cites Hussey 1965) | optimum day T for RGR, first 9 d after emergence | 25 C | direction 16 < 20 < 24 |
| tomato-070 p4 Table II | crop photosynthesis at sub-optimal T | hardly affected; flat canopy optimum | no photosynthesis term |
| tomato-070 p2 | growth cessation | almost no growth below 12 C (secondary) | function range |
| tomato-053 p4 Table 3 | leaf / stem DM 30 d after sowing | 234 / 263 mg (16 C minimum) vs 91 / 104 mg (12 C minimum) | per-day direction only (mean T not given) |
| tomato-017 p3-5 (TOMGRO) | SLA = Sp/(ST SC), ST = 1 + betaT (24 - T), betaT 0.085 C-1; Smn/Smx 0.024/0.075 m2 g-1 | | **F1** |
| tomato-017 p7 Table 3 | PGRED (photosynthesis) | 0 at 0 C, 0.67 at 9 C, 1.00 at 12-28 C, 0 at 35 C | no photosynthesis term |
| tomato-017 p7 Table 3; tomato-072 p216 eqn 2 | Fn(T) node initiation and sink | 1 + 0.0281 (T - 28) for 12-28 C (0.55 at 12 C) | sensitivity S-T2 |
| M02 p254-256, p267-268 | Vanthoor: leaf/stem outflow x h_Tcan24 (12/18/22/27 C) x g_Tcan24 = 0.047 T + 0.060 | 16 C 0.54, 20 C 1.00, 24 C 0.71 | sensitivity S-T5 |
| tomato-040 p4 eq 12 (from Gent & Seginer 2012) | LUE x (1 - 0.0013 (T - 25)^2) | 16 C 0.925, 24 C 1.032 relative to 20 C | sensitivity S-T3 |
| tomato-072 p236 Table 1, p73; tomato-086 p3 Table 1; M02 p260, p272 | maintenance 0.03 / 0.015 / 0.01 / 0.01 g CH2O g-1 d-1 at 25 C; Q10 2.0; ASR 1.37-1.45 | | deferred F4 |
| tomato-017 p5 Table 1 | TOMGRO maintenance Q10 | 1.4 | deferred F4 |
| tomato-056 p57 Table 3.4.2 | fruit growth period | 72 / 62 / 56 / 49 d at 17 / 19 / 21 / 23 C | F2 core |
| tomato-070 p4 (cites Adams 2001) | progress to fruit maturity | rate linear in mean T over 14-26 C | F2 extension rule |
| M02 p56 Table 3.1, p74 (cites Adams 2001) | fruit growth period | 94.8 d at 14 C, 41.5 d at 26 C; De Koning's FGP is 24 d short at 14 C | F2 check |
| tomato-072 p191 eqn 6; tomato-073 p3, p7 | direct temperature effect on the vegetative:fruit sink ratio | rejected by data (slopes 0.81-1.19 with it vs 0.95-1.04 without) | against an absolute sink factor |
| tomato-070 p5 | fruit growth rate at a given stage | long-term temperature-independent | against an absolute sink factor |

**Derived per-degCd contrasts (tomato-048).** Thermal time since emergence (base 4 C) at the mean harvest day is 545 degCd at
22/22 C and 506-573 degCd per genotype at 14/14 C (544 for the mean). I adjusted each genotype to 545 degCd with its own 14/14
Table 2 rate per degCd (l/10). Then, 14/14 vs 22/22 C:

| | Sonatine | Radio | Stupicke Polni | IVT F7 | range | 16 vs 20 C (log-interpolated, exponent 4/8) [E] |
|---|---|---|---|---|---|---|
| leaf DM per degCd | 2.08 | 2.57 | 2.54 | 2.27 | 2.08-2.57 | **1.44-1.60** |
| leaf area per degCd | 0.84 | 1.15 | 0.99 | 0.96 | 0.84-1.15 | **0.92-1.07** |
| SLA (regime means) | | | | | 0.42 | 0.65 |
| per-day leaf-area RGR (Table 2) | 0.44 | 0.42 | 0.39 | 0.58 | 0.39-0.58 | 0.62-0.76 |

Caveats, stated, not corrected:

- The ln-scale mean levels of the concave 14/14 curve slightly understate the value at the mean day, so the true cool ratio is
  somewhat higher.
- The sowing date of experiment 1 is not given [?]. The cool plants were harvested weeks later in a daylight glasshouse, so they
  may have had more light per day. That favours the cool plant.
- The DM is leaf DM, not whole-plant DM. LWR is slightly higher at low T (tomato-070), so whole-plant ratios run slightly lower.
- The 8 C contrast is interpolated to 4 C log-linearly [E].
- The day length of the 22/14 regime is in Part I, which is not in the corpus, so 22/14 is used for direction only.
- A higher base temperature puts the cool plants at less thermal time, which raises the ratio. Base 4 C is the model clock
  (tomato-038 p5).

**Reading.** The previous reading, "roughly equal growth per degCd" from Table 2, holds for **leaf area**. For **dry matter**,
Table 1 says the cool seedling is heavier per degCd. Thicker, starch-rich leaves (tomato-070 p4) reconcile the two. The v2.2 S
model gets the DM direction right but has no SLA response, so its leaf area per degCd is 1.6-2.6x the observed contrast at PAR 6
and 3-7x at PAR 3.

## 3. Q3: the fix

### 3.1 Process by process

| Process | Decision | Function | Provenance |
|---|---|---|---|
| SLA of new leaf and cotyledon tissue (tomato S) | **adopt (F1)** | SLA = SLA(PAR) x ST(T_ref)/ST(T); ST(T) = 1 + betaT (T_st - T); betaT 0.085 C-1, T_st 24 C; T_ref 20 C; T = daily mean, clamped to [12, 28] C; result bounded to [175, 750] cm2 g-1 | [M] tomato-017 p3-5 (form, betaT, T_st, Smx 750); [M] tomato-072 p31 (lower bound 175); [D] normalisation at T_ref: the mapped TOMSIM SLA range (tomato-072 p31) comes from crops at 20.0-23.2 C (tomato-018 p3 Table 1); [D] clamp: TOMGRO Fn linear range (tomato-072 p216) and tomato-070 p2 (no growth below 12 C); it also avoids the ST singularity at 35.8 C |
| Vegetative-unit stage clock and fruit maturation (P_fruit) | **adopt (F2)**, v2 tomato only (F, B and S, since fruits share the clock) | table 14/15/16/17/19/21/23/24/25/26 C -> 94.98/85.85/78.32/72/62/56/49/46.12/43.56/41.26 d, linear interpolation, clamped outside 14-26 C | [M] 17-23 C tomato-056 p57; [E] outside, linear in rate (tomato-070 p4) on the end slopes of the de Koning table; check: Adams 2001 94.8 d at 14 C and 41.5 d at 26 C (M02 p56, p74), matched within 0.25 d |
| Gross / net photosynthesis | **no temperature term** | | [M] TOMGRO PGRED 1.00 over 12-28 C (tomato-017 p7 Table 3); tomato-070 p4 Table II. Chen's LUE(T) is a net-LUE response that contains respiration, so it would double count with any later F4: sensitivity S-T3 only |
| Growth respiration | **none** | ASR is temperature-independent | [M] tomato-072 p236 Table 1 (ASR per organ, no T term); it stays inside the net RUE |
| Maintenance respiration | **deferred (F4)**, section 3.6 | relative to the 20 C net RUE: + [Rm(20) - Rm(T)] / ASR, Rm = sum c_i W_i Q10^((T-25)/10) | [M] coefficients tomato-072 p236, Q10 tomato-086 p3; [D] defer |
| Absolute sink strength (Fn, Vanthoor) | **not adopted**; sensitivities S-T2, S-T5 | | [D] The S sink is TOMSIM's stage-based per-day potential. TOMSIM and De Koning found no long-term T effect at a given stage (tomato-070 p5) and rejected a direct T effect on the vegetative:fruit ratio (tomato-072 p191, tomato-073 p3, p7). An extra factor would double count the temperature already carried by the stage clock (F2) |
| Leaf initiation | **unchanged** | 3 x FR(T, A) | [M] tomato-056 p31, p47; consistent with tomato-048 p5 at 14 C (section 1.3 item 6) |
| Reserve bound | **unchanged** | 30% of leaf DM | [M] tomato-065 p3, tomato-072 p195; the cold sink limitation it produces matches the starch-rich cool leaves of tomato-070 p4 |

### 3.2 New records (`phenology.simulation_v2`, tomato only; v1 never reads this block)

| Record | Value | Conf |
|---|---|---|
| `sla_temperature_coefficient_per_degC` | 0.085 | M (tomato-017 p5 Table 1, betaT; equation p3-4) |
| `sla_temperature_function_reference_degC` | 24 | M (tomato-017 p3-4, T_st of ST) |
| `sla_temperature_range_degC` | [12, 28] | D (tomato-072 p216 eqn 2 range; tomato-070 p2) |
| `specific_leaf_area_min_cm2_g` / `_max_cm2_g` | 175 / 750 | M (tomato-072 p31 / tomato-017 p5 Smx 0.075 m2 g-1) |
| `fruit_period_table_temperature_degC` | [14, 15, 16, 17, 19, 21, 23, 24, 25, 26] | M 17-23 (tomato-056 p57); E extension |
| `fruit_period_table_days` | [94.98, 85.85, 78.32, 72, 62, 56, 49, 46.12, 43.56, 41.26] | as above; note the Adams check (M02 p56, p74) and the linear-rate rule (tomato-070 p4) |

The existing clock `fruit_period_de_koning` is **not edited**, so v1 stays frozen. Normalisation uses the existing
`thermal_reference_temp_degC` (20, [D]). No value is fitted. No benchmark window or [C] value changes.

### 3.3 Why not Fn or Vanthoor, although they "help"

Both reduce the 16 C excess (table 1.2, rows 4 and 4b), but:

- (a) The evidence for S's sink model says the potential per day at a given stage is temperature-independent, and the
  temperature effect enters through development rate (tomato-070 p5, tomato-073). F2 is that mechanism.
- (b) Fn applied to fruits contradicts tomato-070 p5. Applied to vegetative sinks only, it changes the vegetative:fruit ratio
  that TOMSIM's data reject.
- (c) The Vanthoor h_Tcan24 trapezoid cuts the 24 C plant by 29% and drives T13dm to 2.96. Vanthoor validated it at crop scale
  with a carbohydrate buffer that S does not have.

Both stay pre-registered sensitivities (S-T2, S-T5) under the user rule: recorded, not silently dropped.

### 3.4 Predicted effect (emulated exactly at constant T; calypso unless named)

| | 16 C PAR 6 | 20 C PAR 6 | 24 C PAR 6 | 16 C PAR 3 | 20 C PAR 3 | 24 C PAR 3 |
|---|---|---|---|---|---|---|
| DM @440 / 690 / 1035 degCd, v2.2 (g) | 2.04 / 17.5 / 93.8 | 0.85 / 10.3 / 63.4 | 0.27 / 3.78 / 39.2 | 0.36 / 5.34 / 64.7 | 0.106 / 0.85 / 12.0 | 0.052 / 0.28 / 2.6 |
| DM, v2.4 (g) | **1.39 / 13.8 / 84.3** | unchanged | **0.94 / 8.52 / 46.9** | **0.150 / 1.40 / 21.9** | unchanged | **0.122 / 1.08 / 15.3** |
| leaf area @440 / 690 (cm2), v2.2 -> v2.4 | 414 / 3545 -> 226 / 2233 | 172 / 2086 | 56 / 767 -> 257 / 2319 | 89 / 1300 -> 30 / 273 | 26 / 206 | 13 / 68 -> 40 / 352 |
| SLA of new tissue (cm2 g-1) | 334 -> 266 | 334 | 334 -> 447 | 400 -> 319 | 400 | 400 -> 536 |
| per-day RGR, seed -> 440 degCd | 0.178 -> 0.167 | 0.205 | 0.205 -> 0.261 | 0.131 -> 0.107 | 0.130 | 0.129 -> 0.169 |
| first anthesis (d) | 77 (same) | 57 | 48 (same) | 77 | 57 | 48 |

Other paramsets at PAR 6, DM 16/20 @440/690/1035 for v2.2 -> v2.4: counter 2.82/1.66/1.45 -> 1.67/1.26/1.29; merlice
2.88/1.77/1.47 -> 1.68/1.38/1.30. The calypso family and rx958 are identical to calypso up to 1035 degCd.

Against section 2:

- DM 16/20 is now 1.26-1.83 across calypso (PAR 3 and 6), counter and merlice (literature 1.44-1.60, window below 0.96-2.40).
- Leaf area 16/20 is 1.00-1.34 (literature 0.92-1.07, window 0.61-1.60).
- The per-day leaf-area RGR ratio in the 440-690 degCd window is 0.69 (PAR 6, inside Paul's 0.62-0.76) and 0.81 (PAR 3,
  slightly above). In v2.2 it is 0.65 and 0.97.
- The SLA ratio is 0.80, against Paul's 0.65 interpolated. TOMGRO is the conservative choice. Paul's own SLA contrast is
  sensitivity S-T1.

The 24 C side reverses from too small (0.32) to 1.11 / 0.83 / 0.74. The corpus has no per-degCd seedling contrast above 22 C, so
24 C is reported, not gated. Its direction (RGR 24 > 20) agrees with Hussey's 25 C optimum (tomato-070 p3). The 24 C per-day RGR
of 0.26 d-1 at PAR 6 is above A2-006's realised 0.196-0.242 d-1 (26/20 C, low light, adoption check pending). Report it.

### 3.5 Risk to the plausibility checks (evidence-manifest classes)

Every tomato check except T13dm, T13la and T15/T16-warm/cool runs in the 20 C chamber (T11 uses the 20 C `tomato_2p1` density scenario), where both functions are exactly 1. Those
checks are bit-identical by construction.

| Class | Checks touched | Expected |
|---|---|---|
| literature_independent (ILA headline) | none (T5i, T6, T10, T2s-a/b all at 20 C) | **0 flips** |
| shared_source | T1-T3, T5min/max, T7, T8a/b, T9, T11, A7, A9 at 20 C | unchanged at 20 C. A7 stage at count at 16/24 C becomes about +0.014 / +0.028 (v2.2 +0.047 / +0.020, one-day bias included), inside +-0.05 |
| calibrated | T4a/b/c (20 C) | unchanged; probe re-run required |
| model_sensitivity | T13dm (24/16 total DM, d120, window 0.4-1.5) | stays **fail**: 1.63-1.84 -> 1.85-2.02 (calypso 2.02, counter 1.89, merlice 1.85) |
| | T13la (24/16 live LA, d120, window 0.3-1.6) | **flips pass -> fail** in about 4 of 5 paramsets: calypso 1.02 -> 2.02, counter 0.98 -> 1.93; merlice 0.91 -> 1.49 still passes |
| | T13e (stage-aligned, if implemented) | DM and CGR roughly unchanged (no source temperature term); LAI sensitivity turns positive per K against TOMSIM's -0.07 / -0.10: expect a fail |
| | T12dm/T12la (PAR 3 vs PAR 6 at 20 C) | unchanged |
| design_sanity | T15/T16 warm and cool | expected pass (assimilation every day; SLA constant in chamber runs; under weather it changes new tissue only, never standing area) |
| invariant | C1, A3, A5, A6 | must hold; neither function touches bookkeeping |

The T13dm/T13la evidence is a TOMSIM simulation_output whose own SLA has no temperature term. The manifest note already says the
seed-started contrast "cannot test the sign". The flips are therefore expected model differences, not evidence against F1. Record
them as strict xfails with this reason. Do not tune them. Adams 2001 measured production at 14/18/22/26 C of 123 / 720 / 970 /
241 g DM m-2 (M02 p73 Table 3.4). That shows a measured crop where warm (22 C) is far above cool (18 C), against TOMSIM's negative
sign. Report it next to T13.

**[C] `anthesis_delay_days`: not affected.** Neither function touches the flowering gate, the truss clock or the counted-leaf
clock. First-anthesis days are identical in every emulated run: calypso 77/57/48, counter 75/56/47 and merlice 74/55/45 at
16/20/24 C. Its checks T4a/b/c run at 20 C. F2 moves fruit maturation (first harvest) at T < 17 C or > 23 C only.

**Golden impact: none on the promoted files.** The tomato golden series (rx958, F/B/S) run with no environment block, i.e.
constant 20.0 C on every day (checked on the golden spec). Potato and maize do not carry the new records. The implementation must
short-circuit both functions to the exact v2.2 path at T = T_ref, so the series stay bit-identical. v1 goldens are untouched.
These change and need test review:

- ctest and pytest cases at 16/24 C (`[seedling-v22]` A2, A7, A9 values);
- weather-driven tomato scenarios with T outside 17-23 C (F2, all v2 tomato variants) or T != 20 C (F1, S);
- Unity/scenario-pack outputs.

### 3.6 Deferred: maintenance Q10 (F4)

It is physiologically right that the 20 C net RUE should carry a temperature correction. TOMSIM's -6 to -10% per K
production-phase response (tomato-018 p4) depends on it. A correction of +[Rm(20) - Rm(T)]/ASR has the mapped coefficients
listed above. It is not adopted here, for two reasons:

- (a) **Formulation.** The net RUE is proportional to light; maintenance is proportional to biomass. A biomass-based correction
  at T < 20 C creates dry matter on dark days, which is unphysical. A correct form needs a gross-RUE re-derivation or an [E]
  maintenance fraction at the reference, and that is its own pre-registered re-baseline.
- (b) **Direction.** It raises the 16/20 seedling ratio (+2 to +12% at 440 degCd, up to +29% at 1035 degCd when source-limited).
  At PAR 3 that would push the 1035 degCd ratio towards the 2.40 window edge.

Estimated benefit: T13dm about x0.6-0.8, which could bring it inside 1.5.

Follow-up item: "v2.5 net-RUE temperature correction", gated on (a). The memo's analytic estimate (`maint.py` logic) goes into the
v2.4 report as S-T4.

## 4. Q4: implementation brief (Sonnet)

### 4.1 Scope and rules

- Branch `v24-temperature` from current main. Build through the ASCII junction `E:\cropsim` (or a worktree under
  `C:\cropsim_work\`): Release, `msvc` preset, at most 8 parallel jobs.
- No error dialogs: use process-scoped `SetErrorMode(0x8003)` (`scripts/process_errors.ps1`; Python drivers via ctypes), quiet
  flags and `CREATE_NO_WINDOW`. Logs go to `out/logs/v24_*.log`. Inspect exit codes. Never kill processes you did not start (a
  GPU job and other agents are running).
- Do not tune. Do not change any benchmark window, any [C] value, the v1 code or v1 goldens, maize/potato templates, Unity or
  the dataset.

| Owned path | Change |
|---|---|
| `core/src/sim/resources_v2.cpp` | F1: after the PAR-based `sla` (current lines 128-137), if `sla_temperature_coefficient_per_degC` is present, multiply by ST(T_ref)/ST(T_c) with T_c = clamp(d.temperature, range). Clamp to [min, max]. **If T_c == T_ref, skip all of it** (bit identity). The `1/lma_reference` fallback (maize, potato) is untouched. Header comment |
| `core/src/sim/development_v2.cpp` | F2: one helper `fruit_period_days_v2(t)`: if both `fruit_period_table_*` records are present, linear interpolation clamped at the table ends; otherwise the existing `fruit_period_de_koning` clock. Use it at both call sites (unit stage, lines ~601-607; fruit maturity, ~666-670). Header comment |
| `data/crops/tomato/tomato.yaml` `phenology.simulation_v2` | records of 3.2 with full notes (map id + physical page, or [E]/[D] reasoning as in 3.1). Do not edit `clocks:` |
| `tests/cpp/sim/test_temperature_v24.cpp` (new) | AT5, AT6, AT7, AT8 |
| `tests/plausibility/temperature_report.py` (new) | AT2-AT4 tables, sensitivities S-T1..S-T5, JSON output |
| `tests/plausibility/known_failures.py` | strict xfails for the expected T13la flips and updated T13dm ranges, with the 3.5 reason; nothing else |
| `tests/plausibility/plausibility_lib.py` | none, unless a report field is needed (no window edits) |
| `docs/REBASELINE_2026-12.md` new section 11 | change log, counts by manifest class, flip table, report tables, sensitivities, F4 deferral |

### 4.2 Acceptance criteria (all required; the reviewer reproduces from a clean build)

- **AT1 Bit identity at the reference.** `test_model_version_2_golden_hashes` passes against the promoted file for all 9
  series, with no candidate file needed. v1 golden test passes. A calypso S chamber run at 20 C (PAR 3 and 6) is byte-identical
  to v2.2. Capture `capture_baseline_v2.py --output daily-hashes-msvc-v2.4-candidate.json` once from the clean commit and show
  it is identical to the promoted file, then delete the candidate.
- **AT2 DM criterion (the literature range).** For all 5 tomato paramsets and PAR 3 and 6: R_DM(tt) = DM16(tt) / DM20(tt) (T3
  metric, base 4 C, interpolated day emergence + tt/(T - 4)) at tt = 440, 690 and 1035 degCd lies in **[0.96, 2.40]**. This is
  tomato-048's 1.44-1.60 (section 2) widened by the manifest `factor_1_5` rule, derived mechanically from the source and fixed in
  this memo before the implementation run. Report each value against the unwidened 1.44-1.60. v2.2 fails at PAR 3 (3.42 / 6.31
  / 5.40) and sits at the edge at PAR 6 (2.404).
- **AT3 Leaf-area criterion.** R_LA(tt), live leaf area, at 440 and 690 degCd lies in **[0.61, 1.60]** (0.92-1.07 x/÷ 1.5),
  same runs. Report it against 0.92-1.07.
- **AT4 Direction.** Per-day DM RGR (3 mg -> DM at 440 degCd) is strictly increasing 16 < 20 < 24 C at PAR 3 and 6, for all
  paramsets (tomato-048 p3 Table 2; tomato-070 p3). Report the per-day leaf-area RGR ratio 16/20 over 440-690 degCd against
  0.62-0.76 (report only).
- **AT5 SLA unit tests.** New-tissue SLA equals SLA(PAR) x ST(20)/ST(T) within 1e-12 at 16 and 24 C. Exactly the v2.2 value at
  20 C. Bounds of 175/750 bind at 12 C high light and 28 C low light. The T clamp holds at 5 and 35 C. Standing leaf area is never
  rescaled.
- **AT6 Fruit-period unit tests.** 72 / 62 / 56 / 49 at 17 / 19 / 21 / 23 C; 59 at 20 C; 78.32 at 16 C; 46.12 at 24 C; 94.98
  at <= 14 C; 41.26 at >= 26 C. v1 reads the unchanged clock.
- **AT7 Timing identity.** For 5 paramsets x 16/20/24 C: leaf count, truss-initiation days, `flowering_day` and the
  first-anthesis day equal v2.2 (A4 extended). The first-harvest day may change only at 16 C; report it.
- **AT8 Conservation and existing tests.** C1 <= 1e-7 in every S run, including 16/24 C and the sensitivities. A1-A9 pass, with
  A2, A7 and A9 checked at 16 and 24 C. Determinism: two runs byte-identical. ctest all pass; template check 0 errors / 0
  warnings.
- **AT9 Plausibility.**
  - Full suite with strict xfails, 0 XPASS, no window change.
  - Probe re-run; `CALIBRATED_KEYS` regenerated from its output, not by hand.
  - The ILA headline (literature_independent) has 0 flips against v2.2. Any other flip is listed with its manifest class and
    cause. Expected: T13la fails in about 4 paramsets; T13dm still fails.
- **AT10 Provenance.** Every new record has a map id and physical page, or [E]/[D] with reasoning. Notes contain no
  benchmark-driven wording. F4 is recorded as deferred in REBASELINE section 11.
- **AT11 Report.** `temperature_report.py` prints the 1.2-style table (v2.2 vs v2.4) and 3.4-style absolute values. It also
  prints sensitivities, using run-spec overrides only, with no code paths:
  - S-T1: Paul SLA contrast (betaT equivalent of a 0.42 SLA ratio over 8 C);
  - S-T2: TOMGRO Fn on all sinks (scale `fruit_potential_richards_a_g` by Fn(T)/Fn(20));
  - S-T3: LUE(T) (scale RUE);
  - S-T4: the analytic maintenance estimate;
  - S-T5: Vanthoor (scale `fruit_potential_richards_a_g` by h x g).
  Paramsets x PAR 3/6 x 16/20/24 C. JSON saved under `out/logs/v24_temperature_report.json`.

### 4.3 Expected numbers (from this memo; deviations above 5% need an explanation in section 11)

Calypso v2.4: DM 16/20 = 1.65 / 1.34 / 1.33 (PAR 6) and 1.42 / 1.66 / 1.83 (PAR 3). LA 16/20 = 1.31 / 1.07 and 1.13 / 1.32.
Per-day RGR 0.167 : 0.205 : 0.261 (PAR 6). T13dm 2.02, T13la 2.02. The 25 C table point (43.56 vs 43.5 used in the emulation)
has no effect on these runs.

## 5. Sources cited (map id, physical page)

tomato-048 p3 (Tables 1, 2; Fig. 1), p4 (Table 3), p5 (Table 4); tomato-070 p2, p3 (Table I), p4 (Table II), p5; tomato-053
p4 (Table 3); tomato-017 p3-5 (eqns 9-12, Table 1), p7 (Table 3); tomato-072 p31, p45, p73, p191 (eqn 6), p195, p216 (eqn 2), p236
(Table 1); tomato-073 p3, p7; tomato-086 p3 (Table 1); tomato-056 p31, p47, p57 (Table 3.4.2); tomato-038 p5, p11; tomato-040 p4
(eq 12); tomato-018 p3 (Table 1), p4 (Table 2); tomato-065 p3; M02 p56 (Table 3.1), p73 (Table 3.4), p74, p254-256, p260,
p267-268, p272; A2-006 p20 (evidence brief, adoption check pending).
