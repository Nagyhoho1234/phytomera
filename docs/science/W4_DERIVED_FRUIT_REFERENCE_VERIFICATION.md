# W4-82 derived-fruit reference verification

This delivery evaluates `derived-fruit/1` on authored synthetic inputs. The scientific basis is the separately admitted material closure and prescribed exchange contract. The automated checks assess the declared stocks, transfers and events of that model. [Numerical verification design](W4_DERIVED_FRUIT_NUMERICAL_CONTRACT.md) · [Executable reference](W4_DERIVED_FRUIT_REFERENCE.md)

## Independent execution

The audit independently computes the sucrose solution and reflects the unbounded hexose stock at its running minimum. It evaluates water at allocation boundaries and interior stationary points and derives one-sided rates from the adjacent intervals. It uses exact binary64 request quantities and authored decimal formula masses. The exact constant-flux coincidences also have rational witnesses. Internal arithmetic is compared at 40, 80 and 120 decimal digits. The named event times are compared before output rounding, with an additional `2e-40 min` limit for these fixtures. This tighter witness limit is distinct from the user-facing event comparison tolerance.

The balance check reconstructs stock deltas from serialized constituent inventories. It independently integrates reaction, gas, unmet-demand and forcing rates over read-only accepted dense intervals, using interior 8- and 16-point Gauss–Legendre panels seeded by `k Δt ≤ 4`. Prescribed solvent and sucrose integrals are also calculated directly from the forcing durations. Each directed gas and gross boundary channel is checked separately. It checks every reporting window and the entire trajectory. Short panels use the certified semantic event ordering even when two distinct event times have the same reported minute.

The fixture catalog covers closed hydrolysis and construction, oxidation under explicit gas exchange, depletion of initially present hexose, an empty donor, feeding with signed drying, and coupled forcing and donor recovery with maintenance priority. Water cases include an initially dry fruit, first contact inside a forcing span, at a knot and at the horizon, and paired positive and negative interior minimum margins. One exact fixture terminates with coincident hexose contact, water contact and forcing knot at 62.5 min. Another produces two distinct rows at reported minute 1 with separately checked markers, exact incoming construction `2⁻⁵⁵ µmol/min`, zero outgoing construction and positive cumulative construction. [Pinned fixture catalog](../../examples/research/derived_fruit/fixtures/index.json)

The oxidation test has both a fruit boundary and an enclosing sealed boundary with finite gas stocks. The enclosure opens with 30 µmol O₂ and 3 µmol CO₂. At minute 2 it holds 6 µmol O₂ and 27 µmol CO₂. The enclosing carbon and total-mass inventory count fruit and gas throughout. The fruit module uses its prescribed available oxygen supply and vent, with no modeled gas limitation.

## Executed results

All 18 nominal requests passed. Eleven reached their horizon and seven reached an expected terminal water contact. The independent pass checked 100 rows, integrated 99 windows, and accepted 145 nominal quadrature panels. The enlarged oxidation boundary finished at `0.006439465 g` total mass and `51 µmol C`, with both closing residuals zero in the reported arithmetic. Eleven focused tests passed on CPython 3.12.6 on Windows. The checker rejected deliberate corruption of a reported cumulative oxygen channel and of a dense carbon-dioxide rate with the reported trajectory held fixed.

| Check | Selected recorded absolute error |
| --- | ---: |
| Hexose and repeat stock budgets at the exact triple contact | `2.91×10⁻¹¹ µmol` each |
| Free-water budget at the exact triple contact | `3.89×10⁻¹⁶ g` |
| Modeled dry-mass budget at the exact triple contact | `7.99×10⁻¹⁵ g` |
| Fresh-mass budget in the small-hydrolysis case | `4.44×10⁻¹⁵ g` |
| Carbon budget in the small-hydrolysis case | `1.60×10⁻¹⁰ µmol C` |
| Independent semantic event time at hydrolytic water contact | `1.46×10⁻⁴⁵ min` |

## Refinement and failure behavior

Four requests were re-queried on sparse and irregular output grids and independently executed with those grids. Shared rows, accepted intervals and event evidence matched bytewise or by exact structure where applicable. Three requests used halves and quarters of each original forcing interval with identical forcing. Their common times agreed within the frozen tolerances under increasingly fine independent quadrature. The reference advances each branch analytically. The fast hydrolysis fixture tested a 20-minute forcing interval with `k Δt=80`. Another fixture isolated hydrolysis from a nearly unchanged, initially empty fed pool. The coupled case also agreed after re-expression in hours, mmol and mg and after changing stocks, accepted fluxes and capacities by factors `2⁻¹⁰` and `2¹⁰`.

Preflight rejected 11 malformed inputs before advancement. A separate late-failure fixture passed preflight and advanced through minute 1. Its next positive water stock is one quarter of the smallest positive binary64 number and would serialize as zero. The reference rejected that advance with `accepted_state`, bracket `[1, 1.75]`, and an accepted checkpoint at minute 1 with its original nonzero water and zero cumulative transfers. CLI validation, advancement and publication failures returned codes 2, 3 and 4 respectively. The prior successful artifact survived byte for byte, and a new destination received no partial result. [Natural late-failure input](../../examples/research/derived_fruit/fixtures/late_unrepresentable_water.json)

## Exact reproduction

Run the following from the repository root with CPython 3.12.6 and Git. The evidence command takes a fresh output directory with an existing parent. Its manifest verifies the worktree bytes against the exact Git blobs before execution.

```powershell
python -m unittest -v research.wave4.derived_fruit.verification.test_oracle
python -m research.wave4.derived_fruit.verification.run `
  --contract-revision c4b62ef8949618b80c39bf1c3eea621046a860f9 `
  --reference-revision 76eed9a64df2bbfc77042f61af9f82daf1cd40e9 `
  --verification-revision 749d6fd97fabdc1a178207647d4133e1be651076 `
  --output out/derived-fruit-reference-reproduction
```

The [manifest](../../examples/research/derived_fruit/reference_evidence/manifest.json) records the runtime, exact source and fixture hashes and output payload hashes. The [trajectories](../../examples/research/derived_fruit/reference_evidence/trajectories.json) carry stocks, rate sides, cumulative transfers, event certificates and sealed reservoir stocks. The [verification results](../../examples/research/derived_fruit/reference_evidence/verification.json) record the measured errors, independent event brackets, quadrature and refinement counts, output-grid checks, invalid requests and failure receipt.

The specified tests verify conservation and numerical event behavior for the named authored inputs. The parameter values and synthetic trajectories have no empirical cultivar interpretation. The result gives no A2-012 reproduction, full tissue composition or whole-plant prediction.
