# WLP rainfed diagnosis: why water-limited WOFOST underpredicts the rainfed cases, and why calibration worsens it

Status: **diagnosis and design memo, no code changed** · 4 December 2026 · Track C (C6 yield-fix follow-up).
Branch inspected: `yield-fix` (worktree `E:/cropsim/.claude/worktrees/yield-fix`, head `7abb74d`), CLI `out/build/msvc/bin/Release/cropsim.exe` from that worktree.
Labels as in [YIELD_MODEL_Y_POTATO_MAIZE.md](YIELD_MODEL_Y_POTATO_MAIZE.md): [M] mapped (map id, physical page), [M-sw] pinned software, [M-data] dataset deposit file, [E] estimate, [D] design decision, [?] unknown.

## 1. Answer

**The WLP engine is correct. The rainfed failure comes from the case specification. The "rainfed" and "water-deficit" treatments were irrigated, but CropSim runs them on rain alone.**

- **Maize (DROPS, Welcker).** The DROPS study records describe the rainfed regime as "targeted irrigation along the cycle (watered) and targeted drought around flowering time (rainfed)" [M-data: `11-Info-Study.tab`, `StudyDescription`, all 19 study rows]. The deposit gives no irrigation amounts. The WLP-FD balance has no irrigation term (`soil.cpp`: `RIRR: irrigation not modelled`), so each rainfed case is simulated with rain as the only water input. On the 13 training environments, whose forcing files are byte-identical to the rainfed ones, crop-period rain averages 207 mm (0 to 730 mm; 9 of 13 environments at or below 210 mm). Over the same periods, ET0 averages 516 mm, potential transpiration 368 mm, and the soil holds 129 to 169 mm of plant-available water at field capacity. Under rain only, WLP gives **34.5 % of PP** (mean storage-organ mass). Seven of 13 environments fall below 20 % of PP, and Graneros 2013 has 0.4 mm of rain. If the irrigation-except-flowering protocol is emulated, WLP rises to **72 % of PP** [E: window]. With irrigation to demand, WLP equals PP exactly.
- **Potato (Raymundo/CHIP).** Every European "rf" case was irrigated according to the dataset's own data paper (potato-079 Table 1, physical pp. 2–3). Jyndevad 1981–83 received 169, 222 and 156 mm, and the workbook records these irrigations. The importer misses them because of a column-offset bug. Rapolano 1998, the only potato rainfed held-out site-year, received 285 to 309 mm under "Full" automatic irrigation.
- **Secondary input error.** Engine ET0 runs 14 % above the DROPS station FAO-56 ET0 overall (−5 % to +41 % across environments). Using station ET0 raises rain-only WLP from 34.5 % to 47 % of PP. PP is unchanged.
- **Ruled out as root causes.** Soil hydraulics, rooting depth, initial water, rain units and gaps, and the WLP implementation are not root causes (§4).
- **Calibration** is not a cause either. It removes the default's +62 % PP overprediction on the watered training cases. That overprediction had been masking the rain-only drought. On training inputs, calibrated/default yield is 0.59 under PP and 0.58 under WLP. Applying that PP ratio to the already published default rainfed biases reproduces the calibrated biases within 2.5 points (§5).

## 2. What was run, and held-out discipline

All new simulations used **training-split inputs only**:
- Maize: the 13 watered DROPS training environments. Their forcing files are byte-identical to the rainfed treatment of the same site-year (SHA-256 checked for Bol12), so WLP runs on them are counterfactuals with the rainfed input, and they are never compared with a rainfed observation.
- Potato: the 12 train-split WLP cases (5 scored, 7 unscored).

No held-out observation was read, compared or used to choose anything. Held-out numbers below are quoted from the stored report (`examples/yield/wofost/calibration/report.json`, `index.html`) only. I also used the DROPS soil-water-potential series and environment classes in §4.1. These are environmental covariates printed in the deposit, not yields. They were used once, as an input plausibility check, and nothing was fitted to them.

