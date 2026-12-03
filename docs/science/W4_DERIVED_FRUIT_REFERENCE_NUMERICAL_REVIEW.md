# W4-82 · Independent numerical review of the derived fruit reference

## Executed scope and source custody

The review covers the authored four-stock `derived-fruit/1` model for a single fruit under prescribed exchange. The admitted contracts are at `c4b62ef8949618b80c39bf1c3eea621046a860f9`. The 18 successful request inputs were first frozen at `cfa70de9be3724565b18578dfc87c70f34e45f7b`. [W4-81 scientific admission](W4_DERIVED_FRUIT_CONTRACT_SCIENCE_REVIEW.md) · [W4-81 engineering admission](W4_DERIVED_FRUIT_CONTRACT_ENGINEERING_REVIEW.md) · [Numerical contract](W4_DERIVED_FRUIT_NUMERICAL_CONTRACT.md)

| Executed input | Exact Git revision or hash |
| --- | --- |
| Reference source | `76eed9a64df2bbfc77042f61af9f82daf1cd40e9` |
| Reflected oracle, comparison rules and all fixtures | `749d6fd97fabdc1a178207647d4133e1be651076` |
| Oracle evidence | `5f0646a15581b8eef928852712d9427682b85fd4` |
| Reviewer-side audit source | `6a874590c36b84e5efa9024caf4e31fc40c842dc` |
| Reviewer-side audit output SHA-256 | `5cadd0a817e67f5e856fce7c8e12c9e4a234a131e2af6c27a4b5af77bdb19163` |

The reviewer extracted the pinned Git blobs into an isolated scratch directory and ran both the reference executable and the independent oracle there. The reference and primary oracle use the Python standard library. The second audit uses NumPy 2.5.5 for the Gauss–Legendre nodes and SciPy 1.18.1 for independent scalar root and stiff ODE computations. Both used 64-bit CPython 3.12.6 on Windows 11 `10.0.26300`. The exact reference uses rational arithmetic on rational branches and 160 significant decimal digits with directed enclosures on nonrational branches. A varying decreasing stock contact uses a strict sign bracket, at most 192 bisections and an absolute width of at most 10⁻⁴⁴ min.

## Material and trajectory findings

The audit derived six formula masses from the C/H/O atom counts and the admitted atomic weights. The endpoint dry and fresh masses were recomputed from serialized S, H, R and W. Retained carbon was recomputed as 12S + 6H + 6R in µmol C. Reference cumulative channels and printed rates were checked separately from the stock sums. The audit independently integrated each gross forcing channel from the authoritative binary64 inputs and accepted elapsed time. Interior Gauss–Legendre orders 8 and 16 reintegrated dense realized reaction, gas and shortfall rates, splitting at every accepted interval boundary and before any panel could exceed `k Δt = 4`. Using the exact ordered dense intervals retained the short interval between the two distinct times reported as minute 1. These measurements exercise the specified physical scale floors, transaction-based budget bounds and separate event and sign rules. [Reviewer audit](../../research/wave4/derived_fruit/review_checks/audit.py)

All 18 trajectories passed endpoint material identity, projection, rate and cumulative checks. The independent re-integration used 43 panels in aggregate, including 20 for the rapid hydrolysis transient. The largest panel-order disagreement divided by `1 µmol + |extent|` was 3.65 × 10⁻¹⁴. The largest whole-fixture budget residual used 5.05 × 10⁻⁷ of its allowed bound. In the enclosing sealed oxidation check, the independently integrated oxygen and carbon-dioxide stocks progressed from 30 and 3 µmol to 6 and 27 µmol. Fruit mass plus both gas masses stayed constant to 8.68 × 10⁻¹⁹ g and retained carbon plus carbon dioxide carbon stayed constant. The bare fruit in that same run had an open gas boundary.

The exact triple tie joined water depletion, hexose contact and the forcing knot at 62.5 min. The terminal row contained H=W=0, R=390625 µmol, incoming construction 6250 µmol/min and a null right rate. The distinct-time fixture emitted the contact and the forcing knot in that order, both reporting 1 min. The rational separation is `1/36028797018963969` min. The contact kept incoming construction at exactly 2⁻⁵⁵ µmol/min, outgoing construction at zero and a positive cumulative construction extent. Only the later knot shared the requested minute-1 sample and took the new solvent driver.

The positive and negative interior-water-minimum cases have nominally wet trial horizons at approximately 5.030 × 10⁻⁶ and 5.010 × 10⁻⁶ g. An independent 150-digit evaluation from the exact binary64 inputs located the minimum of each continuous trial trajectory close to minute 1 and gave water of approximately +1.000 × 10⁻⁸ and −1.000 × 10⁻⁸ g there. The positive case completed. The negative case ended at 0.9601634368934675 min, on the decreasing side of the minimum. Its reported contact bracket independently enclosed a strict positive-to-negative sign change. The primary oracle additionally checked continuous wet extrema and donor states over the accepted branches.

The reviewer manufactured an independently solved decreasing-supply case. Supply fell through full demand while hexose remained positive, hexose exhausted at 0.605859977919 min, and construction then used only the hydrolysis supply remaining after maintenance. At 2.079441541680 min supply fell below maintenance and further construction ceased. Independent integrated stocks agreed within 1.94 × 10⁻⁷ of the allowed numeric comparison bounds. A separate exact equilibrium kept H=0 for one minute while funding both demands. The reference marked release at the knot, where the right derivative of stock H was zero and positive H followed immediately. A smooth case at 17.25 °C exercised a nonintegral Q10 exponent under concurrent feed, oxidation, construction and signed solvent exchange. A subnormal base hydrolysis coefficient at 0 °C gave an exact effective coefficient of 2⁻¹⁰⁷⁶ min⁻¹. Its reaction rate and extent remained representable. It terminated at its independently derived first water contact, 6.776037330002776 min.

