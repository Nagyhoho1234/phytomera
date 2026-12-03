# W4 Research viewer usability

The packaged Windows player opens Research and loads the included tomato example on a normal interactive launch. A plant viewport fills the workspace beside a scrollable sidebar. The sidebar retains the selected run and DAT while keeping the metrics, inventory, exports and import provenance within reach. The shared runtime theme pairs readable foreground and background colors for buttons, input fields and dropdowns, with separate hover, active, focus and disabled treatments. Explicit command-line workflows keep their selected mode.

## Bundled example

The [DAT 0–80 fixture](../../tests/data/single_plant/research/ctrlplant-ref-d1s1-dat80-depth1.csrun.gz) is a byte-for-byte copy of the completed direct depth-1 `CTRLPLANT-REF-D1S1` archive. The viewer opens it at DAT 80 and allows playback through all 81 committed snapshots. The file remains a controlled research run with its recorded forcing, parameters, hashes and native diagnostics.

| Source or identity | Value |
|---|---|
| Experiment | `E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203/experiment` |
| Receipt within experiment | `runs/CTRLPLANT-REF-D1S1-depth-1--direct/attempt-e6bd3a2028a943bd8be6835dcd15fc4b/receipt.json` |
| Archive within experiment | `archives/b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8.csrun.gz` |
| Stored SHA-256, 923,470 bytes | `c5d75d24ae15394bf9718b0a2fa11c3193ed8801d20fa63ae0a06290c5fc5c91` |
| Decoded SHA-256, 12,447,780 bytes | `b9d580b2090560f6e1e8fe0a226deb00fe45f3c3dedf9adeaf2f67c4105c19e8` |
| Declared case SHA-256 | `27621a7982ab6d7dd06961d78dca055cec12864bc669a2827c3a09059c6c84db` |
| Native source revision | `93eee1d7aa49cd5258d836703181a02275f51895` |

The receipt recorded a completed, nonsynthetic run, committed DAT 80 and valid runner checks. The copy was verified against both receipt sizes and SHA-256 digests, and the decoded bundle contained 81 snapshots and 81 daily hashes. The player resolves the example from `examples/research/` beside its data directory and executable. In the Unity Editor the button opens the repository fixture. Local import stays available if the example file is absent. The separate two-snapshot fixture still serves the focused playback and export tests.
