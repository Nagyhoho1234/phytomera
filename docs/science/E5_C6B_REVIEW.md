# Independent review: E5 (one leaf area) and C6b (WOFOST potato/maize on the v2 architectures)

Reviewer: independent scientific and code review (Opus), 2026-12-04. Scope: branch `worktree-agent-a653b66ed4ed14b13`
(af4ba24, 585d946, 58d9159) against `main` (merge base 6b688ae). Review only: no source file was changed.

## Verdict: FAIL (two blocking issues, both small to fix)

The numerical core is sound: WOFOST yield is reproduced exactly, mass closure holds, the rule-4 anchors are tested,
topology is identical to an architecture-only run, the run is deterministic, and no golden changed. The merge is blocked
by (B1) the E5 leaf enlargement, which redraws the **sourced [M]** maize leaf-area profile at twice its length for
seven weeks, while the docs say "nothing sourced is rescaled", and (B2) the app labelling WOFOST potato/maize results as
"Vanthoor (2011)".

## Reproduction (this review)

Fresh configure and build from the junction path (`E:/cropsim/.claude/worktrees/agent-a653b66ed4ed14b13`), MSVC
Release, `-j 4`, binary dir in the reviewer's scratchpad.

| Check | Result |
|---|---|
| ctest | **256/256 passed** |
| pytest (`tools/py/tests`, worktree on `PYTHONPATH`, `CROPSIM_NATIVE_EXE` = the fresh CLI) | see the final section |
| `cropsim run` coupled_potato_pcse40 / coupled_maize_pcse13 / coupled_spring_greenhouse | exit 0, empty stderr |
| Cross-process determinism (maize run twice, frames and `manifest.yield_coupling` compared) | identical |
| `git merge-tree` against current `main` (b8ba1a9) and against the v2.1 candidate (`worktree-agent-ac995e32760b47df4`) | both clean, no conflict |
| Goldens / baseline fixtures in the diff | none touched (only `tests/cpp/coupling/test_field_coupling.cpp` added) |

Note: the implementer's own log `out/logs/e5c6b_pytest.log` shows `1 failed, 433 passed`
(`test_all_data_is_lf_and_utf8`, CRLF in `model_profile.schema.json`). The committed blobs are LF (checked with
`git show`), so that was a working-copy artefact, not a defect of the commit. A first pytest run without `PYTHONPATH`
silently imports `cropsim_tools` from the **main** checkout (`E:\Paradicsom_fejlődés\software\tools\py`) and reads
main's schema. It then fails `test_schemas_are_valid_draft_7_and_catalog_matches_profile_ids` and skips 246 tests.
Anyone re-verifying must set `PYTHONPATH` to the worktree's `tools/py`.

Example results reproduced exactly as claimed: tomato drawn = Y = 1.200 m2/plant on the last day, 0 unplaced, maximum
enlargement ratio 3.02 over the run (2.0 at the end). Potato 128 d, 249.4 g DM/plant, offsets emergence -1, tuber
initiation 0, maturity 0. Maize 146 d, silking day 69, CERES 488 kernels (Andrade 476), 153.9 g DM/plant, unplaced leaf
area on days 1-58.

## Blocking issues

### B1. E5 enlarges sourced maize leaves 2x in length for seven weeks, including leaves that just appeared, and the docs deny it

* The cap is `kLeafAreaCapRatio x full_area_m2`, where `full_area_m2` is the **mature** blade area of the template
  (`field_yield_coupler.cpp`, caps in `advance()`; `yield_coupler.cpp:203`). It does not depend on the leaf's
  expansion stage. Water-filling by potential area fills the old leaves first. Once they are capped, the overflow goes
  to the youngest leaves until they also reach 4x their *mature* size.
* Maize run (reproduced): on days 10-58, **every** live leaf has `growth` = 2.00 (min = max = 2.00). Every blade,
  including one that appeared that day (architecture-only `growth` about 0.03-0.3), is drawn at twice the length of
  its mature blade. 74 of 146 days have a maximum ratio above 1.
* In the v2 maize template these blade sizes are **[M]**: rank profile `leaf_area_rank_peak_m2` 0.0855 m2 at rank
  13.8, width 4.5 [M maize-052 p7]; leaves 1-4 = 9.8 cm2 x rank [M maize-057 p3] (`data/crops/maize/maize.yaml`
  l. 329-361). The display therefore overrides sourced geometry. `docs/YIELD_COUPLING.md:140` claims "the template
  priors [E] are not changed, nothing sourced is rescaled". That holds for tomato, but not for maize.
