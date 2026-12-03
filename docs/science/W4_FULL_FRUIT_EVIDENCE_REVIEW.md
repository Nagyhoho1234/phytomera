# Independent engineering review of the W4-77–80 evidence report

**Accept the documentary report at `009861535b6bdf3a72d67ca57d20f115eb9a7537`.** The report pins the contract inputs at `f4340fa40c25f95612d2b60e77a3c8e69607b4f5`. It presents the bounded W4-77 contract and W4-80 eligibility audit. The executable reference and native implementation remain held at W4-78 and W4-79. This review covers report engineering and reproduction. The forcing and other scientific contracts have separate independent reviews. [Report](../../research/wave4/a2_012_full_fruit/report/index.html) · [Usage](W4_FULL_FRUIT_EVIDENCE_USAGE.md) · [Scientific contract review](W4_FULL_FRUIT_CONTRACT_REVIEW.md)

## Reproduction and custody

I ran the checked-in suite from the exact candidate on Windows with CPython 3.12.6 x64 (MSC v.1940). All 19 tests passed without skips in 0.764 seconds. I ran the generator twice into distinct fresh temporary directories using the retained workspace, then a third time against a relocated copy of all eight retained inputs. All three builds returned 0 and matched the exact candidate's Git blobs byte for byte.

| Output | Bytes | SHA-256 |
|---|---:|---|
| `evidence.json` | 61,818 | `7e82d48982b6683085793a43d12e8c5b24fd85b11f89cd1b1cb524e2567889a8` |
| `index.html` | 30,104 | `62adda877c14bb08f6efcae98fe2e6fdb21edc414ba6d3daa8d3c9b5421c27a5` |
| `manifest.json` | 4,561 | `48d82eb0de5990d252c66c4486ef811fca70fcc2580ae28bc49d4d70cf7e8bed` |

I recomputed all eight retained input fingerprints from filesystem bytes and all eight documentary input fingerprints from the frozen Git blobs. They matched the manifest and evidence payload. I recomputed the two output hashes and the generator hash directly from the candidate blobs. Poppler 24.08.0 `pdfinfo` read physical page counts of 16 for A2-012 main, 39 for its supplement, 14 for Chen and 13 for A2-014. `pdfdetach -list` reported zero embedded files in each. The report's provenance includes the checked extraction bytes and pinned recovery manifest.

## Failure and scope checks

- The CLI rejected the candidate commit itself when passed as the documentary input revision, exiting 2 without a new bundle. I flipped one byte while preserving file length in each of seven separate tests on the relocated copies of the supplement, supplement extract, main paper, Chen paper, A2-014 paper, Chen extract and recovery manifest. Each returned 2 with a hash/byte-count diagnostic and published no output.
- Independent in-memory probes removed one printed slot, replaced a flux key with V29, and used a source locator at line zero. Each was rejected. The supplied tests additionally exercise duplicate coverage, malformed or nonfinite JSON, cross-contract provenance, material coefficient inconsistency and a fabricated V27 destination.
- A second request to an existing successful output returned 3 and preserved every file byte. A fault injected at the staged HTML write after the staged JSON write left no published destination or staging directory. In production the generator finishes payload construction first, stages files beside the target and publishes via a same-volume directory rename. The test exercised Windows and the documented new-destination workflow.
- Independent HTML parsing resolved five internal section links and the two local JSON links. It found no scripts, embedded resources, external asset links or event handlers. A claim string containing scripted and image markup rendered as escaped text. CSS is inline.
- The evidence records 25 printed slots, 28 flux labels including V0 and V27, 30 extent descriptors and 18 documentary carbon-zero columns. V27 has no assigned rate or destination. The execution status is `not_executed`, state/flux trace and budget result arrays are empty, and three whole-fruit budget definitions are held. One bookkeeping definition describes the arithmetic check.
- The four Cappricia series report 22 eligible within-fit endpoint/age pairs. Heated day-50 hexose is excluded and the main table's undated heated value stays separate. Moneyberg low-load FW is marked calibration-exposed. Moneymaker shade is a reported contrast with estimated Cp, and independent dynamic prediction has no admission. The exact author-run and A2-014 holds remain visible.

## Commands

From the exact candidate checkout with the retained workspace supplied:

```powershell
$lane = 'research/wave4/a2_012_full_fruit'
$inputRev = 'f4340fa40c25f95612d2b60e77a3c8e69607b4f5'
$candidate = '009861535b6bdf3a72d67ca57d20f115eb9a7537'
$sourceRoot = 'E:/Paradicsom_fejlődés'
$first = Join-Path ([System.IO.Path]::GetTempPath()) ('fruit-review-' + [guid]::NewGuid())
$second = Join-Path ([System.IO.Path]::GetTempPath()) ('fruit-review-' + [guid]::NewGuid())
$env:CROPSIM_FULL_FRUIT_SOURCE_ROOT = $sourceRoot

python -VV
python -E -s -B -m unittest discover -s "$lane/tests" -p test_evidence_report.py -v
if ($LASTEXITCODE -ne 0) { throw 'Evidence checks failed' }

foreach ($destination in $first, $second) {
    python -E -s -B "$lane/evidence_report.py" --input-revision $inputRev --source-root $sourceRoot --output-dir $destination
    if ($LASTEXITCODE -ne 0) { throw 'Evidence generation failed' }
}

python -E -s -B -c "from pathlib import Path; import subprocess, sys; a,b,lane,rev=sys.argv[1:]; names=('evidence.json','index.html','manifest.json'); assert all((Path(a)/n).read_bytes() == (Path(b)/n).read_bytes() == subprocess.check_output(['git','cat-file','blob',f'{rev}:{lane}/report/{n}']) for n in names)" $first $second $lane $candidate
if ($LASTEXITCODE -ne 0) { throw 'Report bytes differ' }
```

The independent inline probes used `hashlib`, `HTMLParser`, `TemporaryDirectory` and `unittest.mock.patch` from the standard library. The reproduction verdict applies to the bounded evidence bundle and the exact revision above.
