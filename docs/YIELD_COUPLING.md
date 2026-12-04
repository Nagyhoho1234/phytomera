# Yield model Y coupled to the plant architecture (tracks C3 tomato, E5 leaf area, C6b potato and maize)

Sections 1-5 describe the tomato coupling (C3) with the E5 leaf-area decision; section 6 the WOFOST potato and maize
coupling (C6b).

Labels: [M] mapped from a paper (map id + physical PDF page), [M-sw] pinned software dataset, [E] estimate, [D] design
decision, [?] unknown.
Design memo: [YIELD_MODEL_Y_CHOICE.md](science/YIELD_MODEL_Y_CHOICE.md) section 5. Implementation: `core/models/coupling/**`
(library `cropsim_coupling`), adapter `core/src/sim/yield_coupling.cpp`, tests `tests/cpp/coupling/**`.

## 1. What it is

Profile ids (run_spec v2 `model_profile`):

| id | architecture | note |
|---|---|---|
| `yield-vanthoor-botanical` | B | the supported, tested combination |
| `yield-vanthoor-fractal` | F | same coupling over the anchored fractal architecture |
| `yield-vanthoor` | none | C2 standalone stand model (unchanged) |
| `yield-wofost-potato-architecture` | B (v2) | C6b, section 6 |
| `yield-wofost-maize-architecture` | B (v2) | C6b, section 6 |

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
| Leaf dry matter and area | Y leaf DM per plant shared over live leaves by the architecture's current potential area. **E5 [D]:** the drawn leaf area is Y's own leaf area, `SLA * carbohydrate` = LAI / n_Plants, water-filled over the leaves in proportion to the potential area; each leaf is drawn enlarged beyond its template size (`growth` = sqrt of the area ratio) up to 4 times the template leaf area (tomato, potato: [E] template sizes); a remainder, if any, is reported as unplaced (section 5) | SLA Eq. 9.5 [M: M02 p. 249]; sharing and 4x limit [D] |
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
| `yield_leaf_area_unplaced_m2_plant` | m2 per plant | Y leaf area no leaf could carry (E5), 0 when none |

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
* [D] E5, one leaf area. Before E5 the drawn area was capped by the template leaf size (0.036 m2 per leaf, [E]): Y
  showed 1.2 m2 per plant (LAI 3, Vanthoor example) against about 0.6 m2 drawn. Now the drawn area IS
  Y's area: it is water-filled over live leaves in proportion to their potential area. **Cap by provenance of the leaf
  size.** Where the template leaf size is an [E] prior (tomato, potato) each leaf is limited to `leaf_area_cap_ratio`
  (default `kLeafAreaCapRatio` = 4 [D]; 2 in linear scale) times its template area; the option is honoured in the
  drawing, in the reported cap and in the tomato coupler. Where the size is mapped [M] (maize rank profile, maize-052 p. 7
  and maize-057 p. 3) a leaf is never drawn beyond its sourced size at its current age (cap = 1 x its current potential
  area), so nothing sourced is rescaled and the expansion sequence stays visible; Y's larger early leaf area is reported
  as unplaced. Leaves are drawn enlarged (`growth = sqrt(area ratio)`). The S v2 resource model uses the same constant to
  clamp its drawing `growth`, but it leaves its own area uncapped and reports no unplaced area. Result for the
  tomato example: Y = drawn = 1.2 m2 per plant, maximum enlargement ratio about 2-3 (limit 4), unplaced 0 on every day.
  Any remainder is reported as `leaf_area.unplaced_m2_plant` (and as the flat metric
  `yield_leaf_area_unplaced_m2_plant` in CSV, TSV and DOCX), never dropped. Before emergence (potato days 1-18, seed-
  reserve leaf pool, no organ) the whole of Y's area is unplaced and `leaf_area.pre_emergence` is true. The metric `leaf_area_m2` includes
  cotyledons in coupled runs, so it equals Y's area. The app note (YieldView) appears only when all leaves sit at the
  limit.
* [?] Y does not know topping: the architecture stops making leaves at its truss limit while Y keeps growing leaf
  carbohydrate. Pruning removal is capped as described above.
* Not done: S combination, fruit abortion, calibration (C4).

## 6. Potato and maize on the v2 architectures (track C6b)

Profiles `yield-wofost-potato-architecture` and `yield-wofost-maize-architecture` (variant B, model version 2; variant S
is rejected, F is not offered). Examples: `examples/yield/coupled_potato_pcse40.json`,
`examples/yield/coupled_maize_pcse13.json` (PCSE reference forcing and parameters [M-sw]).

