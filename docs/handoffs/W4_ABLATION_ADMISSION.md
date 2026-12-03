# Independent W4-30 demand and source comparison review

**Accept design `9c7e4dd02295e67f6b54c5adb188e8d691a37bb7` for the twelve CTL software controls.** The twelve BIO identities, treatment definitions and input requirements are suitable for reserving a future whole-plant experiment. Execution of those biological cases and a verdict on W4-08 remain pending. A CTL manifest or output cannot establish a cultivar effect or qualify a BIO cell. [Design](../science/W4_ABLATION_DESIGN.md) · [Verification ownership](W4_ABLATION_DESIGN.md)

## What the factor changes

The audited S implementation uses incident PAR energy, opening photosynthetic area, ground footprint, extinction, radiation-use efficiency and the minimum of water and nitrogen status. It estimates gross dry matter in g per plant per day. The tomato parameter records 2.5 gDM/MJ as an estimated stand-scale proxy. In the native leaf demand branch, potential fresh mass equals area times dry mass per unit area divided by the tissue dry/fresh fraction. Multiplication by that fraction gives the target dry mass used in the headroom calculation. Original S also pays maintenance from reserve plus gross, caps the four group quotas and redistributes unused supply across remaining demand. These source and demand implementations were identical between the design's audited revision and my review tree. [Native development](../../core/src/sim/development.cpp) · [Native resources](../../core/src/sim/resources.cpp) · [Tomato parameter provenance](../../data/crops/tomato/tomato.yaml)

The CTL reference source scales a dimensionless ratio of S outputs by one independent reference carbohydrate amount. With all optical geometry constant, the ratio measures the linear response to the imposed incident dose. It cannot identify extinction or absolute RUE, both of which cancel in that ratio. The raw gDM check therefore matters. CTL D0 and D1 share the same structural target trajectory, availability and individual-sink allocator. D0 retains unrealized headroom. D1 expires the day's unmet increment. The common zero maintenance and fixed capacity keep feedback at one on all 36 simulated days across the matrix. The CTL load treatment adds one initially identical internode, and both share the globally limited substrate equally. The BIO load treatment removes a live fruit on the first truss of a separately qualified plant.

## Independent numerical checks

I evaluated the 600 nm incident energy with exact SI constants and the raw S expression with 60-digit decimal arithmetic. The unattenuated one-hour dose is 0.001435518787664364109752457440 MJ m⁻². Its raw S output is 0.0000231386694413343323981552870144 gDM per plant. Shade halves both. At reference, the rate of 1 µmol CO₂ m⁻² s⁻¹ acting on 0.01 m² for one hour gives 36 µmol CO₂ and 1.08053352 mg CH₂O. The saturating leaf source yields that same amount even at the halved synthetic light level.

Starting with zero reserves and structures, I computed all three daily updates in each CTL case using exact rational arithmetic. The cumulative gross equals reserve plus total structural gain times unit formation cost at every day end. All twelve pairs of structural and reserve endpoints matched the design. The interaction below is the difference in source effects between D1 and D0. It is an independent check on the cell labels and direction of the contrasts.

| Treatment | Total standing structural DM interaction, mg | Closing reserve interaction, mg CH₂O |
|---|---:|---:|
| Reference | 0 | 0 |
| Shade | +0.16106704 | −0.16106704 |
| Additional internode | 0 | 0 |

## Execution and biological gate

The independent verifier may implement the CTL fixture and test harness at the paths in the design handoff. Exercise D1S1 for each treatment on native W4-25 after W4-26 verifies it, including split-run continuation. Identify any harness-only operator, preserve the intact S regression separately, and compare the raw S equation against an actual controlled S step wherever the native path is claimed. Include the W4-25 daily exhaustion-roundoff diagnostic in replay checks for that path. These calculations are a design audit. No native harness or BIO cases were executed as part of this review.

W4-31 biological execution still needs a compatible whole-plant inventory and parameter vector, a qualified common light and gross-substrate basis for both sources, documented root/leaf/fruit demands and costs, and a matched live fruit and date for the load intervention. Evaluate any biological improvement against independent reference data using a predefined criterion. Until those inputs and criteria are available, the defined CTL experiment can test software behavior while the original cultivar comparison remains open.
