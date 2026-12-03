# W4-38 twelve-case method controls

Final coordinator disposition: **accepted** at main819999c after actual integrated execution on tested5035005. All twelve CTL cases passed 4,870 assertions in each of MSVC Release, clang Release and AddressSanitizer Debug. The fixture-path correction changed no oracle values. [Final verification](W4_PLANT_TESTS.md) and [independent high acceptance](W4_PLANT_NATIVE_REVIEW.md) supersede the pending-execution status in the original author checkpoint below. BIO qualification remains separate.

The [fixture](../../tests/data/single_plant/w4_ablation/method_control_v1.json) and [native Catch2 harness](../../tests/cpp/sim/test_w4_ablation_control.cpp) implement the twelve CTL cases from design `9c7e4dd02295e67f6b54c5adb188e8d691a37bb7` as admitted at `b0dc6bf53ea55a143fe024a99942bacf5030336a`. One shared synthetic scenario supplies the coefficient vector and opening stocks. The SHA expansion halves photon flux. LOD adds the one identical-demand internode with its own ID and rank. The fixture records every day's inputs, analytical source amounts, per-organ budgets, endpoints and contrast tables. CTL supports software verification. The twelve BIO cases await qualified biological inputs. [Design](../science/W4_ABLATION_DESIGN.md) · [Scope of admission](W4_ABLATION_ADMISSION.md)

## Raw legacy source and operator seams

The legacy probe warms the generic tomato S simulation to day 20 with incident PAR set to zero. It prepares a copy of the resulting `cropsim-run-2` opening snapshot with exactly 0.01 m² of active area on leaf 5 and zero on other leaves and cotyledons, then restores it with `Simulation::from_bundle`. The next actual native S step uses the CTL ground footprint, explicit incident energy, water and nitrogen status and documented RUE/extinction. The measured raw flux is the increment in `assimilated_dry_g`. Opening area, used coefficients and absolute gDM source are independently checked. This manually prepared snapshot tests the source operator. The historical unmodified S trajectory remains a separate regression. S0 uses the dimensionless ratio of actual native gross gDM values at the treatment and reference doses, multiplied by analytical reference CH₂O. No conversion of legacy gDM to physiological gross substrate is asserted.

D0 computes current headroom on the admitted shared synthetic potential targets and uses a test-side proportional substrate allocator. D1S0 uses the accepted internode kernel on the normalized source. D0S1 uses the accepted leaf kernel with the headroom operator. D1S1 uses the accepted W4 profile scenario reader, whole run, checkpoint serializer and resume in all three treatments. The harness verifies each prefix and each checkpoint boundary, including the native profile's exhaustion-roundoff diagnostic and hashes. The local kernel-only controls continue from caller-owned stocks at each boundary. No production profile is added for D0 or S0.

## Independent calculation

Incident dose and raw S were calculated with 60-digit Decimal values using exact SI constants. At REF the incident dose is approximately 0.0014355187876643641 MJ m⁻² and the theoretical raw source is 0.00002313866944133433 gDM per plant. Shade halves both. A separate exact rational calculation treats the equally configured internodes symmetrically. On day `t`, the maximum cumulative material available per sink is `t × G / sink_count`. The other bound is opening structure plus eligible demand for that day. At unit formation cost the smaller of those quantities gives each sink's new standing structure. The reserve is the remaining cumulative supply. This prefix calculation yields the following analytical endpoints and all daily expected rows.

| CTL treatment | Day-three structural DM (mg) in D0S0 / D0S1 / D1S0 / D1S1 order | Day-three reserve (mg CH₂O), same order |
|---|---|---|
| REF | 2 / 2 / 1.58053352 / 1.58053352 | 1.24160056 / 1.24160056 / 1.66106704 / 1.66106704 |
| SHA | 1.62080028 / 2 / 1.04026676 / 1.58053352 | 0 / 1.24160056 / 0.58053352 / 1.66106704 |
| LOD | 3.24160056 / 3.24160056 / 2.08053352 / 2.08053352 | 0 / 0 / 1.16106704 / 1.16106704 |

The D1−D0 difference in S1−S0 at SHA is +0.16106704 mg structural DM and −0.16106704 mg CH₂O reserve. Both interactions are zero at REF and LOD. All within-treatment source and demand effects and within-cell SHA−REF and LOD−REF contrasts are checked against the fixture.

## Execution

Candidate `167ab9eca6549f75f4a778790a5d03febcc12aa6` is based on `867101e`. Preflight used the accepted MSVC Release geometry CLI from `56ad19894b24e9ba2d541818e0b7adf5f20cb1a4`. Restoring the prepared legacy frames returned 0.00002313866944133429 gDM on REF and exactly half on SHA at both CTL step temperatures, 6.7 and 5.7 °C. With the fixture scenarios, all three D1S1 treatments matched the independent daily reserve, source and organ ledgers. Every cut at days 0 through 3 resumed to byte-identical complete output. These preflights are under `E:/cropsim_wt/sp-w4-ablation-controls/out/w4-legacy-probe-smoke/` and `E:/cropsim_wt/sp-w4-ablation-controls/out/w4-ctl-cli-profiles/`.

The primary plant verifier owns the compiled twelve-case run in the shared build. The Catch harness remains pending at this checkpoint. Run `cropsim_tests.exe "[w4-ablation]"` after building the automatically discovered test and record the actual revision, assertion count and all twelve CTL cases. W4-38 acceptance awaits that result.
