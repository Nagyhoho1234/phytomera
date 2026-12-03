# Twiggy Red determinate structural inventory

The native `cropsim run` workflow accepts the tagged `cropsim-w4-plant-scenario-1` for `twiggy-red-determinate-inventory` v1. The named `twiggy35-inventory-v1` transplant grows a root compartment, main and branch internodes, foliage, truss supports and individual fruit in one stable-ID graph. The plant draws growth substrate for all represented sinks from one accessible reserve. [Contract and parameter evidence](W4_FULL_PLANT_CONTRACT.md)

Run the [80-day controlled reference](../../examples/research/w4_plant_v1.json) with the research-enabled CLI from the repository root.

```powershell
$cropsim = './out/build/msvc/bin/Release/cropsim.exe'
$scenario = 'examples/research/w4_plant_v1.json'
& $cropsim run $scenario --hash-every-day --out plant-whole.json
& $cropsim run $scenario --days 41 --hash-every-day --out plant-checkpoint.json
& $cropsim run plant-checkpoint.json --days 80 --hash-every-day --out plant-resumed.json
```

The example starts at 390 °C d with supplied transplant masses, zero reserve and five zero relative-growth rates. It uses a daily mean of 21 °C and 16 h at a directional plane PPFD of 230 µmol photons m⁻² s⁻¹. The equivalent rectangles are single physical laminae with unit absorptance and first-depth centroid sampling. The experiment exercises the published parameter vector and declared design conventions under this controlled scene. Measured fruit yield, whole-plant photosynthesis and the original optical run require separate evidence. [Reference experiment](W4_FULL_PLANT_CONTRACT.md#fully-specified-reference-experiment-and-controls)

## Forcing and management

- The scenario's `initial` record contains the reserve, five growth rates from oldest to newest, light mode, subdivision depth and absorptance. The parameter set supplies their defaults and the transplant graph. The bundle records the resolved initial controls and parameter vector.
- Each day supplies `day`, `mean_temperature_c`, `events` and ordered nonoverlapping `intervals`. In `geometry-resolved-direct` mode, each interval supplies simultaneous directional beams. The coordinator derives the opening scene from attached structure after management.
- In `prescribed-absorbed` mode, provide each day's opening patch identities and one-sided areas from that day's geometry trace, with absorbed PAR replacing the beams. Include leaf ID, patch ID, facet ID and child path. The validator checks the complete opening registry for each interval. Unlisted hours are dark.
- An opening event specifies `kind` and `organ_id`. Use `prune_leaf`, `thin_fruit` or `harvest_ripe_fruit` on an eligible attached organ. Harvest eligibility comes from the previous committed state. Removal preserves the organ ID and exports its standing structure and attributed reserve once.

## Reading the result

The selected state is written to stdout. `--out` writes a resumable `cropsim-w4-plant-run-1` bundle with the scenario, snapshots, daily diagnostics, resolved parameters and build identification. A checkpoint is accepted after replay verifies its stored prefix. Each snapshot retains the organ clocks, ranks, issued fruit positions, living and removed identities, growth-rate history and cumulative material quantities.

Leaf assimilation uses separate CO₂ units. Production, maintenance, net input, allocation, reserve and reserve removed with attached material use mg CH₂O. Structural gain and exports use mg structural dry matter by organ class. Snapshot leaf tissue partitions describe one whole leaf stock. Intrinsic lamina area uses the whole leaf mass and density-specific area coefficient once. The optics then applies incidence and occlusion.

This is a fixed-parameter, leaf-only source experiment with a changing full structural graph. The production Unity app provides the established tomato, maize and potato F, B and S workflows. [Scope and validation gates](W4_FULL_PLANT_CONTRACT.md#remaining-empirical-and-comparison-gates) · [Production app guide](../SINGLE_PLANT_GUIDE.md)