**Design.** WOFOST 7.2 (C6a) runs the whole season first from weather only (one-way coupling). Its key dates are
translated into the architecture's development-day clock (rate = max(0, min(T,35) - base) / (20 - base), base potato 0,
maize 10) and written as overrides: emergence, physiological maturity, management termination, safety maximum, potato
tuber initiation, maize silking. The architecture owns organ identity, position and count; Y supplies masses per day
(kg/ha to g per plant with 4.4 plants m-2 potato [M potato-033 p. 123], 7.9 maize [M maize-092 p. 6]). Offsets between
the Y date and the architecture date are reported per event (integer clock, +-1 day). Leaf area follows E5 (water-filled,
4x limit). Dead leaf matter (twlv - wlv increments) removes the oldest leaves whole, never the last. Stem/stolon share
WST, roots WRT. Any pool without an organ is carried as unplaced, so sum(organs) + unplaced = Y live pool every day
(closure 1e-9). One managed harvest on the last Y day takes all tubers/kernels.

**Anchors (tested).** Potato: tubers on stolon tips below ground, count stays the template value (12 [E]; Y cannot
predict it). Maize: one ear in a mid-stem axil, tassel rank minus ear rank = `ear_node_offset_from_top`, kernel count
at least 1 so the anchor is kept. Organ ids, parents, types, birth and start/end days equal an architecture-only run with
the same overrides. Yield equals standalone WOFOST (1e-12).

**Potato display.** Tuber fresh mass uses the dry-matter content 11% + 15% HI, capped at 26% [M potato-031 p. 8 Eq. 4],
HI = TWSO / TAGP. Radius is a sphere of the fresh mass at 1.08 g cm-3 [E]. Tuber masses: equal at initiation, then
growth share by previous mass^(2/3).

**Maize kernel rule [D]: CERES-Maize stage 4** [M maize-095 p. 86], GPP = G2 (PSKER - 195) / (1213.2 + PSKER - 195),
over silking to 170 degC d (base 8, cap 34) after silking, PSKER = mean WOFOST dry-matter increase per plant (mg/day),
G2 = 697 kernels per plant [E: about the mean (699) of the 21 printed Table 3.4 values, range 520-834; the PCSE maize case
names no cultivar, so it is not made [M]]. Reason: it is driven by the same window and flux the yield model
supplies, has a stated mechanism and parameters from the mapped source, and its output is bounded by G2; Andrade 1999
(K = 567 - 1531 exp(-PGR/1.2)) needs a plant growth rate from a fixed window and can go negative. The CERES 3.4/5.0 factor
(SUMP x 3.4/5.0, maize-095 p. 86 and 90) IS applied: it converts the RUE-5.0 carbon supply to the RUE-3.4 basis on
which the constants 195 and 1213.2 were fitted, so the same conversion belongs on WOFOST's DMI (a net production like
CERES PCARB). Without it PSKER is 47% higher (3027 instead of 2058 mg plant-1 d-1) and the kernel count 488 instead of
422; both values are reported (`psker_without_3p4_5p0_mg_plant_d`, `ceres_gpp_without_3p4_5p0_kernels_plant`). CERES
barrenness (`ceres_ears_per_plant`) is computed but not applied: the single-ear anchor wins. Andrade's PGR is a shoot
growth rate, the code uses total DMI including roots [D]. Andrade is selectable
(`yield.kernel_rule = "andrade1999"`); both are reported in `manifest.yield_coupling.timing.kernel_rule`. Kernel fresh
mass uses DMC 0.86 [D].

**Example results.** Potato PCSE 40: 128 days, 249.4 g DM per plant (fresh 1126 g), initiation and maturity offsets 0,
emergence -1 day, peak Y leaf area 1.185 m2, unplaced leaf area 0 after emergence (maximum enlargement 3.96 x; one
unplaced day, the day the first leaf appears; 18 pre-emergence days carry Y's 0.033 m2 as unplaced). Maize PCSE 13: 146 days, silking day 69,
CERES 422 kernels (Andrade 476; 488 without the 3.4/5.0 factor), 153.9 g DM per plant.

**Open items.** Maize: with the sourced leaf sizes never enlarged, the v2 leaves cannot carry Y's early leaf area: 86-98%
of it is unplaced on days 20-58 (day 70: 51%, day 83: 3%, 0 from about day 90; 25% of the season's area-days). This is a
real disagreement between WOFOST's early LAI per plant (7.9 plants m-2) and the mapped rank areas of the leaves v2 has
produced, shown instead of hidden by inflating sourced organs. A hook in the v2 seedling sink is needed (not in owned paths).
Tomato Y profiles stay at model version 1. Y does not know topping. G1 yield-and-architecture runs for these crops can use
the new profiles. The Unity edits (profile list, scenario model, labels) are not compiled in this worktree.
