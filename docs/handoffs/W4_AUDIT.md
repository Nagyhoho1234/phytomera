# Wave 4 scientific audit handoff

3 December 2026. Astra medium, branch `sp/w4-audit`, worktree `E:/cropsim_wt/sp-w4-audit`, baseline `c80076c6a344eeb93bed124803e2d9c046be8810`. Deliverables are this handoff and [the A2-008 source and accounting contract](../science/W4_A2_008_CONTRACT.md). The commit containing this handoff identifies the reviewed document revision.

**Decision.** Isolated Eq. 12 arithmetic is supported. Eqs. 11–18 as a coupled mechanism, daily organ demand, pool conversion and high-wire transfer remain held. The archive uses previous/current thermal ages and divides allocated carbohydrate by an organ multiplier. Its dynamic 50 plants m⁻² input swaps the fruit and root multipliers relative to Table 1. Source correspondence, chemical composition and reference outputs remain open. No runtime or parameter change follows.

| Read-only check | Result |
|---|---|
| `Get-FileHash` on accepted and named A2-008 PDFs, and on the stored GitHub ZIP | Both article copies match. ZIP digest matches its archive record. Full hashes appear in the contract. |
| `pdftotext -layout` on physical pp. 1, 5–8, 11, 19, local rendered pp. 5 and 8, `pdfinfo -url`, `pdfdetach -list` | Checked both ASR labels, Table 2 variables and printed equations. The p. 19 annotation identifies the repository without a release pin. Zero embedded attachments. |
| `rg --files` on local inventory, `Get-Content` on archive metadata, `tar -tf` on ZIP, venv Python `zipfile` text reads | Identified candidate model inputs, organ and plant accounting sites and the fruit/root discrepancy. No version-matched dynamic output identified. No archive member was executed, installed or built. |
| Independent Sol medium source arithmetic | Confirmed interior differences for thermal ages 228→229 and 228→240 °C d. Independent worker owns `research/wave4/potential_reference.json` and `docs/science/W4_POTENTIAL_REPRODUCTION.md`. These are cross-branch companions. |

Reviewers should use the DOI, physical pages, archive member paths and one-based line numbers in the contract. The proposed ledgers are diagnostic requirements [D]. Missing conventions and source records are marked [?]. HIGH validation was explicitly requested from the coordinator for the unresolved ambiguities. Keep the existing reduced S comparator and the named dwarf/high-wire distinction. No runtime tests apply to these two documentation files.

## Supplement follow-up

The original two-file audit was committed at `75cc402`. After the user supplied the 18-page supplementary PDF, the audit added [the supplement inventory](../science/W4_A2_008_SUPPLEMENT.md) and revised the contract above. The previous missing-supplement observation is historical. S2 confirms the article's fruit/root ASR labels, adds buffer and dimension coefficients, and S3 supplies a minimal seedling. S3 rank-1 I1 has thermal age 75 °C d versus 300 in the archive's dynamic-50 line 125. S5 records the measurement schedule. The remaining version, daily stock/flux, unit, edge-case and allometry evidence requirements are documented in the revised audit.

Verified the supplied file size and SHA-256 with `pdfinfo` and `Get-FileHash`, read all 18 physical pages with `pdftotext -layout`, confirmed zero embedded files with `pdfdetach -list`, and rendered physical pp. 1–10 using `pdftoppm -r 105 -png`. Visually verified the root equation, key S2 coefficient tables, S3 seedling columns and S5/S6 in saved renders at `C:/Users/admin/AppData/Local/Temp/w4-audit-supp-20261203-{01,03,06,07,08,10}.png` (one two-digit page number per file). Static text reads checked dynamic-50 CSV lines 119–130. The original source PDF remains at its supplied location. Review the exact follow-up commit separately at HIGH before integration.
