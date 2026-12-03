# Wave 4 evidence recovery handoff

The worktree branch `sp/w4-evidence` begins at `fbec837`. The two tracked deliverables are this handoff and [the research note](../science/W4_EVIDENCE_RECOVERY.md). Recovery assets are in `E:/Paradicsom_fejlődés/literature/work/w4_recovery_2026-12-03`. No production files or literature indexes changed.

## Searches and retrieval

1. Read `literature/now/AGENTS.md`, `README.md` and `heyoka/AGENT_GUIDE.md`. Searched the exact A2-008 and follow-up DOIs, the authors' titles, Twiggy Red and calibration terms, and authors' university and project records. Principal queries included `diaf024 dataset correction Butturini dwarf tomato data Wageningen`, `Michele Butturini Twiggy Red tomato dataset dwarf tomato 35 65 internode dry mass Wageningen`, `Towards a tomato ideotype for vertical farming Butturini data`, and `diag030 Supplementary Data`.
2. Queried Crossref for exact `diaf024`, `diag030` and `10.18174/682055` and for `Correction diaf024 Butturini functional structural plant model dwarf tomato`. A2-008 Crossref has no `update-to`, `updated-by` or relation cited for a correction. The later study has a version-of-record PDF link and no linked data DOI in that metadata. [Crossref A2-008](https://api.crossref.org/works/10.1093/insilicoplants/diaf024) · [Crossref follow-up](https://api.crossref.org/works/10.1093/insilicoplants/diag030) · [Crossref thesis](https://api.crossref.org/works/10.18174/682055)
3. Queried DataCite for exact related DOI `10.1093/insilicoplants/diaf024` (0), title `Twiggy Red` (0), title `tomatrix` (0), title `dwarf tomato` (21), and Michele/Butturini creator terms. The dwarf-tomato title result yielded the Zenodo release and unrelated 4TU experiments. The author results were noisy and included the author’s unrelated lettuce dataset. Checked the author's GitHub repositories, release assets and fork metadata. The Zenodo record supplies CC BY 4.0 for the deposited software. It links to the known tag and has a single ZIP. No archives were downloaded, executed or reused. [DataCite query](https://api.datacite.org/dois?query=titles.title%3A%22dwarf%20tomato%22) · [Zenodo files](https://zenodo.org/api/records/17980443)
4. Used the packaged Heyoka against the explicit university file URLs and follow-up DOI. The initial reading list failed because Windows PowerShell wrote a UTF-8 BOM. Rewriting the list as UTF-8 without BOM let import and resolution exit 0. First download exited 3 (one success, two failed). WUR's alternate thesis file paths also failed and the retry exited 3. Exact per-item statuses and checksums are retained in the two queue files.

```powershell
Set-Location 'E:/Paradicsom_fejlődés/literature/work/w4_recovery_2026-12-03'
. 'E:/cropsim_wt/sp-w4-evidence/scripts/process_errors.ps1'
$heyokaExe = 'E:/Paradicsom_fejlődés/literature/now/heyoka/heyoka.exe'
& $heyokaExe --queue queue.json import reading-list.json --json
& $heyokaExe --queue queue.json resolve --json
& $heyokaExe --queue queue.json download --output downloads --jobs 3 --json
& $heyokaExe --queue recovery-retry.json download --output downloads --jobs 2 --json
```

| Queue entry | Observed result |
|---|---|
| `c3cf07a2bca7`, WUR eDepot `683247` | Acquired 38-page Riyanto report, 1,943,767 bytes, SHA-256 `a2b908bbeedcfce2caac547c4e20d94b2680554ac9b27b110aabab1335202b82`. Verified exact title and author on rendered physical p. 1 and Appendix 1 column alignment on p. 35. The queue's initial search-title label is only a placeholder. |
| `bd83c5b69623`, `10.18174/682055` | Official WUR eDepot path HTTP 400. Retry entries `8e41f56bcbc9` and `d1c5bbd30b73` give HTTP 404 (eDepot .pdf variant) and HTTP 403 (WUR library fulltext). |
| `ac686ffbeaef`, `10.1093/insilicoplants/diag030` | OUP PDF retries HTTP 403. The publisher indexed the article and listed the supplementary PDF. The supplement had no verified direct file URL or local copy during the search. Both PDFs were subsequently supplied by the user. |

## Physical checks

Heuvelink's thesis was already local. SHA-256 `6cb92a2394e7489ad70a0ea4ebee8f5dfd8e6c1250f1a958d128d6581cdb5341`. I matched layout extraction with rendered pp. 114 and 131, including the root/fruit labels and the denominator of Eq. 7. Physical p. 110 identifies the 1995 paper and physical p. 126 identifies the 1993 comparison. Riyanto's report was acquired through Heyoka, then inspected with Poppler. Its report covers static architecture and fitted leaf light response summaries. The data rows lack dry masses paired with dimensions.

```powershell
Set-Location 'E:/Paradicsom_fejlődés'
$study = Join-Path $PWD 'literature/work/w4_recovery_2026-12-03'
$riyanto = (Get-ChildItem -LiteralPath (Join-Path $study 'downloads') -Filter '*c3cf07a2bca7*.pdf').FullName
$heuvelink = 'literature/pdf/tomato/Heuvelink_1996_TomatoGrowthYieldQuantitativeAnalysisSyn.pdf'
Get-FileHash -Algorithm SHA256 $riyanto, $heuvelink
pdfinfo $riyanto
pdfdetach -list $riyanto
pdftotext -layout -enc UTF-8 -f 7 -l 19 $riyanto -
pdftotext -layout -enc UTF-8 -f 35 -l 36 $riyanto -
pdftotext -layout -enc UTF-8 -f 110 -l 114 $heuvelink -
pdftotext -layout -enc UTF-8 -f 126 -l 131 $heuvelink -
pdftotext -layout -enc UTF-8 -f 236 -l 236 $heuvelink -
pdftoppm -f 1 -l 1 -r 105 -png -singlefile $riyanto (Join-Path $study 'riyanto-p1')
pdftoppm -f 35 -l 35 -r 105 -png -singlefile $riyanto (Join-Path $study 'riyanto-p35')
foreach ($page in 114,131) {
    pdftoppm -f $page -l $page -r 120 -png -singlefile $heuvelink (Join-Path $study "heuvelink-p$page")
}
```

Evidence delivered to the coordinator and both reviewers covers the cited reciprocal ASR lineage, published alternatives for the root/fruit numerical assignments, the geometry-only MTG, the Zenodo software rights record, and the unresolved thesis/follow-up access. Experimental and run-specific gaps are listed in the [research note](../science/W4_EVIDENCE_RECOVERY.md).

## Follow-up after the user supplied diag030

Supplied files were inspected in place on 3 December 2026. `diag030.pdf` has 20 physical pages, 1,750,821 bytes and SHA-256 `311df5dee2beb119ff8fb1de9b14c06c5a4cee1efce41a0fdd38937087d6a01a`. `diag030_supplementary_data.pdf` has 15 physical pages, 8,278,452 bytes and SHA-256 `a1eef2ddb43edb19fd26b13bf328fb580f87211b22befba9711428e2b6b1ccbd`. Main p. 1 and supplement p. 1 confirm identity by DOI and matching title/authors. Both attachment checks returned 0 embedded files. The earlier failed downloads are preserved in the queue history.

```powershell
Set-Location 'E:/Paradicsom_fejlődés'
$study = Join-Path $PWD 'literature/work/w4_recovery_2026-12-03'
foreach ($file in 'diag030.pdf','diag030_supplementary_data.pdf') {
    (Get-Item -LiteralPath $file).Length
    (Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash
    pdfinfo $file
    pdfdetach -list $file
}
foreach ($page in 1,4,5,6,18) {
    pdftotext -layout -enc UTF-8 -f $page -l $page 'diag030.pdf' -
}
pdftotext -layout -enc UTF-8 -f 2 -l 6 'diag030_supplementary_data.pdf' -
pdftotext -layout -enc UTF-8 -f 11 -l 11 'diag030_supplementary_data.pdf' -
foreach ($page in 3,4,5,6) {
    pdftoppm -f $page -l $page -r 120 -png -singlefile 'diag030_supplementary_data.pdf' (Join-Path $study "diag030-supp-p$page")
}
```

All four 120 dpi page images in `literature/work/w4_recovery_2026-12-03/diag030-supp-p{3,4,5,6}.png` were visually checked. P. 3 Table S1 confirms stock units, p. 4 Eq. 7 structural-only geometry, p. 5 Eqs. 11–16 source and sink mechanics, and p. 6 Eq. 17 the reciprocal ASR gain and the growth-respiration fraction. The [research note](../science/W4_EVIDENCE_RECOVERY.md) records related source conditions, Table S4's aggregate simulated outputs and remaining inputs. Contract `d1eb68a` already agrees with Eq. 17's division and the stock boundary. The later published respiration convention is source evidence. It leaves elemental carbon validation and absolute respiratory CO₂ unverified. No production changes were made.
