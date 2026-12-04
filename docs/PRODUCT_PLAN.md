# CropSim 1.0 — product plan

Status: **draft for user approval** · 2026-12-03 · author: Claude Opus (planning) · supersedes nothing; sits *above*
`SINGLE_PLANT_PLAN.md` and the W4 roadmap as the delivery objective they serve.

## 0. Why this plan exists

The original brief (fractal crop sim, Unity + C++, daily step, menus, charts, DOCX, LiDAR view, sci-fi video) was
largely delivered in Waves 0–3/5. Wave 4 then spent most effort on a separate Twiggy Red BIO model and validation
gates that ended in held/failed outcomes, and the last prepared step (W4-89–96 "labs") would add two more isolated
UIs. Nothing defined *what the app is for*, so nothing defined *done*.

User decision 2026-12-03: CropSim must be useful for **all four** purposes, implemented in parallel:

| Use | Who uses it | What "useful" means |
|---|---|---|
| U1 Synthetic LiDAR dataset | phenotyping / ML researchers | labelled organ-level point clouds at scale, checked against real data |
| U2 Teaching / demo | students, talks, the user | one coherent app; change input → see plant + numbers respond; video; EN/HU |
| U3 Methods paper | reviewers, community | Q1 paper: provenance-tracked FSPM + virtual LiDAR + honest evaluation |
| U4 Yield / decision support | agronomists | season yield under scenarios from *established, published-validated* crop models |

## 1. What exists (reuse, don't rebuild)

- Single-plant app (Mono + IL2CPP players): tomato/maize/potato × F/B/S, daily playback, A/B comparison, organ
  inspector, forcing + management editors, DOCX EN/HU, TSV, OBJ/glTF, TLS scan with per-point organ ID + class,
  point-cloud view, off-screen NVENC video. CLI `cropsim run|metrics|mesh|scan`.
- Research mode (player `061f513`, producer `93eee1d`): Twiggy Red W4 whole-plant / controlled, 80 DAT, compare, export.
- Bounded modules: derived-fruit (W4-81–84), prescribed architecture (W4-85–88). Verified, uncoupled.
- Evidence: 268 mapped papers; public tomato datasets (Hoogstraten, Axiany, 4TU dwarf, Leuven) already extracted;
  **Pheno4D** (daily maize + tomato labelled point clouds, addendum P01) and **TomatoWUR** (annotated tomato, P02) mapped
  but never used for evaluation. TOMGRO (tomato-017), Heuvelink TOMSIM evaluation (tomato-018), Fink 2023 dynamic tomato
  model comparison (M01) mapped.

## 2. Key decisions [D]

1. **One app, one release.** Research mode folds into the main app as a model profile, not a second product.
2. **W4-89–96 lab plans are shelved** (kept on record, not executed). Fruit/architecture modules surface only where a
   track below needs them.
3. **Scientific holds stay recorded but stop gating delivery.** Every output keeps its provenance label; the app never
   claims more than its evidence.
4. **Yield comes from established models, not the held BIO design.** Implement published crop-level tomato models
   (reduced TOMGRO / TOMSIM / Vanthoor family) as variant **Y**. Credibility = reproduce the published model's own
   simulation results (verification) + calibrate/test on public data with an explicit train/test split. Calibration is
   allowed, labelled `[C]` (calibrated) with its dataset; the earlier "no fitting" stance applied to the BIO
   reconstruction only.
5. **Pheno4D/TomatoWUR are held out** from any parameter tuning: they are the independent architecture/realism test.
6. **Process:** four tracks, each one Sonnet coordinator with owned paths; Opus only for this plan and one review per
   milestone. Each milestone ends in something the user can open (an exe, a dataset folder, a report page) — no
   receipt-only milestones.

## 3. Tracks (run in parallel)

### Track A — Synthetic LiDAR dataset (native + Python; no Unity)
Owns: `cli/dataset*`, `core/observe/**` (scanner), `tools/dataset/**`, `examples/dataset/**`.
- A1 `cropsim dataset CONFIG`: sweep crop × variant × scenario × seed × day × scanner set → PLY/LAZ with per-point
  semantic class + organ instance ID + day; per-sample JSON ground truth (organ counts, leaf area, height, fruit count);
  dataset manifest, hashes, deterministic splits. Parallel across 24 cores.
- A2 Scanner realism: multi-view TLS + laser-triangulation profile matching Pheno4D's sensor; noise/dropout/density
  models from the addendum sensing corpus; mixed-pixel/edge effects.
- A3 Realism check vs Pheno4D + TomatoWUR: point-density, organ-size and per-day trait distributions (domain-gap report).
- A4 Sim-to-real baseline: train a standard segmenter (e.g. PointNet++/DGCNN) on synthetic only and on synthetic + few
  real, test on Pheno4D real. This is the headline number for U1 and U3.
