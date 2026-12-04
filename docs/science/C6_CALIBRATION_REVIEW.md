# C6 calibration review (independent, read-only)

Branch `worktree-agent-a0537da6f5962627a`, tip `d3b1e67`, reviewed 2026-12-04 against `main` (`6b688ae`).
Reviewer wrote only this file and scratch output outside the repository.

## Verdict: FAIL for the current tip. It passes once three report fixes are made, and none of them needs refitting.

The engine, the data pipeline, the guard code and the arithmetic are sound. I recomputed every stored metric, and every one matches. The merge is blocked because the held-out claims overstate what the evidence supports:

- **B1.** An undisclosed train/test overlap exists in the Welcker group.
- **B2.** The headline conclusion rests on a Hungarian aggregate that mixes two water regimes, and it does not flag which numbers are untouched.
- **B3.** The held-out validity wording is too weak, given the disclosed wide-grid look.

The fixes are confined to `report_calibration.py` text, the regenerated `index.html` and `report.json`, and licence notices. The fitted parameters, split and hashes can stay as they are.

## 1. Split timing, access log, leakage

| Check | Evidence | Result |
|---|---|---|
| Split before fitting | `field_split_v1.json` was added in `80ba91d` (02:24:30 UTC) and never changed afterwards (`git log` shows only that commit). The first held-out access is at 02:30:40 UTC. The datasets were fetched at 02:17 UTC. The hash `380eee04…` is checked at load (`calibrate_field.load_split`). | OK |
| Metadata-only grouping | `assign_group` (potato) uses the site, CO2 token and cultivar. The maize grouping uses country and treatment. Exclusions depend on whether a field is present, never on its value. | OK |
| Guard | `FitData.get` refuses non-train ids, and `HeldOut.get` logs each access. The guard is cooperative: `Cases` holds every observation in memory, and `cases_*.json` on disk holds held-out observations readable by any script. | Acceptable, disclosed |
| Access log | 225 lines in five runs. Run 1 is the wide grid (`e64b…`/`1e94…`, 29+44 accesses). Run 2 is final (`98aa…`/`dce2…`, 29+44, plus 6 Kooman). Run 3 is the post-merge rerun (73). The counts match the group sizes. **Not complete:** the pre-fit smoke test that printed default outputs of 18 cases, held-out ones included, is disclosed in the text but absent from the log. | Minor gap; say "the log records guard-mediated accesses only" |
| **Leakage path (undisclosed)** | Welcker environments `l1` and `l2` are the DROPS training site-years **Gai13 and Ner13**. Same dates: Tmax differs by 1.15 and 0.18 °C on 153 and 131 shared days, and the radiation ratio to DROPS `Rad` is 1.005 and 1.000. Simulated default yields are almost identical (10 756 vs 10 758 and 11 763 vs 11 738 kg/ha). `mz_drops_Gai13W` and `mz_drops_Ner13W` are in `train`. | **Blocking (B1)** |
| Environment overlap (by design but not stated) | 12 of the 23 `heldout_cultivar` potato cases (Tylstrup DITY 1981–83, non-Bintje) share site-years and weather with the training Tylstrup Bintje cases. | Must be stated |

Effect of removing the overlapping cases, which I recomputed from `report.json`:

| Group | Variant | All cases | Without overlap |
|---|---|---|---|
| Welcker (n=22 → 20) | default | +5.1 % / 46.3 % | +1.2 % / 46.7 % |
| | phenology-only | −3.3 % / 41.0 % | −7.2 % / 41.7 % |
| | phenology + growth | −36.8 % / 45.4 % | −39.1 % / 47.6 % |
| Potato cultivar (n=23 → 11) | default | +5.7 % / 25.2 % | +14.5 % / 22.1 % |
| | phenology-only | +3.3 % / 24.5 % | +12.0 % / 20.2 % |
| | phenology + growth | +16.0 % / 28.9 % | +25.2 % / 29.8 % |

Values are bias / RRMSE. The fix does not require changing the split file, which would break its hash. Report each group with and without the overlapping cases, and list `l1 = Gai13` and `l2 = Ner13` in the rules text.

## 2. Wide-grid held-out look (disclosed): what it invalidates

