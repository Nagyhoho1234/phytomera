# Host scientific review of the controlled depth-5 campaign

**Accept the matched depth-4/5 classifications at delivery `60b4e190004ad2b61e1446b6aee6c4e9024d5d6c`.** All twelve DAT-80 attached-plus-removed fruit structural dry mass totals agree locally. **Ten of the 23 signed contrasts of that same endpoint remain resolution-sensitive.** Differencing two large stocks can expose changes large relative to the treatment effect. The largest fruit cell change is 0.416178% of the depth-5 value, in REF-D1S1 (8,336.163462 to 8,301.614002 mg/plant). This endpoint includes attached fruit plus fruit dry mass previously exported once by management, harvest or shedding. Fresh mass, marketable yield and observed yield are different quantities.

| DAT-80 comparison | Locally agrees | Resolution-sensitive | Total |
|---|---:|---:|---:|
| Cell | 561 | 3 | 564 |
| Signed contrast | 943 | 138 | 1,081 |
| Total | 1,504 | 141 | 1,645 |

All 141 sensitive quantities fail the magnitude criterion. Two also change direction class. Among the 943 agreeing contrasts, 555 have values within absolute direction resolution at both depths, including exact zeros. A local pass alone cannot assign a positive or negative effect to these quantities.

## What changed

* **LOD source effect at D1, attached-plus-removed fruit.** Switching from the Beer source to the patch response at fixed daily-increment demand under thinning gave **+89.242011, −695.753454 and −725.909670 mg/plant** at depths 1, 4 and 5, respectively. The sign reversal belongs to the descriptive 1→4 comparison. Both fine grids give a negative effect. The 4/5 difference of 30.156217 mg exceeds its 7.259097 mg tolerance. The ten sensitive fruit contrasts comprise all five within-REF factorial effects, LOD S at D0, LOD S at D1, LOD D at S1, and LOD minus REF at D1S0 and D1S1.
* **LOD D at S0, natural shedding.** The two 4/5 sign reversals are leaf and total shedding exports for the same demand effect, **−29.297363 → +2.078336 mg/plant**. Only leaf mass contributes to these exports. In LOD-D0S0, attached leaf dry mass increased from 2,604.215238 to 2,636.707402 mg/plant and cumulative shedding fell from 342.785843 to 311.410144 mg/plant. Those leaf stock, leaf export and total export rows account for all three sensitive cells.
* **Discrete histories.** Eight cases changed, all through natural leaf shedding. Ten organ dates moved and leaf 40 in LOD-D0S0 shed on DAT 80 at depth 4 but had no shedding event by DAT 80 at depth 5. Leaf 28 in that case moved from DAT 52 to 53. Comparing the complete event keys and dates leaves birth, set, ripening and intervention events identical. All four depth-5 thinning cases removed fruit 34 on DAT 28. Full changed-event identities and the largest daily discrepancies are retained in the [paired report](<E:/cropsim_wt/w4-controlled-tooling/out/w4-depth5-native-ram-20261203/refinement-report/index.html>).

## How the host checked it

The [prospective contract](../science/W4_CONTROLLED_COMPARISON_CONTRACT.md) has one file revision, `48fed7cf0f6b657cbea530a25687adedd3a1eee3`, an ancestor of the tested native revision `93eee1d7aa49cd5258d836703181a02275f51895`. The diff from the freeze to delivery is empty (Git blob `c8e718ef734b470087b7cf771f9a95236c76d496`). We applied |x₄−x₅| ≤ max(a, r|x₅|). For structural DM and substrate, absolute floors are 1 mg for cells and 2 mg for contrasts, with relative allowances 0.005 and 0.01. Beer-intercepted energy uses 0.0001/0.0002 MJ per plant and the same relative allowances. Incident PAR uses 10⁻¹⁰ MJ m⁻² absolute only. Counts and scheduled delivery require equality. Contrasts additionally need matching direction classes, negative below −a, positive above +a and within resolution otherwise.

An independent host script loaded each original depth's report after verifying its SHA-256 and manifest pin. It compared all actual endpoints with DAT-80 day rows, checked attached-plus-removed fruit against its stock/export components on all 972 daily rows per depth, rebuilt the four simple effects and interaction in each treatment plus eight between-treatment contrasts for each of 47 endpoints, and applied the frozen rule to all pairs. It compared all twelve original input pairs after replacing only the initial subdivision depth. All matched. Original scenario SHA-256 was `4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083`. This was a readback of reported states and events. Raw native equation and replay evidence comes from the separately retained delivery audits. See the [earlier host review](W4_CONTROLLED_DEPTH4_HOST_REVIEW.md) and [execution evidence](W4_CONTROLLED_DEPTH5_EXECUTION.md).

Actual commands from `E:/cropsim_wt/depth5-host-science`. The host script SHA-256 is `23acd224495c1b58925c6c186d0817ff589688b96fcb26ba32442afbb9c9192e`. Its stdout is in `out/host-review/science-check.txt`. The separate repository audit returned passed for paired report SHA-256 `7ebf1dacca8befb591144daed1fe3af772c25d7cdb9cc36af23a113eca1eea07`.

```powershell
git log --format='%h %as %s' -- docs/science/W4_CONTROLLED_COMPARISON_CONTRACT.md
git merge-base --is-ancestor 48fed7c 93eee1d
git diff --exit-code 48fed7c HEAD -- docs/science/W4_CONTROLLED_COMPARISON_CONTRACT.md
$py = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$out = 'E:/cropsim_wt/w4-controlled-tooling/out'
& $py -X utf8 out/host-review/science_check.py
& $py -X utf8 research/wave4/controlled_tests/fixtures_c/refinement_results_audit.py --report "$out/w4-depth5-native-ram-20261203/refinement-report/report.json" --evidence-parent $out --out out/host-review/rechecked-refinement.json
```

## Decision and follow-up

With the host custody check accepted, close **W4-47** for execution and reporting, **W4-51** for the frozen matched plan and **W4-52** for complete classification of every prescribed operand. The delivery records 239 successful physical receipts (235 canonical), 12 complete trajectories, 972 day rows and 2,430 depth-5 events. The paired report resolves the standalone depth-5 report's missing partners. There is no incomplete pair. Preserve the individual outcomes, including all 141 sensitivity flags. These deterministic grids establish neither whole-trajectory or continuum convergence nor empirical BIO validity. They supply no basis for cultivar calibration, default-parameter changes or release promotion. C++ retains ownership of biology and committed states, and Unity remains the replay and presentation layer.

When a decision depends on a sensitive effect, first inspect the existing daily exports and shedding events in its exact operands. For the LOD D at S0 sign flip, compare LOD-D0S0 and LOD-D1S0 around the moved shedding dates and the DAT-80 boundary, alongside opening absorbed-light and shedding diagnostics. For the LOD fruit source effect at D1, use LOD-D1S0 and LOD-D1S1 and inspect the daily selected gross, allocation, and attached/removed fruit accounting. Keep paired values and the flag attached to the claim. A need for tighter numerical evidence would justify a separately proposed test with named operands and prospective criteria. No further grid campaign is required to close this finite experiment.
