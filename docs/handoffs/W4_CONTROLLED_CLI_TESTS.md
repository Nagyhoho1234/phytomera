# W4 controlled normal CLI verification

The standard-library suite `tests/capi/w4_controlled_cli.py` exercises the production `cropsim run` entry point. It checks all 36 canonical case and depth digests at DAT 0 against the independent analytic fixture and runs all 12 cases at depth 1 through DAT 80. For each full run it checks byte-identical repeat, DAT 27 no-op and DAT 27→80 continuation, selected source routing, daily and cumulative substrate and tissue closure, and fruit set, loading and ripening. D1S1 comparisons check all shared plant-v1 records at depth 1 for every treatment and two-day prefixes at depths 4 and 5. Separate cases cover DAT 0 continuation, numeric JSON types and formatting, malformed and noncanonical inputs, replay corruption including borrowed prefixes, invalid CLI requests and output staging cleanup.

Run from the repository root with the chosen compiled CLI. The fixture file is `tests/data/single_plant/w4_controlled/analytic-expected.json` (introduced at `041fed6`).

```powershell
python tests/capi/w4_controlled_cli.py <cropsim.exe> tests/data/single_plant/w4_controlled
```

Set `CROPSIM_W4_CONTROLLED_ARTIFACTS` to an existing empty directory to retain the 12 direct depth-1 bundles under their case IDs. The test creates those files exclusively. Routine runs clean their temporary workspace. Individual unittest method names can be appended after the fixture path for focused execution.

## Initial run against source revision `9cb7428`

Seven unittest methods ran in 27.195 s against MSVC Release executable SHA-256 `c538518a16826aa7405acd083276a7d5bc5065a4865c6aff82ff53fc2f9a3bd0`. One raw-byte scenario subtest failed. Appending raw NUL followed by `junk` to valid scenario JSON was accepted at DAT 0 and overwrote the preexisting output sentinel. The test requires validation exit 2, empty stdout, a strict-JSON diagnostic and unchanged output. The failure reproduced in the focused negative suites. Full and focused logs are in `E:/cropsim_wt/sp-w4-controlled-cli-tests/out/w4-controlled-cli-v2.log` and `out/w4-controlled-cli-fast.log` in the same worktree. The source owner received the defect for correction and exact-build retest.

The full fine-depth factorial and signed refinement comparisons belong to the separate quantitative workflow. This suite provides native interface and depth-1 arithmetic regression evidence.
