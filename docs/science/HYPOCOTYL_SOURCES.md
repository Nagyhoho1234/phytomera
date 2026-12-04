# Tomato hypocotyl: sources and v2.3 parameterisation

Date: 2026-12-04. Scope: `HEIGHT_GAP_DIAGNOSIS.md` fix H1 (tomato hypocotyl). Values were chosen from the literature
below before any projection or dataset comparison. Pheno4D and TomatoWUR were not used.

Page references are physical PDF pages. `S<n>` means physical page n of the paper's supplement file. Map files and
paired CSVs are in `literature/maps/`. PDFs are in `literature/pdf/tomato/` and `literature/pdf/tomato/supplements/`.

## 1. What was retrieved (NOW suite, Heyoka)

| Map | Source | Setting | Use |
|---|---|---|---|
| tomato-044 suppl. | Kalaitzoglou et al. 2019, Table_1.DOCX (Tables S1-S4), https://doi.org/10.3389/fpls.2019.00322 | Greenhouse, LED ± diffuse sun, 23/18 degC, Komeett | Final hypocotyl length vs PSS |
| tomato-038 suppl. | Smoleňová et al. 2025, Tables S1-S4, https://doi.org/10.1093/insilicoplants/diaf022 | Greenhouse FSPM, Merlice | No hypocotyl organ. Gives the base temperature and internode logistic |
| tomato-097 (new) | Gómez and Mitchell 2015, https://doi.org/10.21273/HORTSCI.50.1.112 | Sunlit glass greenhouse, 6 cultivars | **Final length (default)** and diameter |
| tomato-098 (new) | Ohtaka et al. 2020 + Suppl. Fig. S2, https://doi.org/10.3389/fpls.2020.577235 | Growth chamber, 25/20, 30/25, 25/30 degC | **Elongation time course** and temperature response |
| tomato-099 (new) | Hernández et al. 2016, https://doi.org/10.1016/j.scienta.2016.11.005 | Growth chamber, 100 umol, 25 degC, Komeett | Low-light sole-source upper bound |
| tomato-100 (new) | Heuvelink 1989, https://doi.org/10.1016/0304-4238(89)90015-0 | Cabinets, 9 day/night regimes | Young-plant height, day-temperature dominance |
| tomato-101 (new) | Grimstad 1993, https://doi.org/10.1016/0304-4238(93)90137-F | Propagation rooms, 18 h | Transplant height at 13.8 leaves |

All new maps pass `check_maps.py`. The manifest and `PARAMETER_TABLE.csv` were updated (+465 rows). The work log is in
`literature/work/hypocotyl_2026-12-04/`.

## 2. Recommended parameterisation (CropSim v2 tomato, H1)

Hypocotyl length L_h is a function of thermal time tau since emergence (daily-mean air temperature above Tb):

    L_h(tau) = L_max / (1 + exp(-k (tau - tau_m)))

The cotyledons and the shoot apex (`axis_base`) sit at z = L_h. The hypocotyl is geometry only, as the diagnosis
proposes.

| Parameter | Value | Provenance |
|---|---|---|
| `hypocotyl_length_m` (L_max), greenhouse, natural light | **0.030** | [M] tomato-097 p. 5, Table 2: control (sunlight only) 3.0 cm at 21 DAS, 6 cultivars pooled |
| L_max with supplemental lighting (scenario option) | 0.020-0.023 | [M] tomato-097 p. 5, Table 2 (HPS and LED SL) |
| L_max range for sensitivity runs | 0.014-0.030 | [M] tomato-044 S2, Suppl. Table S3: Komeett 1.42-2.78 cm at PSS 0.70-0.73 (closest to daylight); tomato-097 p. 5 |
| Cultivar spread | 0.020-0.027 | [M] tomato-097 p. 5, Table 3 (Felicity 2.0, Komeett 2.7 cm) |
| Base temperature Tb | **4 degC** | [M] tomato-038 S8, Table S1 `baseTemp` (used there for organ elongation); applied to the hypocotyl as [E]. Check: Ohtaka's 30/25 vs 25/20 degC hypocotyl ratio after 7 d (5.2/4.2 = 1.24, tomato-098 p. 3, Fig. 1B, L?) matches the Tb = 4 thermal-time ratio of 1.26 (D) |
| `hypocotyl_elongation` steepness k | **0.022 per degC_day** | [E] least-squares logistic fit to tomato-098 S2, Suppl. Fig. S2B (+DIF series, L? readings), k = 0.0225 (−DIF 0.019). The organ-level internode logistic has kLenInt = 0.019 (tomato-038 S8), consistent |
| Inflection tau_m | **100 degC_day** after emergence | [E] same fit (101 for +DIF, 96 for −DIF), with full cotyledon opening placed at tau = 64 degC_day (the existing cotyledon-expansion window, itself [E]). tau_m moves 1:1 with that anchor |
| Implied length at emergence | 0.09 L_max (about 3 mm) | D, from the fit |
| End of elongation (95 % of L_max) | about 235 degC_day after emergence | D, tau_m + ln(19)/k. Consistent with tomato-097, where the hypocotyl was measured about 340 degC_day after emergence (7 DAS cotyledon expansion + 14 d at 21.4-26.5 degC, p. 2-3) |
| Hypocotyl diameter (final) | 1.6 mm | [M] tomato-097 p. 5, Table 2 (control). It rises from 0.8 to 2.1 mm over 7 d in the chamber (tomato-098 S2, Fig. S2D, L?) |

