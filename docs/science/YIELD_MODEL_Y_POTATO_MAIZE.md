# C5: choosing the potato and maize yield models Y

Status: **C5 memo, for user approval** · 4 December 2026 · Track C of [PRODUCT_PLAN.md](../PRODUCT_PLAN.md) (C5 → C6; C6 coupling waits for Track E E4).
Companion to [YIELD_MODEL_Y_CHOICE.md](YIELD_MODEL_Y_CHOICE.md) (tomato, C1). Same labels: [M] mapped (map id + physical PDF page), [E] estimate, [D] design decision, [?] unknown, [C] calibrated (named dataset). A new source kind is proposed in §2.3: **[M-sw]**, a value taken from a pinned, licensed software dataset (repository + commit + key path instead of a page). Paper content is treated as data. Nothing here changes F/B/S, the Track E v2 work, or any default.

**Recommendation.** For both crops, Y = **WOFOST 7.2** (one C++ engine, crop parameter sets for potato and grain maize), with potential production (PP) and water-limited production on the classic free-drainage water balance (WLP-FD), daily step. Fallbacks: potato = **LINTUL-POTATO** (Kooman 1995, fully mapped in potato-033); maize = **SIMPLE** (Zhao 2019, shared-089), implemented only as a stand-level bound. C6 must reproduce, at the stated output precision, the **24 published WOFOST 7.2 reference runs** for potato and grain maize that ship with PCSE (§3). C6 calibrates on public European field data and tests on held-out data. For maize the held-out set includes **all Hungarian DROPS experiments** (Debrecen 2011–13, Martonvásár 2013, Murony 2013). For potato the held-out sets are CHIP/Raymundo sites and Kooman's Wageningen trials (§4).

## 1. Candidate models

### 1.1 Potato

| Model | States | Inputs | Outputs | Specified in corpus | Reference code, licence | Gaps |
|---|---|---|---|---|---|---|
| **WOFOST 7.2 (potato)** | DVS, TSUM; leaf age classes (LV, SLA, LVAGE) → LAI; WLV/DWLV, WST, WSO (tubers), WRT; RD; SM, W (WLP) | Daily TMIN, TMAX, IRRAD, VAP, WIND, RAIN, E0/ES0/ET0 (Penman), lat; soil SM0/SMFCF/SMW/RDMSOL/K0…; sowing/emergence date | TWSO = tuber DM (kg ha⁻¹), TAGP, LAI, DVS, TRA, SM, RD | **Not mapped.** Corpus has only secondary mentions: 3 cultivar parameters and 16% yield error (potato-036 pp. 6–7 Table 2–3); 1987 dry run 5.8 t DM ha⁻¹ vs 7.0 observed (potato-036 p. 8 Fig. 2). Equations: WOFOST system description (web doc) + PCSE source | **PCSE (EUPL 1.1+)**: `Wofost72_PP`, `Wofost72_WLP_CWB` configs; WOFOST_crop_parameters `wofost72` branch (EUPL; Potato_701–704, Fontane, Innovator, Markies, Premiere, Festien). **Reference outputs**: 5 potato sites × PP/WLP plus 8 component tests (§3) | No photoperiod effect on tuber initiation (IDSL = 0, DLO/DLC = −99 in the test parameter sets). Tuber onset is a thermal proxy: TSUM1 = 150 °C·d to DVS 1, with FOTB rising from DVS 1.0 to 1.27. No tuber number. No CO₂ in 7.2 (7.3 adds CO2AMAXTB/CO2EFFTB/CO2TRATB) |
| **LINTUL-POTATO** (Kooman 1995; Kooman & Haverkort 1995) | LAI, W_leaf by daily class, W_dead, W_stem, W_tuber, TI development integral [M: potato-033 pp. 120–121; potato-032 p. 9] | Daily mean T, photoperiod at emergence, incident PAR (≤ 12 MJ m⁻² d⁻¹), planting depth, density [M: potato-033 p. 118, 123] | Tuber and total DM, LAI, phase dates | **Complete, with defects.** Eqs. 6.1–6.21 (pp. 120–121), Table 6.2 (pp. 123–124), Fig. 6.3 cardinal functions (p. 117, graph read ±1 °C), cultivar TI regressions Table 5.2b (p. 99), W_Tub0 = 1 g m⁻² (pp. 55, 95) | None public [?] | ST_T/ST_p appear swapped in Table 6.2; Eq. 6.4 printed as transmission; Eq. 6.9 sign; S_Tub (Eq. 6.17) and ΣT_LUE undefined; Table 6.3 phase-1 ends not reproducible from Eq. 6.12 alone [M: potato-033 §9, §11] |
| LINTUL-POTATO-DSS (Haverkort 2015) | Sprout length, cover/LAI, W, HI, tuber DMC, soil water [M: potato-031 p. 1 front matter] | Daily Tmax/Tmin, global radiation, rain, ETP, CO₂ | Tuber DM/FW, tuber count per 10 kg, DMC | Rates fully stated but simplified: LUE 1.25 g MJ⁻¹ global, 3/15–20/28 °C trapezoid, LAI/3 interception, HI linear to 0.75 [M: potato-031 pp. 3–5, 10] | None public [?] | HI-driven, not sink-driven; trapezoid shape between points [?] (p. 5). Example outputs need unpublished weather and soil inputs (p. 11, p. 13) |
| SUBSTOR-Potato (DSSAT) | XSTAGE, CUMRTFVINE, LAI, leaf/stem/root/tuber W, TIND [M: potato-035 pp. 3–4] | Tmin/Tmax, SRAD, photoperiod, rain, soil water/N, CO₂ | Tuber DW/FW (20% DM), LAI | Temperature/photoperiod functions and partitioning printed (pp. 3–4), cultivar table G2/G3/PD/P2/TC (pp. 14–15) | DSSAT-CSM **BSD-3-Clause** (GitHub) | Primary description (Ritchie 1995, potato-069) not held. No senescence routine (p. 24). **LAI RRMSE 82%** and tuber DW RRMSE 37% across 87 experiments (pp. 22–23): weak for an architecture whose leaves follow Y |
| Kooman Ch. 2 SUCROS-type / GECROS (Khan 2012) | Gross-photosynthesis level-3 model [M: potato-033 pp. 34–36]; GECROS with 5 genotype inputs [M: potato-074 pp. 150–151] | Daily/hourly weather | Organ DM | Ch. 2 equations partly ambiguous (P_rt, L0 units [?], potato-033 §9); GECROS not written out (potato-074 p. 150) | GECROS code not public [?] | Not reproducible |
| SPUDSIM | Leaf/branch appearance, Farquhar–Ball–Berry, carbon reserve [M: potato-014] | Hourly | Organ DM | Gas exchange and leaf appearance only | Not public [?] | Hourly; tuber parts not mapped |
| SIMPLE (potato) | TT, biomass, I50B [M: shared-089 p. 2] | Daily T, radiation, rain, CO₂ | Yield = HI × biomass | Complete; Russet Burbank / Desiree parameters (Table 1a, p. 4) | R/Excel/DSSAT code reported (p. 1), not retrieved | No organ pools or LAI |