* The underlying disagreement is real and worth reporting: WOFOST's early LAI per plant at 7.9 plants m-2 exceeds the
  [M] rank areas of the leaves v2 has produced. At day 58, v2 has 9 leaves at DVS 0.76 while Y has LAI 5.1. Hiding
  that gap by inflating sourced organs misrepresents the architecture. It also erases the visible leaf-expansion
  sequence during the period the app shows most.

Required fix (either is acceptable; record it as [D]):
1. Cap each leaf at `ratio x potential_area` (its current expansion stage), not `ratio x full_area`. The order of
   expansion is then kept, and the extra area becomes `unplaced`. Or
2. Cap at 1x for leaves whose size is [M] (maize rank profile), keeping 4x only where the template size is [E]
   (tomato, potato).

Under either option, correct the sentence in `YIELD_COUPLING.md` §5 and the leaf rule in the manifest. Add a test that
a leaf's drawn `growth` never exceeds its architecture-only `growth` times sqrt(cap). Tomato (max ratio 3.0) and
potato (max 3.80, `growth` up to 1.95, above 1 on 109/128 days) use [E] template leaf sizes. For them, 4x is a
defensible [D], and the tomato outcome (1.2 m2 drawn instead of 0.6) is an improvement.

### B2. The app attributes WOFOST potato/maize results to Vanthoor 2011

`YieldPanel.cs:98` always shows `YieldView.Honesty()`, which is the fixed text "Yield comes from the Vanthoor (2011)
model …" (`YieldView.cs:112`). The panel appears for any run with `yield_fw_har_g_plant`, so a loaded
`coupled_potato_pcse40.json` is labelled as Vanthoor. This misattributes provenance in the user interface (rule 3).
Make the text depend on `YieldProvenance.Model` (WOFOST 7.2, PCSE reference parameters [M-sw], not calibrated to a
cultivar), in EN and HU.

## Verification of the implementer's claims