- **Accept:** one command builds ≥10k labelled clouds for 3 crops; validator passes; A3/A4 report page exists.

### Track B — The app (Unity; the single Unity/GPU/build lane)
Owns: `unity/**`, player build scripts, release packaging.
- B1 Merge Research mode into the main shell; one crop/model/scenario picker; Y variant slot ready for Track C.
- B2 Guided lessons: 6–8 preset contrasts (temperature, light, water/N, pruning/topping, determinate vs indeterminate,
  tomato vs maize vs potato) with a short explanation panel and fixed camera paths.
- B3 Presentation: yield & fruit panel (from Y), complete HU translation, one-click sci-fi video per lesson, advanced
  controls collapsed behind "Expert".
- B4 Release: single ZIP/installer, first-run welcome, the product acceptance demo (§4) automated in batch mode.
- **Accept:** §4 gate G1 runs unattended and passes.

### Track C — Yield model Y (native C++ + Python verification)
Owns: `core/models/yield/**`, `data/params/yield/**`, `research/yield/**`, `examples/yield/**`.
- C1 Model choice memo (short, Opus): which published model(s) and which published simulation results to reproduce
  (use M01 Fink 2023 comparison and its code/data if public; TOMGRO tomato-017; TOMSIM tomato-018).
- C2 Implement Y for tomato, daily step, weather-driven (temperature, radiation, CO₂); reproduce published curves.
- C3 Couple Y → architecture: Y supplies daily dry-matter partitioning and fruit growth; the plant's trusses/fruit
  sizes in the 3D view follow it (flower/yield anchors preserved).
- C4 Calibrate on part of the public tomato data, test on the rest; scenario library with real weather (greenhouse
  climate + Hungarian field season).
- C5 Potato and maize yield-model choice memo (Opus), same rigour as C1.
- C6 Implement, verify and couple potato/maize Y to their architectures (tubers on stolon tips; ear ~5 leaves below
  tassel); calibrate/test on public field data with Hungarian weather scenarios.
- **Status note 2026-12-04 (C6b / E5, branch `worktree-agent-a653b66ed4ed14b13`, after independent review `docs/science/E5_C6B_REVIEW.md`):**
  WOFOST potato and maize are coupled to the v2 architectures (profiles `yield-wofost-*-architecture`, examples
  `examples/yield/coupled_{potato_pcse40,maize_pcse13}.json`); yield equals standalone WOFOST, anchors and topology are
  tested. E5: the drawn leaf area is Y's own leaf area; the 4x cap [D] applies only to [E]-sized leaves (tomato, potato);
  sourced [M] maize leaf sizes are never enlarged, so 86-98% of Y's maize leaf area is unplaced on days 20-58 (25% of
  the season's area-days; reported, not hidden). Unplaced area is in CSV/TSV/DOCX. The app attributes the model per run
  (Vanthoor 2011 vs WOFOST 7.2). Open: v2 maize seedling-sink hook; G1/calibration (C4) not started for these crops.
- **Accept:** published-curve reproduction within stated tolerance; held-out error reported; Y selectable in app.

### Track D — Methods paper (writing; uses q1-* workflow)
Owns: `paper/**` (new, outside the software repo or as `software/paper/`).
- D1 Now: framing, outline, methods for the provenance system, F/B/S architecture, scanner. Target journal chosen.
- D2 Figures/tables pulled automatically from A3/A4 and C2/C4 outputs (reproducible scripts).
- D3 Full draft → q1 integrity gates → submission package.
- **Accept:** draft passes citation/placeholder/statistics gates with all numbers traceable to artifacts.

### Track E — Baseline model plausibility (added 2026-12-04)
Owns: `core/src/sim/*_v2*`, crop templates under `data/`, `tests/plausibility/**`, `examples/plausibility/**`.
Source: `docs/science/BASELINE_MODEL_AUDIT.md` (S budget, seedling/internode growth, potato axis, leaf lifespan).
- E1 Sourced plausibility benchmarks as automated tests, each tagged independent / in-sample / calibrated.
- E2 Reduced dry-matter model S v2 as a genuine source/sink model (v1 kept for old runs).
- E3 Architecture growth fixes (gradual elongation, first-leaf lag, potato sympodia, thermal-time leaf lifespan).
- E4 Deliberate re-baseline with change log; dataset, lessons and packages regenerated.
- E5 Reconcile Y leaf area (LAI-based) with displayed architecture leaf area.
- **Accept:** independent benchmark count reported first; no tuned value presented as sourced; two independent reviews.

### Dependencies
A, C, D1 start immediately and independently. B1–B2 start immediately; B3 consumes C3. D2 consumes A3/A4/C2/C4.
E gates G1/G2 (app and dataset must use the fixed models). C5 → C6; E4 → C6, E5.
Unity builds: only Track B. Native heavy builds: at most one per track, ≤4 compile threads each.

