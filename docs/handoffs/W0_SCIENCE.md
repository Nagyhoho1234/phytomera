# Wave 0 handoff — SP-07 scientific audit

**Ready for coordinator review.** The baseline release can proceed. All four candidate coupled mechanisms remain held. One isolated Twiggy Red potential-mass calculation is reproducible from the paper. New models and transfers require separate evaluation. [Scientific audit and gate table](../SINGLE_PLANT_SCIENTIFIC_AUDIT.md).

| Item | Record |
|---|---|
| Worker and source tree | Wave 0 science, Astra xhigh assignment, branch `sp/w0-science`, worktree `E:\cropsim_wt\sp-w0-science`. |
| Audited software | `487d65e1468005b8fa5ae956f655f918930aa9b2`, initial worktree clean. |
| Findings commit | `bca1ca600662fe8333985a8155e2eb0aecec677d` adds `docs/SINGLE_PLANT_SCIENTIFIC_AUDIT.md`. This follow-up adds `docs/handoffs/W0_SCIENCE.md`. |
| Acceptance performed | Read-only native source inspection, physical-page comparison against local PDFs, visual inspection of preserved page renders, file identity, equation arithmetic and document link checks. Runtime behavior was outside this documentation assignment. |

## Evidence and reproduction

Paths in the next table begin at `E:\Paradicsom_fejlődés\literature\addendum-2\`. The four PDF SHA-256 results from `Get-FileHash -Algorithm SHA256` matched their source maps. `pdfinfo` returned the page counts shown. Physical pages can be rechecked with `pdftotext -layout -f N -l N <PDF> -`. For the table and equation layout, use the page images listed below.

| PDF under `pdf/` (unique filename prefix) | Pages | SHA-256 | Checks that determine the decision |
|---|---:|---|---|
| `A2-008_` | 21 | `399addf05fd1d4e397ef2dae79ee855d8036af880df0250a5afa0a7f34cb4656` | Physical pp. 5–8, Tables 1–2 and Eqs. 4–18. Printed growth/respiration sign and units, stock carryover, thermal-step convention. Pp. 9–11, 15 establish cultivar, initialization, calibration/validation split and per-plant fruit-DM evaluation. |
| `A2-012_` | 16 | `4b5d77017b92d5925918ecd52d93196a2f4301b5cb5fafa70ea31b1f882d2148` | Pp. 3–6, 10, 14–15. P. 15 identifies Tables S1–S6 and Protocols S1–S2 needed for numerical reproduction. |
| `A2-014_` | 13 | `273f898c1b9926aad95d222f2f04b990b8933e2ce2685e255d1196c156bac318` | Pp. 2–3, 7–8, 11–12. P. 2 defines whole-plant fruit dry weight, rate normalization and TOM-GRO fruit-model dependence on Supporting Method S1. P. 7 gives the N2Wck reference input. |
| `A2-026_` | 13 | `d9a8c4e7da9fb11ab6f49ac630b506a82e6d063e04728cecff039db64af940d1` | P. 2 Table 1 gives g/root, whereas p. 5 Fig. 2A caption gives g/plant for the same potential input. P. 3 distinguishes realized dry-weight output and assumes nonlimiting water. |

Other inputs inspected on disk:

- Project root `CLAUDE.md`, `EXECUTION_STATUS.md`, and the current-scope portion of `RESEARCH_PLAN.md`.
- Software `docs/ORCHESTRATOR_START_PROMPT.md`, `docs/SINGLE_PLANT_PLAN.md`, `docs/ADDENDUM_2_RECONCILIATION.md`, `docs/CROP_PARAMETER_DECISIONS.md`, `docs/MATURITY_EVIDENCE.md` and the S description in `docs/USAGE.md`.
- Dossier `STOP_HANDOFF_NOTES.md`, `planning_2026-12-02/{README,FORMULA_AUDIT,MODEL_IMPROVEMENT_PLAN}.md`, `planning_2026-12-02/MAPPED_QUANTITIES.csv`, `planning_2026-12-02/maps/{A2-008,A2-012,A2-014,A2-026}.md` and `planning_2026-12-02/visual/{A2-008-p5,A2-008-p8,A2-026-p2}.png`. Only archive metadata was used for the dwarf repository, from `code_archive/Micbut__FSP-model-dwarf-tomato/ARCHIVE_RECORD.json`.
- Core maps `literature/maps/{tomato-052,tomato-056}.md` and software profile `data/crops/tomato/paramsets/rx958_managed_reference.yaml`. These distinguish RX958 managed-season observations from the borrowed developmental clock.
- Software source `core/src/sim/simulation.cpp` (mixed S activation, initialization, daily allocation, snapshots), `core/src/sim/geometry.cpp` (organ growth and mesh) and `tools/py/tests/test_native_evidence.py` (independent existing gDM closure assertions).

**Numerical and document checks.** Direct arithmetic evaluation of A2-008 Eq. 12 using the p. 5 internode parameters returned 0, 94.31863370765775, 101.263831277071 and 203 mg at 0, 228, 240 and 513 °C d. The calendar-day and 12 °C d examples in the audit are explicitly derived diagnostics. Four relative links in the findings resolved to local files. `git diff --cached --check` passed before the findings commit. No production or research program was run.

**Assumptions and outstanding work.** Availability of supplementary material means availability in the preserved local dossier. The missing A2-012/A2-014 material, A2-008 publication-version and mass-basis reconciliation, A2-026 aggregation rule and independent high-wire transfer evaluation remain open. No author correction or replacement coefficient was inferred. The immediate SP-07 option is an isolated source-equation fixture on a future branch after the coordinator approves that scope. A differential growth curve or synthetic ledger check alone does not clear a coupled profile or establish biological validation.
