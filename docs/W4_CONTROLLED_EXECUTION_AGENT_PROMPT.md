# W4 controlled experiment: execute the bounded depth-1 delivery

The host has accepted the native runtime. Continue from your tooling delivery `d9a3142b250db2ccd6355afdd2c37d1d1d5158ec` in `E:/cropsim_wt/w4-controlled-tooling`. This assignment authorizes actual depth-1 native execution in that isolated workflow; it does not mark your tooling or experiment results as host-accepted yet.

Read `E:/cropsim/docs/handoffs/W4_CONTROLLED_VERIFIED_RUNTIME.md` first. Use its exact executable paths, SHA-256 values, compiler strings and tested build revision. Both executable receipts must use `93eee1d7aa49cd5258d836703181a02275f51895` as their full build revision, rather than the later main merge or the production-only commit. Verify the executable hashes before running. The host releases one serial native execution slot to this assignment; do not rebuild or replace either binary.

## Execute now

1. Inspect your clean branch and existing evidence. Use fresh output roots. Rerun the relevant tooling checks if your code changes after d9a3142. Preserve all prior evidence and worktrees.
2. Generate or verify the twelve canonical depth-1 cases. Keep plant density, initialization, operators, coefficients, forcing, intervention and prospective tolerances unchanged. Depth 1 is reduced optical sampling, not reduced plant density.
3. Produce a dry-run plan with `--depths 1 --max-disk-gb 10`, including the pinned cross-compiler executable if its planned footprint fits. Use lossless compression and deduplication. The approximately 0.3 GiB footprint is a provisional estimate; measure actual retained and peak scratch usage. The 10 GiB limit is monitored, not an operating-system quota; retain monitoring headroom and report any overshoot or resource stop honestly.
4. First execute a complete REF-D1S1 depth-1 pilot recipe. Confirm native schema/digest compatibility, actual 80-day completion, retained archive hashes, lossless restore, repeat/restart, accounting and report extraction. Do not equate exit zero with valid science. If a tooling compatibility issue appears, fix only your owned tooling files, add a focused regression and retain the failed receipt. Escalate a suspected native defect with a minimal reproducer; do not edit native source or coefficients.
5. Once that pilot passes and the measured footprint fits the budget, complete all twelve depth-1 cases using the runner's required REF/LOD preflights, exactly-once removal, repeats, restarts and plant-v1 comparisons. Validate reuse of the pilot through manifests and hashes; avoid rerunning it needlessly. Execute only one native process at a time. Include the cross-compiler recipe within the same budget, or explicitly mark missing cross-compiler receipt coverage; do not silently substitute historical test artifacts for planned receipts.
6. Produce the actual HTML, CSV and JSON results: all twelve endpoints, daily accounting, all 23 signed contrasts per estimand at depth 1, intervention eligibility, event histories, receipt coverage and validation outcomes. All absent depth-4/5 operands and their refinement decisions remain inconclusive. Describe the depth-1 outputs as coarse exploration/regression; no numerical-resolution, empirical-validation or published-run reproduction claim follows.
7. Delegate independent result/evidence auditing and report checking to separate workers where useful. Keep file ownership distinct, start at medium reasoning, and use high review for a numerical/scientific disagreement or a substantive source finding. Read-only auditing can run alongside orchestration; it must not launch competing native jobs.

## Deliver back to the host

Commit tooling fixes and the final handoff; leave large artifacts outside Git in their retained evidence directories. Report:

- Exact tooling commit and native executable identities.
- Cases and receipts actually completed, failed or resource-limited.
- HTML/CSV/JSON report and execution manifest paths.
- Measured retained bytes, peak scratch/total bytes and elapsed time, distinguishing measurement from the earlier estimate.
- Independent accounting, replay, preflight and cross-compiler verdicts.
- Any unsupported or unresolved interpretation, including all missing fine-depth checks.
- A proposed small, matched depth-4/5 validation batch with its measured-storage basis and the complete operands required for each proposed contrast. Do not launch an all-depth matrix or silently increase the budget.

Do not merge main, edit the shared roadmap, change the accepted native installs, execute Unity/GPU work, or fit model parameters. The host owns integration and W4-47 acceptance. Continue through the actual depth-1 execution and report; do not stop after another plan or synthetic test summary.
