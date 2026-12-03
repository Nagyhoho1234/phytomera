# Wave 4 independent validation

**Decision, 3 December 2026.** Accept the A2-008 source audit and the isolated internode potential-growth calculation. Daily demand, numerical allometry, respiration, reserve allocation, coupled source physiology and cultivar transfer remain held. Both candidate commits add research or documentation files only. Existing reduced S dry-matter accounting and the RX958 high-wire profile retain their baseline behavior.

| Reviewed deliverable | Exact candidate commit | Disposition |
|---|---|---|
| [Publication and archive audit](../science/W4_A2_008_CONTRACT.md) | `75cc402ac2d641a7e1c6eca6f493e40924da8be2` | Accept evidence and proposed diagnostic requirements. The version and accounting gates remain open. |
| [Internode arithmetic reproduction](../science/W4_POTENTIAL_REPRODUCTION.md) | `525d69a16429578b4bf9f0ab786fbf2c8e0716e0` | Accept Eq. 12 on explicit in-domain thermal ages for the stated internode parameter vector. |

Reviewer used Astra high in `sp/w4-validation` from `aeed561a3c1b41612e1ad4dd9186f9fac5afbccc`. The two candidate commits were reviewed directly against their common parent `c80076c6a344eeb93bed124803e2d9c046be8810`.

## Physical source, units and archived inputs

I checked the accepted local A2-008 PDF (SHA-256 `399addf05fd1d4e397ef2dae79ee855d8036af880df0250a5afa0a7f34cb4656`) using layout extraction, the rendered physical pages 5 and 8, the p. 19 link annotation and the attachment list. The p. 19 annotation identifies the Micbut dwarf-tomato repository without specifying a revision. The PDF has zero embedded attachments. The archive record marks publication-version correspondence unverified and records no standalone licence. The stored ZIP for snapshot `2d727a3364f87392b3f8b74d8ff7127cc5090c3a` matches its recorded SHA-256 `ef82646b12456f139b490d4434f9380f8d4b3576afb8f6d3f419a9e3b3fce6d0`. I inspected selected ZIP member text without extracting or running the archived model.

| Check | Independent finding |
|---|---|
| Thermal clock and endpoint | Table 2 uses degree-days for age. Eq. 13 writes a unit step, and p. 8 describes the daily temperature increment relative to 5.7 °C. In the snapshot, `model/organs.rgg` lines 49–53 and 279–289 store the previous thermal age, advance by temperature minus base and difference old and new potential on the non-fruit, non-root path. At or beyond the endpoint that path sets demand to zero, so it can drop a positive final partial increment. The published run's boundary behavior remains unresolved. |
| Growth conversion | Table 1 specifies ASR in g CH₂O per g structural DM. Table 2 gives growth respiration in mg structural DM per day, while p. 8 prose gives mg CH₂O per day. Applying Eqs. 15–16 to a unit leaf allocation gives a negative numerical result (−0.39), and ASR multiplied by a CH₂O rate has neither proposed respiration unit. The division in `organs.rgg` line 307 is compatible with a substrate requirement. A chemical-basis conversion and reference flux would still be needed to identify respiratory loss. |
| Fruit and root values | Physical p. 5 assigns fruit 1.37 and root 1.39. The dynamic-50 CSV assigns fruit 1.39 and root 1.37 on physical lines 99 and 100. In `model/param/auxiliary_tools_and_charts.rgg` lines 352–368 CSV line 2 becomes array row 0. Lines 162–163 read rows 97 and 98 into the fruit and root slots respectively. The organ assignments retain these labels (`organs.rgg` lines 1234 and 328). This establishes a discrepancy with this snapshot input. Which vector generated the published results remains unknown. |
| Reserve stock and flow | Table 2 labels stored buffer in mg CH₂O per day. Eq. 11 makes it available with daily net supply, and Eq. 18 attributes a share to organ dry mass. The static text in `plant_level.rgg` lines 160–172 and 194–195 credits net supply and debits summed allocations. `updates.rgg` lines 93–103 and `organs.rgg` lines 310–317 use a share based on structural mass plus a minimum pool before biomass update. The candidate accounting contract correctly distinguishes interval amounts, paid maintenance, stock, reserve attribution and structural DM. The treatment of a dark-day shortfall and the material basis of reported stored mass still need independent traces. |

## Numerical check

I ran the following from the clean reproduction worktree at the exact candidate commit using a profile-disabled PowerShell session. The checker exited 0.

```powershell
. ./scripts/process_errors.ps1
& 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe' -B -I research/wave4/potential_reproduction.py
```

The checker evaluated 4,105 in-domain ages, nine mass/slope pairs and five increments. It rejected four invalid intervals and three nonfinite ages. Peak slope was 0.579149505222 mg structural DM per °C d at 228 °C d. Maximum error against the fixture for its centered-difference checks was 3.956 × 10⁻¹⁰ mg per °C d.

I independently evaluated the fixture with 70-digit decimal arithmetic. For `x = age/513` and `n = 9/5`, I used `W = 203 xⁿ(1+n−nx)` in mg and obtained interior slopes from centered mass differences with a step of 10⁻¹² °C d. The one-sided endpoint limits are zero for this particular exponent. Maximum absolute differences against the stored values were 3.684 × 10⁻¹⁴ mg for mass, 4.800 × 10⁻¹⁷ mg per °C d for slope and 1.052 × 10⁻¹⁶ mg for increments. These are arithmetic precision checks. Thermal ages 228→229 and 228→240 give 0.579146832573 and 6.945197569413 mg respectively. A calendar day requires its own thermal increment before the difference acquires a daily interpretation.

## Mechanism disposition

Physical pp. 5 and 10–11 support the main-stem internode example fitted to the largest rank-6 internode at 35 plants m⁻². Eq. 4 uses realized structural mass in mg and dimension in m. The rank split on p. 11 leaves the exact rank-5 assignment unclear and incompletely specifies upper-stem and side-branch dimensions. Group-specific coefficients and matched observations on the correct mass basis remain unverified. A numerical geometry check needs at least one identified same-organ observation and the fit applicable to it. Testing the fitted growth curve against observations needs the underlying age–mass series.

Accept W4-01 for the documented source contract and explicit unresolved holds, W4-02 for the bounded arithmetic reproduction, W4-03 for the completed allometry evidence inventory, and W4-04 for independent review of these exact commits. Production admission still requires a run-linked parameter vector, reference clocks, chemical-basis resource closure and a compatible evaluated profile. The 12-case demand/source comparison remains gated. The established SP-07 holds for A2-012, A2-014 and A2-026 retain their prior evidence requirements. This review introduced no runtime, parameter or calibration change.
