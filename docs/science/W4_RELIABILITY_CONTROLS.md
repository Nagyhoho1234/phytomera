# W4 reliability under controlled inputs

The structural model passed fresh independent equation and accounting checks across **63 native CLI executions**, including three clang cross-checks, with **19,673,605 auditor assertions**. The existing MSVC Release CTest suite also passed **168/168**. A material numerical sensitivity was found: the depth-1 shadow sampling example overestimates final standing structural mass by **5.16% relative to the tested depth-5 result**. Software verification passes; quantitative output should use a documented spatial refinement check.

This work follows the user's clarification: “we dont need real situation model, we need to test if our model is reliable”. It does not fit missing publication parameters or require a recovered original experiment. It verifies the admitted equations and stock/flux boundaries under explicit synthetic inputs. Reliability here means correct arithmetic, conserved declared materials, reproducibility, and measured numerical sensitivity. Predictive biological accuracy is a separate question.

## Complete test inputs

The [runnable control](../../examples/research/w4_reliability_v1.json) uses the complete existing `twiggy35-inventory-v1` parameter set, with depth **4** centroid shadow sampling, unit PAR absorptance, zero opening reserve and growth-rate history, 21 °C daily mean, and a 230 µmol photons m⁻² s⁻¹ upward `toward_light` beam during [0,16] h for 80 days. The source direction means downward-travelling illumination. All scenario choices are [D] verification inputs. Eighty days is an observation horizon, not a plant lifespan.

The [whole-plant contract](W4_FULL_PLANT_CONTRACT.md) supplies the fixed initial graph, clocks, potential-growth curves, tissue costs, maintenance, root coupling, SLA, leaf response and source provenance. Published quantities retain their documented [M] status; project extensions retain [D]. No coefficient was estimated, optimized or changed to pass this test. Each run bundle serializes its complete resolved parameter vector and build identity.

Depth 4 is a practical test setting, selected after measuring levels 0–5. It is not a change to the versioned profile defaults or a universal accuracy guarantee. In this experiment, depth 4 costs about 8 s of native runtime and depth 5 about 37 s; the saved full diagnostic bundles are approximately 0.4 GB and 1.6 GB. These timings are machine-specific.

## Independent checks

The [auditor](../../research/wave4/reliability_controls.py) invokes the native executable and reads only scenario inputs, exported states and diagnostics. It imports no production simulation code and uses only the Python standard library. The printed beta cumulative curve and smaller quadratic photosynthesis root are evaluated independently with 60-digit Decimal arithmetic. Fixed coefficient values come from the admitted contract, rather than from native reported answers. This verifies the adopted model, including its declared conventions; it cannot detect a biological mechanism omitted by that contract.

| Control | Independent requirement and result |
|---|---|
| Source and units | Recompute each patch's potential/adjusted CO₂ rate, seconds × area integral, mg CO₂ and mg CH₂O. Sum to plant gross. Passed. Optical exposure itself is supplied by the ray tracer; its spatial sensitivity is assessed separately below. |
| Feedback and maintenance | Reconstruct accessible opening reserve after removals, structural capacity, inhibition, five-day activity, temperature multiplier and tissue maintenance. Paid plus unpaid equals requested; maintenance is debited once. Passed. |
| Growth and competition | Check curve identity against the declared class/initial-organ vector. Recalculate potential increments, mass headroom, root request, tissue-specific formation demand and one proportional plant allocation. Removed organs receive no allocation. Passed. |
| Materials | Check each organ's stock plus exports, tissue-class daily and every-prefix structural balances, and daily/every-prefix carbohydrate balance. Check serialized daily and cumulative totals. Passed. |
| Boundaries | Check thermal increments, opening SLA area, patch area closure, zero-mass births, dense stable IDs, parent-before-child, nonnegative stocks, five-rate history and zero standing stock in tombstones. Passed. |
| Representation | Eight equal light intervals versus one; two collinear half-intensity simultaneous beams versus one; a clock shift preserving duration. Compare all biological snapshots with the declared tolerance. Passed. |
| Reproducibility | Variable-forcing exact repeat; interrupted/resumed variable and managed cases at day 37; variable geometric-to-prescribed absorbed-light replay. Snapshots/restart bundles matched exactly where required. Passed. |
| Independent compiler | MSVC and clang compare reference, variable-forcing and prune/thin trajectories, including complete snapshots. Passed within the numerical comparison tolerance. |
| Detector controls | Deliberately corrupt CO₂ conversion output, maintenance, formation gain, reserve, daily allocation ledger and cumulative gross ledger. All six corruptions are rejected by the auditor. These are output fault injections, not production edits. |

Balances and comparisons use absolute tolerance 1e-10 plus relative tolerance 1e-10 on the larger magnitude; patch-area comparisons use absolute 1e-15 m² plus that relative tolerance. Check counts include repeated organ/patch/day comparisons, not millions of distinct experiments. Failures raise exceptions and return nonzero; assertions are not disabled by Python `-O`.

