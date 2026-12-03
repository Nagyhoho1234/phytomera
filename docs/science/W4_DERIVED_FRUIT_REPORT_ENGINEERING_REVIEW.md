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
