# Wave 4 leaf source reproduction

The published Twiggy Red leaf response and carbohydrate conversion are ready for independent review as a bounded C++ gross-source primitive. The review inputs are the [native contract candidate](../science/W4_LEAF_SOURCE_CONTRACT.md) and [43-significant-digit numeric fixture](../../research/wave4/leaf_source_reference.json). The fixture uses published response and conversion coefficients with prescribed absorbed PAR, active area, light duration and remaining photosynthesis fraction.

## What the sources establish

- The original article and its parameter supplement agree on `alpha=0.06`, `theta=0.7` and `P_sat=27 µmol CO₂ m⁻² s⁻¹`. The follow-up prints the same hyperbola, explicitly gives a leaf factor of 1, and specifies absorbed PAR. Use the smaller root and avoid subtraction in the native calculation. [A2-008](https://doi.org/10.1093/insilicoplants/diaf024) · [Follow-up model](https://doi.org/10.1093/insilicoplants/diag030)
- The original supplement gives 44,010 mg CO₂ mol⁻¹ and 0.682 mg CH₂O per mg CO₂. The follow-up supplement clarifies the elapsed-light-hours and µmol conversion. With prescribed absorbed PAR 200, active area 0.01 m², 16 h and remaining fraction 1, the potential and adjusted rates are 10.160723295374933 µmol CO₂ m⁻² s⁻¹, and the interval amounts are 5852.576618135961 µmol CO₂, 257.571896964164 mg CO₂ and 175.664033729560 mg CH₂O. These are comparison targets for arithmetic with declared forcing. [Source and dimensional contract](../science/W4_LEAF_SOURCE_CONTRACT.md)
- Riyanto reports chamber measurements over incident light, fits an explicit respiration term and reports different fitted parameters. The original paper describes a separate rank-3 fit spanning higher light. Use the published A2-008 coefficient set for the reference case. The thesis provides comparison context subject to its own light, respiration and area basis. The follow-up's 230 µmol photons m⁻² s⁻¹ at cube height and cumulative Table S4 output constrain scene forcing and aggregate behavior. Matching time-resolved absorbed PAR, active areas and whole-plant stock/flux observations remain pending. [Riyanto report](https://edepot.wur.nl/683247) · [Follow-up article and supplement](https://doi.org/10.1093/insilicoplants/diag030)
- Keep the reserve and maintenance owners explicit. For a future bounded adapter, compute remaining photosynthesis from opening reserve and a positive reference capacity once. Sum gross CH₂O across represented surfaces and apply the requested maintenance floor once at plant scope. Give the internode experiment the resulting `N` and the distinct opening reserve `B0`. Reserve-funded growth under the floor on a dark day is distinct from paying any maintenance shortfall. Matching the original whole-plant run additionally needs model revision, initialization, optical forcing and daily ledger evidence. [Internode contract](../science/W4_RESOLVED_CONTRACT.md)

## Local sources and PDF verification

All digests are SHA-256 from PowerShell `Get-FileHash -Algorithm SHA256`. All page numbers below are one-based physical pages. Sources were already present. The poppler renders and per-page text stayed under `$env:TEMP/cropsim-w4-leaf-source`.

| File relative to `E:/Paradicsom_fejlődés` | SHA-256 | Rendered and inspected pages |
|---|---|---|
| `literature/addendum-2/accepted/A2-008.pdf` | `399addf05fd1d4e397ef2dae79ee855d8036af880df0250a5afa0a7f34cb4656` | 5–7, 10 |
| `diaf024_supplementary_data.pdf` | `e8d4132ba7724d4749cd3117f6d224f6eb32c3b0b78591c3281ed56f53e88d44` | 7–8 |
| `diag030.pdf` | `311df5dee2beb119ff8fb1de9b14c06c5a4cee1efce41a0fdd38937087d6a01a` | 4–5 |
| `diag030_supplementary_data.pdf` | `a1eef2ddb43edb19fd26b13bf328fb580f87211b22befba9711428e2b6b1ccbd` | 3–5, 11 |
| Riyanto PDF in `literature/work/w4_recovery_2026-12-03` (basename starts `c3cf07a2bca7`) | `a2b908bbeedcfce2caac547c4e20d94b2680554ac9b27b110aabab1335202b82` | 7–8, 15–17 |

Commands used for each source and cited page range, with `$pdf`, `$out`, `$first` and `$last` set to the matching file, scratch prefix and page boundaries:

```powershell
Get-FileHash -Algorithm SHA256 $pdf
pdftotext -layout -enc UTF-8 $pdf "$out.txt"
pdftoppm -f $first -l $last -r 105 -png $pdf $out
```

Poppler emitted display-font messages for Symbol and ArialUnicode during the render batch. The visual review confirmed the relevant original and follow-up formulas, table values and narrative. The supplied diaf024 supplement's extracted math glyphs were garbled, so its values and symbols were transcribed from the rendered pages.

## Reproduction results

```powershell
python -B research/wave4/leaf_source_reproduction.py --write
python -B research/wave4/leaf_source_reproduction.py
git diff --cached --check
```

Each Python invocation regenerated the independent 420-digit subtraction-root calculation in memory. The five output fields matched for 19 leaf cases. The scaled float evaluator passed 2001 monotonic grid checks, area and time proportionality, patch addition and nonlinear averaging, unit closure, a subnormal-rate control, five plant-floor controls, 34 invalid inputs and four range failures. `--write` also rewrites the committed JSON deterministically, with SHA-256 `559e303f5b108d04b78b2ce3b9f424cf05a76e660df0b4700fdbb90a9cc34918`. The script uses the Python standard library. The candidate contains a Python oracle, fixture and documentation. Native implementation and review remain separate work.
