# WP-05 / Spike S4: DOCX export results

Date 2026-12-02. DocumentFormat.OpenXml 3.5.1 + Framework 3.5.1 + System.IO.Packaging 8.0.1 (netstandard2.0 DLLs), Unity 6000.3.28f1, API level .NET Standard 2.1, Windows x64 players.

## Verdict

PASS on all three backends: .NET 8 console, Unity Mono player, Unity IL2CPP player. Every file has 0 `OpenXmlValidator` (Office2019) errors, opens in python-docx with 1 table (51 rows x 6 columns: header + 50 data rows) and 1 inline image (1200 x 800 PNG, valid, PIL loads it). Hungarian text `őűáéíóöüú ŐŰ` round-trips exactly (checked in body paragraph and table cell). Header row repeat (`w:tblHeader`), header, footer with PAGE/NUMPAGES fields, Heading 1/2 styles and core properties (title "CropSim DOCX spike", creator "CropSim") are present.

## Backend and stripping matrix (all runs exit 0, 0 validation errors, Unity batchmode -nographics)

| Backend | Stripping | link.xml | Build time | Player size | build / validate ms | Result |
|---|---|---|---|---|---|---|
| .NET 8 | n/a | n/a | n/a | docx 17.6 kB | 316 / 107 | pass |
| Mono | Low | yes | 22 s | 75.4 MB | 1318 / 315 | pass (docx 17065 B) |
| Mono | Medium | yes | 40 s | 75.2 MB | 1153 / 349 | pass |
| Mono | Low | no | 49 s | 72.8 MB | 2063 / 529 | pass |
| Mono | Medium | no | 24 s | 72.6 MB | 969 / 335 | pass |
| IL2CPP | Low | yes | 136 s | 971.7 MB | 174 / 119 | pass (docx 17063 B) |
| IL2CPP | Medium | yes | 124 s | 973.2 MB | 191 / 123 | pass |
| IL2CPP | Low | no | 128 s | 873.0 MB | 161 / 116 | pass |
| IL2CPP | Medium | no | 80 s | 872.0 MB | 147 / 109 | pass |

(Player folder sizes include the whole output folder; the IL2CPP folders are large, and the ~100 MB difference between with and without link.xml is the cost of preserving all of OpenXml. Mono: OpenXml.dll 7.5 MB with link.xml, 5.0 MB without. The cause of the base IL2CPP size was not investigated.) Timings are single runs; first-call JIT cost explains the Mono vs IL2CPP gap.

## Recommendation (link.xml)

The spike scenario (create document, styles, table, image, header/footer, validate) works at Medium even without link.xml. Reflection-heavy parts of OpenXml (schema/validator, part factories) can still be stripped in other code paths (templates, charts, other part types), so keep the design's link.xml (`preserve="all"` for the three assemblies) at stripping Low as the safe default; Medium also passes and can be adopted when the product's DOCX test (WP-13 player smoke) passes with it. Content of link.xml used:

```xml
<linker>
  <assembly fullname="DocumentFormat.OpenXml" preserve="all"/>
  <assembly fullname="DocumentFormat.OpenXml.Framework" preserve="all"/>
  <assembly fullname="System.IO.Packaging" preserve="all"/>
</linker>
```

`System.Memory` (dependency of System.IO.Packaging netstandard2.0) needed no extra DLL: Unity's .NET Standard 2.1 profile provides it. No other NuGet DLLs were needed.

## Culture formatting (identical on .NET 8, Mono and IL2CPP; `CurrentCulture` in players = en-US)

- `hu-HU` `1234.5.ToString("N1")` = `1 234,5` where the separator is U+00A0 (no-break space; codepoints `0031 00A0 0032 0033 0034 002C 0035`). `F2` = `1234,50`. Date `d` = `2026. 12. 02.`, `D` = `2026. december 2., szerda` (.NET 8 and IL2CPP/Mono), `g` = `2026. 12. 02. 14:05`.
- `en-GB` `N1` = `1,234.5`, `F2` = `1234.50`, `d` = `02/12/2026`, `g` = `02/12/2026 14:05`. `D`: .NET 8 `Wednesday, 2 December 2026`, Unity (Mono and IL2CPP) `02 December 2026` (Unity's own culture data has no weekday in en-GB long date). Not an error, but do not assert the long date string in cross-backend tests.
- Under IL2CPP `new CultureInfo("hu-HU")` works without extra data/link.xml entries.

## Files

- `E:\cropsim\spikes\dotnet_docx\` (`SpikeDocx.cs` master copy, `Program.cs`, csproj with PackageReference to OpenXml 3.5.1).
- `E:\cropsim\spikes\unity_docx\` `fetch_nuget.ps1`, `packages.lock.json` (SHA-512: openxml `KujkUMyS...YG9g==`, framework `E81n0A49...+A==`, packaging `VZkg6d4Z...Kg==`), `build.ps1 -Backend mono|il2cpp -Stripping Low|Medium [-NoLinkXml] [-OutDir]`, project `DocxSpike\` (`Assets\Scripts\SpikeDocx.cs` is a copy refreshed by build.ps1, `DocxRunner.cs`, `Editor\DocxBuild.cs`, `Assets\link.xml`, `Assets\Plugins\Managed\OpenXml\`).
- Outputs: `E:\cropsim\out\spikes\s4_*.docx`, logs `E:\cropsim\out\logs\s4_*.log`, players `unity_docx\out\*`.

## Issues found

- OpenXmlValidator caught two element-order mistakes during development (rPr child order); fixed. The validator itself works in the IL2CPP player.
- The player exes are GUI-subsystem: calling them directly in PowerShell returns immediately and `$LASTEXITCODE` is stale. Use `Start-Process -Wait -PassThru` and read `.ExitCode` (all exit 0).
- The package stores the image at `/media/image.png` (SDK default, outside `word/`); valid OPC, python-docx reads it.

## Manual items for the user

1. Open `s4_dotnet.docx`, `s4_mono.docx`, `s4_il2cpp.docx` (in `E:\cropsim\out\spikes\`) in Word and confirm there is no repair prompt, the table header repeats on page 2, page numbers show in the footer and Hungarian diacritics render.
