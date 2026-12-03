# Reproduce the W4-77–80 fruit evidence report

The [offline report](../../research/wave4/a2_012_full_fruit/report/index.html) links to the [machine-readable evidence](../../research/wave4/a2_012_full_fruit/report/evidence.json) and [SHA-256 manifest](../../research/wave4/a2_012_full_fruit/report/manifest.json). It records a bounded partial W4-77 material contract and a bounded W4-80 eligibility audit. The executable reference and native implementation remain held at W4-78 and W4-79. The execution record has empty state, flux and budget result arrays with the reason. The arithmetic check recomputes carbon-weighted stoichiometric column sums for the specified bookkeeping fixture. [Material basis and holds](W4_FULL_FRUIT_MATERIAL_CONTRACT.md) · [Reference design](W4_FULL_FRUIT_REFERENCE_DESIGN.md)

## Inputs

Use Python 3.12 and Git. The generator uses the Python standard library. Run from a checkout containing the generator and frozen documentary contract commit `f4340fa40c25f95612d2b60e77a3c8e69607b4f5`. Git provides the exact source, material and forcing JSON, their accompanying Markdown and the solver design. The frozen input commit is fixed in the CLI for this edition. A new contract requires a new reviewed report edition.

Supply the original workspace root, or a relocated copy with the same relative source paths. The report checks verified PDF digests and sizes against the pinned recovery manifest. It also checks the retained layout extracts. The user-supplied Chen PDF resides at the workspace root as listed by that manifest. Filenames, extraction bytes and source locator numbering are part of provenance. Physical page counts are from the verified recovery record. [Source and recovery paths](W4_PUBLICATION_INPUTS_RECOVERY.md) · [Independent source review](../handoffs/W4_PUBLICATION_INPUTS_REVIEW.md)

## Verify and reproduce

From the repository root in PowerShell, choose a new output directory. Set the retained source root to the location that contains `literature/` and the user-supplied Chen PDF.

```powershell
$fruitLane = 'research/wave4/a2_012_full_fruit'
$fruitRev = 'f4340fa40c25f95612d2b60e77a3c8e69607b4f5'
$fruitSourceRoot = 'E:/Paradicsom_fejlődés'
$fruitOutput = Join-Path ([System.IO.Path]::GetTempPath()) ('cropsim-fruit-evidence-' + [guid]::NewGuid())

$env:CROPSIM_FULL_FRUIT_SOURCE_ROOT = $fruitSourceRoot
python -E -s -B -m unittest discover -s "$fruitLane/tests" -p test_evidence_report.py -v
if ($LASTEXITCODE -ne 0) { throw 'Evidence checks failed' }

python -E -s -B "$fruitLane/evidence_report.py" --input-revision $fruitRev --source-root $fruitSourceRoot --output-dir $fruitOutput
if ($LASTEXITCODE -ne 0) { throw 'Evidence generation failed' }

python -E -s -B -c "import pathlib, subprocess, sys; out = pathlib.Path(sys.argv[1]); lane = sys.argv[2]; names = ('evidence.json', 'index.html', 'manifest.json'); bad = [name for name in names if (out / name).read_bytes() != subprocess.check_output(['git', 'cat-file', 'blob', 'HEAD:' + lane + '/report/' + name])]; sys.exit('Report bytes differ: ' + ', '.join(bad) if bad else 0)" $fruitOutput $fruitLane
if ($LASTEXITCODE -ne 0) { throw 'The rebuilt report differs from the checked-in report' }
Write-Output $fruitOutput
```

All 19 checks run when the retained workspace is supplied. Without the environment variable, the eight frozen-evidence checks are skipped. Use `--repo-root` on the CLI and set `CROPSIM_FULL_FRUIT_INPUT_REPO` for the tests if the frozen object is held in another local clone. All report rendering takes place offline. The three output blobs are UTF-8 with LF newlines. The byte comparison reads the committed blobs directly to avoid working-copy line ending conversion. The manifest hashes the two report payloads, names input objects and the canonical LF generator digest, and excludes its own bytes. It records no output directory, wall time or absolute source root.

An invalid input exits 2. A filesystem or publication failure exits 3. The generator publishes a complete new output directory only after custody, scope and payload checks pass. An existing output directory is preserved. After a successful run, open `index.html` from the generated directory.