- **Default [M-sw]:** no parameter depends on any data. These are the only fully untouched held-out numbers.
- **Phenology-only [C]:** TSUMEM/TSUM1 were fitted on training dates only, and the implementer reports that the wide-grid revision did not change them. I cannot verify this independently, because the run-1 report was not kept: only its hash is in the log. These values are a valid held-out test of the parameters. Choosing this variant as the recommendation, however, was done after seeing the held-out results.
- **Phenology + growth [C]:** the 0.7–1.3 bounds were set after the wide-grid fit had been scored on every held-out group. This is one model-selection step taken with held-out knowledge. The step did not improve held-out results in a way that suggests tuning: Hungarian maize bias went from −27 % to −31 %, Welcker from −30 % to −37 %, and only the potato cultivar group improved, from +24 % to +16 %. It is still not an untouched test.
- **Recommended set** (default growth + [C] phenology): it was chosen using held-out results, so it has **no independent held-out error**. A fresh, never-scored set is needed for that, for example the Yang 2004 Lincoln PP check (maize-032), which is not yet run.

"Held-out data never entered an objective" is true but not sufficient. The required wording is in §9.

## 3. Calibrated parameters and labels

- The set is small and justified. Potato fits TSUMEM, TSUM1, an AMAXTB multiplier and a SPAN multiplier. Maize fits TSUM1, AMAXTB× and SPAN×. That is within spec §4: phenology first, then at most two growth parameters.
- TSUM2 is not fitted because the data have no maturity dates, which is disclosed. Maize TSUMEM is not fitted because emergence is assumed at the first DROPS date [E], which is disclosed.
- The fitted values sit inside the published regional ranges. Maize TSUM1 910 is within 695–935 °C d (Boons-Prins types 0201–0205, shared-090 p. 82). Potato TSUM1 175 is within 150–200 (shared-090 p. 145).
- The ±30 % growth bound is a [D] with no source. It is labelled as such, which is correct.
- `[C]` labels in `data/params/yield/{potato,maize}/calibrated/*.yaml` carry the dataset name, DOI, licence, case count and split hash. That passes. Minor defects:
  - The archive SHA-256 required by spec §4 is missing. It is in `FIELD_DATA_MANIFEST.json` and only needs to be referenced.
  - The phenology parameters say "18 cases" although only 15 had observed dates.
  - Header lines inherited from the base file ("Generated by convert_cases.py", "conf stays M-sw") contradict the `[C]` keys.
- Potato growth multiplier: AMAXTB × 1.3 sits on its bound, training r = 0.02, and the first five SSE minima are flat in SPAN. The model shifts only the yield level here, with no across-site skill. Not recommending this set is correct.

## 4. Recomputed headline metrics

I recomputed bias, RRMSE and r from the per-case rows in `examples/yield/wofost/calibration/report.json` for all 7 groups × 3 variants, both crops. Every value matches the stored summaries and the HTML to 0.1 %. For example, the Hungarian maize default is n = 9, mean observed 5925 and mean simulated 6695 kg DM/ha, bias +13.0 %, RRMSE 74.9 %. The potato central-EU default is n = 6, bias −27.6 %, RRMSE 33.6 %, r = 0.79.

I checked observations against the raw files. DROPS `grain.yield` plot means × 0.85 × 1000: Deb11W 5351, Gai13W 8808 and Mar13R 6631 kg/ha all match `report.json`. Raymundo BE01 1998 SRAD, Tmax, Tmin and rain match `BE019801.WTH` (DOY 127–128).

**Hungarian aggregate hides opposite errors (B2).** Split by mode:

| Hungarian DROPS | default | phenology-only | phenology + growth |
|---|---|---|---|
| Watered → PP (n=4), obs 6.52 t DM | +66.5 % / 68.6 % | +54.6 % / 57.5 % | **+1.8 % / 19.7 %** |
| Rainfed → WLP-FD (n=5), obs 5.45 t DM | −38.3 % / 80.9 % | −32.7 % / 80.0 % | −63.2 % / 82.6 % |
| Welcker watered PP (n=14) | +31.7 % / 33.2 % | +22.2 % / 25.0 % | −19.6 % / 22.1 % |

