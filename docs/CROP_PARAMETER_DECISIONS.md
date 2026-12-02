# Crop parameter and season decisions

Updated 2026-12-02. Physical PDF pages are one-based; `source:pN` refers to a map and its local PDF, not the journal's printed page. The source maps and `literature/PARAMETER_TABLE.csv` are evidence; model defaults below are decisions with explicit uncertainty.

## Active sets

| Crop / set | Active development definition | Evidence and limits |
|---|---|---|
| Tomato / **calypso** (default) | `FR = -0.296 + 0.1454 ln(T) - 0.001 A`; three leaves per truss; fruit periods 72/62/56/49 d at 17/19/21/23 °C | `tomato-056:p31,p47,p57`. The clock is a rate in calendar days with 24-hour temperature, valid over the experimental range. There is no degree-day base. The 59 d compact value at 20 °C is an **E** interpolation, subordinate to the table. |
| Tomato / **counter** | `FR = -0.2903 + 0.1454 ln(T)`; fruit periods 71/56/48 d at 17/20/23 °C | `tomato-072:p189-190`. The fruit periods are numerical integrations of the TOMSIM equation, explicitly **D**, not measured observations. The zero age coefficient is part of selecting this equation; it does not retain Calypso's age term. |
| Tomato / **merlice** | Leaf appearance 32.5 °C d per leaf, base 4 °C; optimized internode maximum 0.071 m | `tomato-038:p5,p8`, experiment 1. This is a leaf/architecture calibration, with generic estimates for uncovered fruit and other geometry. Experiment 2 has 47.8 °C d and 0.060 m and must not be mixed into experiment 1. |
| Tomato / **determinate_reference** | Self-pruning topology with shorter successive sympodial units; same explicit generic temperature response pending a genotype calibration | `tomato-001:p1-3`. The paper supports terminal consecutive inflorescences, not a calendar date of death or an invariant 3→2→1→0 sequence. Calendar shoot cessation at 100 d is **E**; it is separate from ripening and management termination. This is not a named cultivar. |
| Maize / **modern_hybrid** (default) | 57.9 / 30.9 °C d per collared leaf, switch leaf 9.8; APSIM thermal response with nominal base 8 °C | `maize-017:p1,p4-p5`, 98 modern-hybrid datasets, not one identified cultivar. The 0/18/34/44 °C response must remain paired with these coefficients. Below 18 °C it is not `max(0,T-8)`. Base-10 emergence and reproductive milestones remain separate clocks. |
| Potato / **bintje** (default) | 28 °C d per leaf, base 0 °C | `potato-002:p7-8`. The generic 32–41 °C d range has an unstated base and is retained as inactive evidence. Base-4 coefficients and base-2 sprout elongation remain separate alternatives. Geometry is generic; the set does not claim a complete cultivar calibration. |
| Potato / **tps_reference** | True seed, sowing origin, separate emergence prior, daily leaf fallback **E** | No Bintje leaf thermal coefficient or tuber sprout-elongation model is transferred to TPS. Seedling roots and single-stem propagation use the existing template evidence. Lifecycle and geometry are explicit estimates until seedling-specific calibration is available. |

`filled` means an executable reference configuration with explicit overrides. It does **not** mean every morphological, optical or physiological gap has been measured or that the full simulator is validated. Existing `?` records remain gaps. Compact records consumed by the procedural model live in `phenology.simulation`; every uncalibrated size, biomass, expansion duration and light-use proxy remains **E**. Original transcription records remain available for other models.

## Lifecycles and origins

| Scenario | Day zero | Physiological/season endpoint | First harvest | Management end | Safety guard |
|---|---|---|---|---|---|
| Indeterminate tomato | Sowing | No single whole-plant maturity date (**D**, null); individual fruit cohorts mature | 114 d **E**, then weekly schedule **D** | 300 d **D** | 400 d **D** |
| Determinate tomato | Sowing | No single death or whole-plant maturity date; shoot cessation 100 d **E** | 114 d **E**, then weekly | 170 d **D** | 220 d **D** |
| Maize | Sowing | 120 d **E**, source-bound reference described below | 130 d **E** | 150 d **D** | 230 d **D** |
| Seed-tuber potato / Bintje reference | Planting | 140 d **E**, using complete canopy senescence as a seasonal proxy | 150 d **E** | 160 d **D** | 240 d **D** |
| TPS potato | Sowing | 150 d **E**, range 120–180 d | 160 d **E** | 180 d **D** | 250 d **D** |

All dates are relative to the declared origin. Nursery age is included when sowing is the origin; transplanting does not silently reset plant age. Emergence has its own record. A supplied scenario with another origin must adjust dependent dates rather than only relabel day zero.

The maize 120 d prior uses the **simulated** 113 d mean emergence-to-black-layer result plus a 7 d **E** emergence interval. `maize-092:p6-7`, Fig. 5, represents 19 weather years (1986–2004), Lincoln, irrigation, 1 May planting and a generic 1500 GDD10 hybrid. The paper's 63 d emergence-to-silking and 51 d silking-to-maturity means are independently rounded. They do not establish a universal 120 d lifespan. The paper's thermal-origin wording differs between prose and figure, so those GDD values are not copied as new forcing thresholds. The separate base-10 milestones retained from extension sources are **L**, not upgraded to **M** by the unrelated model study.

`potato-024:p2-5`, Table 5, supplies **M** canopy senescence evidence: Bintje planted from pre-sprouted seed tubers on 12 May 1999 in an irrigated Wageningen sandy field had complete aboveground senescence at 140 days after planting. The 96 d entry is the last sample without senescence, not an exact onset date. The two measured records are stored separately as `canopy_senescence_day` and `senescence_onset_proxy_day`. Tuber physiological maturity/skin set was not measured by this endpoint; the 140 d maturity proxy therefore stays **E**. Harvestable tubers can remain alive after the aboveground season ends. The source does not cover TPS.

Potato early/late maturity-class options use 90/150 d **E** seasonal priors, with separately updated harvest, management and safety dates. These are scenario estimates, not cultivar observations. When combining a maturity class and TPS, apply the TPS parameter set last or explicitly override its lifecycle; do not silently claim a seed-tuber class is a TPS calibration.

Harvest changes the organ's state; it does not set plant death. Topping and determinate shoot cessation stop new shoot production while fruit cohorts continue ripening. An indeterminate tomato is a tender perennial managed for one season, maize an annual, and potato a perennial tuber-forming organism represented for one crop season. Management termination and physiological maturity can stop a simulation season without asserting organism death. The finite safety limit exists solely to prevent an unbounded run and must be reported as a safety stop. There is no universal 200-day crop life.

## Validation contract

The existing schema's extensible `phenology` container supports the new record-valued blocks without changing the schema version. Only explicitly inapplicable lifecycle events allow **D** null (`physiological_maturity_day`, `shoot_cessation_day`); null elsewhere retains the existing gap rules. The Python checker validates lifecycle ordering, finite positive safety limits, harvest/death separation, and active leaf-clock/base pairing. Parameter-set overrides replace complete provenance records on a copy and are validated after application, preventing inherited source rows from describing a newly selected coefficient.

These records supply auditable inputs to a procedural reference simulator. Matching a published clock is not validation of the whole physiological model; source-sink allocation, optical constants, stresses, TPS calibration and cultivar-specific organ geometry still require their own evidence and model comparisons.