The synthetic matrix uses daily temperatures 5.7/12/21/30 °C and normal beam irradiances 0/25/230/1000 µmol photons m⁻² s⁻¹. Additional controls cover reserve feedback boundaries and 1000 mg opening reserve, no illumination intervals, a declared zero-flux interval, zero/half absorptance, 4/24 h photoperiods, pruning with positive reserve, fruit thinning, ripe harvest, and deterministic variable multi-directional forcing (generator seed 20261203). Nine fixed-opening light values from 0 to 2000 check increasing, concave gross source without confounding changed architecture or reserve history.

These are verification stress inputs, not a declared physiological validity range. Temperature advances the adopted thermal calendar and affects maintenance; this version has no temperature correction to the leaf response, no water stress physiology and no starvation mortality. Dark treatments can continue issuing massless organ identities on the thermal calendar while recording unpaid maintenance. Passing their balances establishes no creation of substrate, not realistic survival under prolonged darkness. Standalone kernel rounding/overflow and malformed-state controls are also covered by the existing 168-test suite; no new native production build was needed.

## Spatial sensitivity found

Each equivalent leaf has two physical triangles and each is sampled at 4^depth centroids. More samples change estimated shadowed area. Source then changes growth, which changes subsequent geometry. Therefore the 80-day controls test the entire feedback trajectory, not just quadrature on a fixed canopy.

| Depth | Samples per leaf | Cumulative gross, mg CH₂O | Day-80 standing structure, mg | Day-80 fruit structure, mg |
|---:|---:|---:|---:|---:|
| 0 | 2 | 31318.610186 | 19121.269560 | 13985.659193 |
| 1 | 8 | 20073.391151 | 12243.137196 | 8815.089627 |
| 2 | 32 | 18953.227122 | 11556.223626 | 8228.603862 |
| 3 | 128 | 19106.117212 | 11654.502549 | 8319.892901 |
| 4 | 512 | 19158.506852 | 11684.052136 | 8336.163462 |
| 5 | 2048 | 19091.460279 | 11642.305709 | 8301.614002 |

Levels 4 and 5 differ by 0.359% in final standing mass, 0.416% in final fruit mass and approximately 0.35% in cumulative gross, taking depth 5 as the denominator. This supports local numerical stability below 0.5% for these three integrated metrics in this specific test. The threshold is a descriptive comparison, not a prespecified validation acceptance criterion or an error bound against an exact solution. Centroid shadow integration is not monotone in depth, and another scene/treatment may require finer sampling.

On the identical day-1 opening geometry, gross at depths 4 and 5 is 24.655892 and 24.661131 mg CH₂O (about 0.021% apart). A single opening result would consequently understate the sensitivity of the coupled 80-day run. All full refinement runs still issued 121 organ identities and had 17 attached ripe fruits; topology timing agreement alone cannot verify mass accuracy.

The accepted depth-1 example remains a deterministic software reference, but it should not be used as evidence of spatially converged mass prediction. For comparisons, hold resolution fixed across treatments and check that treatment contrasts as well as absolute results are stable under refinement. Do not fit biological parameters to compensate for quadrature error.

## Reproduce and inspect

Use the existing independently tested native executable whose production source matches main `114c7e0`. The [evidence summary](../../research/wave4/reliability_evidence.json) records binary hashes, counts, metrics and artifact paths. The executable's build revision is `503500591124`; documentation/test integrations explain why that differs from main. A Git diff of `core`, `capi`, `cli`, `data` and `CMakeLists.txt` against that tested revision was empty.

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
$exe = 'E:/cropsim_wt/sp-w4-plant-tests/out/install/msvc/Release/bin/cropsim.exe'
$clang = 'E:/cropsim_wt/sp-w4-plant-tests/out/build/clang/bin/Release/cropsim.exe'
& $python research/wave4/reliability_controls.py --exe $exe --cross-exe $clang --out out/reliability/new-run
& $python research/wave4/reliability_controls.py --exe $exe --out out/reliability/new-fine --refinement-depths 4 5
& $exe run examples/research/w4_reliability_v1.json --days 80 --hash-every-day --out out/reliability/control.csrun
```

Choose fresh output directory names. The harness preserves generated inputs, complete bundles, stdout, stderr, per-command exit codes/timings and a final report. `--audit-bundles` independently rechecks existing bundles without rerunning the native model; the final auditor was applied to both finer outputs. Paths and commands in [the handoff](../handoffs/W4_RELIABILITY_CONTROLS.md) identify the actual artifacts.

The result supports continuing controlled structural-model experiments without original-run recovery. W4-29 exact publication reproduction and independent biological validation retain their separate meanings. No roadmap gate, production default, model coefficient or Unity installation was changed by this work.