### 1.2 Maize

| Model | States | Inputs | Outputs | Specified in corpus | Reference code, licence | Gaps |
|---|---|---|---|---|---|---|
| **WOFOST 7.2 (grain maize)** | As potato; WSO = storage organs | As potato | TWSO (grain, see gap), TAGP, LAI, DVS | **Not mapped** (no WOFOST maize source in corpus) | PCSE, EUPL. Parameter sets `temperate_maize` → Grain_maize_201–205, Fodder_maize_nl. **Reference outputs**: 7 sites × PP/WLP plus component tests (§3) | No kernel number or ear; DVS 1 = anthesis/silking proxy. **Whether TWSO is grain only or grain + cob is unresolved [?]**; default: treat as grain DM [D] until Boons-Prins 1993 or the system description confirms it |
| CERES-Maize | P1, P2, P5, G2, G5 stages; PLA, LW; grain number and mass [M: maize-032 pp. 5–10, 21] | Daily Tmin/Tmax, SRAD, photoperiod, soil water/N | Grain yield, kernels, LAI | **Second-hand only.** The book file is a one-page review (maize-090). Stage-3 coefficient, P2 photoperiod function, TLNO/PHINT, pre-silk leaf expansion and kernel number from stem growth are **not printed** (maize-032 §9) | DSSAT-CSM BSD-3 (unmapped source) | Equations would come from code, not from a mapped paper |
| Hybrid-Maize | CERES phenology + INTERCOM/WOFOST layered photosynthesis and respiration [M: maize-032 pp. 7–10] | Daily weather, density, GDD | Grain, stover, LAI | Photosynthesis, respiration, senescence, root, density factor and App. A defaults printed (pp. 7–10, 21–22). Same CERES gaps | Freeware, not open source [?] | Not fully specified. Its published runs are scenario means over 19 weather years (maize-092 p. 7 Fig. 5), not single runs |
| APSIM-Maize | Thermal time 0/18/34/44 °C [M: maize-017 p. 4]; leaf-size bell curve (maize-015 p. 2) | Daily | Grain, LAI | Fragments only | ApsimX, **APSIM General Use Licence** (restrictive, not OSI) | Not specified in corpus; licence unsuitable for reuse |
| LINTUL maize | – | – | – | No maize LINTUL source in corpus. LINTUL3 in PCSE is spring wheat only (`lintul3_springwheat.*` test files) | – | Rejected |
| SIMPLE (maize) | TT, biomass, I50B | Daily T, radiation, rain, CO₂ | Yield = HI × biomass | Complete; McCurdy 84aa (T_sum 2050, HI 0.50, RUE 2.10, T_base 8, T_opt 28) [M: shared-089 pp. 2–4 Table 1a] | Code reported (p. 1), not retrieved | No LAI or organs. S_CO2 unit inconsistent [?] (shared-089 §3) |
| GRAAL | Vegetative organs, carbon sufficiency [M: maize-009 p. 12] | Radiation, T | Vegetative DM | Vegetative phase only | – | No grain; context only |

## 2. Recommendation [D]

### 2.1 Potato and maize Y = WOFOST 7.2 (profiles `yield-wofost-potato`, `yield-wofost-maize`, variant letter Y)

1. **It is the only candidate with exactly reproducible published simulations for both crops.** PCSE ships self-contained WOFOST 7.2 reference cases. Each YAML holds the full parameter set, daily weather (including E0/ES0/ET0), agromanagement, daily expected outputs and a per-variable precision. The cases cover 5 potato and 7 grain-maize site-years, each in PP and WLP mode. These are stronger targets than the tomato V1/V2 checks: daily trajectories, not end points.
2. **One engine serves potato, maize and later the blind 4th crop.** The same test suite has 4 sunflower cases (indices 06–09), so the sunflower test needs a parameter file, not a new model.
3. **It has the inputs a Hungarian field scenario needs:** daily open-field weather, a soil water balance (rain-fed drought is the main Hungarian field-crop risk [E]) and leaf-area dynamics with age classes, which the architecture can display.
4. **The reference code is open (PCSE, EUPL)** and installable in the project venv for cross-checks (as GreenLight was for tomato). It is never vendored into C++.
5. Alternatives fail on specification or licence. LINTUL-POTATO is fully mapped but has five printing defects and no reproducible run under real weather. CERES/SUBSTOR/Hybrid-Maize are only second-hand or partly unprinted in the corpus, and SUBSTOR's published LAI error is 82%. APSIM's licence is restrictive.

