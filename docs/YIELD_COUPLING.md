# Yield model Y coupled to the tomato architecture (track C3)

Labels: [M] mapped from a paper (map id + physical PDF page), [E] estimate, [D] design decision, [?] unknown.
Design memo: [YIELD_MODEL_Y_CHOICE.md](science/YIELD_MODEL_Y_CHOICE.md) section 5. Implementation: `core/models/coupling/**`
(library `cropsim_coupling`), adapter `core/src/sim/yield_coupling.cpp`, tests `tests/cpp/coupling/**`.

## 1. What it is

Profile ids (run_spec v2 `model_profile`):

| id | architecture | note |
|---|---|---|
| `yield-vanthoor-botanical` | B | the supported, tested combination |
| `yield-vanthoor-fractal` | F | same coupling over the anchored fractal architecture |
| `yield-vanthoor` | none | C2 standalone stand model (unchanged) |

S (`reduced-dm`) is deliberately not combined: S has its own dry-matter ledger (RUE source, sink demand) that would
compete with Y's carbohydrate buffer. Y replaces it, so the coupled B/F profiles run with S's carbon feedback disabled
[D].

The architecture (B) stays the only authority on organ identity, position and timing. Y supplies the dry-matter budget.
Y never creates, moves or deletes a truss, flower or fruit; a test compares every organ's id, parent, type, birth day and
end points against an architecture-only run fed the same daily temperatures.

Run spec (see `examples/yield/coupled_spring_greenhouse.json`):

```json
"model_profile": {"id": "yield-vanthoor-botanical", "version": 1},
"hourly_weather_file": "forcing/greenhouse_spring.csv",
"yield": {"coupling": "architecture", "params": ".../vanthoor2011.yaml", "start_day": 28,
          "n_plants_m2": 2.5, "lai_max": 3.0, "days": 120, "initial": {"t_can_sum_degC_d": -450}}
```

* `start_day` [D]: architecture day on which Y's first day is computed (transplant day). The architecture runs alone
  before it (environment from the spec). The run ends with the forcing (managed termination on `start_day + days - 1`).
* Between `start_day` and the last forcing day the architecture's daily temperature is the 24 h mean of Y's hourly canopy
  temperature, so both models run on one climate.
* Y pools not given in `initial` are taken from the architecture on `start_day` [D]: leaf carbohydrate = live leaf area /
  SLA (x n_Plants), stem+root carbohydrate = structural dry mass. Defaults otherwise as the standalone run
  (`T_CanSum0 = -550` [D]).
* Fruits per truss is set to 9 [M: M02 p. 257] (template prior 7 [E]) so architecture and Y fruit counts agree by
  construction, unless `/overrides` sets `/phenology/simulation/fruit_per_truss`.
* Schema additions: `yield.coupling` accepts `architecture`, `yield.start_day`, three profile ids.
* A coupled bundle is replay-only: `from_bundle` restores every frame and the yield blocks; extending it throws (the
  coupler state is not stored). Re-run the run spec to extend.

## 2. Allocation rules

All Y quantities are per m2 of ground; per-plant values divide by `n_plants_m2` (high-wire stems count as plants [D]).

