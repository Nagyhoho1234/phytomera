# Baseline single-plant model plausibility audit (F/B/S, tomato, maize, potato)

> Status 2026-12-04 (track E, second round after the follow-up review `TRACK_E_REVIEW.md` F.0-F.8): the fix plan is implemented as
> model version 2 (version 1 stays frozen). **113** passing checks are independent of the model's own parameter sources, of
> calibration and of the amended T15/T16 rules (previous round, re-tagged per review F2: 120; version 1: 93). T14/T15/T16 are design/consistency checks without literature numbers; without them the figure is 109 of 140 independent checks. By evidence category
> (version 1 / previous round / this round): independent 101 / 147 / 120 passing, in-sample 32 / 146 / 134, calibrated [C] 11 / 40 /
> 42. Counting in-sample and calibrated checks too, 296 of 385 pass (previous round 333, version 1 144); the drop comes from P0-5:
> S sink strengths are now mapped organ potentials (TOMSIM fruit and vegetative unit, tomato-072; maize kernel G5, maize-032;
> LINTUL-POTATO tuber sink, potato-033; potato leaf area by rank, potato-002) instead of the B potentials, leaf area is S carbon x
> SLA without the B cap, and the free reserve is bounded at 30% of the leaf dry mass (TOMGRO feedback, tomato-065 p3) and
> reported (`nonstructural_reserve_dry_g`, `total_dry_matter_g`). 89 checks fail on version 2; each has a written, sourced reason in
> `tests/plausibility/known_failures.py` (strict xfail), which documents a limitation and does not make the value acceptable. Main
> open limitations: the tomato seedling has no mapped sink during the first-leaf lag (T15, T3), the large S canopy from the TOMSIM unit sink, SLA 334 cm2 g-1
> with [E] light thresholds and the RUE-LAI feedback (T5max, T11, T16 rise; TOMSIM's own LAI over-prediction, tomato-072 p247, is attributed there to overestimated SLA), seed-started temperature and light contrasts (T12dm, T13dm, T14), true-seed potato.
> See `docs/REBASELINE_2026-12.md`; before/after report `examples/plausibility/report/index.html`.

Audit date 2026-12-04, repository `main` at `b726a70`. Diagnosis and fix plan only; no model code or parameter was changed. Pages are one-based physical PDF pages from `literature/maps/<id>.md`, `literature/PARAMETER_TABLE.csv` and `literature/addendum/`. Provenance flags follow the project rule: **[M]** mapped, **[E]** estimate, **[D]** design/derived, **[?]** unknown. Pheno4D and TomatoWUR are held out. They appear below only as a symptom and must never be used for fitting.

## 1. Method

- Native CLI `E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin/cropsim.exe`, build `1fa4dd8`. `git diff 1fa4dd8 b726a70` touches only mesh emission in `core/src/sim/geometry.cpp`. `development.cpp`, `resources.cpp`, `simulation.cpp` and the crop templates are identical, so these daily trajectories represent HEAD.
- Runs: six `examples/single-plant/*.json` fixtures, plus all 27 crop × parameter set × F/B/S combinations at 20 °C, 6 MJ PAR m⁻² d⁻¹, no stress, seed 42, template defaults (leaf removal enabled). Scratch outputs, specs and probe runs are under `E:/Paradicsom_fejlődés/work/model_audit_2026-12-04/` (`sweep/`, `probe/`, `s_*.csim.json`).
- Probe runs changed template parameters only through the documented `/overrides` JSON Pointer mechanism. They separate parameter errors from structural errors.
- Comparison with literature uses dry matter (`dry_biomass_g` in the bundle frames). The metrics CSV reports only fresh mass.

## 2. Symptom table

| # | Symptom as reported | Reproduced (this audit) | Root cause (file:line) | Class |
|---|---|---|---|---|
| 1 | Tomato "B" baseline: d120 height 2.357 m, leaf area 0.065 m² | Yes, but the fixture is **S** (`reduced-dm`), not B. S d120: 0.0647 m², 10.7 g DM standing + 2.2 g harvested. B at d120 has 1.44 m² and 230 g DM, which is plausible. | S budget starts from a stranded seed reserve and stays in an exponential, source-limited phase all season (R1–R5 below). Height is not coupled to carbon (R6). | Implementation bug + missing process + parameter |
| 2 | Tomato S warmer (24 °C) vs cooler (16 °C): d127 LA 0.0375 vs 0.320, A spikes then collapses | Yes. d127: 0.0375 vs 0.320 m². DM d120: 6.3 vs 51.7 g. Warmer LA rises from 0.053 (d140) to 0.227 (d165), then falls to 0.029 (d180) and freezes at 31.7 g DM from d180. | Temperature acts only on development. Faster development sets all 70 fruits on a tiny plant, and the binary "filling" switch drops leaf share from 0.6 to 0.2 (R4). When the last fruit is picked (d150) the switch flips back and leaves surge (spike). Leaf senescence runs on calendar age 80 d (`development.cpp:258-259`), and topping already stopped new leaves (~d90 at 24 °C). The canopy then dies and the respiration trap (R3) freezes the plant. | Design simplification + missing process |
| 3 | S halved PAR: 4.6 g vs 440 g; water 0.6/N 0.8: 16 g | Yes. Total DM produced by d211 (standing + harvest): 0.69 g at 3 MJ vs 66.5 g at 6 MJ (ratio 0.010). Water/N limits: 2.0 g (ratio 0.031). The reported 4.6 g and 16 g are standing fresh mass at d211. | RGR ≈ k·PAR·RUE·LAR − m applies all season because the plant never approaches canopy closure (LAI ≤ 0.4). Halving PAR roughly halves RGR, and over 200 days the gap compounds into ~100×. The same compounding applies to the stress multiplier (`resources.cpp:58-61`). With S tuned to plausible size (probe §6), it instead saturates at the B potential and becomes light-insensitive (R5). | Missing process (sink/source structure) + bug (R1) |
| 4 | Maize `leaf_area_m2` constant 3.7e-5 m² | Yes: `modern_hybrid`, variant S, any forcing (sweep and lesson "Tomato versus maize", `unity/.../LessonCatalog.cs:126`, maize `reduced-dm` + Baseline preset). From d14 to d150: DM 0.248 g, LA 3.74e-5 m², while height reaches 2.82 m and leaf count 20. | On d14 the remaining 0.17 g seed reserve is redistributed into the first stem internode, whose full-length potential is 58.8 g fresh (`development.cpp:115-116`, `resources.cpp:33-37, 97-103`). The leaf receives 2 mg. Gross ≈ 0.0005 g d⁻¹ < maintenance 0.015 × 0.248 = 0.0037 g d⁻¹. Maintenance is capped at available carbon (`resources.cpp:62-64`), so growth is exactly zero forever (respiration trap). A 4× larger reserve (probe `m_res1`) or literature LMA 36 (`m_lma36`) does not escape it. | Implementation bug |
| 5 | Pheno4D domain gap: tomato 12–21 DAE height 359 mm (synthetic) vs 105 mm (real); maize matched | Symptom confirmed from `examples/dataset/report/index.html` (also leaf length 150 vs 33 mm, granularity caveat). Model reason reproduced against **mapped, in-corpus** data: Merlice B/S at 440 °Cd since emergence (base 4) is 107 cm tall with 14 leaves, versus 13 cm and 5.4 leaves observed (`tomato-038` p11 Fig. 6). | No lag before the first true leaf, and every internode is created at full final length on appearance (`development.cpp:104-116`). Leaves and internodes have no rank-dependent size. Maize "matches" by coincidence: its first internode is also full length (0.13 m), and leaf 1 is a full 0.8 m blade (synthetic leaf length 487 vs real 101 mm). | Design simplification (missing organ elongation/size ontogeny) |

## 3. Root causes

### 3.1 Reduced dry-matter model S (`core/src/sim/resources.cpp`)

**R1. Propagule reserve is committed in one or two days, mostly to non-photosynthetic organs [bug].** `available = reserve + gross − maintenance` is offered to all current demands. Unmet demand absorbs the remainder through redistribution (`resources.cpp:64, 92-103`). The reserve carries over only if total demand is smaller. Tomato: on d7 cotyledons receive 0.62 mg (capped by their age-based expansion, `development.cpp:256`). On d8 the root takes the remaining 2.2 mg. Cotyledons end at 2.9e-5 m² instead of their 3.9e-4 m² potential. Maize: the reserve goes into the first internode (R2). Literature uses gradual release. GRAAL maize uses seed DM 0.29 g, seed supply rate 0.15 d⁻¹ and reserve supply 0.05 d⁻¹ (`maize-009` p4 Table 1). Potato mother-tuber supply stops at LAI 0.75 (`potato-031` p2).

**R2. Demand equals the full final mass of an organ on the day it appears [bug/design].** Stems and roots: `potential_mass = π r² L ρ` from instantly full-length geometry (`resources.cpp:33-37`; segments created at full `internode_length_m` and `stem_radius_m`, `development.cpp:115-116`). Lateral roots are also appended at full length (`development.cpp:211-212`). The fractal root system is created in one day (`development.cpp:214-244`). Demand `potential·df − dry` (`resources.cpp:72-75, 107`) is therefore a one-day pulse. Maize internode 1 demands 8.8 g DM on its first day, 35× the seed. Literature treats organ sink strength as a **potential growth rate** over an expansion period. Examples: logistic internode elongation (`tomato-038` p10 Eq. 4, p8 Table 3), internode expansion lasting 124–154 °Cd (`tomato-015` p7), beta-function potentials (`tomato-038` p6), and GRAAL `effective growth = potential growth × R` (`maize-009` p12 Eqs. 33–34).

**R3. Maintenance is double-counted against a net RUE and creates an absorbing zero-growth state [unit/basis + bug].** Production uses `assimilation_rue_g_mj` in g **DM** per MJ intercepted PAR (`resources.cpp:48, 58-61`; template note at `tomato.yaml:417-421`). Literature RUE/LUE values are derived from measured DM increase and are already net of respiration. Examples: `tomato-072` p45 Table 2, LUE 2.60–4.04 g DM MJ⁻¹ from growth analyses; LINTUL uses LUE without explicit respiration (`potato-031` p5). The code then subtracts an unsourced `0.015 × dry_biomass` per day (`resources.cpp:62-63`; no template record, hidden fallback). It is temperature-independent and capped at available carbon. When gross ≤ maintenance, growth is exactly zero and cannot recover (maize S, warmer tomato from d180). Where maintenance is explicit in the literature, it is organ-specific, temperature-dependent and RGR-reduced: tomato leaves/stem/roots/fruit 0.03/0.015/0.01/0.01 g CH₂O g⁻¹ d⁻¹ at 25 °C (`tomato-072` p236); maize 0.01/0.006/0.005/0.005 (`maize-032` p21); Q10 = 2 (`M02` p260) or 1.4 (`tomato-017` p5); `Rm·(1 − e^(−33·RGR))` (`tomato-072` p113, 237; `tomato-018` p2). Those coefficients apply to a **gross** assimilation model and are not consistent with the net RUE used here.

**R4. Partitioning is a binary vegetative/filling switch with fixed, unsourced fractions [design simplification, hidden E].** `resources.cpp:76-85`: leaf/stem/root 0.6/0.2/0.2 before any fruit demand exists, then leaf/fruit/stem/root 0.2/0.6/0.1/0.1. None of these fractions has a template record. Fruit number is fixed per truss (`development.cpp:179-185`, `fruit_per_truss` 7, `tomato.yaml:373`). Anthesis follows the calendar/thermal clock regardless of plant size. A 0.8 g plant therefore carries 14 fruits (d60) and loses two thirds of its leaf allocation. The switch flips back when the last fruit is picked, which causes the warmer-run spike. Literature uses sink-strength-proportional partitioning: fruit fraction `nf/(nf + 2.96)`, vegetative-unit:fruit sink ratio 2.96–3.0 (`tomato-072` p152-153, p191), vegetative sink 2.8 g d⁻¹ plant⁻¹ (p191), root sink 15% of above-ground vegetative (p238), root share 13% at first anthesis falling to 4% (p115, p134). Fruit set depends on source: 0.37 flowers g⁻¹ vegetative-unit DW (`tomato-056` p53); fruit DM share is ~70% only in a full-grown crop (`tomato-056` p10).

**R5. S is bounded by B's instantaneous potential geometry and has no sink-limited regime of its own [design].** Leaf area is `min(B potential area, leaf DM / LMA)` (`resources.cpp:113-114`), and all demands are B potentials. Probe `t_all_p6` (RUE 3.0, LMA 33, reserve 0.03 g) gives S d120 = 234 g DM, essentially the B value of 230 g. Halving PAR with the same parameters gives 2.3 g (`t_all_p3`). The model is therefore bistable: it is either capped by B (light-insensitive above a threshold) or exponentially starved. Literature crop-growth-rate elasticity to radiation is 0.89–1.00 and total-DM elasticity 0.66–0.89 (`tomato-018` p4 Table 2). Neither regime reproduces that.

**R6. Height and stem geometry ignore carbon in S [design].** Stem length comes from the development clock only, so S height equals B height (sweep). S tomato at d120 carries 1.33 g stem DM over 2.357 m (0.56 g m⁻¹), against 9.9–26.4 g m⁻¹ measured (`tomato-072` p165).

**R7. Leaf lifespan and stress act on calendar days and development clocks without sources [E].** Leaf expansion (12–14 d) and senescence (80 d + 30 d decline) use calendar age (`development.cpp:246, 256-259`), so warmer plants lose their canopy as early as cooler ones. Age-based leaf removal (`development.cpp:254-255`, default on in the template) empties the topped RX958 canopy by d211 (B/F/S LA = 0). Commercial crops keep LAI ≈ 3 by picking leaves below the ripening truss (`tomato-072` p31). The stress multiplier also slows leaf appearance by √stress (`development.cpp:76`) and fruit maturation linearly (`development.cpp:269`), with no mapped source.

**R8. Parameter values outside or at the edge of mapped ranges [parameter provenance].**

| Parameter (file:line) | Current | Mapped evidence | Note |
|---|---|---|---|
| tomato `assimilation_rue_g_mj` (`tomato.yaml:417`) | 2.5 [E] | LUE 2.60–4.04 g DM MJ⁻¹ intercepted PAR, Counter, `tomato-072` p45; 3.07–3.10 absorbed sunlight PAR, `tomato-010` p4 | Below the mapped range |
| tomato `leaf_mass_per_area_dm_g_m2` (`tomato.yaml:244`) | 40 [E] | SLA 300–400 cm² g⁻¹ winter/spring crops, 175–250 summer (`tomato-072` p31); young leaves 230/354 (p79); 274–301 high-wire (`tomato-013` p35); TOMGRO 0.024–0.075 m² g⁻¹ (`tomato-017` p5) | 40 g m⁻² = 250 cm² g⁻¹, summer-crop value. Seedlings and low light need 25–33 g m⁻². Exponential-phase RGR is directly proportional to SLA (probe: LMA 28 → d120 LA 1.11 m²) |
| maize `leaf_mass_per_area_dm_g_m2` (`maize.yaml:245`) | 60 [E] | Structural 36.1 g m⁻² (`maize-004` p8); SLA cap 400, field max 300 cm² g⁻¹ (`maize-032` p8) | Too high by 1.7× |
| potato `leaf_mass_per_area_dm_g_m2` (`potato.yaml:268`) | 45 [E] | Bintje green-leaf SLA 183 cm² g⁻¹ = 55 g m⁻² (`potato-010` p7) | Acceptable [E] |
| light extinction (hidden, `resources.cpp:59`) | 0.65, no record | tomato 0.58 (`tomato-017` p5), 0.75 (`tomato-072` p45); maize 0.55 Hybrid-Maize, 0.65 CERES (`maize-032` p7) | Needs crop records |
| ground area per plant (`config.cpp:382`, `resources.cpp:48`) | 0.4 m² for every crop | tomato 2.5 pl m⁻² (`tomato-018` p4 reference); potato 4 pl m⁻² (`potato-031` p4); maize 79,000 pl ha⁻¹ (`maize-092` p7) | Make crop-specific: 0.4 / 0.25 / 0.127 m² |
| maintenance, allocation fractions, `structural_fresh_density_g_m3` (hidden fallbacks) | 0.015 d⁻¹; 0.6/0.2/0.2 and 0.2/0.6/0.1/0.1; 1e6 g m⁻³ | See R3, R4 | Not in any template; recorded only as backend fallback [E] |

### 3.2 Architecture in B and F (`core/src/sim/development.cpp`)

**G1. No organ ontogeny.** Internodes appear at final length (`:115-116`), leaves have one size for all ranks (`:117-125`), and the first true leaf appears at emergence with no lag (`:75-76`). Tomato B therefore holds 31 g DM and is 107 cm tall at 440 °Cd, against 0.9 g and 13 cm observed (`tomato-038` p11). It reaches plausibility only around 1035 °Cd (101 g vs 60.5 g; 235 cm vs 110 cm). The observed Merlice internode counts (9.0 at 560 °Cd, 21.2 at 1035 °Cd) imply a 38.9 °Cd phyllochron with a ~210 °Cd lag before the first phytomer [D from `tomato-038` p11]. The model uses 32.5 °Cd and no lag. At first-truss anthesis the model has 20–22 leaves, against 11.1–17.0 observed (`tomato-072` p25 Table 3).

**G2. Maize leaf-size profile.** Every blade is 0.8 × 0.08 m (416 cm²) from leaf 1 (`maize.yaml:297-302`). Leaves 1–4 should be about 9.8 × rank cm² (`maize-057` p3), with a Gaussian rank profile peaking at 855 cm² at rank 13.8 and a 4.5-rank width (`maize-052` p7). The largest leaf is 640–990 cm² for 17–21 leaves (`maize-015` p7). The 0.13 m, 12 mm radius internode created at leaf 1 gives 29.8 g B dry mass at V3. Early maize internodes stay short until stem elongation begins; no mapped maize internode-elongation function was located [?].

**G3. Potato stacks all 45 leaves on one vertical axis.** `max_leaf_count` 45 × `internode_length_m` 0.04 m (`potato.yaml:381, 301`; `development.cpp:104-116`) gives 1.86 m height in all six potato runs. Mapped data: main stem 27–45 cm (`potato-015` p12), 25/40 cm for TPS/seedling tuber (`potato-004` p5), plant height 47–64 cm (`potato-020` p20). The main stem ends in an inflorescence after ~18 leaves; further leaves are on sympodial and basal branches (`potato-002` p8), with 32–38 leaves per stem system at 70–75 DAE (p8).

### 3.3 Reporting and lesson consistency

- `state.cpp:73` sums only `leaf` into `leaf_area_m2`, while S intercepts with leaves plus cotyledons (`resources.cpp:56`). Early tomato S leaf area is under-reported by up to 60% (d14: 1.9e-5 reported vs 4.8e-5 m² intercepting).
- The guided lesson "Cooler versus warmer" (`LessonCatalog.cs:95-99`) says "the cooler plant reaches the same stage later rather than simply being smaller". Current S output shows the warmer plant 8.5× smaller in leaf area. The "Tomato versus maize" lesson (`:126`) shows a frozen 0.25 g, 2.8 m maize. Hold both lessons until re-baselined.

## 4. Screen of all 27 combinations (20 °C, 6 MJ PAR)

| Crop / set | F, B | S | Flags |
|---|---|---|---|
| tomato rx958, calypso, calypso_long_cycle, counter, merlice, determinate | Mid-season LA 1.4–2.0 m² and DM 140–300 g are plausible. Early phase is 30–100× too heavy and 5–8× too tall (G1). Merlice B reaches 7.2 m by d211 (100 leaves, no topping); counter 5.4 m. rx958 canopy LA reaches 0 by d211 (R7). | Every set follows the same starved trajectory: d60 0.79 g, d90 4.2 g, d120 9–11 g DM; peak LA 0.12–0.66 m² only after fruit removal. Harvested fruits ≈ 0.5 g DM each, against 2.6–5.4 g (`tomato-056` p165). | R1–R7, G1. S height = B height (R6). |
| maize modern_hybrid | Peak LA 0.76 m² and height 2.8 m are plausible. 311 g DM at d120, 102 g kernel DM (HI ≈ 0.35, below 0.48–0.54). 29.8 g DM at V3 (G2). | Frozen from d14 (symptom 4). | R1–R3, G2 |
| potato bintje | Peak LA 1.08 m², tubers 240 g DM; height 1.86 m (G3) | Survives because of its 10 g mother-tuber reserve: peak LA 0.63 m², tubers 84 g DM | G3; S partly OK |
| potato tps_reference | Similar to bintje B; height 1.86 m | Starved like tomato: d90 0.40 g, peak LA 0.038 m², tubers 1.1 g DM | R1–R5, G3 |

B and F differ only by the bounded stochastic perturbation (≤2%), as designed. B and F ignore PAR entirely (probe `t_B_p3` equals the baseline). B/F must not be used for light or resource lessons. That is by design (potential growth), but the UI should state it.

## 5. Prioritised fix list

Order is chosen so that each step can be verified by the benchmarks in §7 before the next. Every new coefficient gets a template record with `conf`, `src`, `rows`. Code-only fallbacks are removed or turned into explicit [E] records.

| P | Fix | Files / parameters | Literature | Expected effect |
|---|---|---|---|---|
| **P0-1** | **Gradual propagule reserve release.** Release `k_seed × reserve` per day into the available pool. Keep the remainder as a separate seed pool, not as a generic surplus. For seed tubers, supply until canopy LAI 0.75. Add records `propagule_release_rate_per_day` (maize 0.15 [M], tomato/TPS 0.15 [E transfer]) and `mother_tuber_supply_end_lai` 0.75 [M]. | `resources.cpp:62-64, 97-103, 124`; `simulation.cpp:288-290`; templates `phenology.simulation` near `initial_propagule_reserve_dm_g` (`tomato.yaml:239`, `maize.yaml:240`, `potato.yaml:263`, `tps_reference.yaml:98`) | `maize-009` p4 Table 1; `potato-031` p2 | Cotyledons can reach their full 3.9e-4 m² potential instead of 2.9e-5 m², roughly a 10× better start for tomato and TPS. Maize seed carbon reaches leaves 1–4. |
| **P0-2** | **Demand as a potential growth rate.** Give stems and roots an elongation state: internode length `L(t) = maxlen / (1 + e^(−klen (tt − tmlen)))` in thermal time since appearance. Lateral and fractal roots grow over a declared duration. Daily demand is the increment of potential mass. Geometry reads realized length (fixes R6 and G1 together). | `development.cpp:104-116, 201-252`; `resources.cpp:33-37, 72-75, 107`; new records `internode_elongation_klen`, `internode_elongation_tmlen_degC_day` | `tomato-038` p8 Table 3 (Merlice maxlen 0.071 m, klen 0.02 °Cd⁻¹, tmlen 116 °Cd, base 4) and p10 Eq. 4; `tomato-015` p7 (124–154 °Cd duration); `maize-009` p12 Eqs. 33–34 | Removes the one-day sink pulses. Maize internode 1 demand drops from 8.8 g on day 1 to a small daily increment. Tomato height at 440 °Cd falls from 107 cm toward the observed 13 cm. |
| **P0-3** | **Make respiration basis consistent.** For the RUE-based S profile, use net production with no separate maintenance term (LINTUL convention) [D]. Keep `respired_dry_g` at 0, or reserve it for an explicit future gross-assimilation profile. If explicit maintenance is retained instead, it must use gross assimilation, organ coefficients, Q10 and the RGR factor, never a net RUE. | `resources.cpp:62-64, 123`; remove hidden `maintenance_respiration_per_day` fallback; doc update in `SINGLE_PLANT_SCIENTIFIC_AUDIT.md` ledger section | `tomato-072` p45 (LUE from DM growth); `potato-031` p5 (LINTUL LUE); for a gross variant `tomato-072` p113, 236-237, `maize-032` p21, `M02` p260 | Eliminates the absorbing zero-growth state (maize S, warmer d180+). Adds ~0.015 d⁻¹ to seedling RGR and ~30–50% to mid-season growth at current sizes. The conservation identity stays valid (respired term 0). |
| **P0-4** | **Sink-strength partitioning.** Replace the binary switch with partitioning proportional to organ potential growth rates. Tomato: one fruit's potential growth rate from its age (existing fruit clock); vegetative unit = 2.96–3.0 × one fruit; root = 15% of above-ground vegetative sink (or 13% → 4% table); leaf:stem 7:3. Maize/potato: stage-based partition tables from mapped LINTUL/Hybrid-Maize sources, [E] until mapped. Unused supply goes to reserve, not into any organ beyond its rate. | `resources.cpp:65-110`; new tomato records `vegetative_unit_to_fruit_sink_ratio` 2.96 [M], `root_sink_fraction_of_aboveground_vegetative` 0.15 [M], `leaf_stem_partition_ratio` 0.7 [M] | `tomato-072` p33, p152-153, p191, p238, p115, p134; `tomato-056` p10, p137 | Fruit share rises gradually with fruit number instead of jumping to 60%. Leaves keep growing while fruits set, which removes the warmer-run inversion and the spike. |
| **P0-5** | **Source-dependent fruit set and an S-specific leaf area.** Set flowers/fruits per truss from the vegetative source (0.37 flowers g⁻¹ vegetative-unit DW, capped by `fruit_per_truss`), or abort fruits when the source/sink ratio is below a declared threshold [E]. Leaf area = leaf DM × SLA with SLA bounded in [0.024, 0.075] m² g⁻¹ and rising at low light. It is no longer capped by B potential area, so S has a light-responsive regime (R5). | `development.cpp:172-187`; `resources.cpp:111-117`; records `fruit_set_flowers_per_g_vegetative` 0.37 [M], `sla_min_m2_g`/`sla_max_m2_g` [M] | `tomato-056` p53; `tomato-017` p5; `tomato-072` p31, p79, p217 | Fixes symptoms 3 and 2: halved PAR should give total-DM ratio ≈ 0.5–0.65, not 0.01, and warmer/cooler stays within the elasticity window. |
| **P1-1** | **Parameter corrections (only together with P0).** tomato RUE 2.5 → 3.0 [E within M range]; tomato LMA 40 → 33 (SLA 300) or the bounded SLA of P0-5; maize LMA 60 → 36; crop-specific ground area 0.4 / 0.127 / 0.25 m² and extinction 0.58–0.75 / 0.55 / [?] as template records | `tomato.yaml:244, 417`; `maize.yaml:245`; new `ground_area_m2`, `light_extinction_coefficient` records; `config.cpp:382`, `resources.cpp:48, 59` | Table in R8 | Probe `t_rue3_lma33`: tomato S d120 210 g DM, 1.44 m². **Applied without P0, the change moves S onto B's cap and leaves halved PAR at 0.3% (probe `t_rue3_lma33_par3`). Do not merge it alone.** |
| **P1-2** | **Tomato ontogeny in B/F.** Delay the first true leaf (~210 °Cd base 4 after emergence [D]); internode elongation as in P0-2; leaf size increasing with rank for the first ~9 leaves [E pending a mapped tomato rank profile]. | `development.cpp:36-53, 75-76, 104-125`; `merlice.yaml`, `tomato.yaml:290-316` | `tomato-038` p8, p10-11; `tomato-072` p25-26 (11–17 leaves at first anthesis; mean leaf size 236–493 cm²) | Merlice height at 440/1035 °Cd → ~10–20 / ~100–130 cm; B DM at 440 °Cd falls from 31 g toward ≈1 g. Mitigates the Pheno4D gap, which must still not be fitted. |
| **P1-3** | **Maize leaf rank profile and delayed internode elongation** | `development.cpp:117-125`; `maize.yaml:287-302`; new rank-profile records | `maize-052` p7; `maize-057` p3; `maize-015` p7; `maize-004` p6 | Seedling blades 5–30 cm instead of 80 cm; V3 dry mass falls by ~30×. |
| **P1-4** | **Potato sympodial architecture.** Terminate the main stem after `first_reproductive_node` (≈16–18) and continue on apical/basal branches with lateral offset. Cap vertical height accordingly. | `development.cpp:104-116, 144-145`; `potato.yaml:371, 381, 301` | `potato-002` p7-8; `potato-015` p12; `potato-004` p5; `potato-020` p20 | Height 1.86 m → ~0.4–0.7 m with leaf count and leaf area unchanged. |
| **P1-5** | **Leaf lifespan in thermal time; truss-position leaf picking.** Senescence and removal by thermal age (80 d × 16 °Cd = 1280 °Cd base 4 [E]). Pick leaves below the lowest ripening truss so LAI stays ≈ 3 after topping. | `development.cpp:246, 253-259`; `tomato.yaml:321` | `tomato-072` p31 (LAI ≈ 3 maintained by picking) | Removes the d211 zero-canopy state and the temperature-independent canopy death. |
| **P1-6** | **Stress scope.** Keep the water/N multiplier on production. Remove or source its action on leaf appearance (√stress) and fruit maturation (×stress). | `development.cpp:76, 269` | No mapped source for either development effect [?] | Resource-limits ratio governed by production only (expected ≈ multiplier in the closed-canopy phase). |
| **P2-1** | Reporting: include cotyledons in an `intercepting_leaf_area_m2` metric or document the exclusion. Expose `dry_biomass_g` in the metrics CSV. | `state.cpp:73`; CLI metrics writer | n/a | Removes a misleading early-season leaf-area figure and the fresh/dry confusion in symptom reports. |
| **P2-2** | Lessons: hold "Cooler versus warmer" and "Tomato versus maize". Rewrite the temperature text after P0 to state the observed model behaviour. | `unity/CropSim/Assets/CropSim/Core/LessonCatalog.cs:95-99, 126-131` | n/a | Lessons no longer teach inverted or frozen dynamics. |

Implementation notes for the Sonnet implementer:

1. Introduce the S changes as `reduced-dm` **version 2** in `data/schema/model_profile.schema.json` rather than silently changing version 1. Old `cropsim-run-2/3` bundles keep their stored frames. Continuing a v1 bundle under v2 code must be refused with a clear error, or run under a frozen v1 branch (decision [D] for the orchestrator).
2. Keep the existing conservation identity and its 1e-8 tolerance test (`tools/py/tests/test_native_evidence.py:159-167`). Reserve release only moves mass between `reserve_dry_g` and organs.
3. Determinism: no new RNG draws are needed. Elongation and partitioning are deterministic.

## 6. Probe evidence (parameter-only, no code change)

Tomato `rx958_managed_reference`, S, 20 °C. Day-120 DM is standing dry mass.

| Probe | Overrides | d60 DM / LA | d120 DM / LA | Reading |
|---|---|---|---|---|
| control | none | 0.79 g / 0.0082 m² | 10.6 g / 0.065 m² | Symptom 1 |
| `t_lma28` | LMA 28 | 8.1 / 0.146 | 138 / 1.11 | Exponential sensitivity to SLA |
| `t_rue3` | RUE 3.0 | 3.0 / 0.032 | 55 / 0.32 | |
| `t_res10` | reserve 0.03 g | 3.5 / 0.039 | 41 / 0.24 | Start-size sensitivity (R1) |
| `t_rue3_lma33` | RUE 3.0, LMA 33 | 11.6 / 0.19 | 210 / 1.44 | Plausible size |
| same, PAR 3 | | 0.095 / 0.0013 | 0.64 / 0.0053 | Light ratio 0.003: structural (R5) |
| same, 24 °C / 16 °C | | 5.8 / 0.048 vs 7.5 / 0.137 | 71 / 0.62 vs 139 / 1.26 | Still a 2× inversion (R4) |
| `t_all_p6` | RUE 3, LMA 33, reserve 0.03 | 36 / 0.65 | 234 / 1.44 | Equals B (230 g): S sink-capped by B |
| `t_all_p3` | same, PAR 3 | 0.36 / 0.0046 | 2.3 / 0.019 | Ratio 0.01 |
| `t_all_w06` | same, water 0.6 | 0.50 / 0.0078 | 7.2 / 0.046 | Ratio 0.03 |
| maize `m_lma36`, `m_res1` | LMA 36.1; reserve 1.0 g | frozen | frozen | Trap is structural (R1–R3) |

## 7. Plausibility benchmarks for a regression test

Proposed test module: `tools/py/tests/test_plausibility_benchmarks.py`. It uses the existing `native_run` fixture and explicit `CROPSIM_NATIVE_EXE`, and defaults to 20 °C, 6 MJ PAR m⁻² d⁻¹ and the crop's ground area. Windows are **[D] plausibility bounds** derived from the cited **[M]** values, widened because the model is uncalibrated. They are not calibration targets and must not be used to fit parameters. Thermal time is computed from the stored emergence day with the cited base. "Now" gives current status (S unless noted).

### Tomato (indeterminate sets; Merlice rows are in-sample for the `merlice` set)

| ID | Quantity | Evidence [M] | Test window [D] | Now |
|---|---|---|---|---|
| T1 | Leaf count at 440 / 1035 °Cd since emergence (base 4) | 5.4 / 17.4 leaves ≥5 cm, Merlice, `tomato-038` p11 Fig. 6 (L?) | 3–9 / 12–24 | 14 / 32 fail |
| T2 | Height at 440 / 560 / 1035 °Cd | 13 / 27.5 / 110 cm, same; model NRMSE 10% (p8) | 5–30 / 12–55 / 70–160 cm | 107 / 128 / 235 fail |
| T3 | Plant DM at 440 / 690 / 1035 °Cd (S and B) | 0.9 / 14.8 / 60.5 g, same | 0.3–3 / 5–45 / 25–150 g | S 0.04 / 0.26 / 1.8; B 31 / 53 / 101: fail |
| T4 | At first-truss anthesis: leaves, LA, DM | 11.1–17.0; 446–1842 cm²; 1.42–8.21 g, `tomato-072` p25 Table 3 | 9–20; 0.03–0.25 m²; 0.7–16 g | 20–22; S 0.008 m², 0.8 g: fail |
| T5 | Leaf area per plant, first harvest → management end (ground 0.4 m²) | LAI ≈ 3 plateau, max ≈ 5, low-light ≈ 2, commercial 1.69–2.41, `tomato-072` p31, p117; 2.7–3.4, `tomato-010` p3 | 0.6–2.0 m² | S ≤ 0.16 fail; B 1.4–1.6 pass, 0 at d211 fail |
| T6 | Stem DM per metre of stem (S) | 9.9–26.4 g m⁻¹, `tomato-072` p165 | 5–40 g m⁻¹ | 0.56 fail |
| T7 | Leaf/(leaf+stem) of vegetative DM | 7:3, `tomato-072` p33; `tomato-056` p137 | 0.55–0.80 | 0.67 pass |
| T8 | Root share of standing DM at first anthesis / after first harvest | 13% / 4% (model assumption), `tomato-072` p115, p134; 13 → ~6%, `tomato-056` p16 | 5–20% / 2–10% | 16% / 13%: second fails |
| T9 | Fruit share of DM increment, from first harvest to end | ~70% full-grown, `tomato-056` p10; nf/(nf+2.96), `tomato-072` p152 | 50–85% | check after P0-4 |
| T10 | Mean DM per harvested fruit | 2.6–5.4 g, `tomato-056` p165; 2.98–4.04 g, `tomato-072` p34 | 1.5–8 g | S ≈ 0.5 fail; B 4.2 pass |
| T11 | Total DM produced 95–101 d after first anthesis | 197–1025 g m⁻², `tomato-072` p27 → 79–410 g plant⁻¹ at 2.5 pl m⁻² | 60–500 g | S ≈ 30 g at d150–160 fail; B pass |
| T12 | Light: total DM produced (standing + harvest + removed) at PAR 3 / PAR 6, at d120 and endpoint; same for LA | Elasticity of total DM 0.66–0.89, CGR 0.89–1.00, LAI 0.51–0.92 to radiation, `tomato-018` p4 Table 2 → 0.5^0.66–0.5^1.0 = 0.50–0.63 | DM ratio 0.40–0.75; LA ratio 0.35–0.85 | 0.010 / 0.010 fail |
| T13 | Temperature: DM and LA at 24 °C / 16 °C, d120 | Local elasticities around 20 °C: total DM −0.06 to −0.10 K⁻¹, LAI −0.07 to −0.10 K⁻¹, CGR −0.05 to −0.07 K⁻¹, `tomato-018` p4 (TOMSIM sensitivity, not an experiment) | DM ratio 0.4–1.5; LA ratio 0.3–1.6 | 0.12 / 0.11 fail |
| T14 | Imposed water 0.6 / N 0.8 (multiplier 0.6) vs none: total DM d120 | No mapped single-plant evidence for the prescribed multiplier [?]. Expected ≈ multiplier once growth is linear in intercepted light [D]. | 0.35–0.75 | 0.031 fail |
| T15 | Liveness: weekly increase of `assimilated_dry_g` > 1% from emergence until shoot cessation, maturity or topping + 30 d, while live LA > 0 | Structural [D] | must hold | maize S, warmer tomato from d180: fail |
| T16 | Smoothness: no > 50% drop in live LA within 10 d without a removal or harvest event; no > 3× rise within 10 d after d60 | Structural [D] | must hold | warmer tomato d145–180: fail |

### Maize (`modern_hybrid`; ground area 0.127 m² once added)

| ID | Quantity | Evidence [M] | Test window [D] | Now |
|---|---|---|---|---|
| Z1 | Final leaf number | 11.6 below + 5.7 above primary ear (n = 960) and treatment ranges 10.8–15.5 / 4.5–6.2, `maize-021` p4, p8; 4–7 above ear, `maize-020` p2 | 16–22 | 20 pass |
| Z2 | Area of leaves 1–4 / largest leaf and its rank | 9.8 × rank cm², `maize-057` p3; 855 cm² at rank 13.8, width 4.5, `maize-052` p7; 640–990 cm² for TLN 17–21, `maize-015` p7 | ≤ 80 cm² / 500–1100 cm² at rank 11–16 | 416 cm² everywhere: fail |
| Z3 | Peak plant leaf area | LAI 4.5, `maize-041` p7; LAI 4 light-competition threshold, `maize-032` p22; 79,000 pl ha⁻¹, `maize-092` p7 | 0.4–1.0 m² (ground 0.127 m²) | B 0.76 pass; S 3.7e-5 fail |
| Z4 | Height at maturity | 104–150 cm (parents), 70–246 cm (F2:3), `maize-020` p5. Commercial hybrids can be taller [E]. | 1.2–3.2 m | 2.82 pass |
| Z5 | Above-ground DM at maturity; grain harvest index | 24.0–25.7 Mg ha⁻¹ at 79,000 pl ha⁻¹ ≈ 305–325 g plant⁻¹ (Hybrid-Maize **simulation**, `maize-092` p7); HI 0.48–0.52 (p7); measured HI 0.49–0.54, `maize-032` p15 | 150–450 g; HI 0.35–0.60 | B 311 g, HI 0.35 (edge); S 0.25 g fail |
| Z6 | Seed carbon use | seed DM 0.29 g, supply 0.15 d⁻¹, `maize-009` p4 | Seed reserve > 10% left 7 d after emergence; leaves receive > 40% of seed DM used before V4 | fail |

### Potato (`bintje` seed tuber, `tps_reference` true seed; ground area 0.25 m²)

| ID | Quantity | Evidence [M] | Test window [D] | Now |
|---|---|---|---|---|
| P1 | Plant height / main-stem length | main stem 27–45 cm, `potato-015` p12; 25 (TPS) / 40 cm (seedling tuber), `potato-004` p5; plant height 47–64 cm, `potato-020` p20 | height 0.25–0.8 m | 1.86 m fail (all six runs) |
| P2 | Main-stem leaves; leaves per stem system at 70–75 DAE | ~18 then sympodial; 32–38, `potato-002` p8 | main stem ≤ 20; total 25–45 | 45 on one axis: fail |
| P3 | Peak leaf area per plant | LAI 3 = full cover at 4 pl m⁻², `potato-031` p3-4; max LAI 2.4–6.8, `potato-062` p1, `potato-027` p16 | 0.5–1.6 m² | B 1.08, bintje S 0.63 pass; TPS S 0.038 fail |
| P4 | Thermal time emergence → LA 0.75 m² plant⁻¹ (LAI 3) | 650 °Cd base 0, no stress, `potato-031` p4 | 450–1000 °Cd (seed tuber) | B ~1000 (edge); S never: fail |
| P5 | Tuber DM per plant at harvest; tuber dry fraction | TPS stand 511 g m⁻², 19.6% DM, `potato-005` p12; large-tuber DM 3.30 g per MJ intercepted PAR, `potato-025` p10 | seed tuber 80–350 g; TPS 40–250 g; fraction 0.17–0.23 | bintje B 240 pass, S 84 pass; TPS S 1.1 fail |
| P6 | Mother-tuber supply | stops at LAI 0.75, `potato-031` p2 | reserve exhausted by LAI ≤ 1.0, not on the emergence day | check after P0-1 |

**Amendment A1 (2026-12-04, [D], track E): T15/T16 definitions.** The rules above were first committed in the suite in a stricter
form (T15 also required the standing-plus-removed dry matter to rise) and were then re-stated crop-consistently, with the reasons:
(1) T15 follows the table text: only `assimilated_dry_g` must rise (the net-LUE profile has no respiration, so a seedling that banks
assimilate in its reserve during the first-leaf lag is not frozen); (2) for the single-harvest crops (maize, potato) T15 ends and T16
windows after the season-end event (physiological maturity or the harvest event, whichever is first) are excused, which the table
already allows for harvest events and CLAUDE.md rule 9 requires for a managed season end; (3) the rise rule of T16 ("after d60") is
replaced by the crop-consistent condition LAI >= 0.5 at the window start (ground areas 0.4, 0.127 and 0.25 m2 per plant), because a
cool or late seedling is still exponential at d60. A check that passes only under the amended rules is flagged
`amended_rule_dependent` in the results and counted separately in the report. (The suite's code first kept "after day 60" as an extra condition; it was aligned with this text on 2026-12-04, review F6.)

Run every benchmark for F, B and S. Mark T12–T14, T15–T16, Z6 and P6 as **S-only** (B/F ignore carbon by design). Mark T3 S-and-B and the rest geometry/all-variant.

## 8. Golden-hash and artifact impact (deliberate re-baseline required)

Every P0 fix changes S trajectories for all crops. P1-2 to P1-5 change B and F, because they share `development.cpp`. After the fixes are reviewed, one deliberate re-baseline is needed, recorded as a new software hash and a `reduced-dm` version bump. It touches:

| Artifact | Change |
|---|---|
| `tests/data/single_plant/baseline/daily-hashes-msvc.json` (9 frozen series, 1,572 daily hashes from `487d65e`) | All three S series change at the first post-emergence day. B/F series change with P1 fixes. Recapture with `tests/data/single_plant/baseline/capture_baseline.py` from the new clean Release build. Consumers: `tests/cpp/sim/test_single_plant_baseline.cpp`, `tools/py/tests/test_single_plant_baseline.py`. |
| `tests/data/single_plant/baseline/weather-checkpoint-v2.json` (mixed B/F/S tomato day-10 checkpoint) | Continuation diverges; recapture. Keep the two expected-failure probes' behaviour documented. |
| Hash-equality tests that run fresh native pairs (`test_management_events.py`, `test_observation_seed.py`, `test_native_generated.py`, `test_single_plant_state.py`, `test_single_plant_workflow.py`, `scripts/verify_single_plant_workflow.py`) | Self-consistent, no fixture change expected. Re-run them. |
| `docs/SINGLE_PLANT_BASELINE.md` (endpoint table, `487d65e`), `docs/SINGLE_PLANT_GUIDE.md` and `examples/single-plant/README.md` (verified CLI `1fa4dd8`, `mesh --day 106` example), `docs/IMPLEMENTATION_STATUS.md`, `docs/SINGLE_PLANT_EXECUTION_LEDGER.md`, `docs/SINGLE_PLANT_PERFORMANCE.md` (organ counts and timings change with root/internode fixes), `docs/SINGLE_PLANT_SCIENTIFIC_AUDIT.md` (ledger section: maintenance term) | Update numbers, build ids and the S description |
| Track A dataset `examples/dataset/{v1,smoke}.json`, `examples/dataset/report/*` | Regenerate synthetic clouds and the domain-gap report. Pheno4D stays held out (report only, no tuning). |
| Unity packages `out/players/single-plant-release-{mono,il2cpp}` (bundled native DLL), `scripts/lesson_matrix.ps1` selftests, `LessonCatalog.cs` texts | Rebuild, repackage and re-run the lesson matrix. Rewrite the temperature lesson text. |
| Saved user bundles (`cropsim-run-2/3`) | Playback unaffected. Continuation of v1 bundles needs the version-gate decision (§5 note 1). |
| W4 research kernels (`core/src/sim/w4_*.cpp`, `tests/capi/w4_*_cli.py`) | Separate code paths; expected unchanged. Verify their hashes as a guard. |

The invariant tests in `tools/py/tests/test_native_evidence.py` (endpoints, conservation, PAR/global equivalence, zero-light seed bound, leaf-area sum) should pass unchanged. The zero-light test still holds with gradual reserve release.

## 9. Limits of this audit

- Benchmarks use stand-grown greenhouse or field plants. A single plant with a declared ground area is a stand proxy [D].
- The Merlice trajectory (`tomato-038` p11) was read from a raster figure (±15 °Cd, L?). It is also the source of the `merlice` set's phyllochron and internode maximum, so T1–T3 are consistency checks for that set and out-of-sample only for the other tomato sets.
- `tomato-018` p4 elasticities are TOMSIM model sensitivities around 20 °C, not experimental contrasts. They bound magnitude and sign; they do not predict the 16/24 °C pair.
- `maize-092` biomass values are Hybrid-Maize simulations (19 weather years), not measurements.
- No mapped source was found for maize early internode elongation or for a prescribed water/N multiplier acting on development. Those items stay [?]/[D].