Batch: 25 cases × up to 19 variants plus irrigation emulations, 8 workers, through `research/yield/wofost/field_runner.py`. The runner uses CREATE_NO_WINDOW, the CLI links `no_dialogs.hpp`, and stderr goes to the logs. Scripts and outputs are in `C:/cropsim_work/wlp_diag/` (`diag.py`, `diag_et.py`, `diag_dijy.py`, `pcse_xcheck.py`, `diag_results.json`, `diag_table.csv`, `aggregate.txt`). Logs are `E:/cropsim/out/logs/wlp_*.log`. All runs exited 0.

## 3. Engine versus PCSE under water limitation (question 2)

1. **Reference fixtures.** `cropsim_wofost_verify` on the 12 PCSE `test_waterlimitedproduction_wofost72_{10..16,40..44}` cases: **12/12 PASS, 32,900/32,900 values within the fixtures' own precision**. Half of the 24 reference cases are WLP, including two extreme-drought maize cases (11: TWSO 0.0, 12: 150.7 kg/ha). Log: `wlp_verify.log`.
2. **Field inputs, identical in both models.** I ran PCSE 6.1.0 `Wofost72_WLP_CWB` (classic free-drainage balance) from the project venv against the CLI on 7 training cases (4 maize, 3 potato), each with default and calibrated parameters. Both models received the same crop YAML values, soil YAML, forcing, and E0/ES0/ET0 from `pcse.util.reference_ET` (PM). Final TWSO and TAGP agree to ≤ 2·10⁻¹² kg/ha and daily SM to ≤ 6·10⁻¹⁷ (`pcse_xcheck.json`). One case (Finland FI03) first differed by 0.7 %. The cause was my harness: its forcing header carries `elev: -99.0`, the DSSAT missing code, and `lat 60.8`, where the case record has 60.83 / 0. With the header values in both models, the agreement is exact again. The −99 elevation is a minor input defect (§6, F6).
3. **Consistency.** With irrigation added to demand, WLP equals PP to the last digit in all 25 training cases. Irrigation was added to the rain column, which is exactly PCSE's `RINPRE = (1 − NOTINF)·RAIN + RIRR + SS` when NOTINF = 0 [M-sw: PCSE 6.1.0 `soil/classic_waterbalance.py` l. 452–460].

**Conclusion: no engine bug.** The same inputs give the same output as PCSE, including under severe drought.

## 4. Candidate causes, quantified on training inputs (question 1)

Mean storage-organ mass over the 13 maize training environments, default parameters, as a percentage of mean PP (10,765 kg/ha):

| Variant (WLP-FD unless stated) | % of PP | Environments < 20 % of PP |
|---|---|---|
| Rain only, site soil (the configuration used for the rainfed cases) | **34.5** | 7 |
| Generic soil (old) | 28.9 | 8 |
| SMLIM = SM0 instead of SMFCF | 34.5 | 7 |
| Start at half of field capacity | 27.5 | 8 |
| AWC × 1.5 (SMFCF raised) | 53.4 | 3 |
| RDMSOL = RDMCR = 150 cm | 44.4 | 6 |
| AWC × 1.5 and 150 cm (beyond any evidence) | 64.2 | 2 |
| DEPNR 5 (most drought-tolerant group) | 35.5 | 7 |
| Rain × 1.5 | 45.9 | 5 |
| Station ET0 (DROPS `ET0.air`), E0/ES0 scaled the same way | 47.1 | 6 |
| Irrigation to demand (ET0 − rain every 3 d) | **100.0** | 0 |
| Irrigation except a drought window from anthesis − 21 d to + 14 d [E] | **72.1** | 0 |

Per environment (kg/ha; rain and ET0 over the crop period of the default WLP run; station ET0 over the matched days):