The calibration was fitted on watered (PP) cases, and in that regime it transfers in level to Hungary and to Welcker. The WLP failure is dominated by the generic-soil water balance: Mur13R simulates 0.36 t, Mar13R 1.08 t and Deb12R 1.49 t, against 4.6–6.6 t observed. That is a soil/forcing problem, not a growth-parameter result.

The headline "yield calibration does not transfer" and the +13 % Hungarian default bias are therefore misleading. The +13 % is the net of +67 % and −38 %. The recommendation of default growth leaves Hungarian PP maize about 55–66 % above observed. The headline must be stratified by water regime, and the recommendation must be restated or re-justified. Because the recommendation already used held-out information, a revised one is also post-look and must be labelled that way.

## 5. Licences

- Raymundo: CC0. Welcker: CC BY. Open-Meteo/ERA5: CC BY. All are attributed in the CSV headers and the manifest.
- DROPS (CC BY-SA 4.0): the 18 `mz_drops_*.csv` forcing files carry a correct BY-SA header, and `index.html` states the share-alike condition.
- Missing notices:
  - `data/weather/field/cases_maize.json` contains DROPS-derived observations and has no licence field.
  - `examples/yield/wofost/calibration/report.json` contains per-case DROPS observations and does not mention BY-SA.
  - The maize `calibrated/*.yaml` files cite BY-SA only inside `src` and have no file-level notice.
  - `LICENSES/THIRD_PARTY.md` lists none of the four datasets.
- The repository is local-only, so this does not block the merge. It must be fixed before any bundling: add file-level `licence` fields and a THIRD_PARTY entry for each dataset.

## 6. Weather units and spot check

- The C++ loader (`core/models/yield/wofost/src/io.cpp` l. 102–108) converts MJ → J m⁻² d⁻¹ (×1e6), keeps hPa (the PCSE internal VAP unit), and converts mm → cm d⁻¹ (÷10) for rain and E0/ES0/ET0. `weather.hpp` documents the PCSE units. This is correct.
- Debrecen 2010-07-14/15: the CSV and `om_47p530_21p630_1986m01m01_2025m12m31.json` agree on Tmin/Tmax 20.4/30.8 and 19.6/32.4, radiation 22.32/23.4 MJ and rain 2.2/0.1 mm. VAP from dew point 21.2 °C gives 25.177 hPa, and wind 1.3 m/s at 10 m gives 0.972 m/s at 2 m. All values match exactly.
- The Open-Meteo request uses `timezone: GMT`, so daily sums are on UTC days. The effect is negligible but should be noted [E].
- Welcker `Incident_rad`: the deposit metadata labels it PAR in µmol m⁻² s⁻¹. The values (maximum 33, mean 19.4) and the exact match with DROPS `Rad` at l1/l2 (ratio 1.000–1.005) show it is global MJ m⁻² d⁻¹. This supports the implementer's [E] reading, and the report should cite that evidence. The Welcker latitude of 44 °N [?] lies inside the published 43–48 °N band (maize-094 p. 2). l1/l2 are identifiable as Gaillac and Nérac.
- The DROPS/ERA5 radiation ratio is misreported as "0.88–1.05 over 16 environments". `cases_maize.json` gives 0.876–1.074 over 18 environments (Cam12 1.074, Bol12 1.048).

## 7. Hungarian scenario plausibility

- The corpus has no mapped Hungarian potato or maize yield statistics: only tomato-052 mentions Hungary at length. The only in-country evidence is the DROPS-HU data itself: watered 5.35–9.04 t DM/ha, rainfed 4.56–6.63 t.
- The scenario library's maize PP means (10.6–10.9 t DM default; 9.4–9.8 with [C] phenology) are about 1.5–1.7 × the DROPS-HU watered yields. That is consistent with "simulated potential yields are often well above reported regional yields" (shared-091 p. 8).
- The WLP means (6.8–7.4 default, 5.5–6.0 [C]) are close to the DROPS-HU rainfed mean (5.4 t). The soils differ (HYPRES versus the generic soil).
- Potato PP 10.0–10.6 t tuber DM is below Kooman Wageningen (12.2 t, potato-033 p. 78). That is plausible for a warmer site with earlier maturity: potato reaches DVS 2 about 110 days after planting. No Hungarian potato check is possible from the corpus.
- The report's sentence "not validated … except through the DROPS held-out test above, where water-limited runs under-predict" omits that PP runs over-predict Hungarian watered yields by about 66 %. Fix it.
- The HYPRES van Genuchten evaluation is verified for the medium class (SMFCF 0.3469 at pF 2.0, SMW 0.1499 at pF 4.2), and the inputs match the shared-093 Table 4 rows.
- `WAV` is labelled `conf: M`, but it is computed from [E] conventions (pF 2.0 and 4.2), an [E] rooting depth of 120 cm and an [E] initial condition. It must be [E]. The same mislabel appears in all five Hungarian soil files.