Temperature: within the elongation window the length follows thermal time. L_max has no temperature term by default:
the greenhouse value was measured at 21.4-26.5 degC 24-h means. The chamber series cannot separate rate from final
length. It is consistent with up to about +5 % L_max per degC (tomato-098 Fig. 1B, L?). Use that only as a
sensitivity, [E].

Thermoperiod: negative DIF shortens the hypocotyl by 15-20 % at the same daily mean (tomato-098 p. 4, Fig. 2B, and
S2). Day temperature drives young-plant length about three times more than night temperature (tomato-100 p. 9,
Table 5: 4.48 vs 1.37 cm per degC). A daily-mean clock cannot represent this. Do not model it in v2.3 [D].

Light: daylight-free LED or sole-source light gives very different lengths: 9.5-13.3 mm at high PSS (tomato-044 S2),
and 44-93 mm at 100 umol m-2 s-1 in a chamber (tomato-099 p. 4-5, Fig. 2). These are out of scope for the greenhouse
default. The DLI slope (about −0.6 mm per mol m-2 d-1; tomato-097 p. 4, Fig. 4, L?) is an optional modifier, [E].

## 3. Seedling height course to the 4-6 leaf stage (validation only)

| Stage | Height (stem, cm) | Leaves | Source |
|---|---|---|---|
| Cotyledons fully open (chamber) | 1.7 (hypocotyl) | 0 | tomato-098 S2, Fig. S2B (L?) |
| 7 d after cotyledon opening (chamber, 25/20 or 30/25 degC) | 4.7 or 7.0 | about 2 | tomato-098 p. 3, Fig. 1B (D sum of L?) |
| 2nd true leaf | - | 2 | 15-17 DAS, tomato-044 p. 3 (L) |
| 21 DAS, greenhouse, sunlight | 6.1 (3.0 hypocotyl + 3.1 epicotyl) | 2.7 | tomato-097 p. 5, Table 2 (D sum) |
| 21 DAS, greenhouse + SL | 7.0-7.7 | 4.2-4.7 | tomato-097 p. 5, Table 2 (D sum) |
| 440 degC_day (Tb 4) | 13 | 5.4 (≥ 5 cm) | tomato-038 p. 11, Fig. 6 (L?, existing map) |
| 560 degC_day | 27.5 | 8.0 | tomato-038 p. 11, Fig. 6 (L?) |
| 45 DAS transplant (chamber) | 62.6 | 13.8 | tomato-101 p. 6, Table 3 (L) |
| about 55 DAS, 18-24 degC means | 18-54 | 13-18 | tomato-100 p. 5, Table 2 (L) |

## 4. Gaps

- No greenhouse (daylight) hypocotyl time course exists in the retrieved set. The kinetics come from a growth chamber.
- Not retrieved, next candidates:
  - Hernández and Kubota 2012, tomato seedlings under SL red:blue ratios at varied solar DLI, https://doi.org/10.17660/ActaHortic.2012.956.19
  - Chia and Kubota 2010, end-of-day far-red and tomato rootstock hypocotyl elongation, https://doi.org/10.21273/HORTSCI.45.10.1501
  - Calvert 1964, young tomato growth vs air temperature in natural light, https://doi.org/10.1080/00221589.1964.11514105 (catalog MD5 47507e30d6ca9713656f1f0d45792a4e is available)
  - Wollaeger and Runkle 2014, tomato seedlings under blue, green and red LEDs, https://doi.org/10.21273/HORTSCI.49.6.734