| Env | Rain mm | ET0 engine / station mm | PP | WLP rain only | WLP + window irrigation [E] | WLP calibrated | WLP station ET0 |
|---|---|---|---|---|---|---|---|
| Bol12 | 24 | 541 / 382 | 9,082 | 163 | 3,116 | 23 | 1,434 |
| Cam11 | 730 | 472 / 416 | 11,621 | 8,324 | 11,621 | 5,100 | 10,893 |
| Cam12 | 24 | 478 / 407 | 9,996 | 345 | 4,635 | 94 | 934 |
| Cam13 | 127 | 439 / 384 | 10,533 | 4,816 | 8,099 | 2,851 | 7,045 |
| Cra12 | 82 | 522 / 381 | 8,122 | 996 | 3,512 | 295 | 2,582 |
| Gai12 | 114 | 543 / 469 | 9,751 | 676 | 5,990 | 409 | 1,356 |
| Gai13 | 204 | 511 / 432 | 10,758 | 3,000 | 8,690 | 1,478 | 5,650 |
| Gra13 | 0 | 665 / 700 | 17,047 | 1 | 10,961 | 0 | 1 |
| Kar11 | 317 | 515 / 542 | 11,448 | 11,448 | 11,448 | 7,799 | 10,859 |
| Kar13 | 501 | 488 / 396 | 11,521 | 8,963 | 10,403 | 5,771 | 11,521 |
| Ner11 | 287 | 485 / 430 | 10,181 | 7,372 | 10,184 | 3,631 | 9,370 |
| Ner12 | 139 | 543 / 476 | 8,142 | 711 | 4,780 | 147 | 1,873 |
| Ner13 | 143 | 502 / 445 | 11,738 | 1,454 | 7,416 | 417 | 2,461 |

### 4.1 Case specification: "rainfed" is not rain-only (root cause)

- **DROPS design.** The 19 study rows read "targeted irrigation along the cycle (watered) and targeted drought around flowering time (rainfed)" [M-data `11-Info-Study.tab`]. Millet et al. 2016 report mean Ψsoil of −0.01 to −0.42 MPa around flowering across the 29 experiments, and 18 of 29 experiments fall in the well-watered scenario (Ψsoil > −0.1 MPa) [M: maize-093 p. 9]. Ψsoil was measured at 30, 60 and 90 cm in both regimes [M: maize-093 p. 23]. Of the CropSim rainfed cases that the deposit's own classification indexes, 10 of 16 are in EC_water "WW", including Deb11R, Deb12R, Deb13R and Mur13R [M-data `3b-Indices_Env_level.tab`].
- **Water balance.** Rain-only simulation is physically incompatible with these measurements. Graneros 2013 had 0.4 mm of rain against 665 mm ET0, and the measured rainfed Ψsoil at 30–60 cm averaged −99 kPa over 119 days. A maize crop could not stay that moist through four rainless months unless irrigated. At flowering the simulated root-zone relative available water is 0.08–0.56, below the value implied by the measured WD Ψsoil in 11 of 12 environments with data. The measured values convert to about 0.31–0.80 on the HYPRES medium-subsoil curve [M: shared-093 p. 9]. Caveat: the sensors saturate near −239 kPa, which is about 0.30 relative available water, so this check is supportive only.
- **Welcker water-deficit environments.** Crop-period rain is 67 to 290 mm against 418 to 624 mm ET0 [M-data `Exp_ijlm_dailyEnv_data.tab`]. These cases also keep the generic soil, which starts at WAV = 10 cm of 24 cm plant-available water with SMLIM = SM0. The field drought protocol is not printed in maize-094: its methods cite earlier papers [?].
- **Potato.** potato-079 Table 1 lists, physical p. 2: Jyndevad 1981 169 mm, 1982 222 mm, 1983 156 mm irrigation ("Mixed"). Physical p. 3: Carlow 1998 31–61 mm and 1999 89–91 mm ("Full"); Jokioinen 1998/99 "Full" with the amount "–" [?]; Rapolano 1998 285–309 mm ("Full"). The footnote on physical p. 4 defines "Full" as automatic irrigation.
  - The DIJY8101 workbook has dated irrigation rows (7, 9 and 6 events, matching Table 1). `field_data_potato.parse_experiment` misses them because it selects sections with `s[1][:1] == ["idate"]`, and this sheet's header has an extra `!` column (`% ! idate IRVAL IROP`). Jyndevad, a WLP-scored training site, was therefore simulated rain-only. With the recorded events added, Jyndevad becomes 9,961 / 11,425 / 7,850 kg/ha instead of 9,961 / 10,354 / 7,741 (`diag_dijy.json`).
  - The CHIE9801 sheet says "No irrigation was applied", contradicting Table 1 [?].
  - Rapolano 1998 has no irrigation rows, but Table 1 lists 285–309 mm. Its WTH rain, 97 mm, also conflicts with the 554 mm in Table 1 [?]. The held-out potato rainfed group (n = 2) is that one irrigated site-year.
