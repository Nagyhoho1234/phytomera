# W4-84 report engineering review

I reviewed generator `d0e3604a65bba85c69a9c9c54322f3d91e9fbe83` and publication `b19c4c2f9878553dd77a3b4e3fa53a2aa4663f58`. The publication uses frozen reference evidence `5f0646a` and native evidence `077ca2a`, with native source `9fb0806` and the accepted review receipts. I verified the 37 input blob hashes and their Git ancestry in the publication. [Published report](../../examples/research/derived_fruit/report/index.html) · [Input manifest](../../examples/research/derived_fruit/report/manifest.json) · [Output receipt](../../examples/research/derived_fruit/report/outputs.json)

| Published artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `index.html` | 563,686 | `6d3168678b71a449ed03b6687d7fd656762b8479a14e5208e8925e04e6fdeeba` |
| `manifest.json` | 5,917 | `ace3c2a9f344f9c2b716599d007e89b2e3c08ae96f400b4d8abc8177cfae0334` |
| `outputs.json` | 234 | `e2acceaa14201c4f7da123a1935c4cc10ccee3535e0f474fded956b5cbffa86d` |

The first publication had clipped labels on some free-water plots. The final generator widened the left margin and adjusted axis-label precision. The replacement preserves the table precision and all frozen data. I checked the final axes and the plotted stock coordinates against the evidence.

## Reproduction

Use a clean detached checkout of the exact publication and a fresh probe directory under an existing physical parent. The harness temporarily changes evidence files in that disposable checkout and restores them after each refusal test. Relative report links resolve from the canonical repository report directory. [Independent probe harness](../../research/wave4/derived_fruit/engineering_checks/probe_report.py)

```powershell
& 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe' -E -s -B -X utf8 `
  research/wave4/derived_fruit/engineering_checks/probe_report.py $fruitDisposableCheckout $fruitFreshProbeDirectory
```

The report's own suite ran on CPython 3.12.6 for Windows with `python -B -m unittest -v research.wave4.derived_fruit.report.test_report`. Sixteen tests passed. Windows denied file symlink creation (`WinError 1314`), so one test skipped. The real Windows junction and alias tests executed, including the independent publication probes.

## Independent execution and decision

The detached exact checkout passed `--check` before and after the probes. A fresh publication reproduced all 563,686 HTML bytes. Read-back checked 75 rendered evidence tables, 34 stock plots and 50 local links. The tables matched the frozen trajectories, transfers, independent mass and carbon budgets, enclosure gas balances, sampling and refinement checks, native parity and failure records. The plotted coordinates match the ordered trace rows and all vertical labels fit within the updated SVG margins under the independent width check.

The full release path rejected a held native gate, a real ancestor with the wrong native discriminator source, an escaped duplicate manifest key, and a same-size alteration of the native evidence. It rejected a corrupt output receipt, and read-only verification left deliberately corrupted canonical HTML untouched. Publication preserved an occupied path and a hardlink to the canonical HTML. A real Windows junction and an output path with parent traversal were refused without modifying the targets. Probe output and the transcript are retained under `E:/cropsim_wt/derived-fruit-engineering-review/out/report-engineering/`. The disposable checkout ended clean. The publication diff against `0ce6e16` is limited to the generator, its tests, report documentation and its three output files. Git whitespace validation passed.

**Engineering accepts the pinned W4-84 publication for bounded numerical verification.** The report states the prescribed synthetic scope and preserves the existing empirical and full-fruit holds.

## Final Unicode-console replacement

This acceptance supersedes the publication pin above. The default CP1252 console in the actual `E:/cropsim` checkout failed on U+0151 in its resolved physical path. I reproduced exit 2 with the previous HTML hash preserved. The replacement CLI escapes characters that its diagnostic stream cannot represent and preserves the report's filesystem path and payload.

**Engineering accepts generator `34b5d05b5d4ae95f14fd46085084299cfece0f97` and publication `2f4783b591de557c3e77b3ce417f1a4d6619c0b7`.** I verified all 37 historical pins and the three frozen artifacts. The HTML delta is limited to the generator revision and the two changed generator file digests. The data, tables, plots and existing evidence pins are identical to the earlier reviewed edition.

| Final artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `index.html` | 563,686 | `a11ca63de86db39389cc65fdcefec5fb0172dee222a0c20866b17b231b5bb934` |
| `manifest.json` | 5,917 | `67f1eab1691cd559c0b88850d317accdd008324b73f7391b55111f134ee9ce9a` |
| `outputs.json` | 234 | `e32c2d2e801c1f7680c799c8fd0964943e16724a5bb035401b82bb3383e11cee` |

I replayed the full independent report probe at a detached physical path containing `Paradicsom_fejlődés`. It reproduced the HTML byte for byte, rechecked 75 tables, 34 plots and 50 links, and passed the prior mutation and publication probes. With `--console-replay`, default-code-page CP1252 and strict ASCII streams both passed read-only verification and fresh publication to a Unicode filename, and each correctly refused an occupied destination. A separate project Python invocation with default console settings and no explicit UTF-8 mode flag also passed `--check`. This exact generator's suite passed 17 tests with one Windows symlink-creation privilege skip. The disposable checkout ended clean. The final probe transcript is `out/report-engineering/probe-transcript-2f4783b.txt` in the engineering worktree.
