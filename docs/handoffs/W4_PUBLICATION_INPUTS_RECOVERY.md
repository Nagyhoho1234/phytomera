# W4 publication-input recovery handoff

The isolated branch is `evidence/w4-publication-inputs` in `E:/cropsim_wt/w4-publication-inputs`, forked from main at `bc594c801cd36ffd7d27a132a90847685149f4d9`. The branch tip adds the supplied far-red chapter check to the original two-document handoff. Its full Git ID, checked author and changed-file list are recorded in [handoff-revision.json](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/handoff-revision.json>). The file is outside the committed tree so its hash can record the commit that contains this document.

- `docs/science/W4_PUBLICATION_INPUTS_RECOVERY.md` holds the [evidence table, source links and precise gaps](../science/W4_PUBLICATION_INPUTS_RECOVERY.md).
- `docs/handoffs/W4_PUBLICATION_INPUTS_RECOVERY.md` is this handoff.

All new payloads and logs are under `E:/Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831`. The [artifact manifest](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/source-manifest.json>) gives full citation, exact URL, retrieval time where recorded, local path, SHA-256, page count, version linkage and status. Git authorship is CropSim Automation, `cropsim-agent@localhost`. This branch is ready for coordinator review.

## Verified artifacts and access results

| Scope | Result | Files |
|---|---|---|
| A2-012 main and supplement | Main hash matches A2-012 dossier. BioStudies returned the exact 736,801-byte PDF. Native Yossarian processed all 39 physical pages. Verified S1–S6 and Protocols S1–S2 against the title page, extraction and rendered source pages. No embedded attachment. | `downloads/eb993b0ab87a - A2-012 supplementary tables and protocols via BioStudies.pdf`, `verified-queue.json`, `yossarian-native/622ddec15fb5bc76-f311b41d/`, `a2012-supp.txt`, `a2012-supp-p*.png` |
| Chen 2021 predecessor | Verified user-supplied version of record (14 pages); rendered and checked the forcing and outcome pages. The shade case provides an observed pericarp comparison, with estimated phloem concentration. The Wiley-listed supplement returned HTTP 403 via Heyoka and HAL metadata listed only the main article. | `chen.txt`, `chen-p*.png`, `chen-poppler-exits.jsonl`, `chen-queue.json`, `chen-now-exits.jsonl`, `chen-hal-metadata.stdout` |
| A2-014 main and supplement lead | Main hash matches dossier. Main p. 12 links online Appendix A and states data can be made available on request. The publisher's linking hub returned an HTML redirect page without a supplement file URL. Exact-DOI BioStudies hit count zero. Methods, code and exact-run driver/observation files remain unresolved. | `a2014.txt`, `a2014-p*.png`, `zhou-crossref.stdout`, `zhou-linkinghub.stdout`, `zhou-bio-studies.stdout`, `alternate-queue.json` |
| diaf024 and diag030 | Four existing PDFs, supplements and the Riyanto report independently inventoried with SHA-256, PDF signatures/page counts and rendered pages. GitHub HEAD, main and tag resolve to the already-audited commit. The GitHub archive contains distinct static CSVs, one dynamic-50 vector and optical/emission/temperature inputs for candidate scenes. No run trace, raw measurement package or diag030 Morris/Bayesian R scripts appeared in that archive. The prior Zenodo file listing and current DataCite licence/version metadata identify the release. | `release-inventory.txt`, `release-inputs-review.txt`, `github-refs.stdout`, `datacite-metadata.stdout`, `diaf024*.txt`, `diag030*.txt`, `riyanto.txt` |
| Butturini thesis | Publisher and alternate registry records agree on the title/DOI. The distinct institutional library eDepot resolver returned HTTP 400. DOI-only Heyoka resolution did not produce a payload URL. Prior official direct path HTTP 400, .pdf variant 404, library fulltext 403. The optional Tor bootstrap exited due to its Unicode path handling on the first attempt and reached only 45% on the relative-directory attempt within the allotted 28 checks. No request used the incomplete Tor connection. | `thesis-crossref.stdout`, `thesis-openalex.stdout`, `thesis-wur-uuid.stdout`, `queue.json`, `alternate-queue.json`, `tor-exits.jsonl`, `tor*.stdout` |