- **Potato does not collapse on its training inputs as maize does.** Scored WLP training cases: observed mean 12,218, PP 10,191, WLP 8,682, WLP with irrigation to demand 10,191 kg/ha. Water accounts for 1.5 t of the 3.5 t gap. The rest is a PP-level shortfall that calibration has not solved (AMAX scale at its bound of 1.3).

### 4.2 ET0 input (secondary)

Engine ET0 (PCSE Penman-Monteith, ERA5 10 m wind × 0.748 [E]) exceeds the DROPS station ET0 over matched days by 14 % in total. Eleven of 13 environments are 13 % to 41 % higher (Bologna 1.41, Craiova 1.37) and two are 5 % lower. The station series is FAO-56 PM from hourly records [M: maize-093 p. 24; M-data `10-Info-ObservedVariable.tab`]. The formula transcription matches FAO-56, so the gap comes from the inputs. Halving the wind closes about half of it at Bologna. The remainder is consistent with daily-versus-hourly aggregation [E]. Effect: rain-only WLP rises from 34.5 % to 47.1 % of PP; PP is unaffected. The genuinely rainfed Hungarian scenarios use the same ERA5-wind path and probably carry the same bias [E].

### 4.3–4.7 Not root causes

- **Soil hydraulics.** Site AWC is 0.129 to 0.169 (plant-available water 129–169 mm per 100 cm), the same range as the PCSE WLP fixtures (13.9–16.6 cm over 100 cm, cases 10, 12 and 40) [M-sw]. A 50 % larger AWC still leaves rain-only WLP at 53 % of PP, with 3 environments below 20 %. The rule forbids tuning soils to yields, and no tuning is proposed.
- **Rooting depth.** Maize RDMCR = RDMSOL = 100 cm matches the fixtures [M-sw]. 150 cm gives 44 %. Potato RDMCR 50 → 100 cm adds 5 % on scored training WLP (8,682 → 9,155), or 8 % together with the F5 initial-water convention (9,418).
- **Initial water.** Already at field capacity over the whole profile (WAV = AWC × RDMSOL, SMLIM = SMFCF), the maximum the free-drainage balance allows. SMLIM = SM0 changes nothing (34.5 %), consistent with `soil_init_sensitivity.json`. Potato field soils still use WAV = 10 cm and SMLIM = SM0. Switching them to the PCSE convention adds 1.8 %.
- **Rain units and gaps.** No missing rain in the DROPS daily file (0 gaps in all environments), no zero-filled days, and no unit errors: mm per day passes to cm per day through `/10` in `io.cpp`. The 13 training totals are within 4 % of ERA5 precipitation (3,209 vs 3,349 mm). Single sites differ both ways (Bologna 25 vs 76 mm; Campagnola 2011 808 vs 314 mm).
- **WLP implementation.** See §3. DEPNR, SWEAF, RDM, redistribution and the evaporation limit all match PCSE exactly.

## 5. Why calibrating on watered cases makes the rainfed results worse

1. **The default rainfed bias was two compensating errors.** The default overpredicts watered training yields by +62 % (PP 10,765 vs observed 6,634 kg/ha). The rain-only drought cuts WLP to about a third of PP. Together they produced a modest rainfed bias, between −17.5 % and −25 % for HU and non-HU DROPS.
2. **The calibration removes the PP excess.** AMAX × 0.75 and SPAN × 0.8 take the PP bias from +62 % to −4 % (`report.json`). Calibrated/default yield is 0.591 under PP and 0.580 under WLP (training inputs, sum over 13 environments). Taking that ratio from training only and applying it to the already published default rainfed biases:

   | Rainfed group | Default bias | Predicted calibrated bias | Stored calibrated bias |
   |---|---|---|---|
   | HU | −25 % | 0.75 × 0.591 − 1 = −55.7 % | −58.5 % |
   | Non-HU DROPS | −17.5 % | −51.2 % | −52 % |
   | Welcker | −59 % | −75.8 % | −78 % |

   The deterioration is almost entirely the expected rescaling, not a new failure.