| Pool | Rule | Source |
|---|---|---|
| Fruit dry matter | Y standing fruit DM per plant, `sum(C_Fruit) * eta_C_DM / n`, is shared over the live (not harvested, not removed) architecture fruits in proportion to `W(s_i*FGP) - W(0) + W1`: the De Koning/Gompertz potential cumulative mass at the fruit's own stage `s_i` (`W1` = mass of the first boxcar stage at set) | Gompertz Eq. 9.35, 9.38-9.41 [M: M02 pp. 258-259]; weighting rule [D] |
| Fruit stage `s_i` | `s_i` grows each day by the integral of `r_Dev(T24)` over the day, starting at the fruit's birth day (architecture anthesis day) | Eq. 9.32, 9.39 [M: M02 pp. 258-259]; per-fruit clock [D] |
| Ripeness / harvest | fruit is ripe at `s_i >= 1` (organ `maturity = min(1, s_i)`), picked every day at the end of the architecture step | De Koning mean development time [M]; daily pick [D] (Y's outflow is continuous) |
| Fruit fresh mass | `DM / DMC`, `eta_DMFM = 15.95e-6 kg FM mg-1 DM` (DMC 6.27 %) | Table 5.1 [M: M02 p. 126] |
| Fruit radius | existing realised-mass rule: `fruit_radius_m * cbrt(fresh / fruit_mass_g)` (not capped) | architecture rule, template [E] values |
| Leaf dry matter and area | Y leaf DM per plant shared over live leaves by the architecture's current potential area; leaf area = `SLA * carbohydrate`, capped at each leaf's full geometric area; `growth` (mesh scale) follows the area | SLA Eq. 9.5 [M: M02 p. 249]; sharing [D] |
| Leaf pruning | Y's pruning flux (C_Leaf above LAI_max/SLA, Eq. 9.46-9.47) removes the oldest live leaves whole once the accumulated flux exceeds a leaf's dry mass; never more leaves than were born since Y started, and never the last leaf (a topped plant is not stripped) | Eq. 9.46-9.47 [M: M02 p. 261]; rule [D] |
| Stem and root | Y `C_Stem` (includes the root) shared over stem/root/stolon organs by potential structural mass | [D] |

If the architecture has no fruit yet, Y's standing fruit DM is kept as `fruit_dm_unplaced_g` and handed to the first
fruits that appear: dry matter is never lost. In the example this is zero from the first fruit onward because
`t_can_sum` was chosen so that Y's fruit set starts as the architecture's first truss flowers [E].

User management events on fruit or leaves (`harvest`, `prune`) act on the coupled masses after the allocation of that
day; Y has no fruit abortion or user pruning, so the next day Y's pools are shared over the remaining organs again.

## 3. Mass closure

Checked inside every step (a violation fails the step with a validation error):

* Y's carbon identity (relative 1e-8, C2).
* `sum(live fruit dry mass) + unplaced = Y standing fruit DM per plant` (relative 1e-9; measured about 1e-15).
* the same for leaf and for stem/root.

The reported yield is Y's `DM_Har`. The dry matter of the picked display fruit is logged next to it
(`display.harvested_dm_g_cum`, `display.harvest_minus_y_dm_g`): the two differ by the boxcar dispersion (Y's outflow
starts before the mean development time; every display fruit leaves at `s_i = 1`). In the example the season totals agree
to a fraction of a percent, but Y's curve leads the display curve in the middle of the season; that difference is a
diagnostic and is not forced to zero.

## 4. Output fields for Track B (run bundle `cropsim-run-3`)

Everything is in the existing bundle; no new file. Non-coupled runs are unchanged (no new keys).

Per frame (`frames[d]`), only on days Y runs (absent before `start_day`):

`frames[d].metrics.*` (flat, for charts/tables):

| key | unit | meaning |
|---|---|---|
| `yield_dm_har_g_plant` | g DM per plant | cumulative harvested dry matter, from Y |
| `yield_fw_har_g_plant` | g FW per plant | cumulative harvested fresh mass, from Y |
| `yield_dm_har_g_m2` | g DM m-2 | the same per m2 of ground |
| `yield_fw_har_kg_m2` | kg FW m-2 | the same, fresh |
| `yield_standing_fruit_dm_g_plant` | g DM per plant | fruit dry matter on the plant |
| `yield_lai` | m2 m-2 | Y leaf area index |

`frames[d].yield` (full block):

* `active`, `model` ("vanthoor2011"), `coupling` ("architecture"), `y_day` (1-based Y day)
* `T_mean_degC`, `T24_degC`, `TSum_degC_d`, `LAI`, `n_plants_m2`, `fruit_dmc`
* `per_m2`: `dm_har_g`, `fw_har_kg`, `harvest_dm_g_today`, `standing_fruit_dm_g`, `fruit_n`, `leaf_dm_g`, `stem_dm_g`,
  `pruned_dm_g`
* `per_plant`: `dm_har_g`, `fw_har_g`, `harvest_dm_g_today`, `standing_fruit_dm_g`, `standing_fruit_fw_g`, `leaf_dm_g`,
  `stem_dm_g`, `leaf_area_m2` (Y), `fruit_n` (Y)
* `display` (what the 3D plant shows): `fruit_count`, `ripe_count`, `fruit_dm_g`, `fruit_fw_g`, `fruit_dm_unplaced_g`,
  `leaf_count`, `leaf_dm_g`, `leaf_area_m2` (capped), `stem_dm_g`, `harvested_dm_g_cum`, `harvested_fw_g_cum`,
  `harvest_minus_y_dm_g`
* `closure`: relative residuals `fruit`, `leaf`, `stem`, `carbon`

Organ fields in `frames[d].organs[]` that follow Y: `dry_mass_g`, `mass_g` (fresh), `radius_m` (fruit), `maturity`
(fruit; 1 = ripe), `leaf_area_m2` and `growth` (leaf). Events: standard `harvest` events (mass, fresh g) and
`{"kind":"yield_leaf_prune","organ_id","dry_mass_g"}`.

`manifest.yield_coupling`: model, coupling, `params_id`, `parameter_provenance_counts` (counts of [M]/[E]/[D]/[C] per
parameter), `start_day`, `last_day`, `n_plants_m2`, `forcing_meta`, and the `rules` strings of section 2. A panel should
show these provenance flags with the numbers.

Standalone Y (`yield-vanthoor`, bundle `cropsim-yield-run-1`) is unchanged.

## 5. Decisions and open items

* [D] Y runs from a transplant day, initialised from the architecture; Y is not valid for a seedling.
* [D] One daily time step: Y integrates hourly (RK4, 60 s) inside the architecture's daily commit; the coupler duplicates
  Y's daily loop and its Gompertz helper (about 40 lines) instead of editing `core/models/yield`, which was under
  review. A small interface addition to C2 (an incremental `run_day()` and an exported `gompertz()`) would remove the
  duplication.
* [D] The coupled leaf area is capped by the architecture's own leaf size (0.036 m2 per leaf with the template priors,
  [E]); in the example Y's LAI 3 (1.2 m2 per plant) is therefore larger than the displayed area (about 0.6 m2). Both
  are reported (`per_plant.leaf_area_m2` vs `display.leaf_area_m2`). Y yield is unaffected (Y's own LAI drives light
  interception). Calibrating leaf size or leaf count to the cultivar is C4 work.
* [?] Y does not know topping: the architecture stops making leaves at its truss limit while Y keeps growing leaf
  carbohydrate. Pruning removal is capped as described above.
* Not done: S combination, potato/maize Y, fruit abortion, calibration (C4).