### E5: is the 4x cap "the same constant" as the S v2 clamp?
Numerically yes, structurally no. `leaf_area.hpp:13` defines `constexpr double kLeafAreaCapRatio = 4.0`.
`resources_v2.cpp:282` uses a separate literal: `o.growth = std::sqrt(std::clamp(o.area / ..., 0., 4.))`. Nothing ties
them together, and `FieldOptions::leaf_area_cap_ratio = 4.0` (`field_yield_coupler.hpp:47`) is a third copy. The
semantics also differ. S v2 clamps only the **drawing**: its area itself is uncapped ("carbon x SLA, no cap by the B
blade", `resources_v2.cpp:273`), so S can report more area than it draws, with no "unplaced". E5 caps the area itself
and reports the excess. The comment at `leaf_area.hpp:11-12` ("lets leaf area exceed the blade by at most this ratio")
misdescribes S. Non-blocking, but use one shared constant and correct the comment.

### E5: is "unplaced" visible?
* Bundle JSON: yes. `frames[].yield.leaf_area.{value_m2_plant, y_m2_plant, unplaced_m2_plant,
  max_enlargement_area_ratio, cap_enlargement_area_ratio}` holds on every coupled day, and so do the per-pool
  `display.*_unplaced` values. Nothing is silently dropped.
* App: indirectly. The yield panel plots the Y area and the drawn area as two series (`YieldPanel.cs:100`), and
  `LeafAreaNote` appears when they differ by more than 5%. No table column or label says "unplaced".
* CLI `metrics --csv`, clipboard TSV and DOCX (`ReportWriter.cs:42`): **no**. They carry only `leaf_area_m2` (drawn),
  plus `yield_lai` in the CLI. Unplaced area can be derived from `yield_lai / n − leaf_area_m2`, but it is not
  reported. Non-blocking: add `yield_leaf_area_unplaced_m2_plant` to the flat metrics.
* Pre-emergence masking: `field_yield_coupling.cpp:307` forces `unplaced_m2_plant = 0` while
  `f.stage == Emerging`. Potato days 1-18 have Y LAI 0.144 (0.033 m2/plant) with no organ, so drawn + unplaced is not
  equal to Y. The `pre_emergence` flag explains it, but the app note on those days would claim "every leaf is already
  enlarged to 4 times …" when no leaf exists. Non-blocking.

### C6b: mass closure
The adapter recomputes the closure from the committed organs, independently of the coupler's bookkeeping
(`couple_field_yield`), and rejects the run above 1e-9. This is a real check. The coupler-side `closure` values are
tautological: unplaced is defined as Y minus the sum. Leaf, stem, root and storage DM close on every day of both runs.
Yield equals standalone WOFOST to 1e-12 (tested). "Other" organs (mother tuber, inflorescence, flower, coleoptile,
ear, tassel) carry 0 g, so nothing is counted twice. The cob carries no mass, and all of WSO is on the kernels
(0.315 g/kernel at maturity, plausible for G3 5.6-10.5 mg/d). The ear-versus-grain split follows the C5 §1.2 gap and
is stated as [D].

### C6b: anchors (rule 4)
* Potato: tubers have a stolon parent, start and end z below 0, and the stolon end is below 0 (tested). The tuber
  count equals the template. In the reproduced run, tuber tops are at -0.15 m with a 2.7 cm radius, so the sphere stays
  below ground.
* Maize: exactly one ear; tassel rank minus ear rank = `ear_node_offset_from_top` (tested); the kernels hang on the
  ear; the kernel count is never below 1.
* Topology test: ids, parents, types, birth days and end points equal an architecture-only B v2 run with the same
  overrides, over more than 1000 organ-days per crop. This is the right test.

### C6b: timing (offsets of 1 day or less)
Reproduced: potato emergence -1, tuber initiation 0, maturity 0; maize 0/0/0. Both the plan offsets and the actual
architecture event days are tested. The clock `max(0, min(T,35) − base)/(20 − base)` is **duplicated** from
`development_v2.cpp` inside the coupler library. If anyone changes the v2 clock, the plan drifts silently, and only the
±1 test would catch it. Non-blocking: expose the rate from one place. In coupled runs the `flowering_threshold` and
`physiological_maturity` events still carry `clock_conf: "E"`, although they are now set from Y ([D]/[M-sw]). That is
minor.

### Kernel rule: CERES with G2 = 697 [E]
* Form and constants agree with maize-095 p. 86 (GPP = G2 (PSKER−195)/(1213.2+PSKER−195), window = 170 °C d at base 8,
  barrenness 0.55 G2).
* **G2 should stay [E]. Make it [M] only with a matching cultivar.** The PCSE case-13 grain-maize parameter set names
  no variety, and no Table 3.4 hybrid (US Corn Belt / tropical, 1986) corresponds to it. Assigning B73 × MO17 (730) or
  any other hybrid would be false precision. The value needs correcting, though: the "560-834" range comes from the
  map's summary, but `maize-095.params.csv` holds 21 printed G2 values, including the tropical hybrids **H610 520** and
  **PIO X 304C 550** (p. 62). The true range is 520-834. The mean of the 21 values is 699 and the median 710. Restate
  697 as "≈ mean of the 21 Table 3.4 values (699)", or use 699. Also report the inconsistency in the maize-095 map
  summary to the mapping owner.
* **The 3.4/5.0 rationale is wrong.** CERES CARBO (`PCARB = 5.0·PAR/PLANTS·(1−e^{−0.65 LAI})`, maize-095 p. 90) is
  already a net dry-matter production. CERES has no separate respiration, so it is the same kind of quantity as WOFOST
  DMI. The factor 3.4/5.0 converts the supply to the older RUE basis on which 195 and 1213.2 were fitted (map note l.
  79). Omitting it raises PSKER by 47%: 3027 instead of 2058 mg plant-1 d-1, which gives 488 instead of **422**
  kernels. Non-blocking, because the result is display-only and both values lie within the G2/barrenness window.
  Either apply the factor, or keep the [D] but state the real reason (an untested basis mismatch) and report both
  values.
* Andrade is selectable (`yield.kernel_rule`), and both rules are always computed and reported in
  `timing.kernel_rule` (tested). Andrade's PGR is a shoot growth rate, while the code uses total DMI including roots.
  This is minor: mention it.
* `ceres_ears_per_plant` is computed but not applied; the single-ear anchor wins. That is fine, but say so in the
  manifest.

### Potato tuber DMC (potato-031)
Checked against the PDF (Haverkort et al. 2015, physical p. 8, Eq. 4): "Tdmc = a × HI + 11% … a … between 6 (15.5%) and
20 (26%) … a = 15 … (15×0.75)+11 = 22.25%". The code (0.11 + 0.15·HI, cap 0.26) reproduces the worked example. The
paper's wording "per 0.01 HI" contradicts its own arithmetic. The code follows the arithmetic, which is correct. The
cap of 26% is the top of the printed 16-26% maturity range used as a bound. It is [D]-use of an [M] range, and with
a = 15 it never binds unless HI > 1. HI = TWSO/TAGP is reasonable; the paper's HI runs to 0.75 at crop end.

### Profiles, schema, CLI and Unity
* Schema: both ids are in the enum and in `x-cropsim-profiles` (`versions: [2]`, `variant: B`). `run_spec_v2`
  accepts `kernel_rule`, `kernel_g2` and `leaf_area_cap_ratio`. `config.cpp` now checks `versions` for every profile;
  all 10 profiles carry `versions`, so this is safe.
* CLI: `cmd_simulation.cpp` resolves `daily_field_weather_file`, `yield.params` and `yield.soil` relative to the spec.
  The three examples run.
* Unity (inspected, not compiled): no syntax or type errors found. `ProfileVersion` precedence is correct, and the
  constants and arrays are well-formed. Functional gaps (non-blocking apart from B2):
  - The new ids are offered only when the draft is already coupled (`ScenarioEditorPanel.cs:127/147`), and the only
    coupled draft the app can create is the tomato greenhouse example. Choosing "WOFOST potato" there keeps the tomato
    template, hourly weather and Vanthoor yield block, and the core then rejects the run. `SetProfile`
    (`ScenarioModel.cs:224`) needs a crop/profile consistency check.
  - `BuildScript.cs:59` bundles only `coupled_spring_greenhouse.json`. The potato and maize examples and their WOFOST
    forcing and parameters are not in a player build.
  - The validation message still says "/yield requires /hourly_weather_file" for field profiles.
  - No EditMode test covers the new profiles.

### Other defects (non-blocking)
* `yield.leaf_area_cap_ratio` (schema, minimum 1) reaches the field allocator, but the drawing clamp
  (`field_yield_coupling.cpp:217`) and the reported `cap_enlargement_area_ratio` (l. 309) use the constant 4. With a
  value above 4, the mesh shows less area than is reported as placed. The tomato coupler ignores the key entirely.
  Use the option everywhere, or drop it from the schema.
* Tuber share: when a new tuber appears it enters at the smallest existing weight. Because WSO is redistributed each
  day, existing tubers can lose mass that day. This is cosmetic.

## Missing documentation
* `docs/PRODUCT_PLAN.md`: E5 and C6 (C6b) are not updated (status, results, open items).
* `docs/SINGLE_PLANT_CONTRACT_V1.md:35` still says the yield profiles "are tomato-only". It lists neither the C6a
  standalone nor the C6b coupled WOFOST profiles.
* `YIELD_COUPLING.md` §5: see B1. §6 should give the G2 range and basis correctly and state the real 3.4/5.0 reason.

## Interaction with the v2.1 candidate (`worktree-agent-ac995e32760b47df4`)
* No file overlap. v2.1 touches `development_v2.cpp`, `resources_v2.cpp`, potato and tomato templates, baseline
  hashes and plausibility tests; this branch touches none of them. `git merge-tree` is clean.
* Potato with 3 stems per seed tuber. The coupler keeps working, because it shares Y pools over whatever organs exist:
  - n = 4.4 plants m-2 is a hill (seed tuber) density, which matches one drawn seed tuber with 3 stems. If v2.1 ever
    redefines "plant" as a stem, the per-plant flux would be 3x too high.
  - v2.1 scales each blade by 1/sqrt(3) and creates 3x the leaves. The total 4x capacity (Σ 4·full_area) is about the
    same, so potato unplaced should stay near 0. The test `check_area(potato_run(), false) == 0.0` is tight (max
    ratio is already 3.80) and may start failing after re-baselining; that would be a real signal, not a test bug.
  - The tuber count still comes from the template (12) through one stolon per tuber, so the anchor test holds.
  - Stolons now start at the stem bases: the tuber anchors are unaffected.
* Fragile coupling points to watch when v2.1 or a later version changes the v2 internals:
  - the duplicated development clock (`dev_rate`, germination reference) in `field_yield_coupler.cpp`;
  - the duplicated blade-area formula `hypot·width·0.65` (three copies);
  - the 4x literal in `resources_v2.cpp:282` versus `kLeafAreaCapRatio`;
  - the `id == index+1` organ lookup for `prev_dry_g`.
  The topology test compares against an architecture-only run on the same code, so it stays valid after v2.1.
* After both merge, the C6b examples will change (more potato leaves). The C6b tests use relative checks and contain no
  hashes, so no golden needs updating, but the YIELD_COUPLING §6 example numbers will need refreshing.

## Required before merge
1. B1: stage-aware or provenance-aware leaf cap, plus a test; correct the "nothing sourced is rescaled" sentence.
2. B2: model-specific honesty text in the yield panel.
Strongly recommended in the same pass: G2 range and basis wording, the 3.4/5.0 rationale, one shared cap constant, an
unplaced-area metric in CSV/TSV/DOCX, the PRODUCT_PLAN and contract updates, and the Unity crop/profile guard.

## pytest
Rerun with `PYTHONPATH=<worktree>/tools/py` and `CROPSIM_NATIVE_EXE=<fresh CLI>`: **428 passed, 19 skipped, 0 failed**
(352 s). The implementer reported 434 passed. The difference is in the skips: environment-gated W4 package and
installed-binary tests. No test fails.