3. **A smaller, real amplification in drought-bound environments.** TSUM1 rises from 775 to 910 °C d, which delays anthesis 6 to 12 days (mean 8). Mean RFTRA within ±15 days of anthesis falls from 0.68 to 0.59. The phenology fit is good (anthesis SSE 187 vs 1,144 d²). Its consequence in rain-only runs is flowering later into drier soil.
   - Phenology-only WLP: −16 %. Growth-only: −25 %. Both: −42 %, relative to default WLP.
   - Where the crop sits near the assimilation-minus-respiration threshold, the loss is non-linear: Bol12 0.14, Cam12 0.27, Ner12 0.21, Gra13 0.0.
   - Under emulated window irrigation the ratio returns to normal: calibrated 71.3 % of PP versus default 72.1 % of PP.
4. **Potato.** Calibration raises scored training WLP by only 2.5 % (8,682 → 8,901). The held-out potato change from −95 % to −97 % is noise on a near-zero simulation of an irrigated site-year (449 → 250 kg/ha).

So the calibration does not need to be undone. The watered-case growth multipliers absorb non-water limits that WOFOST 7.2 lacks: the hybrid-panel mean yield, and 14 of 29 experiments in the "Hot" scenario [M: maize-093 p. 9] with no heat-sterility term. Those multipliers can only be judged on rainfed cases once the water input is right.

## 6. Fixes (question 4)

| # | Fix | Source | Predicted effect (training inputs) | Re-calibration |
|---|---|---|---|---|
| F1 | Add irrigation to `WaterbalanceFD`: dated events (amount in cm, efficiency) → `RIRR`, with `RINPRE += RIRR` and `SStmp = RAIN + RIRR − EVW − RIN`; track TOTIRR in the balance identity. Add an `irrigation` block to the run spec. | [M-sw] PCSE 6.1.0 `classic_waterbalance.py` l. 399, 410–414, 452–460, 504, 530–534, 660–671 | No change to the 24 fixtures (RIRR = 0). Enables recorded schedules. Test: dated irrigation must equal the same amount added to rain when NOTINF = 0 (shown equal here), plus one PCSE `irrigate`-signal parity run. | No |
| F2 | Re-specify DROPS "R" and Welcker "wd": `managed_deficit_irrigation_unknown`, not WLP-FD rain-only. Remove them from rainfed WLP scoring [D]. Optional secondary analysis with the protocol emulated [E]: ET0 − rain replaced every 3 d, except anthesis − 21 to + 14 d; window and interval fixed in this memo. Alternative [D]: irrigate when simulated relative available water falls below the value implied by the day's measured WD Ψsoil (30–60 cm, HYPRES class curve). | [M-data] `11-Info-Study.tab`, `3b-Indices_Env_level.tab`; [M] maize-093 pp. 9, 23 | Rain-only 34.5 % → 72.1 % of PP (default) and 33.9 % → 71.3 % of PP (calibrated). | No: PP training cases are unaffected |
| F3 | Potato importer: find `idate`/`IRVAL`/`IROP` by column name, not position. Reconcile every case with potato-079 Table 1. Rules [D]: Table 1 irrigation > 0 or type Full/Mixed/Irrigated means not rainfed. A dated schedule (DIJY) goes to WLP-FD with F1 irrigation. No schedule and "Full" goes to PP-eligible. Workbook/Table conflicts (CHIE "No irrigation was applied" vs 31–91 mm; CHIT 1998 rain 97 vs 554 mm) go unscored [?]. | [M] potato-079 Table 1, pp. 2–3; footnote p. 4; [M-data] DIJY8101, DITY8101, CHIE9801, CHIT9801 workbooks | Jyndevad 1982 +10 %, 1981 0 %, 1983 +1.4 %. Ireland leaves the scored WLP set. The potato rainfed held-out group becomes empty (Rapolano 1998 is irrigated). | **Yes, potato**: the training set and its water inputs change |
| F4 | Use station ET0 where the deposit has it (DROPS `ET0.air`, Welcker `ET0`) through the existing `et0_mm` column. Scale E0/ES0 by the same daily ratio [E]. Where only ERA5 wind exists, record the ET0 source in the forcing header and report it. | [M] maize-093 p. 24; [M-data] `10-Info-ObservedVariable.tab` | Rain-only WLP 34.5 % → 47.1 % of PP; PP unchanged. | No for maize. Potato forcings have no station ET0. |
| F5 | Potato field soils: SMLIM = SMFCF, WAV = (SMFCF − SMW) · RDMSOL, as in the PCSE WLP fixtures and SITE_SOIL_RULE amendment 2. | [M-sw] PCSE fixtures 10, 12, 40; [E] | +1.8 % on scored training WLP (8,682 → 8,840) | Yes (with F3) |
| F6 | Replace the DSSAT missing code `elev -99` in the four Jokioinen forcing headers with the case or DEM elevation; use the case latitude. | [E] | ≤ 0.7 % TWSO | With the F3 re-run |
| F7 | Keep the maize calibration and its method. Label the growth multipliers "PP-calibrated attainable-yield scaling (absorbs heat and panel effects not modelled)". Do not tune soils or DEPNR to rainfed yields. | [D]; maize-093 p. 9 | None | No |