## 4. Product acceptance (what "done" means for 1.0)

- **G1 App demo:** unzip → launch → pick tomato, scenario "greenhouse spring", model Y+B → run to season end →
  see plant with trusses/fruit and cumulative yield curve → compare with a cooler scenario → export HU DOCX + video.
  Same flow for maize and potato (architecture models; Y where available). Automated in `-batchmode`, unattended.
- **G2 Dataset:** `cropsim dataset examples/dataset/v1.json` produces the published dataset; domain-gap + sim-to-real
  report reproduces.
- **G3 Yield:** Y reproduces the chosen published simulation results; held-out public-data error is reported, not hidden.
- **G4 Paper:** submission-ready manuscript referencing G2/G3 artifacts.

## 5. Honesty rules carried forward
Labels [M]/[E]/[D]/[?] plus new [C] calibrated. App, dataset cards and paper state: architecture is literature-derived
and checked against Pheno4D/TomatoWUR; yield comes from model Y with its reproduction and held-out error; the W4 BIO
model remains an unvalidated research profile. Never present synthetic data as measured.

## 6. Shelved / preserved
W4-89–96 (lab prompts, plan `W4_RESEARCH_LABS_PLAN.md`), W4-30/31/32/35/68/69 BIO holds, depth-6 campaigns, Project 2.
All files, worktrees, packages and receipts stay untouched.

## 7. Status

Status note, 2026-12-04 evening (main at f06fe79; sections 0 to 6 unchanged; previous version archived in
`plan_history/PRODUCT_PLAN_2026-12-04_pre-schedule.md`). Source: `docs/roadmap-status.json` plus a branch check.

- **Accepted milestones:** A1 to A4, B1 to B4 (release 1.0.0), C1, C3 to C5, D1, E1 to E4, G1.
- **Integration:** branch `integ` (0cd9781) holds main plus ten fix branches (core, CLI, C API, plausibility harness,
  yield, release 1.0.1, v2.3 geometry, v2.4 temperature, training harness with the v4 prerequisites, dataset). An
  independent Opus review of `integ`, `c2-diag`, `c6-heldout` and `a57-v3` and a Unity EditMode check are running.
- **Active work:** A5 (dataset v3 interim result, synthetic test only; dataset v4 and the pre-registered 70-row
  matrix wait for the merge and the history rewrite), B5 (release 1.0.1: rc3 built, needs the final build and the
  user's go-ahead), C2 and G3 (17/24 within tolerance; diagnosis on `c2-diag` recommends acceptance with restated
  wording), C6 (C6b coupling merged on main; held-out error by water regime on `c6-heldout`; CHUK 1999 exclusion pending
  the primary paper), D2, E5 (mostly delivered with C6b; maize leaf-area placement open), E6 (v2.3/v2.4 under review),
  GSA of the tomato yield model (branch `gsa`).
- **Open items:** G2 and G4; D3; the H3 ablation now runs on v4 as G-L/G-LD (the separate A5.5 v1-plant caches are
  superseded); 89 documented plausibility failures of version 2; 70 provenance offenders (allow-listed, non-growing
  ceiling); literature integrity (187 page candidates, 1,389 rows not text-verifiable, 109 missing core papers, 5
  class A). Project 2 stays preserved and is not a release dependency.

## 8. Execution schedule (2026-12-04)

The parallel schedule is `EXECUTION_SCHEDULE.md`. Summary:

- **Critical path:** review → must-fixes → merge `integ` and the accepted branches to main → history rewrite (freeze) →
  release 1.0.1 final build and publish (user go-ahead) → dataset v4 with G-L/G-LD → caches, preflight, pilot →
  70-row matrix (one GPU job, never stopped at budget) → events 11 and 12 → report and `make_all --regen` → D3.
- **Lanes:** CPU-A heavy generation (40 workers, exclusive), CPU-B analysis (12 to 20), CPU-C literature (4 to 16),
  CPU-D builds/tests (4 compile threads per build, at most two builds), one GPU queue (about 20 h, 13.8 h of it the
  pre-registered Track A block), an Opus lane, a user-decision lane.
- **Rules [D]:** `integ` stays read-only during the review; nothing that records a commit SHA (dataset, caches, run
  hashes, GSA outputs) is produced between the merge and the end of the rewrite repair; model, scanner, label and
  harness behaviour are frozen from v4 generation to event 12, and later model work lands as a new model version.
- **Now (before the merge):** the v4 dry run on a mini dataset with stand-in held-out sets (fills the idle GPU), disk
  archiving for v4, literature integrity work, C6 primary papers and rainfed-data search, design memos (E5 remainder,
  maintenance respiration, indeterminate sympodial graph), small backlog fixes on branches off `integ`, the GSA
  extension to potato and maize, and paper methods drafting.
- **Roadmap edits** are listed in `EXECUTION_SCHEDULE.md` §7 and applied on main after the merge.