The repository records identify the requested parent publications and available verified file links. A2-012 has a verified [direct BioStudies file](https://www.ebi.ac.uk/biostudies/files/S-EPMC13672990/erag331_supplementary_data.pdf). For A2-014 request *Supporting Information Method S1* attached to the [version of record, DOI 10.1016/j.agwat.2024.109222](https://www.sciencedirect.com/science/article/pii/S0378377424005584), plus N2Wck and at least one separate treatment's time-indexed forcing, initialization and observed/calculated outputs. The file URL remains unidentified. For the thesis the [WUR catalogue](https://research.wur.nl/en/publications/vertical-farming-beyond-the-hype-towards-the-ideotype/) explicitly points to the [eDepot full-text URL](https://edepot.wur.nl/682055). All required evidence and its limits are in the [research note](../science/W4_PUBLICATION_INPUTS_RECOVERY.md).

## Commands and outcomes

Read the local evidence/contract files, roadmap gates and the W4-36 proposed structural scope at `40e1094` before writing. Used existing DOI, PMC, institutional and tag identifiers to resolve item-specific leads. The Coyote seed/catalog discovery workflow was unnecessary for these known targets. Used search and public metadata for link discovery and NOW for the attempted payload retrievals. The browser host was unavailable. The [metadata log](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/metadata-log.jsonl>) preserves attempted endpoints and provider responses. Public DOI search for exact A2-014 data produced no BioStudies record, and the DataCite query timed out. WUR OpenAlex and AGRIS showed bibliographic records without a different full text.

Run from the artifact workspace in Windows PowerShell with profiles disabled.

```powershell
$kit = 'E:/Paradicsom_fejlődés/literature/now'
$heyoka = Join-Path $kit 'heyoka/heyoka.exe'
$yossarian = Join-Path $kit 'yossarian/yossarian.exe'

& $heyoka --queue verified-queue.json import verified-files.json --json
& $heyoka --queue verified-queue.json resolve --json
& $heyoka --queue verified-queue.json download --output downloads --jobs 1 --json
& $heyoka --queue verified-queue.json queue list --json
& "$kit/Process-Queue.ps1" -Queue verified-queue.json -Output yossarian
$pdf = (Get-ChildItem -LiteralPath 'downloads' -Filter 'eb993b0ab87a*.pdf').FullName
& $yossarian --json ingest $pdf --output yossarian-native --ocr never --jobs 2
Get-FileHash -LiteralPath $pdf
pdfinfo $pdf
pdfdetach -list $pdf
pdftotext -layout -enc UTF-8 $pdf a2012-supp.txt
pdftoppm -f 23 -l 23 -r 120 -png -singlefile $pdf a2012-supp-p23
git ls-remote https://github.com/Micbut/FSP-model-dwarf-tomato HEAD refs/heads/main refs/tags/v1.0.0
```

- Heyoka initial queue import/resolve/dry-run/list exit 0, download exit 3. Europe PMC aggregate supplementary archive timed out and ended as “download interrupted.” WUR DOI has no resolvable file URL. See [initial queue](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/queue.json>) and [exits](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/now-exits.jsonl>).
- Heyoka verified BioStudies queue import/resolve/download/list exit 0. Method identity and coverage were checked after transfer. See [verified queue](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/verified-queue.json>) and [exits](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/verified-now-exits.jsonl>).
- Heyoka alternate queue import/resolve/list exit 0, download exit 3. WUR alternate resolver returned HTTP 400. The Elsevier DOI route returned HTML outside Heyoka's supported payloads. See [alternate queue](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/alternate-queue.json>) and [exits](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/alternate-now-exits.jsonl>).
- `Process-Queue.ps1` exited 1 when Windows PowerShell promoted Heyoka's normal stderr startup quotation to an error. Direct Yossarian auto OCR exited 3 because Tesseract could not access its runtime data through the Unicode path. The native-text-only rerun completed all 39 pages with exit 0, preserving both earlier diagnostic logs. Poppler physical renders independently verified the equation, table, code and identity pages. [Successful extraction summary](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/verified-yossarian-native.stdout>) · [PDF verification exit log](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/supp-poppler-exits.jsonl>)
- Chen predecessor download via Heyoka exit 3 (Wiley HTTP 403), import/resolve/list exit 0. Poppler physical render, PDF hash and no-attachment check passed for the user-supplied version of record. [Chen queue](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/chen-queue.json>) · [Chen NOW exits](<../../../../Paradicsom_fejlődés/literature/work/w4_publication_inputs_20261203_040256_831/chen-now-exits.jsonl>)
- Source manifest generation checked the ten PDF signatures and physical page counts, GitHub archive integrity and SHA-256, the downloaded supplement byte count, and expected fruit-paper hashes. The Yossarian extraction ID for A2-012 is `622ddec15fb5bc76-f311b41d`. The previous A2-012/A2-014 main-paper IDs are `4b5d77017b92d592-e671704e` and `273f898c1b9926aa-e671704e`.

## Proposed gates for coordinator review

| Roadmap ID | Proposed disposition |
|---|---|
| **W4-05** | Record the evidence pass as delivered and source recovery as **partial**. Preserve closed dwarf conversion/reserve interpretations and append the verified A2-012 document acquisition. Keep the parent held while run-linked W4-29 and A2-014 W4-34 inputs remain unavailable. |
| **W4-29 diaf024** | Record independently verified density/split/static definitions and concrete candidate archive vector/scene files. Keep exact reproduction held for run-linked revision/vector/seed, complete opening graph, thermal history and CH₂O reserve, calibrated optical scene, daily absorption and matching area, full daily material ledger and raw observations. |
| **W4-29 diag030** | Record fixed-climate protocol, scenario parameters and aggregate targets. Keep exact reproduction held until the revision, R workflows, exact reference/ideotype vectors, seed/scene/initial state and per-day model outputs are tied to the published runs. Keep B's population-level cumulative assimilation separate from per-organ daily assays and calibrated observations. |
| **W4-34 A2-012** | Close the S1–S6 / Protocols S1–S2 **document retrieval** gap. Mark the source example as reproducible in principle after independent unit/forcing review, transcription and actual solver checks. Keep exact named-run, independent load or shading evaluation and crop/profile adoption pending. |
| **W4-34 A2-014** | Keep Method S1 and the version-matched forcing and evaluation data held. Record N2Wck, units, initialization and stage requirements from the article, plus the 2023 Jinpeng lineage as a comparison lead without a verified row mapping. |
| **W4-36/37 and W4-33** | No gate change requested. W4-36/37 can review its admitted structural inventory using explicit native conventions. W4-33 empirical allometry still needs same-organ rank/mass and size observations with a held-out split. |

## Next reproduction checks

1. **Dwarf model.** When a matched case becomes available, identify one static case and one dynamic case independently. Bind named runs to archive/revision, seed, calibrated scene, input vector, initial stocks/history and physical dates, then compare paired area/absorbed light and daily material balances with separately identified measurements and simulated reference rows. Archive output path declarations and published aggregates give reproducible target schemas and bounded integrated comparisons.
2. **A2-012.** Review the reported dimensional and forcing conflicts before transcribing the printed MATLAB example under an independent solver. Verify state vector ordering, physical positivity, water and carbon stock/flow closure, per-fruit and per-g FW conversions, solver refinement and observation times. Use pp. 23–24 for the 21/25 °C examples. Use main Table 2 and Figs. 6–7 as scoped comparisons while recovering named Moneymaker shading or Moneyberg load inputs/observations. Flag the use of fitted low-load Cp before evaluating independence.
3. **A2-014.** Obtain the matching Appendix A file and verify Method S1 Eqs. 1–9, related Methods S2/S3, and Fig. S1–S3 coverage. Freeze winter calibration and summer validation seasons separately. Confirm how the reference ratio and soil mineral-plus-applied N were normalized. Verify the initial FW, DW and sugar values and trace hourly stem potential, temperature, RH, radiation, Cp and carbon import before an external water/N comparison.

The user confirmed the Butturini thesis requires login. The supplied 2023 Ji and Butturini chapter is an earlier far-red research synthesis and an ideotype reference. The local PDF, physical-page renders and extraction logs were verified under `far-red*` in the artifact workspace. The chapter contributes no matching W4-29 inputs or validation observations. The verified Chen predecessor gives context for the Moneymaker shading analysis and was added after the initial evidence pass. Its unresolved concentration and water-potential discrepancies were sent to the coordinator for independent high review. The handoff contains the resolved source evidence and the remaining conditions for reproduction and calibration claims.
