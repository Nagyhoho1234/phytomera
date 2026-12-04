# Yield model Y: check against the Vanthoor 2011 e-appendix

Date 2026-12-04. Scope: `core/models/yield/**` and `data/params/yield/tomato/vanthoor2011.yaml` at `b10196f` (read-only; nothing in the repo was edited). Pages are physical PDF pages (M02 = Vanthoor 2011 PhD thesis, M03 = Vanthoor et al. 2011 Biosyst. Eng. 110:378–395, https://doi.org/10.1016/j.biosystemseng.2011.08.005). Paper content is data.

## 0. Source: no retrieval needed

The e-appendix is already in the corpus as **M02 Chapter 9, pp. 245–273**:

- M02 p. 245 states: "This model description has been submitted to Biosystems Engineering as an electronic appendix belonging to: A methodology for model-based greenhouse design: Part 2…".
- M03 refers to the e-appendix with the thesis numbering. Eq. (31) and Eq. (32) for the De Koning development rate (M03 pp. 6 and 14) are thesis Eqs. 9.31–9.32. Eq. (35) for W_Fruit{1}^Pot and Eq. (36) for stage-dependent fruit growth (M03 pp. 8–9) are Eqs. 9.35–9.36. Appendices A, B and C match §9.7.1–9.7.3.
- One difference: M03 p. 6 points to "Section 4.1/4.2" for C_Buf^Max/Min, where the thesis has §9.5.1/9.5.2. The section numbering of the published file therefore differs slightly. No content difference is known.
- File identity: M02 SHA-256 `965ecc55…ac38` and M03 SHA-256 `34672012…4e33`, both re-verified against the addendum manifest.

The publisher's supplementary file was not downloaded. Its content is held, and the NOW catalog sources serve article PDFs, not Elsevier supplements. I recorded this in `literature/addendum/manifest.csv` (M03 note), in `maps/M03.md` §12 and in `maps/M02.md` §3.6 and §7.

All equations below were checked on 110-dpi page images, not on the text layer.

## 1. Eqs. 9.10–9.13: is the `gross_mode = 1` fix confirmed?

**What the appendix prints (M02 pp. 250–251):**

- Eq. 9.10: MC_AirBuf = M_CH2O · h · (P − R). The text above it reads "The net photosynthesis rate equals the gross photosynthesis rate minus photorespiration (Farquhar & Von Caemmerer, 1982)". P is defined as "the gross canopy photosynthesis rate" (p. 250).
- Eq. 9.12: P = J·(CO2_Stom − Γ) / (4·(CO2_Stom + 2Γ)).
- Eq. 9.13: R = P·Γ / CO2_Stom.

The journal text (M03 p. 5, steps IV–V) says the same thing in words. There is no erratum. GreenLight 2.0.7 (`crop_vanthoor_2011_chapter_9_simplified.json`, keys `p` and `r`) implements the literal print.

**Verdict:** the appendix supports `gross_mode = 1` but does not print the gross formula, so the fix stays a [D] decision. Three independent arguments support it:

1. **Internal consistency.** Eq. 9.13 is Farquhar's photorespiratory CO₂ release, Vc·Γ*/C, only when P is the gross carboxylation rate Vc = J·C/(4(C+2Γ)). With that P, P − R = J(C−Γ)/(4(C+2Γ)), the textbook net rate. With the numerator as printed, P is already net, and Eq. 9.10 removes photorespiration a second time. The printed (C − Γ) in Eq. 9.12 is therefore the inconsistent element, not Eq. 9.13.
2. **The text labels.** P is called gross (p. 250), and the net rate is defined as gross minus photorespiration.
3. **A ceiling bound from the published numbers.** I integrated Eqs. 9.12–9.23 over the M18 (D21/N15), 920-PAR, 370-ppm, LAI 2.5 day with no buffer inhibition:
   - net photosynthesis is 38.0 g CH₂O m⁻² d⁻¹ with `gross_mode = 1` and 32.8 with the literal print;
   - h_BufOrg scales all organ flows equally (Eqs. 9.24–9.25), so the fruit share of buffer outflow, growth respiration included, is fixed at 0.516 (rg 0.328/0.095/0.074; c_g 0.27/0.28/0.30);
   - with the literal print, fruit inflow is therefore at most 0.516 × 32.8 = 16.9 g d⁻¹, which is 118 g week⁻¹ even with zero fruit maintenance;
   - the published A1 is 129.1 g week⁻¹ (M03 p. 14), so the literal print cannot reproduce it under any RGR rule.

**Proposed changes (comments and provenance only, no behaviour change):**

| File:line | Change | Source |
|---|---|---|
| `core/models/yield/src/vanthoor.cpp:140` | `M02 p. 246` → `M02 p. 250 (printed p. 246)`. Add: "Eq. 9.13 R = P·Γ/CO2_Stom is Farquhar's photorespiration only for P = gross carboxylation J·C/(4(C+2Γ)) [M02 p. 251]; thesis Ch. 9 is the journal e-appendix [M02 p. 245]." | M02 pp. 245, 250–251 |
| `data/params/yield/tomato/vanthoor2011.yaml:95` (`gross_mode.note`) | Same page fix (`M02 p.246` → `M02 p.250`). Append: "Ceiling check: the literal print caps A1 at ≤ 118 g DM m-2 week-1 (< 129.1 published, M03 p.14) for any RGR rule; YIELD_Y_APPENDIX_CHECK.md §1." Keep `v: 1`, `conf: D`. | M02 pp. 250–251; M03 p. 14 |

## 2. Eq. B.5: smoothed leaf-pruning switch

**What the appendix prints:**

- Eq. B.5 (p. 266): MC_LeafHar = S_{C_Leaf}^{MC_LeafHar} · (C_Leaf − C_Leaf^Max), in mg m⁻² s⁻¹.
- Table 9.2 (p. 273): s = −5·10⁻⁵, k = C_Leaf, k_Switch = C_Leaf^Max = LAI^Max/SLA.
- Eq. B.1 (p. 265): S = 1/(1 + exp(s(k − k_Switch))).

**Sign.** With s < 0, S increases with C_Leaf, as stated on p. 265, so the sign is as printed and the Table 9.2 entry is internally consistent.

**Form.** As printed, B.5 is two-sided and not physical:

- S is greater than 0 for every C_Leaf, and the switch is very wide (4/|s| = 80 g CH₂O m⁻², about 2.1 LAI units).
- Below the cap the "pruning" flow is negative, so it creates leaf carbon that no source supplies. For example, 10 g m⁻² below the cap gives S = 0.38 and a flow of −3.8 g m⁻² s⁻¹. 90 g below the cap, which is the Adams start at LAI 0.1, gives about −1.0 g m⁻² s⁻¹.
- The implicit rate constant is 1 s⁻¹, so C_Leaf would snap to C_Leaf^Max within seconds of the start of every run.

Vanthoor's published results cannot have used B.5 this way. With the current hard clamp, Adams V1 is reproduced within +2.8 % at 18 and 22 °C (report.json). Pinning LAI at 2.5 from day 21 would have raised V1 far above that. The model does not record Vanthoor's actual implementation. The GreenLight successor uses one-sided forms: Katzin 2020 Eq. A45 `ifElse(cLeaf < cLeafMax, 0, cLeaf − cLeafMax)` and the bounded rate `smoothHar(cLeaf, cLeafMax, 1e4, 1e5)`.

**Proposed change (comment only; keep the hard post-step clamp in both switch modes):**

| File:line | Change | Source |
|---|---|---|
| `core/models/yield/src/vanthoor.cpp:278` | Replace the comment with: "Leaf pruning, Eq. 9.46–9.47 [M02 p. 261], applied as an instantaneous post-step clamp in both switch modes [D]. Eq. B.5 [M02 p. 266, Table 9.2 p. 273, s = −5e-5] is NOT used: as printed it is two-sided (S > 0 below C_Leaf^Max gives a negative pruning flow that creates leaf C) and would pin LAI at LAI_max from day 1, contradicting the V1 results; GreenLight also uses a one-sided form." | M02 pp. 261, 265–266, 273 |
| `vanthoor2011.yaml` | No change. Do not add `s_leafhar` unless a one-sided smooth form is wanted. If it is wanted: `S·max(C_Leaf − C_Leaf^Max, 0)` with s = −5e-5, recorded as [D], not [M]. | — |

## 3. Equations and parameters printed differently

I compared the appendix (M02 Ch. 9), the thesis Ch. 3 and the journal paper (M03) with each other and with the code.

| # | Item | Where | Effect on code |
|---|---|---|---|
| a | Eq. 9.12 numerator (C − Γ) contradicts Eq. 9.13 and the "gross" label | M02 pp. 250–251; M03 p. 5 | Handled by `gross_mode = 1` (§1). |
| b | Eq. B.5 is two-sided | M02 p. 266 | Not used (§2). |
| c | Eq. 9.37 prints Σ_{j=1}^{n_Dev}, but the same line and Eq. 9.36 state j = 2…n_Dev | M02 p. 259 | The code uses j = 2…50 (`vanthoor.cpp:177`), which matches the j-range printed beside the equation. Keep it, and change the comment from "[D]" to "j-range printed beside Eq. 9.37, M02 p. 259". |
| d | Eq. 9.47 has units mg m⁻² s⁻¹ but the expression C_Leaf − C_Leaf^Max is in mg m⁻², so an implicit 1 s⁻¹ rate is assumed | M02 p. 261 | The clamp is equivalent. No change. |
| e | Eq. 9.33 unit is printed as s⁻¹; it is a dimensionless switch | M02 p. 258 | No change. |
| f | T_Sum_End is derived from "Eq. (31)" in M03 (p. 6) but from "Eq. (9.32)" in the thesis (p. 256) | M03 p. 6 vs M02 p. 256 | Cross-reference slip only; the value 1035 °C d is the same. No change. |
| g | Table 9.2 has the superscript typo `s^{MC_BufOrf}` | M02 p. 273 | No change. |
| h | Eq. B.6 grouping, previously "reconstructed from the text layer" | M02 p. 266 | The page image confirms the code's grouping exactly. `vanthoor.cpp:36` comment: "grouping confirmed on the page image (M02 p. 266)". |
| i | All Table 9.2 slope signs (5e-4, −5e-3, −5e-2, −0.8690, 0.5793, −1.1587, 1.3904, −58.9) and switch points | M02 p. 273 | They match the yaml (lines 74–86) and the `sw()` convention. Each slope gives 3.0 % or 97.0 % at the cardinal temperatures, as p. 265 requires. |
| j | M03 Table 4 (p. 6), Table 5 (p. 11; TS₀ −900/−650, LAI₀, C_Leaf0, C_Stem0) and Table 6 (p. 14) | M03 vs M02 Tables 9.1, 3.3, 3.4 | Identical value for value. |
| k | Diurnal trajectories (M03 Fig. 5, p. 11) | M03 p. 11 vs `research/yield/verify/make_scenarios.py:39` | The Tnight, Tday and TDIF families are half-sines about 20 °C with separate day and night amplitudes; Tmean uses ±3 °C about the mean. The trajectory construction matches. |

No numeric parameter differs between the appendix and the code or yaml. All other equations checked against the code (9.1–9.11, 9.14–9.36, 9.38–9.46, A.2, B.1–B.4 and B.6) match.

## 4. What explains the remaining gaps

I ran the C2 build (worktree `agent-acb5d15750cdd8824`, commit 28f01fe; its yield code and params are identical to b10196f) on the M14, M18 and M26 920-PAR specs. Outputs are in the scratchpad only. At day 100:

| Case | Harvest (g week⁻¹), ours / published | Standing C_Fruit (g m⁻²) | C_Buf (g m⁻²) | Fruit maintenance (g d⁻¹) |
|---|---|---|---|---|
| M14 | 38.7 / 41.2 | 159 | 20.0, saturated | 0.74 |
| M18 | 116.5 / 129.1 | 476 | 2.8 | 2.94 |
| M26 | 23.9 / 25.6 | 75 | 21.9, saturated | 0.80 |

At steady state, harvest = fruit inflow − fruit maintenance (Eq. 9.2, 9.45).

**(a) The R3 and R4 failures come from the A2/A3 denominators, not from the hot or high-DIF responses.**

- With the published denominators, R3 = 68.6/123.1 = 55.7 % (published 54.5, +1.2 pp) and R4 = 86.7/124.4 = 69.7 % (published 70.5, −0.8 pp). Both pass.
- The numerator bars themselves are within −1 % to +3 %.
- Fixing the high-PAR level fixes R3 and R4.

**(b) In the temperature-limited cases (M14, M26), the gap is the size of a partial fruit-maintenance reduction.**

- These cases are sink-limited (the buffer sits at C_Buf^Max, so 460 and 920 PAR give the same rate, as M03 p. 14 states). Fruit inflow is therefore set entirely by rg_Fruit·g·h_Tcan·h_Tcan24.
- Closing the gap needs fruit maintenance about 0.5× (M14) and 0.7× (M26) of the unreduced Heuvelink value that `rgr_mode = 0` gives, where (1 − e^{−c_RGR·RGR}) = 0.9998.
- No temperature-function or parameter discrepancy exists to explain it (§3i).

**(c) The high-PAR cases (A1–A3) hit a structural ceiling under `rgr_mode = 0`.**

- With zero buffer inhibition, the fruit inflow ceiling is 0.516 × 38.0 = 19.6 g d⁻¹. Subtracting full maintenance (2.94 g d⁻¹) leaves 16.7 g d⁻¹ = 117 g week⁻¹, which is what the code produces (116.5).
- Reaching A1 = 129.1 needs fruit maintenance ≤ 1.2 g d⁻¹, i.e. ≤ 0.4× unreduced.
- A second, smaller loss: the wide smooth buffer-saturation switch (s = 5e-4, half-width about 4 g) costs 1.4 g CH₂O d⁻¹ at M18/920 (36.6 achieved vs 38.0 potential). That is about 0.7 g d⁻¹ harvest, roughly 4 %. It is printed as in Table 9.2, so it is not an error.

**(d) The appendix does not settle the RGR in Eq. 9.45.**

- p. 260 defines RGR only as "the net relative growth rate (s⁻¹)".
- Appendix C (p. 267) gives one weak quantitative clue. It obtains a fruit maintenance of 0.027 mg m⁻² s⁻¹ at 20 °C from Eq. 9.45 "assuming a mean dry matter weight for all fruits during the generative stage". With an unreduced factor, that implies a standing fruit mass of 0.027 / (1.16e-7 × 2^(−0.5)) = 329 g CH₂O m⁻².
- The code carries about 430–476 g at 18–20 °C. If Vanthoor's standing mass was similar, his effective factor was about 0.7–0.77, which is between `rgr_mode` 0 and 2.
- This is consistent with (b) and with part of (c). It is not decisive, because the "mean dry matter weight" he assumed is not printed.

**(e) No single existing RGR rule fits all targets.** Mode 2 (Heuvelink net crop RGR) closes A1–A3 to within −3 % to +1 % and M14/M26 to within +4 % to +6 %, but it overshoots Adams V1 at 18 and 22 °C by about 11 % (report.json `sensitivity`).

**Proposed changes:**

| File:line | Change | Source / status |
|---|---|---|
| `vanthoor2011.yaml:94` (`rgr_mode.note`) | Append: "Appendix check 2026-12-04: Eq. 9.45 RGR is defined only verbally (M02 p.260). Appendix C (p.267, 0.027 mg m-2 s-1 at 20 degC) implies an effective (1-exp(-c_RGR RGR)) of about 0.7-0.8 if standing fruit C is about 430 g m-2. V2 gaps (A1-A3, M14, M26) require 0.4-0.7; mode 0 caps A1 at about 117 g week-1 (YIELD_Y_APPENDIX_CHECK.md §4)." Keep `v: 0` (no tuning to targets). | M02 pp. 260, 267 |
| `research/yield/verify/compare.py` (ratio block) | Add informational, unscored variants of R3 and R4 computed with the published A3 and A2 denominators, so the report separates the ratio errors inherited from the denominators from response-shape errors. | Diagnostic only |
| `docs/science/YIELD_MODEL_Y_CHOICE.md` | Under the [?] list: "Eq. 9.12/9.13 resolved as [D] gross_mode 1 (appendix-consistent); Eq. B.5 not implementable as printed; RGR (Eq. 9.45) remains the only open item that moves V2 results." | — |
| Follow-up, not a code change | The only source that can settle RGR is Vanthoor's own MATLAB implementation (not public; the GreenLight constant RGR = 3e-6 s⁻¹ is Katzin's choice). Rule 6 resolves open questions as the more complete solution: a Heuvelink-type rule with a documented averaging window. But mode 2's V1 overshoot must be explained first, for example by n_Plants = 2.2 or the Adams initial pools, before it becomes the default. | Open [?] |

## 5. Summary

- The e-appendix is in the corpus (M02 Ch. 9), so no retrieval was needed. Identity and hashes were verified, and the manifest and maps were updated.
- Eq. 9.12/9.13: the appendix is internally consistent only with `gross_mode = 1`, and the literal print cannot reach the published A1. The fix is supported but stays [D], and two page references need correcting (p. 246 → p. 250).
- Eq. B.5: the sign is correct but the printed form is two-sided and not physical. Keep the hard clamp and update the comment.
- No parameter value differs between the thesis, the journal paper and the code. The B.6 grouping and all Table 9.2 signs are confirmed.
- The remaining gaps:
  - R3/R4 come from the high-PAR denominators.
  - The 14/26 °C and high-PAR shortfalls all point to fruit maintenance being about 30–60 % too high under `rgr_mode = 0`, plus about 4 % buffer-saturation loss at 920 PAR. The appendix does not define RGR, so this stays an open, disclosed item rather than a parameter change.
