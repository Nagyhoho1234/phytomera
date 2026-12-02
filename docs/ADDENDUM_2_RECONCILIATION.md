# Addendum-2 reconciliation and project sequence

Recorded 2 December 2026 against software checkpoint `99b1233`. This review changes planning and scope records; it does not change model coefficients or runtime behavior.

## Two retained projects in this branch

The user confirmed: "so there will be two projects in this branch, but first lets implement a single crop simulation, and later we can go to the other direction. Dont throw away anything".

Project 1 comes first: simulate one crop plant under selectable prescribed scenarios, with tomato as the first polished implementation. Preserve existing maize/potato support, F/B/S alternatives, named cultivars, scientific provenance and lifecycle distinctions. A single-plant focus does not mean deleting other crops or restricting the eventual application to one species.

Project 2 follows later: coupled greenhouse/environmental systems, equipment/climate, soil/substrate transport, fertigation/salinity, resource and energy economics, stands/compartments, operational forecasting, live sensors and control. Preserve the existing plans and candidates. No separate repository, branch split or speculative system APIs are required now. Both directions remain in this branch; sequence their implementation.

## Evidence retained and interpretation

The [parallel dossier](../../literature/addendum-2/planning_2026-12-02/README.md) contains 33 targeted maps, 53 selected quantities, and a 613-page ledger with 175 targeted evidence pages. Counts and quantity source-ID resolution were checked locally. The maps include 29 main recent records, two extra recent studies and two historical core overlaps; do not double-count the latter as new corpus records. This is targeted review, not exhaustive equation/supplement transcription.

The original core/first-addendum masters remain 198 + 70 records and 33,287 rows. The new candidate table has a different schema and adoption status; it is not automatically part of production evidence lookup or parameter sets. Preserve the original dossier, source PDFs, extraction indexes, maps, quantities, alternative combinations, commercial catalog and stored upstream packages.

The dossier's point-in-time implementation snapshot predates `99b1233`. Current S already conserves a reduced dry-matter budget and feeds allocated mass into leaf area/mesh and fruit radius. Its light source is still reduced Beer-Lambert interception, not geometry-resolved photosynthesis. Structural developmental anchors, fixed dry fractions and imposed resource stress remain approximations. The dossier proposes refinements beyond this implemented baseline.

## Implementation order for Project 1

1. Retain the tested baseline and improve the complete tomato scenario workflow: presets, temperature/light schedules, declared resource assumptions, management events, explicit time origin and endpoint. Native/CLI forcing exists; the full interactive scenario editor remains to implement.
2. Add side-by-side or overlay scenario/model comparison with shared playback, trait curves, source explanations and reproducible scenario exports. Preserve deterministic seeds and distinct cultivar/propagule clocks.
3. Improve organ readability and fidelity through flowering, fruit cohorts, roots, senescence and harvest; validate the same organ IDs/topology across states and exports. Retain existing scanner/export/recording workflows and off-screen capture.
4. Evaluate source-specific thermal organ demand/allometry, then geometry-resolved light and leaf source coupling as bounded plant-model upgrades. Keep current reduced S as a comparator; version new profiles and identify assumptions. Detailed fruit and root submodels are optional plant improvements after evidence and numerical gates, not a requirement to build a greenhouse simulator.

The dossier's C0-C9 combinations are alternatives to evaluate, not ten mandatory implementations. Its latest [software catalog scope](../../literature/addendum-2/planning_2026-12-02/SOFTWARE_CATALOG.md) supersedes earlier recommendations to prioritize commercial cost/control features.

## Scientific gates before adoption

| Source / proposal | Required resolution |
|---|---|
| A2-008, thermal organ demand and allometry | Named determinate Twiggy Red dwarf scope; do not transfer its clock or node counts into high-wire tomato defaults. Resolve printed growth-respiration equations 15-16 and assimilate-requirement units against versioned source/supplements. Define thermal versus daily integration explicitly. |
| A2-012, fruit water/carbon/cell dynamics | Obtain and check missing supplementary tables/protocols and complete inputs. Establish carbon/water conservation and stable internal substeps before claiming a faithful port. |
| A2-014, fruit source/sink response | Resolve rate versus normalized ratio, zero/pre-fruit dry-mass policy and supporting method; prevent double application of stress. Its TOM-GRO fruit model is distinct from classic whole-crop TOMGRO. |
| A2-026, root ideotypes | Resolve g/root versus root-system/plant aggregation. Ideotype bounds are not measured cultivar defaults; nonlimiting-water nitrogen experiments do not establish drought response. |
| A2-001 / A2-011, potato temperature responses | Separate initiation/bulking, cultivar and day/night processes. Daily mean forcing alone cannot substantiate a day/night model. |
| Reconstruction / temporal graph / synthetic sensing papers | Use for organ identity, geometry and observation validation. Distinguish held-out views from held-out plants, synthetic from real evaluation, and repeated plant-days from independent plants. They do not independently calibrate physiology. |

See the original [formula audit](../../literature/addendum-2/planning_2026-12-02/FORMULA_AUDIT.md) and [model plan](../../literature/addendum-2/planning_2026-12-02/MODEL_IMPROVEMENT_PLAN.md). Mapped values retain source identity, physical page, units, scope and evidence flags. No candidate coefficients were promoted by this review.

## Preservation and verification

The upstream [code archive](../../literature/addendum-2/code_archive/README.md) remains inert research material: nothing installed, executed or integrated during this review. License, dependency and paper-version checks remain prerequisites for reuse. Preserve unavailable/deferred package records too.

The previous master plan is archived as `00_init/plan_history/RESEARCH_PLAN_v0.3.2_before_two_project_sequence_2026-12-02.md`. Current implementation tests remain the recorded checkpoint in [implementation status](IMPLEMENTATION_STATUS.md); documentation reconciliation is not a new runtime test pass. No code, data, source archive or alternative plan was deleted.