## Independent refinement and sampling

The reflected-stock oracle uses a running minimum for H independently of the reference mode replay. It checked 100 rows and 99 stock-change windows using 145 Gauss panels across the 18 nominal requests. The largest state or projection error used 1.03 × 10⁻⁷ of its allowed bound. The largest budget error used 3.55 × 10⁻⁶ of its bound. The largest unrounded event discrepancy was 1.461 × 10⁻⁴⁵ min, within its separate 2 × 10⁻⁴⁰ min comparison bound. The oracle also reran at 40, 80 and 120 digits.

The replay verified eight grid variants with identical accepted intervals, event evidence and shared rows. Six half- and quarter-span splits of identical forcing independently refined the analytic advancement in the coupled, fast and small hydrolysis cases. They preserved shared states, cumulative transfers and sided rates within the declared bounds across 65 check windows with separately refined quadrature. The coupled case agreed when evaluated in hours, mmol and mg and converted back to canonical units. After reversing the 2⁻¹⁰ and 2¹⁰ scalings of amounts, capacities and fluxes, the largest public-row discrepancy was 5 × 10⁻¹⁶⁴ g of cumulative xylem solvent.

The reviewer queried each accepted trace using two off-grid checkpoints plus the physical events, and again using an irregular grid sharing those checkpoints. Event streams, common states, all shared rate sides and cumulative channels agreed exactly on the same runtime. Every successful fixture also reproduced byte-identically on two invocations of the independent CLI executable at fresh paths.

The rapid hydrolysis witness has `k Δt = 80` over a 20-min forcing interval. The reviewer integrated its independently transcribed three-stock ODE using SciPy Radau and BDF, sampled at the original fixture times. The three refinement settings use relative tolerance 10⁻⁶, 10⁻⁸ and 10⁻¹⁰ and maximum steps 1, 0.5 and 0.25 min. The table gives maximum absolute error from a separate exponential solution divided by the unit floor plus absolute expected stock.

| Method | First | Second | Third |
| --- | ---: | ---: | ---: |
| Radau | 7.0081 × 10⁻⁸ | 6.7446 × 10⁻¹⁰ | 4.0893 × 10⁻¹² |
| BDF | 2.5066 × 10⁻⁶ | 6.1643 × 10⁻⁸ | 1.4037 × 10⁻⁹ |

The analytic reference's maximum error on that scale was 1.218 × 10⁻¹⁶.

## Deliberate failure and replay

The reviewer supplied a nonfinite future forcing value, a fully valid request with positive terminal W too small to represent, and a valid request with a pre-existing output file. The CLI returned 2, 3 and 4 respectively, using only diagnostics. The late failure identified `accepted_state`, bracket [1, 1.75] min, and the unchanged minute-1 checkpoint with the initial minimum-positive binary64 water amount and zero cumulative xylem. Each failure preserved the prior successful open-oxidation artifact byte for byte and left no staged output. The primary evidence exercised 11 invalid requests and the 11 focused tests passed, including mutations of reported extents and dense fluxes.

The certified arithmetic can diagnose inputs whose signs or event chronology cannot be resolved within its precision and bisection limits, or whose certified nonzero public quantity would underflow on serialization. A successful water-depleted result records the first physical contact. The late underflow witness exercises a failure with still-positive exact water, distinct from water depletion. The verification applies to this declared material basis, effective-hexose assumption and numerically certified trajectories. Empirical validation, native conformance, cultivar prediction, endogenous hydraulics and reconstruction of A2-012 have separate gates.

## Reproduction

The primary oracle runner expects a checkout or scratch materialization containing the exact source, fixtures and contract blobs, with access to the repository's Git objects. The reviewer audit accepts separate extracted trees.

```powershell
python -B -m research.wave4.derived_fruit.verification.run --contract-revision c4b62ef8949618b80c39bf1c3eea621046a860f9 --reference-revision 76eed9a64df2bbfc77042f61af9f82daf1cd40e9 --verification-revision 749d6fd97fabdc1a178207647d4133e1be651076 --output $oracleOutput
python -B -m unittest -v research.wave4.derived_fruit.verification.test_oracle
python -B research/wave4/derived_fruit/review_checks/audit.py --source-root $referenceTree --fixtures-root $fixtureTree --output $reviewerOutput
```

The independent replay byte-matched all three committed evidence artifacts and verified the SHA-256 values of all 34 Git input blobs in the manifest. The reviewer output also records a separate raw CLI trace SHA-256 for each successful fixture, including `d6f0b491060ebd0d4ec70889bd87219390a33b2c0c718c36a38075f1eb78fa78` for coupled refill.

| Artifact | Independently reproduced SHA-256 |
| --- | --- |
| [Manifest](../../examples/research/derived_fruit/reference_evidence/manifest.json) | `694c4b97fa49ea39aa6e37d5f9aa94712f8bd473a87517cffcf1b21149ff74bc` |
| [Trajectories](../../examples/research/derived_fruit/reference_evidence/trajectories.json) | `3e652328567a083b1908afd8f0f3e6ce83e60a2eefaab1dc6ece63ff31dffd9d` |
| [Verification](../../examples/research/derived_fruit/reference_evidence/verification.json) | `9d546934bd13fe22f5cbff506814adb279b14da86df2445c46f882f7fd797702` |

## Independent decision

**Accept W4-82 for bounded numerical verification of `derived-fruit/1` at the pinned reference, oracle and evidence revisions.** The executed cases establish material closure, donor feasibility and the defined forcing and depletion event semantics within the tested envelope. The separately gated W4-83 native port can proceed from this freeze.