## 8. Tests and determinism

- **24 PCSE reference cases.** `compare.py` ran with the worktree `cropsim.exe`, built 04:54, after the merge; no C++ changed afterwards. Result: **24/24 PASS** at each file's own Precision block.
- **Golden hashes.** `data/params/yield/wofost/golden/csv_hashes.json` holds 4 CSV hashes, not 24. The test docstring's "24-case golden hashes" refers to the compare run. A two-dot diff against `main` is empty for `core/`, `cli/`, `capi/`, `tests/`, the golden folder, the `wofost72` references, the `pcse*` examples and both base parameter YAMLs. The engine and goldens are therefore byte-identical to main.
- **Main's binary.** `E:/cropsim/…/cropsim_wofost_tests.exe` passes all 10 cases and 166 270 assertions, golden-hash test included.
- **Worktree binary.** `cropsim_wofost_tests.exe` fails 3 cases. Each fails because it opens `CROPSIM_SOURCE_DIR` (the non-ASCII worktree path) with a narrow `std::ifstream`. That is a path-encoding artefact of the worktree location, not a branch defect.
- **Python tests.** `pytest research/yield/wofost/tests` gives 48 passed. They cover determinism, the 4 golden hashes, the split hash, guard refusals and the Hungarian water balance.

## 9. Required wording on held-out validity (put it directly under the headline)

> **Held-out validity.** The only untouched held-out errors are those of the default WOFOST [M-sw] parameter set. The phenology [C] values were fitted on training data only. The growth-multiplier [C] variant is not an untouched test: its bounds (0.7–1.3) were set after a first, wider-grid fit had been scored on every held-out group. The recommended set (default growth with [C] phenology) was chosen after seeing held-out results, so it has no independent held-out error yet. Two Welcker environments (l1, l2) repeat the DROPS training site-years Gaillac 2013 and Nérac 2013, and 12 of the 23 potato cultivar-transfer cases share site-years with training cases. These groups are reported with and without the overlapping cases. The access log records guard-mediated accesses only. One pre-fit smoke test printed default outputs for 18 cases, some of them held out, and is not in the log.

## 10. Non-blocking items (fix when convenient)

1. Licence notices on DROPS-derived JSON and YAML, and THIRD_PARTY entries (§5).
2. `WAV` `conf: M` → `E` in the Hungarian soil files.
3. The rules text says "all 30 environments" for Welcker, but 22 are scored: 23 are in the env file, and m14 has no yield.
4. Correct the DROPS radiation ratio range and count (§6).
5. In the calibrated YAMLs: reference the archive SHA-256, correct the case count for the phenology parameters, and remove the inherited header lines.
6. The `field_weather.py` docstring cites a non-existent `tests/test_field_weather.py`.
7. `calibrate_field.py` uses `WORKERS = 24` threads. Consider making it configurable for shared sessions.
8. Two spec items are not delivered and should be listed as open in the handoff: the §6 LINTUL-POTATO TI diagnostic beside DVS 1 in the Hungarian potato scenarios, and the §4 Yang 2004 Lincoln PP check. Lincoln is also the natural clean test for the recommended maize set.
9. Hungarian anthesis transfer (−2.2 → +5.7 d): the interpretation is plausible, because type 0203 (775 °C d) suits Hungary better than the fitted 910. Two alternatives should be named: differences in the hybrid mix between sites, and the D20 clock versus the WOFOST DTSMTB response at Hungarian temperatures.

## Merge condition

After B1–B3 are fixed (report text, a stratified table and an overlap sub-analysis, regenerated from the stored per-case outputs with no new held-out access needed), the branch can be merged. Licence notices should land in the same commit.