Scope [D]: WOFOST **7.2** PP and WLP-FD (PCSE `WaterbalancePP` / `WaterbalanceFD`, which PCSE's own YAML tests use). No nitrogen. No multi-layer soil. CO₂ is optional and off by default: `co2_mode: wofost73_tables` multiplies AMAX, EFF and TRA by the WOFOST 7.3 CO₂ tables in the same crop files. It has no reference run, so it is flagged unverified [D] and must equal 7.2 exactly at 360 ppm.

### 2.2 Fallbacks [D]

- **Potato: LINTUL-POTATO** (potato-033 Ch. 6). It is implemented only if WOFOST fails V1/V2 for reasons other than our bugs, or if the user rejects [M-sw] provenance. Resolve its defects by frozen [D] before running: ST_T/ST_p swapped (rate = 0.119 + 6.2e-4·T − 5.8e-3·P, the Spunta row of Table 5.2b) [M: potato-033 pp. 99, 124]; I = I0(1 − e^(−kLAI)); f_l = f_l0 − 0.5·f_Tub (as Eq. 3.3, p. 59); S_Tub = 0 (no shortening) [D]; ΣT_LUE = Σ T·E_T,l [D]. Verification: Table 6.3, p. 126 (constant 10/17/25 °C × 11/17 h, 9 MJ m⁻² d⁻¹ solar, 4.4 plants m⁻²): phase ends ±3 d, total and tuber DM ±10% [D, looser than tomato because Fig. 6.3 is graph-read].
- **Maize: SIMPLE**, standalone only, as a season-total bound. No architecture coupling, because it has no organ pools. Parameters from shared-089 Table 1a (p. 4). S_CO2 is fixed at 0.0007 ppm⁻¹ [D, from the +7–8% per 100 ppm statement, p. 8], so CO₂ is effectively disabled.
- **SIMPLE potato and maize also run as a cheap sanity bound beside WOFOST** in every C6 report (not a gate).

### 2.3 Provenance of WOFOST values [D, needs user approval]

WOFOST parameters come from a versioned dataset, not a paper page. Proposal: label them **[M-sw]** with `src: "WOFOST_crop_parameters@fc6eda46:potato.yaml#Potato_701/TSUM2"` (branch `wofost72`) or `src: "pcse@cb2286e6:tests/test_data/wofost72/<file>#ModelParameters/<key>"` plus the file SHA-256. They carry the same weight as [M] in counts, but are shown separately in `parameter_provenance_counts`. To convert them to page-cited [M], map Boons-Prins et al. 1993 (source of Potato_701 and Grain_maize_20x; edepot.wur.nl/308997) and the WOFOST system description through NOW (see the user items).

## 3. Verification targets for C6 (reproduction)

Source: PCSE repository `ajwdewit/pcse`, commit `cb2286e63cc1c62a652baad10b61f555a4a579a4`, folder `tests/test_data/wofost72/`. The YAML header says "generated with PCSE 5.3.3" and, in the comment, "WOFOST 7.1"; PCSE's runner executes them with `Wofost72` + `WaterbalancePP`/`WaterbalanceFD` (`tests/run_tests.py` lines 39–40). Follow the runner, not the comment [D]. Record each file's SHA-256 at fetch time.

| ID | Cases | What must match | Tolerance |
|---|---|---|---|
| **V0 components** | `test_{phenology,assimilation,partitioning,leafdynamics,respiration,rootdynamics,transpiration,astro}_wofost72_{10..16,40..44}.yaml` (96 files), forced external states | Every daily output listed in the file | The file's own `Precision` block [M-sw] |
| **V1 potential** | `test_potentialproduction_wofost72_{10..16,40..44}.yaml` | Every day: DVS, LAI, TAGP, TWLV, TWST, TWSO, TWRT, TRA, RD, SM… | File `Precision`, e.g. DVS 1e-4, LAI 0.01, TWSO/TAGP 0.1 kg ha⁻¹, TRA 0.001 |
| **V2 water-limited (FD)** | `test_waterlimitedproduction_wofost72_{10..16,40..44}.yaml` | As V1, plus W, WLOW, WWLOW, EVS | File `Precision` |
| V3 (fallback only) | Kooman Table 6.3 (potato-033 p. 126) | §2.2 | ±3 d, ±10% |

End-point anchors (my extraction from the files; the daily series is the gate):

| Index | Crop | Lat / lon | Start | TWSO PP / WLP (kg DM ha⁻¹) | LAI max PP | Note |
|---|---|---|---|---|---|---|
| 10 | Grain maize | 49.44 / 12.99 | 2010-05-07 | 9714.3 / 9750.1 | 5.93 | run ends 2011-04-08 |
| 11 | Grain maize | 39.30 / −3.43 | 2010-04-25 | 5424.2 / **0.0** | 7.89 | drought extreme |
| 12 | Grain maize | 39.67 / 33.50 | 2010-05-06 | 9885.8 / 150.7 | 6.28 | drought extreme |
| 13 | Grain maize | 48.11 / 7.87 | 2010-05-10 | 12159.8 / 12118.3 | 5.94 | |
| 14 | Grain maize | 52.50 / 21.71 | 2010-05-07 | 10984.6 / 10169.4 | 6.71 | |
| 15 | Grain maize | 48.03 / 29.23 | 2010-05-14 | 7068.0 / 6935.8 | 6.33 | nearest continental climate to HU [E] |
| 16 | Grain maize | 54.55 / 27.44 | 2010-05-17 | 6924.1 / 2939.2 | 5.69 | |
| 40 | Potato | 48.11 / 7.87 | 2010-04-16 | 10974.1 / 7122.2 | 5.21 | |
| 41 | Potato | 49.44 / 12.99 | 2010-04-16 | 12609.5 / 9086.3 | 5.44 | |
| 42 | Potato | 39.30 / −3.43 | 2010-04-16 | 5773.7 / 1947.1 | 5.51 | |
| 43 | Potato | 52.50 / 21.71 | 2010-04-26 | 7603.0 / 3573.3 | 9.50 | |
| 44 | Potato | 39.67 / 33.50 | 2010-04-05 | 9051.0 / 1850.6 | 7.35 | |

No case lies in Hungary. Cases 11 and 12 test the zero/near-zero yield path. WOFOST 8.1 PP tests (14 potato cases, no maize) are out of scope; they could only be targets for a later N-model upgrade.

**Cross-check C-X (not a gate, reported):** run PCSE 6.x `Wofost72_WLP_CWB` from the venv on the Hungarian forcing (§6) and compare daily TWSO/LAI with our engine. Expected agreement: within V1 precision. A disagreement means our Penman/E0 path differs, because the YAML cases supply E0/ES0/ET0 precomputed and the Hungarian runs do not.

**Plausibility, model to model (reported, not gates):**
- Maize: Hybrid-Maize Lincoln scenarios at 79,000 plants ha⁻¹, e.g. May 1, 1500 GDD₁₀: grain 11.63 t DM ha⁻¹, emergence → silking 63 d, → black layer 113 d, total above-ground 24.15 t ha⁻¹ [M: maize-092 p. 7 Fig. 5]. Run WOFOST PP on Lincoln ERA5 1986–2004 [E forcing]; report the difference.
- Potato: LINTUL-POTATO-DSS Lelystad 2001–2010, planting 10 April, 59–78 t FW ha⁻¹ at 15 Sep [M: potato-031 p. 13 Table 3]; Kooman Ch. 7 potential ~30 t total DM ha⁻¹ for a 50°N summer [M: potato-033 p. 140].

**C6a acceptance [D]:** V0–V2 all pass for the 12 indices, with no tuning. Any change after a failure is logged as a [D] with its reason.

## 4. Data plan (calibration and held-out testing)

| Dataset (custody) | Forcing | Yield / organs | Role [D] |
|---|---|---|---|
| **Raymundo et al. 2018 global potato set**, Harvard Dataverse [doi:10.7910/DVN/4KJ5ME](https://doi.org/10.7910/DVN/4KJ5ME), **CC0**, 2 archives (~1.6 MB), AgMIP format; data paper [doi:10.18174/odjar.v4i0.15813](https://doi.org/10.18174/odjar.v4i0.15813). **Not in custody** | Daily SRAD, Tmax, Tmin, rain per experiment; **no VAP/wind**: fill from ERA5 at site coordinates [E] | Tuber FW/DW all; in-season biomass, LAI, leaf/stem for some. 87 experiments, 204 treatments, 19 countries (same set as potato-035) | **Potato primary.** Calibrate on CHIP ambient-CO₂ Bintje sites FI, SE, IE, UK and Denmark (Jyndevad, Tylstrup) [M: site list potato-035 pp. 7–12]. **Hold out** CHIP ambient BE, DE, IT (closest to central Europe), Dundee Maris Piper (p. 12), and all elevated-CO₂ treatments (testable only with `co2_mode`). Exclude Andean species and non-tuberosum. Verify the treatment list after download |
| **Kooman 1995 Wageningen trials** (in corpus: potato-033 pp. 72, 78–79) | Table 4.1 gives planting DOY 113 (1991, 1992), sprinkler-irrigated; daily weather from ERA5/KNMI [E] | Final total DM, tuber DM, HI for 8 cultivars incl. Bintje (Table 4.2) | **Independent held-out PP test, never fitted.** Whether the Table 4.2 site rows are 1991/92 means or a single year is unresolved [?]; check the thesis page image before scoring. Rwanda/Tunisia rows are excluded (outside WOFOST potato parameter domain [D]) |
| **DROPS maize network**, Recherche Data Gouv [doi:10.15454/IASSTN](https://doi.org/10.15454/IASSTN), v6 2025-12-15, **CC BY-SA 4.0**; paper Millet et al. 2016 | `1-Env_variables_daily.tab` (from hourly micromet) and soil water status; variable list unverified [?] | Plot-level grain yield and components, leaf stages, phenology; 256 hybrids, 29 experiments (watered/rain-fed) | **Maize primary.** Sites (verified in `11-Info-Study.tab`): Debrecen 2011–13, Martonvásár 2013, Murony 2013 (HU); Craiova 2012 (RO); Gaillac, Nérac (FR); Karlsruhe (DE); Campagnola, Bologna (IT); Graneros (CL). Calibrate on **non-Hungarian watered** experiments (experiment means over hybrids). **Hold out all Hungarian experiments** (watered and rain-fed) and all non-HU rain-fed. Endpoints: grain yield, anthesis/silking date. Note Mar13 end date printed 2012/10/31 (typo). Share-alike: derived calibration files inherit BY-SA |
| **Welcker et al. 2022 genetic-progress panel**, [doi:10.15454/KLD0GH](https://doi.org/10.15454/KLD0GH), **CC BY 4.0** | `Exp_ijlm_dailyEnv_data.tab` | Yield, grain number/weight, silking, cycle length, **plant height, ear height, leaf number** for 66 hybrids × 30 environments | Second maize held-out (site identities [?]). Its ear height, leaf number and plant height are also an independent architecture check (anchor plausibility), separate from Pheno4D |
| **Yang 2004 Lincoln 1999–2001** (in corpus: maize-032 p. 4 Table 1, p. 15 Table 5) | ERA5 [E]; irrigated → PP | Measured grain 12.5–14.0 Mg ha⁻¹, HI 0.49–0.54, silking/maturity DOY, 6.9–11.3 plants m⁻² | Held-out PP check of maize phenology and yield, never fitted |
| PCSE reference cases (§3) | Yes | Simulated | Verification only. Never used as calibration data |
| Hungarian county yields (KSH/Eurostat) | – | Regional means | Plausibility only; management unknown. Optional |
| Pheno4D maize (P01) | – | Point clouds | Stays held out of all tuning (product plan §2.5) |
| Fleisher et al. 2017 AgMIP potato ([doi:10.1111/gcb.13411](https://doi.org/10.1111/gcb.13411), potato-016 missing) | – | – | Not a dataset deposit [?]; paper only for context |

Calibration rules [D]: first phenology parameters (TSUM1, TSUM2; maize also TSUMEM) fitted to observed dates only. Then at most two growth parameters per crop (a multiplier on AMAXTB and SPAN) fitted to yield. Label each value [C] with dataset DOI, experiment list and archive SHA-256. Use a seeded deterministic optimizer, and enforce holdout exclusion in code, as in C4. Report MAE, RRMSE, final RE in t DM ha⁻¹ per held-out experiment, and the uncalibrated [M-sw] default beside it. Starting sets: potato **Potato_701** (NW Europe; Bintje-type use) and **Grain_maize_203** (central France / N Italy; TSUM1 775, TSUM2 880) [M-sw]. Neither WOFOST set is Hungarian, so the Hungarian maize holdout is a genuine transfer test.

## 5. Coupling to the architecture (C6b, after Track E E4)

Y is a stand model per m² of ground. **Y runs first, from weather only.** The architecture is then run with event days taken from Y, and the architecture remains the only authority on organ identity, position and count. Hard anchors (CLAUDE.md rule 4): potato tubers stay at stolon tips below ground (`subapical_swelling(stolon)`, potato.yaml l. 144, 168–170). The maize ear stays in a mid-stem leaf axil, `ear_node_offset_from_top` 5 [M: maize-021 p. 4], with the tassel terminal. Y never creates, moves or deletes a stolon, tuber, ear or kernel position. The same organ-identity test as C3 applies (ids, parents, types, birth days and end points equal an architecture-only run with the same event overrides).

- **Event alignment [D]** (as tomato set its truss clock from Y's De Koning rate): emergence = Y emergence (TSUMEM). Potato tuber induction (BBCH 40, `tuber_initiation_day`) = first day DVS ≥ 1.0, when FOTB becomes non-zero. Maize silking/anthesis = first day DVS ≥ 1.0. Physiological maturity = DVS 2.0 (black layer for maize; haulm senescence for potato, managed termination separate per rule 9). These are written as `/overrides` into the architecture spec, so organ timing agrees by construction.
- **Per-plant flux:** every stand pool ÷ n_plants. Defaults: potato 4.4 m⁻² [M: potato-033 p. 123], maize 7.9 m⁻² [M: maize-092 p. 6], matching the Track E ground areas 0.25 / 0.127 m².
- **Potato tubers:** per-plant tuber DM = WSO / n_plants, shared over the architecture's live tubers. Weights: equal at initiation, then proportional to each tuber's existing mass^(2/3) [D]; Σ = Y exactly (relative 1e-9). Tuber fresh mass uses a DMC rising with harvest index, Tdmc = a·HI + 11%, a = 15 %/0.01 HI [M: potato-031 p. 8 Eq. 4], HI = TWSO/TAGP, capped at 26% [M: p. 8]. Tuber count stays the template value (12 [E]); Y does not predict it (potato-031 p. 7: tuber number "cannot be predicted").
- **Maize ear and kernels:** per-plant ear DM = WSO / n_plants on the single anchored ear (TWSO = grain [D, see §1.2 gap]). Displayed kernel number is set once at silking + 20 d from Y's per-plant growth rate over −10…+20 d around silking: K = 567 − 1531·exp(−PGR/1.2), clamped to [0, 700] [M: maize-082 p. 4 Fig. 4; zero near 1.19 g plant⁻¹ d⁻¹, p. 5]. Kernel mass = ear DM / K. This is display only; Y yield is unchanged. Template 550 [E] remains the pre-silking placeholder.
- **Leaves:** per-plant leaf area = LAI / n_plants, shared over live architecture leaves by their potential area and capped by each leaf's geometric size, as in tomato C3. Y's dying leaf classes (SPAN) trigger the existing oldest-first removal events. Track E5 owns reconciling the two leaf-area figures; both are reported.
- **Stem and root:** WST and WRT drive displays only.
- **Closure checks at every commit:** organ sums equal Y per plant (1e-9). WOFOST mass identity: TDWI + Σ growth = live + dead pools of leaves, stems, storage organs and roots (1e-9). WLP water balance: initial W + rain + irrigation = final W + evaporation + transpiration + runoff + percolation (1e-9).
- Determinism: no RNG in Y. Existing F/B/S golden hashes stay byte-identical (rule 7).

## 6. Forcing, soil water and the Hungarian context

**Daily field forcing CSV v1** [D]: `date`, `tmin_degC`, `tmax_degC`, `irrad_MJ_m2_d`, `vap_hPa`, `wind2m_m_s`, `rain_mm`, optional `e0/es0/et0_mm` (otherwise computed with the WOFOST Penman routine), optional `co2_ppm`. The header carries site, lat/lon/elevation, source URL, licence and SHA-256. The architecture's daily temperature in coupled runs is (tmin + tmax)/2, the WOFOST TEMP definition.

**Sources:** Open-Meteo historical archive (ERA5, CC BY 4.0), the same pipeline as C4. The current custody (`data_external/OpenMeteo_Debrecen/debrecen_2023_hourly.json`) holds only hourly T, shortwave radiation and RH for Feb–Sep 2023. It is insufficient for WOFOST. Extend with daily `temperature_2m_max/min`, `shortwave_radiation_sum`, `precipitation_sum`, `wind_speed_10m_mean` (→ 2 m by the FAO-56 log law [E]) and `dew_point_2m_mean` (→ VAP). Cover Debrecen, Martonvásár, Murony and Lincoln, 1986–2025, and the Raymundo/Kooman sites. PCSE's own `OpenMeteoWeatherDataProvider` is the cross-check. HungaroMet open data (odp.met.hu) is the station alternative; terms to be verified [?].

**Soil water scope [D]:** PP and WLP with the WOFOST 7.2 classic single-layer free-drainage balance only. No groundwater, no N, no multi-layer (WOFOST 7.3/8.1 MLWB/N are deferred; Project 2 candidates). Hungarian scenario soils: hydraulic parameters SM0/SMFCF/SMW from HYPRES class means [doi:10.1016/S0016-7061(98)00132-3](https://doi.org/10.1016/S0016-7061(98)00132-3) for the texture class at the site, or EU-SoilHydroGrids 250 m [doi:10.1002/hyp.11203](https://doi.org/10.1002/hyp.11203) (ESDAC registration needed). Rooting depth RDMSOL 120 cm [E]. All are labelled [E] per scenario. **Status 2026-12-04:** the HYPRES class values in `data/params/yield/wofost/soils/hungary/` are [M] from shared-093 (Wösten et al. 1999 Table 4, physical p. 9, topsoil and subsoil classes; KSUB = subsoil Ks). The Ks unit is not printed in the table: cm d-1 is assumed [D] (HYPRES convention, WOFOST K0/KSUB/SOPE units) and the map flag L? is kept. Site texture classes (Debrecen medium, Martonvásár medium fine) stay [E]: no corpus map holds Hungarian soil data. DROPS soil water status, if usable, supersedes these for its sites.

**Hungarian fit.** Unlike the tomato greenhouse model, both crops are open-field crops, so Hungarian runs are in-domain. Debrecen-type climate is continental; rain-fed WLP is the meaningful mode. The DROPS Hungarian experiments provide an in-country held-out test that no WOFOST parameter set was calibrated on. Potato caveats: WOFOST potato has no photoperiod term. At 47.5°N, days are ~16 h near the June solstice [D, astronomical arithmetic], which delays tuber initiation in LINTUL-POTATO (Fig. 6.3C caps the TI rate at 0.6 under 18 h, potato-033 p. 117). Report the LINTUL-POTATO TI date beside WOFOST's DVS 1 date as a diagnostic in Hungarian potato scenarios. Planned scenarios: `hungary_maize_rainfed_{debrecen,martonvasar}_{year}`, `hungary_maize_irrigated_*`, `hungary_potato_rainfed_*`, `hungary_potato_irrigated_*`, each with a drier and a wetter year chosen by seasonal rain rank [D].

## 7. Implementation brief for the Sonnet C6 implementer

C6a (standalone + verification) can start now. C6b (coupling) starts after Track E E4. **Owned paths:** `core/models/yield/wofost/**` (shared engine; [D] deviation from a pure `{potato,maize}` split, to allow one engine for three crops), `core/models/yield/potato/**`, `core/models/yield/maize/**`, `data/params/yield/{potato,maize}/**`, `research/yield/wofost/**`, `examples/yield/{potato,maize}/**`, `tests/cpp/yield/{wofost,potato,maize}/**`; in C6b also `core/models/coupling/**` (new files only). Shared files get one-line hooks, listed under step 5.

1. **Engine** `core/models/yield/wofost/` (static lib `cropsim_wofost`, C++20, ≤ 4 compile threads):
   - `include/cropsim/yield/wofost/{params,state,weather,soil,engine}.hpp`: `WofostCropParams` (every WOFOST 7.2 crop key incl. AFGEN tables as `std::vector<double>` pairs), `WofostSoilParams`, `DailyWeather`, `WofostState`, `Engine::step(day)`, `DailyFrame`.
   - `src/`: astro (day length, DSINB, DSINBE, DIFPP), Penman E0/ES0/ET0, phenology (TSUMEM, TSUM1, TSUM2, DTSMTB, optional IDSL/vernalisation off), assimilation (3-point Gauss in time and canopy, AMAXTB, EFFTB, KDIFTB, TMPFTB, TMNFTB), maintenance respiration (Q10), partitioning (FLTB/FSTB/FOTB/FRTB, CVL/CVS/CVO/CVR), leaf dynamics with age classes, SPAN, TBASE, SLATB, RGRLAI juvenile phase, DVS-dependent death tables, stem/root/storage organs, root depth, evapotranspiration and water stress, `WaterbalancePP`, `WaterbalanceFD`. Port the algorithm order from PCSE `crop/wofost72.py` and `crop/wofost/*.py` at commit `cb2286e6`, written fresh in C++ (do not copy code; EUPL). Comment every formula with the PCSE module/function it matches.
   - Rate/state ordering must match PCSE's `calc_rates` → `integrate` per day, including the end-of-crop and DVS ≥ DVSEND handling, or V1 will fail at 0.1 kg ha⁻¹.
2. **Crop adapters:** `core/models/yield/potato/` (tuber DMC rule §5, LINTUL-POTATO fallback `lintul_potato.{hpp,cpp}` with the §2.2 [D] fixes, TI diagnostic) and `core/models/yield/maize/` (kernel display rule §5, SIMPLE fallback `simple.{hpp,cpp}` usable for both crops).
3. **Parameters** `data/params/yield/{potato,maize}/`: `wofost72_potato_701.yaml`, `wofost72_grain_maize_203.yaml` (generated by a script from WOFOST_crop_parameters `wofost72` @ `fc6eda46`, every value `{v, unit, conf: M-sw, src, sha256}`); `lintul_potato_kooman1995.yaml` (`conf: M`, src potato-033, page); `simple_{potato_desiree,maize_mccurdy}.yaml` (src shared-089 p. 4); `soils/*.yaml` [E]. C6c writes `calibrated/*.yaml` with `conf: C`. The YAML loader rejects values without `conf` and `src`.
4. **Verification** `research/yield/wofost/`: `fetch_pcse_cases.py` (downloads the 12 × 10 YAML files at the pinned commit into `data_external/pcse_wofost72_cases/`, writes a MANIFEST with SHA-256 and licence), `convert_cases.py` (YAML → run spec + forcing CSV), `compare.py` (per-day, per-variable comparison against each file's `Precision`; JSON + HTML report; non-zero exit on any failure), `pcse_crosscheck.py` (PCSE in the venv, C-X on Hungarian forcing), `plausibility.py` (Lincoln, Lelystad, Kooman Ch. 7 numbers from §3, reported only), `fetch_weather.py` (Open-Meteo daily, §6).
5. **CLI and schema hooks (coordinator one-liners):** add subdirectories to CMake. In `model_profile.schema.json` add `yield-wofost-potato`, `yield-wofost-maize` (variant Y, standalone) and, in C6b, `-botanical`/`-fractal` variants for each, plus `yield-lintul-potato` and `yield-simple` (standalone only). In `run_spec_v2.schema.json` add `daily_field_weather_file` and, in the `yield` object, `model`, `mode` (`pp`|`wlp_fd`), `crop_start` {date, type `sowing`|`emergence`}, `crop_end`, `soil`, `co2_mode`, `variety`. Dispatch in `cli/src/cmd_simulation.cpp` (`try_run_yield`) by profile prefix. Output a daily stand CSV and frame block `yield{date, DVS, TSUM, LAI, TAGP, TWLV, TWST, TWSO, TWRT, TRA, SM, RD, per_plant_*, tuber_fw_g | kernels_n}`. Bundle: `cropsim-yield-run-1` unchanged in shape.
6. **Tests** `tests/cpp/yield/{wofost,potato,maize}/` (Catch2, ctest label `yield`): V0 component cases (read the YAMLs directly; skip with a clear message if `data_external` is absent, and never pass silently in CI mode); mass and water-balance identities; determinism (two runs byte-equal); forcing-reader negatives (missing column, non-monotone date, NaN, wrong units header); LINTUL Table 6.3 smoke; SIMPLE arithmetic anchors. `compare.py` runs V1/V2 for all 24 cases.
7. **Examples** `examples/yield/{potato,maize}/`: `pcse_{pp,wlp}_{10..16|40..44}.json`, `hungary_*` scenarios (§6), `lincoln_pp_1986_2004.json`.
8. **C6b coupling** (after E4): `core/models/coupling/src/field_yield_coupler.cpp` implementing §5. Add the closure and organ-identity tests in `tests/cpp/coupling/` (new file). Note in `docs/YIELD_COUPLING.md` (new section, coordinator).
9. **C6c calibration**: `research/yield/calibrate_field/` with the §4 splits, report `examples/yield/{potato,maize}/calibration/index.html`.
10. **Done =** V0–V2 pass for all 12 site indices with no tuning; C-X reported; plausibility table reported; a handoff listing every [D] resolution and every [?] still open. All existing golden hashes are unchanged.

## Items needing the user

1. **Approve Y = WOFOST 7.2 for potato and maize**, the fallbacks (LINTUL-POTATO; SIMPLE) and exact-precision V1/V2 gates.
2. **Approve the [M-sw] provenance kind** (§2.3), or require mapping of the sources first (item 4).
3. **Allow direct dataset downloads (data, not articles):** PCSE test YAMLs (EUPL, GitHub), WOFOST_crop_parameters `wofost72` (EUPL), Raymundo potato set (CC0, Dataverse), DROPS (CC BY-SA 4.0) and genetic-progress panel (CC BY 4.0) from Recherche Data Gouv, Open-Meteo daily ERA5 for the listed sites, and `pip install pcse` in the project venv. EU-SoilHydroGrids needs an ESDAC registration; say if you want it or accept HYPRES class means [E].
4. **NOW retrieval list (not downloaded):**
   - Boons-Prins et al. 1993, *Crop-specific simulation parameters for yield forecasting across the European Community* (CABO-TT Simulation Reports 32; https://edepot.wur.nl/308997): source of Potato_701 / Grain_maize_20x; resolves the maize TWSO grain/cob question.
   - de Wit et al. 2019, 25 years of the WOFOST cropping systems model, https://doi.org/10.1016/j.agsy.2018.06.018
   - WOFOST system description (software doc, PDF from https://wofost.readthedocs.io/en/latest/), for mapping as a citable source.
   - Raymundo et al. 2018 data paper, https://doi.org/10.18174/odjar.v4i0.15813
   - Millet et al. 2016 (DROPS), https://doi.org/10.1104/pp.16.00621
   - Welcker et al. 2022, https://doi.org/10.1038/s41467-022-30872-w
   - Fleisher et al. 2017 AgMIP potato (potato-016, still missing), https://doi.org/10.1111/gcb.13411
   - Ritchie, Griffin & Johnson 1995 SUBSTOR (potato-069, missing), https://doi.org/10.1163/9789004684348_020
   - Jones & Kiniry 1986 CERES-Maize book (maize-090 holds only a review; no DOI), as context only.
5. **Track E dependency:** C6b coupling waits for E4 (potato sympodial axis, maize leaf ranks, gradual elongation). C6a can start immediately.

## Coordinator decisions, 2026-12-04 [D]
Applied under standing rule 6 (choose the more complete solution and record it as [D]):
1. WOFOST 7.2 is accepted as Y for both potato and maize. The fallbacks are LINTUL-POTATO (potato) and SIMPLE (a season-total bound for maize). Each PCSE reference case must be reproduced at its stated precision.
2. New provenance label `[M-sw]`: a value taken from a pinned software dataset, cited as repository + commit + key path. It counts as sourced, but it is reported apart from page-mapped [M]. Where possible, the primary paper (Boons-Prins 1993) is mapped as well.
3. Datasets are data, not articles, so direct download is allowed: PCSE tests and crop parameters (pinned commit), Raymundo 2018, DROPS, Welcker 2022, Open-Meteo/ERA5 daily weather. `pcse` is installed in the project venv as the verification oracle. Papers are retrieved only through NOW.
4. Soil uses HYPRES texture-class averages [E] until the user registers with ESDAC (optional; does not block).
5. Split: C6a (standalone engine plus verification) starts now; C6b (3D coupling) waits for E4.

## C6 calibration result and held-out status (revised after the independent review, 2026-12-04)

Full report: `examples/yield/wofost/calibration/index.html`; review: `C6_CALIBRATION_REVIEW.md`. Held-out errors below are bias % / RRMSE % of storage-organ dry matter, stratified by water regime (PP watered, WLP-FD rainfed), from the stored per-case outputs.

| Held-out group (watered, PP) | n (all / no overlap) | Default [M-sw] | Phenology [C] | Phenology + growth [C] |
|---|---|---|---|---|
| Maize, Hungarian DROPS | 4 | +66.5 / 68.6 | +54.6 / 57.5 | **+1.8 / 19.7** |
| Maize, Welcker 2022 | 14 / 12 | +31.7 / 33.2 (no overlap +30.1 / 31.8) | +22.2 / 25.0 (+20.3 / 23.4) | **-19.6 / 22.1** (-20.4 / 23.0) |
| Potato, central-EU Bintje | 5 | -20.2 / 24.8 | -21.3 / 25.8 | -10.5 / 18.7 |
| Potato, other cultivars | 11 | +14.5 / 22.1 | +12.0 / 20.2 | +25.2 / 29.8 |
| **Rainfed (WLP-FD)** | | | | |
| Maize, Hungarian DROPS | 5 | -38.3 / 80.9 | -32.7 / 80.0 | -63.2 / 82.6 |
| Maize, non-HU rainfed DROPS | 13 | -30.8 / 67.7 | -38.8 / 61.1 | -59.5 / 72.1 |
| Maize, Welcker 2022 | 8 | -56.0 / 71.6 | -61.9 / 68.9 | -76.2 / 81.7 |

Conclusion. Under watered conditions the calibration transfers in level for maize (Hungary +1.8 % / 19.7 %, Welcker -19.6 % / 22.1 %); the default over-predicts watered maize by 32 to 67 %. Potato is mixed, and its growth multiplier sits on its bound with no across-site skill. The rainfed failure is attributed to the generic soil assumption [E] (DROPS rainfed runs use the generic medium soil; the Hungarian rainfed cases simulate 0.36 to 1.5 t against 4.6 to 6.6 t observed), not to the growth parameters; that attribution is untested. The earlier statements that "yield calibration does not transfer" and that default growth with [C] phenology is recommended are withdrawn: no change to shipped defaults is claimed.

Held-out validity. Only the default [M-sw] errors are untouched. Phenology [C] was fitted on training data only. The growth variant's 0.7 to 1.3 bounds were set after a wider-grid fit had been scored on all held-out groups, and the earlier recommended set was chosen after seeing held-out results. Welcker l1 and l2 repeat the DROPS training site-years Gaillac 2013 and Nerac 2013, and 12 of 23 potato cultivar-transfer cases (Tylstrup 1981 to 1983) share site-years with training cases; the code check is `research/yield/wofost/heldout_overlap.py`, run by the report builder and covered by a test. The access log records guard-mediated accesses only.

Open items: (1) rainfed site-soil gap: site soils for the DROPS rainfed experiments, then a test on unscored cases; (2) Yang 2004 Lincoln PP check, the clean test of the growth variant (not yet run); (3) LINTUL-POTATO TI diagnostic in the Hungarian potato scenarios (not delivered). Corrections: DROPS station/ERA5 radiation ratio is 0.876 to 1.074 over 18 environments; 22 Welcker environments are scored, not 30. DROPS-derived files carry CC BY-SA 4.0 share-alike notices (`LICENSES/THIRD_PARTY.md`).

### Site soils for rainfed trial sites and Hungarian scenarios (post-review soil input change, rule fixed before the look, 2026-12-04)

The generic medium soil was replaced by site soils under the fixed rule `data/params/yield/wofost/soils/SITE_SOIL_RULE_v1.json` (SoilGrids 2.0 CC BY 4.0 texture, SOC, coarse fragments per layer 0-100 cm -> HYPRES class per layer [M: shared-093 p. 7 and 9] -> single-layer WOFOST soil; manifest `soils/SOILGRIDS_MANIFEST.json`, raw responses `soils/soilgrids_raw/`). Dataset soils take precedence (Raymundo DSSAT potato soils unchanged); DROPS and Welcker metadata carry no soil data. [E] items: pF 2.0/4.2 conventions, 30 cm topsoil boundary and the same class rules for subsoil, coarse-fragment reduction, root-zone averaging, RDMSOL = crop RDMCR (soil limitation unknown), initial water at field capacity, SOC >= 120 g/kg organic threshold, pixel fallback by median of the first valid neighbour ring (Debrecen scenario: ring 10); Ks unit cm d-1 is [D]; Welcker WLP keeps the generic soil (no coordinates). Training outputs are identical to the old ones; one new held-out look was taken and is disclosed. Rainfed bias improves only partly and PP is unchanged: see `examples/yield/wofost/calibration/index.html` and `report_sitesoils.json`. Hungarian scenario results: `examples/yield/wofost/hungary/results.csv` (old class-soil results kept in `results_v1_class_soils.csv`).