Not recommended: changing HYPRES-derived soils, rooting depth, DEPNR or rain to close the gap. Only the evidence-free combination of AWC × 1.5 and 150 cm roots reaches 64 % of PP, and it is still wrong in mechanism: the plots were irrigated.

## 7. Re-specification to document before any new held-out look (question 3)

This memo is the pre-registration. Fixed now, before any further held-out access:
1. Treatment categories: F2 for DROPS and Welcker; F3 rules for potato.
2. Irrigation emulation for managed-deficit cases: only the F2 window rule above, or the Ψsoil rule. The choice must be recorded in `field_split_v3.json` before scoring. Neither has been run on held-out cases.
3. ET0 source: F4.
4. Soil conventions: F5; SITE_SOIL_RULE_v1 otherwise unchanged.
5. Maize parameters: the existing calibrated and default sets, not refit.
6. Potato parameters: re-calibrate on the corrected training set (F3, F5, F6) before any held-out look.

Two consequences follow:
- **Exploratory only.** The DROPS rainfed and Welcker water-deficit cases have now been viewed three times (default, site soils, v2 re-specification). After F2 they are managed-deficit cases with unknown irrigation, so any result on them is exploratory, not a confirmatory rainfed validation.
- **A new rainfed test set is needed.** CropSim has no genuinely rain-only held-out field set for either crop. A WLP-FD validation claim needs a new dataset with recorded zero irrigation, selected and specified before it is opened. The Hungarian rainfed scenarios (no observations) stay scenario outputs and carry the F4 ET0 caveat.

## 8. Reproduction

- Scripts: `C:/cropsim_work/wlp_diag/{diag.py, diag_et.py, diag_dijy.py, pcse_xcheck.py, penman_ref.py}`. Run them with the project venv (PCSE 6.1.0) and `CROPSIM_EXE` unset; the runner finds the yield-fix CLI.
- Outputs: `diag_results.json` (per-case daily traces), `diag_table.csv`, `diag_et.json`, `diag_dijy.json`, `pcse_xcheck.json`, `verify_wlp.json`, `aggregate.txt`.
- Logs: `E:/cropsim/out/logs/wlp_{verify,diag,diag_et,diag_wind,diag_rain,diag_psi,diag_dijy,pcse_xcheck,pcse_fi03,probe}.log` and `c6cal_runs.log`.
