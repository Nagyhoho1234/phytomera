# CropSim execution schedule (2026-12-04, evening)

Status: plan · written 2026-12-04 19:30 by Claude Opus (planning) · companion to `PRODUCT_PLAN.md` §8.
Scope: everything left before G2, G4 and release 1.0.1, plus off-path work that can fill idle CPU and GPU time.
This document changes no code, data or roadmap file. Times are estimates [E] unless a measured source is named.

Scratch root for heavy I/O: `C:/cropsim_work` (NVMe). Archive root: `E:` (USB HDD; copy only, never compute there).
Paths below are repo-relative unless they start with the scratch root. `<wt>` = a new worktree under the scratch root.

## 0. Ground truth this schedule rests on (checked 2026-12-04 19:25)

- `main` f06fe79. `integ` 0cd9781 = main + core-fix, cli-fix, capi-fix, harness-fix, yield-fix, rel101, v23-geom,
  v24-temp, a5-harness-fix, dataset-fix2 (and main's f06fe79). `gsa`, `yield-fix` and `rel101` are ancestors of `integ`.
- Not in `integ`: `c2-diag` (2 commits, `docs/science/C2_TOLERANCE_DIAGNOSIS.md` + GreenLight reference run),
  `c6-heldout` (2 commits, `docs/science/C6_HELDOUT_BY_REGIME.md`, CHUK 1999 exclusion, potato refit/profile),
  `a57-v3` (1 commit, `docs/dataset/A57_V3_REPORT.md` + plan log line). The GSA results are untracked in the `gsa`
  worktree (`examples/yield/gsa/`).
- **C6b and most of E5 are already on main** (1a4d236 via the E5/C6B review, `docs/science/E5_C6B_REVIEW.md`): WOFOST
  potato/maize coupled to the v2 architectures with anchors tested; drawn leaf area = Y's own leaf area. Open part of E5:
  86-98 % of Y's maize leaf area is unplaced on days 20-58 (sourced [M] maize leaf sizes are never enlarged), and the v2
  maize seedling-sink hook. The roadmap still shows E5 `planned`; corrected after the merge (§7).
- **The v4 harness prerequisites of TRACK_A §12.6 step 1 are in `integ`** (a5-harness-fix 395168f: `alt_class`,
  alias-aware strata, weights, crossed cells, voxel-once, `freeze_checkpoints.py`, `heldout_eval.py`,
  `external_eval.py`, `run_v4_queue.py` S1-S8; dataset-fix2: 27-byte PLY with flags/`alt_class`, validator,
  `sealed_guard.py`). No v4 dataset config exists yet (`examples/dataset/` holds v1, v2, smoke, smoke_v2).
- **A5.5 v1-plant caches are superseded.** TRACK_A §11.9/§12.6 replace them with ablation datasets G-L and G-LD, made by
  the *v4 generator* with model version 1 forced and with v4 seeds, splits, days and scene. A cache built now from v1
  models would not match the v4 scene and could not be used for H3. G-L/G-LD are therefore part of the v4 generation
  step (CP7); only a small dry-run copy is built now (X1).
- Dataset v3: 59,897 samples, 6.09 G points (manifest). At 27 bytes/point v4 needs about 165 GB plus G-L, G-LD and
  caches; C: has 539 GB free. Archiving v1/v2 caches to E: (X0) is a v4 prerequisite.
- Dataset scenarios are chamber-only (`examples/dataset/v2.json`), so the Hungarian-weather DST bug (M1) does not
  touch v4 and need not block it.
- GPU idle at 19:25 (0 %, 2 GB used) apart from the in-flight Unity EditMode check.

## 1. Lanes

| Lane | Capacity | Rule |
|---|---|---|
| **CPU-A** heavy generation | up to 40 workers | dataset v4 / G-L / G-LD, caches, gap report. Exclusive while it runs: other CPU lanes drop to 4 workers. |
| **CPU-B** analysis | 12-20 workers | GSA, determinism sweep, C6 runs, `make_all --regen`. |
| **CPU-C** literature | 4-16 workers | OCR/vision pre-extraction for unverifiable rows, `check_maps.py`. Outside the software repo; unaffected by the history rewrite. |
| **CPU-D** builds/tests | 4 compile threads per native build, at most 2 builds at once; pytest at 8 workers | must-fixes, merge verification, backlog branches. |
| **GPU** | 1 job | ordered queue in §3. Unity batch jobs run without `-nographics`; recording via RenderTexture, AsyncGPUReadback and the LGPL ffmpeg (NVENC). Training under strict determinism. |
| **Opus** | review, planning, literature mapping, paper prose | no code edits; reads worktrees read-only. |
| **User** | decisions only | §6. |

Total CPU target: 40-44 workers across lanes. Data-loader threads of a GPU training job count as 8.

## 2. Task register

Columns: **Start** = NOW (may start before the merge, never edits `integ`), MERGE (after CP3), REWRITE (after CP5),
V4 (after the v4 dataset), MATRIX (after CP11). **Own** = owned paths / worktree. W = CPU workers.

### 2.1 Critical path

| Id | Task | Model | Depends on | Own | W / GPU | Wall | Accept | Start |
|---|---|---|---|---|---|---|---|---|
| CP1 | Independent review of `integ` 0cd9781, `c2-diag`, `c6-heldout`, `a57-v3`; includes the tri-scanner NN-spacing question (0.020 mm) and the C2/G3 wording | Opus | - | read-only | 4 (tests) | in flight, ~3 h | written verdict per branch with must-fix list | running |
| CP1u | Unity compile + EditMode on `integ` | Sonnet | - | `integ_unity_build` scratch | GPU | in flight, ~0.5 h | 0 compile errors, EditMode green | running |
| CP2 | Must-fix items from CP1, each on its own fix branch off `integ` (never commit to `integ` directly until CP1 is closed) | Sonnet ×N | CP1 | `<wt>/mf-<n>`; disjoint paths per item | 4 threads/build, ≤2 builds | 2-5 h | each fix has a test; reviewer re-checks only the fixed findings | after CP1 |
| CP3 | Merge must-fixes into `integ`; merge `integ`, `c2-diag`, `c6-heldout`, `a57-v3`, GSA results commit, and the NOW branches that are ready (X1 config, M1-M3) into `main`; full verification; push | Sonnet | CP2, CP1u | `main` | 16 (ctest -j4, pytest -n 8) + GPU 0.5 h | 2-3 h | goldens, ctest, pytest, ILA headline (with the 15/30 vs 27/34 explanation), PCSE 24/24, probe, EditMode, `roadmap.html --check` | after CP2 |
| CP3r | Roadmap update (§7 list), regenerated `roadmap.html` | Sonnet | CP3 | `docs/roadmap-status.json`, `docs/roadmap.html` | 1 | 0.3 h | `--check` passes | after CP3 |
| CP4 | History rewrite (§5): census of all worktrees, commit or archive dirty ones, fresh mirror on C:, `git filter-repo` with replace-text + message callback, audit scan, force-push `main` + tags | Sonnet, Opus audit | CP3r | whole repo (**freeze**) | 4 | 2 h | zero hits for the account name and absolute local paths in `git log -p --all` and all messages; tag `v1.0.0` re-pointed | after CP3r |
| CP5 | Post-rewrite repair: re-pin derived_fruit, development_topology and model_correction revision pins via the commit map; run their evidence verifiers; add `docs/HISTORY_REWRITE_MAP.md` (old→new for every SHA cited in docs); reset or re-create worktrees; prune stale ones | Sonnet | CP4 | pinned manifests under `examples/research/**`, `docs/HISTORY_REWRITE_MAP.md` | 8 | 1.5 h | every evidence verifier passes on new SHAs or has a dated erratum; `git worktree list` clean | after CP4 |
| CP6 | Release 1.0.1 final build from the rewritten rc3 source (default: rewritten `rel101` tip, see U2), verify ZIP (notices, no PDB, no private strings), publish after U1, confirm v1.0.0 ZIP asset is gone, bump Zenodo version | Sonnet | CP5, U1, U2 | release packaging, `docs/RELEASE_1.0.1.md` | GPU 1 h + 4 W | 1.5 h + user | ZIP hash recorded; string scan clean; G1 batch demo passes on the final ZIP | REWRITE |
| CP7 | Dataset v4 (new `examples/dataset/v4.json` from X1), G-L (v1 forced, v1 scanner spacing) and G-LD (v1 forced, v4 matched scanner) with the release-grade validator; v4 gap report on plants 1-4 (not a look) | Sonnet (Track A coordinator) | CP5, X0 | `examples/dataset/v4*.json`, scratch `dataset-v4`, `dataset-v4-gl`, `dataset-v4-gld` | 40 | 4-6 h (v3 wall not recorded; record it) | validator pass, 11.3 class gate pass (else S1 stop), manifests hashed and committed | REWRITE |
| CP8 | Caches: v4 main, v4 `keep`, G-L stem, G-L leaf, G-LD, real plants; frozen validation selection; per-arm leakage audit; preflight per crop | Sonnet | CP7 | scratch `ml-cache-v4*` | 40, then GPU 0.5 h | 2 h | preflight exit 0 for both crops; leakage audit pass | V4 |
| CP9 | Pilot (11.5) + schedule check; commit `tools/ml/config_a5_v4.json` and `expected_matrix_v4.json` (70 rows); ETA gate S4 | Sonnet | CP8 | `tools/ml/config_a5_v4.json`, expected matrix | GPU 1.5 h | 1.5 h | valid pilot curves; tomato ETA ≤ 900 min or S4 diagonal rule applied | V4 |
| CP10 | Matrix: tomato then maize, one GPU job, `run_v4_queue.py` S1-S8 (no stop at budget, no outcome-based change) | Sonnet | CP9 | scratch `a57_v4` | GPU ~10.5 h, 8 W loaders | 10.5 h | all 66 trained rows + 4 T0 present or `diverged` | V4 |
| CP11 | Matrix validation, synthetic-test report, `freeze_checkpoints`, commit manifest SHA | Sonnet | CP10 | `docs/dataset/A57_V4_REPORT.md` | GPU 0.3 h | 0.5 h | expected-matrix check COMPLETE | MATRIX |
| CP12 | Event 11 then event 12 in one queued job (HR3D seal opened once) | Sonnet; Opus witnesses the log | CP11 | look log, external cohort outputs | GPU 1 h | 1 h | one look-log entry per event; S7/S8 respected | MATRIX |
| CP13 | Final v4 report wording (11.2, 12.5), `paper make_all --regen`, placeholders filled | Sonnet scripts, Opus text | CP12, X6b, X4 | `paper/` (project root, outside the software repo), `docs/dataset/A57_V4_REPORT.md` | 8 | 3 h | placeholder scan 0; every number traced to an artifact hash | MATRIX |
| CP14 | D3 package: q1 gates (citation, placeholder, statistics, figure audit), licence statements (code Apache-2.0, data/docs CC BY 4.0, DROPS-derived CC BY-SA), submission files | Opus | CP13 | `paper/` | 2 | 4 h | gates pass; G4 candidate | MATRIX |

### 2.2 Off the critical path

| Id | Task | Model | Depends on | Own | W / GPU | Wall | Accept | Start |
|---|---|---|---|---|---|---|---|---|
| X0 | Disk budget for v4: copy `ml-cache-v1`, `ml-cache-v2`, `a57pilot_out`, old smoke/scratch dirs to E: with SHA-256 lists, verify, then delete from C:; keep `dataset-v3` and `ml-cache-v3` until CP11 | Sonnet | - | scratch root, E: archive | I/O only (1) | 3-6 h (USB-bound) | ≥ 350 GB free on C: before CP7 | NOW |
| X1 | **v4 dry run (replaces the A5.5 question).** Detached worktree at `integ` 0cd9781 (read-only base); draft `examples/dataset/v4.json`, `v4_gl.json`, `v4_gld.json` on a new branch `a5-v4-config`; generate a 1-2 % mini v4 + mini G-L/G-LD; build mini caches; run the full `run_v4_queue.py` sequence at a tiny step budget on synthetic stand-ins for held-out/sealed sets with the real loaders patched to raise; time eval and throughput under strict determinism | Sonnet | - (rebased after CP2 if harness files change) | `<wt>/v4dry`, branch `a5-v4-config` (config files only); scratch `v4dry/` | 12 W, then GPU 1.5 h | 3 h | queue completes all 70 row keys, freeze + event-11/12 drivers run on stand-ins, loaders never touch real held-out files (guard log), measured s/step under determinism replaces the 0.53 estimate in CP9's ETA | NOW |
| X2 | C2/G3 decision: accept with the restated wording of `C2_TOLERANCE_DIAGNOSIS.md` §5/§6.3 if CP1 agrees | Opus (in CP1) | CP1 | roadmap text only (applied in CP3r) | 0 | in CP1 | reviewer verdict recorded | NOW (in CP1) |
| X3 | C6 primary papers: retrieve De Temmerman et al. 2002 (Eur. J. Agron. 17; Sutton Bonington 1999 companion) and the CHFI 1998-99 primary reports through the NOW suite only; verify identity; map the UWAH/tuber growth values; turn the CHUK 1999 exclusion from [D] into [M] or reverse it | Opus | - | `literature/` (project root), new map ids | 1 (network) | 3 h | maps with physical-page citations; exclusion decision documented in `C6_HELDOUT_BY_REGIME.md` follow-up | NOW (mapping); doc edit REWRITE |
| X3b | True-rainfed public data search (potato, maize; CC-compatible) and a short adoption memo | Opus | - | `literature/` | 1 | 3 h | ≥1 candidate with licence + case count, or a documented null | NOW |
| X4 | C6 rerun after X3 (only if the exclusion changes): held-out tables by regime | Sonnet | X3, CP5 | `research/yield/wofost/**`, `examples/yield/wofost/**` | 12 | 1 h | PCSE 24/24 still pass; one guarded held-out access logged | REWRITE |
| X5 | E5 remainder: Opus design memo now (maize unplaced leaf area: options and sourced limits; seedling-sink hook); Sonnet implementation as a **new model version**, never altering v2.4 behaviour used by v4 | Opus, then Sonnet | memo: -; code: CP7 started | memo `docs/science/E5_REMAINDER_DESIGN.md`; code `core/src/sim/*_v2*` on branch `e5-rem` | 4 | memo 2 h; code 4 h | anchors preserved; unplaced share reported per day; v4 goldens unchanged | memo NOW; code V4 |
| X6a | GSA extension to potato and maize (WOFOST Morris + Sobol), code and smoke | Sonnet | - | `research/yield/gsa/**` on branch `gsa-ext` off `integ` 0cd9781 | 2 (smoke) | 3 h | smoke Morris on both crops; deterministic seeds | NOW |
| X6b | GSA production rerun on rewritten main: tomato (Vanthoor) + potato + maize | Sonnet | CP5, X6a | scratch `gsa_v2`, `examples/yield/gsa/**` | 20 | 6-8 h | Sobol CI widths reported; tomato rerun agrees with the pre-merge run or the difference is explained by merged model changes | REWRITE |
| X7 | Determinism and stress sweep on the merged build: same scenario + seed across 1/2/8/24/48 threads and worker counts; dataset mini-sweep hashes; release vs debug | Sonnet | CP5 | `tests/determinism/**` (new), scratch `det/` | 16-24 | 4 h | byte-identical outputs or a filed defect per divergence | REWRITE (run during CP10) |
| L1 | 187 unreviewed page candidates (`literature/work/litfix_2026-12-04/`) | Opus | - | `literature/work/litfix_*`, `literature/maps/**` | 1 | 6 h | each candidate accepted/rejected with physical page; `check_maps.py` 0 errors | NOW |
| L2 | 1,389 rows not text-verifiable: Sonnet writes an OCR/vision pre-extraction script (page render + table/figure crop + OCR, CPU-parallel); Opus spot-checks a stratified 10 % sample and all disagreements | Sonnet script, Opus checks | - | `literature/scripts/verify_images*.py`, `literature/work/imgverify/` | 8 → 16 when CPU-A idle | 12-16 h | per-row status verified / disagrees / unreadable; spot-check error rate stated | NOW |
| L3 | 70 provenance offenders (`docs/science/PROVENANCE_OFFENDERS.md`): Opus resolves each against the maps now (worklist); Sonnet applies template fixes after the rewrite and lowers the allow-list ceiling | Opus, then Sonnet | worklist: -; fixes: CP5 | worklist `literature/work/offenders/`; fixes in `data/**` templates + allow-list | 1 | 4 h + 2 h | ceiling strictly lower; no estimate relabelled [M] without a map row | worklist NOW; fixes REWRITE, before CP7 only if no model value changes, else after V4 as a new version |
| L4 | 109 missing core papers (5 class A first) via the NOW suite only; identity check; rebuild `links.html` with `cleanup_download_lists.py` | Opus | - | `literature/` downloads, manifests, `links.html` | 1 (network) | 8 h, rolling | class A count reported; every retrieved file identity-checked | NOW |
| M1 | Hungarian weather nonexistent-hour (DST) bug | Sonnet | - | weather loader + tests, branch `m1-dst` off `integ` 0cd9781 | 4 | 2 h | test on the spring-forward/fall-back days | NOW (merge with CP3 if reviewed, else after CP5) |
| M2 | Unity HU completeness test: the untranslated "WOFOST" string | Sonnet | - | `unity/**` localisation + EditMode test, branch `m2-hu` | 2 (no GPU until CP3) | 1 h | HU completeness test passes (proper names allow-listed explicitly) | NOW (code); GPU test in CP3 |
| M3 | Six tomato yield paramsets that quote 2.85e6: trace to the source page, fix or label | Sonnet; Opus checks the source | - | `data/params/yield/**`, `tools/py/tests/test_yield_specs.py`, branch `m3-285` | 2 | 2 h | each value [M] with map + page or relabelled [E]; C2 checks unchanged or re-reported | NOW |
| M4 | Maintenance respiration (S v2): Opus adoption check + design | Opus, then Sonnet | - | design memo; code later as new model version | 1 | 3 h memo | adoption check per CLAUDE.md; v2.4 goldens untouched | memo NOW; code V4 |
| M5 | Indeterminate tomato sympodial graph: Opus design (truss at each sympodial unit end, anchors) | Opus, then Sonnet | - | design memo; code later as new model version | 1 | 4 h memo | design keeps the yield/flower anchors of rule 4 | memo NOW; code V4 |
| G1 | GPU fill: 1.0.1 player → lesson teaching videos (6-8 lessons) and LiDAR point-cloud view renders for app and paper | Sonnet | CP6 build | `unity/**` recording presets (no model edits), output scratch `renders/` → E: | GPU 2.5 h | 2.5 h | NVENC via the LGPL ffmpeg; hardware adapter logged; no software adapter | REWRITE |
| P1 | Paper drafting not tied to final numbers: methods (provenance pipeline, F/B/S, scanner, Y models, pre-registration and look ledger), data/code availability, using `paper/PROTOTYPE_BUTTURINI.md` as the structural prototype | Opus | - | `paper/manuscript.md` methods sections only | 0 | 6 h | q1 placeholder scan shows only number placeholders | NOW |

Not scheduled (deliberate): training on v3 caches for results (v3 is interim; §10/§11.11), any new held-out access,
W4 holds, Project 2.

## 3. GPU queue (one job at a time, ordered)

| # | Job | Est. h | Earliest start | Notes |
|---|---|---|---|---|
| 1 | CP1u Unity EditMode on `integ` | 0.5 | running | |
| 2 | X1 v4 dry-run queue on mini caches (stand-ins) | 1.5 | ~22:00 Dec 4 | fills the pre-merge idle window; engineering only |
| 3 | CP3 Unity EditMode on merged main (+ M2 test) | 0.5 | after CP2 | |
| 4 | CP6 release 1.0.1 final build + G1 batch demo on the ZIP | 1.0 | after CP5 | |
| 5 | G1 teaching videos + LiDAR renders | 2.5 | after #4 | runs while CPU-A generates v4 |
| 6 | CP8 preflight GPU phases (overfit-one-batch, smoke, throughput) | 0.5 | after caches | |
| 7 | CP9 pilot (12 curves) + schedule check | 1.5 | after #6 | |
| 8 | CP10 matrix, tomato then maize | 10.5 | after #7 | never stopped at budget (S4/S6) |
| 9 | CP11 freeze + CP12 events 11 and 12 | 1.3 | after #8 | |

GPU total ≈ 19.8 h, of which the pre-registered Track A block (#6-#9) ≈ 13.8 h.

## 4. Timeline (next ~48 h, from Fri 4 Dec 19:30)

CPU numbers are planned workers (of 48 threads). Slack is absorbed by L2, which scales between 4 and 16.

| Window | Critical path | GPU | CPU lanes (workers) | CPU total |
|---|---|---|---|---|
| Fri 19:30-22:00 | CP1 review, CP1u | CP1u | GSA tomato 14 · X1 mini gen 12 · L2 8 · review tests 4 · M1/M3 builds 4 · X0 copy 1 | 43 |
| Fri 22:00-Sat 02:00 | CP2 must-fixes | X1 queue (1.5 h), then idle ~2 h [accepted: nothing model-dependent is valid before the merge] | GSA tomato 14 (until done) → L2 16 · CP2 builds 8 · X6a 2 · loaders 8 · X0 1 | 41-44 |
| Sat 02:00-05:00 | CP3 merge + verify + push, CP3r | EditMode on merged main | CP3 tests 16 · L2 16 · X0 1 | 33 (+ headroom for test spikes) |
| Sat 05:00-07:30 | CP4 rewrite (**freeze**), CP5 repair | idle (freeze) | CP4/CP5 8 · L2 16 · literature/Opus lanes | 24 [the freeze is short; heavy CPU waits for new SHAs] |
| Sat 07:30-13:00 | CP7 v4 + G-L + G-LD | CP6 build (1 h) → G1 renders (2.5 h) | CP7 40 · Unity/ffmpeg 4 | 44 |
| Sat 13:00-15:30 | CP8 caches + preflight | preflight | CP8 40 · loaders 4 | 44 |
| Sat 15:30-17:00 | CP9 pilot | pilot | loaders 8 · X6b GSA 20 · X7 determinism 16 | 44 |
| Sat 17:00-Sun 03:30 | CP10 matrix | matrix | loaders 8 · X6b 20 (≈6 h) → X4/L2 · X7 16 (≈4 h) → L2 · X5/M4/M5 code builds 4 | 44 |
| Sun 03:30-05:00 | CP11, CP12 | freeze + events 11/12 | loaders 8 · L2 16 | 24 |
| Sun 05:00-12:00 | CP13 report + regen | idle (book a later render if figures need it) | make_all 8 · L2 16 · determinism follow-ups 8 | 32 |
| Sun 12:00-19:30 | CP14 D3 gates | idle | L2/L1 finish 8 | 8 |

User touchpoints: U1 (release go-ahead) any time after CP6 build, ideally Saturday morning; U3 notice before CP4.

## 5. Conflict rules

1. **`integ` is read-only until CP1 closes.** Fix branches branch off `integ` 0cd9781; NOW branches branch off the same
   commit and touch only their owned paths.
2. **Must merge to `main` before CP4:** `integ` (with must-fixes), `c2-diag`, `c6-heldout`, `a57-v3`, the GSA tomato
   results (commit them on `gsa` first), and any NOW branch that has passed review (X1 config, M1-M3). Branches not
   ready must at least be **committed and their worktrees clean** at CP4 start; `filter-repo` rewrites every local ref,
   so they survive with new SHAs. Uncommitted work is lost.
3. **Freeze during CP4-CP5:** no commits, merges, pushes or worktree checkouts anywhere in the repo; no job that records
   a commit SHA (dataset manifests, cache manifests, run hashes, golden captures, GSA outputs). Literature work
   outside the repo (L1-L4, X3, X3b) and paper prose (P1) continue.
4. **No SHA-recording artifact between CP3 and CP5.** Dataset v4, caches, the pilot config, the expected matrix and
   GSA production runs are produced only on rewritten SHAs, so nothing published points at orphaned history.
5. **Model freeze for v4:** from CP7 start until CP12 ends, no merge may change v2.4 plant behaviour, scanner
   behaviour, labels or the ML harness. Model work (X5, M4, M5, L3 value changes) lands as a new model version after
   CP12 or stays on its branch.
6. **Held-out discipline:** only CP12 opens Pheno4D test plants 5-7, TomatoWUR or HR3D. X1 uses stand-ins with the real
   loaders patched to raise; any guard hit (exit 14) stops X1 and is logged as a possible look.
7. **Resources:** one GPU job; ≤4 compile threads per native build and ≤2 concurrent builds; CPU-A exclusive at 40.
8. **Ownership:** one agent per owned path set (table §2); the Track A coordinator alone owns `tools/ml/**`,
   `tools/dataset/**`, `examples/dataset/**` from CP7 to CP12.

## 6. User-decision lane

| Id | Decision | Needed by | Default if silent |
|---|---|---|---|
| U1 | Go-ahead to publish release 1.0.1 (final ZIP verified) | CP6 publish | hold the build, do not publish |
| U2 | 1.0.1 content: the rewritten rc3 source (`rel101` tip: licence/privacy patch only) or merged main (adds v2.3/v2.4 model changes) | CP6 build | `rel101` tip [D]: keeps 1.0.1 a patch; model changes ship with v4 as 1.1.0 |
| U3 | Notice of the force-push window (rewrite approved 2026-12-04) | CP4 start | proceed; announce the window |
| U4 | NAS password, only if v4 dataset/checkpoints are also to be copied to the NAS share for an off-machine copy | after CP12 | archive to E: only |
| U5 | D3 submission go-ahead (journal already chosen) | after CP14 | hold |

## 7. Roadmap changes to apply after the merge (CP3r)

Edit `docs/roadmap-status.json` (product block) on merged main, regenerate `docs/roadmap.html`, run `--check`:

1. **A5**: accept text → "Dataset v3 interim result recorded (`docs/dataset/A57_V3_REPORT.md`, synthetic test only, no
   held-out look). Integration merged; v4 generation (with G-L/G-LD ablations replacing the A5.5 v1-plant caches)
   follows the history rewrite; then the pre-registered pilot, 70-row matrix and events 11/12." Blocker → "Dataset v4
   waits for the history rewrite (SHA pins)". Add link `dataset/A57_V3_REPORT.md` and `EXECUTION_SCHEDULE.md`.
2. **B5**: replace the blocker "History rewrite runs only after the integration branch merges" with "History rewrite
   scheduled (EXECUTION_SCHEDULE §5)"; keep the user blocker.
3. **C2**: if CP1 agrees, status `accepted`, accept text → "17/24 within the stated tolerance (±5 % / ±3 pp): 12/19
   quantitative reproduction checks plus 5 unit anchors; the 7 misses are unprinted or ambiguous model rules. An
   independent GreenLight 2.0.7 run with aligned structure reproduces our V1/V2 outputs within 1-4 % (M14 excepted,
   single-pool structure) and also misses the published values." Remove the blocker; link
   `science/C2_TOLERANCE_DIAGNOSIS.md`. If CP1 disagrees, keep `active` and replace the blocker with the reviewer's text.
4. **G3**: follows C2 (accepted with the same wording, blocker removed), else unchanged.
5. **C6**: accept text → add "C6b coupling merged (WOFOST potato/maize on v2 architectures, anchors tested); held-out
   error by water regime reported (`science/C6_HELDOUT_BY_REGIME.md`); CHUK 1999 potato site-year excluded [D] pending
   the primary paper; potato refit at the AMAXTB bound not adopted; no true rainfed case (n=0)." Remaining: X3/X3b.
   Link the new doc.
6. **E5**: status `planned` → `active`; text → "Drawn leaf area = Y's own; 4x cap only for [E]-sized leaves; maize
   86-98 % unplaced on days 20-58 (reported); open: seedling-sink hook and placement design (X5)." Link
   `science/E5_C6B_REVIEW.md`.
7. **E6**: `accepted` if CP3 verification passes with the ILA discrepancy explained and CP1 passes; remove the ILA
   blocker; record the ILA figures stated in the merge.
8. **D2**: blocker → "Final numbers wait for the v4 matrix, events 11/12 and the C6 primary-paper check."
9. **delivered**: "Pheno4D and TomatoWUR mapped but not yet used for evaluation" → "Pheno4D and TomatoWUR used as a
   previously examined benchmark (10 looks logged); HR3D sealed for the single external evaluation."
10. Optional new milestone **C7 Global sensitivity analysis** (Morris/Sobol; tomato done pre-merge, potato/maize X6),
    status `active`.
11. `references`: add `EXECUTION_SCHEDULE.md`. Bump `updated_at` and `source_revision`.
12. After CP5: replace any SHA in the roadmap with its rewritten value from `docs/HISTORY_REWRITE_MAP.md`.

## 8. History rewrite procedure and risks (CP4/CP5)

Procedure: (1) census all worktrees (`git worktree list`, `status --porcelain` in each; 234 entries on 2026-12-04,
many stale detached review checkouts); commit or archive dirty ones to E:; (2) `git clone --mirror` of the local repo
onto the scratch root; (3) `filter-repo --replace-text` (account name, `C:\Users\<account>`, the project's
non-ASCII absolute root, scratch absolute paths if desired) plus a message callback; keep `.git/filter-repo/commit-map`;
(4) audit: grep all blobs and messages for the patterns, zero hits; (5) replace the local repo's refs from the mirror,
force-push `main` and tags, re-point the v1.0.0 release; (6) CP5 repairs.

| Risk | Effect | Mitigation |
|---|---|---|
| Worktrees and their indexes point at old SHAs | every checkout reports a diverged HEAD | census first; afterwards `git worktree prune`, re-create the few live ones from rewritten refs; delete stale detached review worktrees (their content is in history) |
| SHAs pinned in docs, manifests and pre-registration text (look ledger code ids such as `c1337fa+…`, W4 reviews, derived_fruit/development_topology/model_correction pins) | evidence verifiers using `rev-parse`/`cat-file` fail; readers cannot resolve cited commits | `docs/HISTORY_REWRITE_MAP.md` maps every cited old SHA to its new SHA; pre-registration and review text stay verbatim (record integrity); machine pins are re-pinned and verifiers rerun |
| Scrubbed blobs change content, so file SHA-256s pinned in evidence manifests change | evidence reports fail hash checks for files that contained private paths | list affected files from the replace-text hits; regenerate those manifests with a dated erratum; never edit hashes by hand |
| v3 artifacts record pre-rewrite code ids | v3 interim results cite orphaned commits | covered by the map; v3 is interim and not used for claims |
| Uncommitted work in flight (GSA worktree, NOW branches) | lost on reset | rule §5.2: commit before CP4 |
| Public clones/forks and GitHub caches keep old objects | old SHAs remain reachable by URL for a while | accept; optionally ask GitHub support to purge cached views; Zenodo's archived v1.0.0 snapshot cannot change (state this in the 1.0.1 notes) |
| Release tag re-point | v1.0.0 release must point at the rewritten commit | re-point tag and release in CP4; v1.0.0 ZIP asset was removed on 2026-12-04, confirm it is still absent |
| Rewrite runs during an active job | job writes SHAs of dead history | freeze rule §5.3; schedule shows no SHA-recording job in that window |

## 9. Other risks

| Risk | Mitigation |
|---|---|
| CP1 finds many must-fixes; merge slips past Saturday morning | everything after CP3 shifts as a block; X1, L1-L4, X3, P1 and the backlog keep CPU busy; the GPU queue item 2 already absorbed the main pre-merge GPU window |
| v4 fails the 11.3 class gate (S1) | stop; fix from literature or a documented rule; regenerate; thresholds never relaxed |
| C: runs out of space during CP7/CP8 | X0 must reach ≥350 GB free; CP7 records size per crop as it goes |
| Matrix exceeds the S4 ETA gate | X1 measures determinism throughput first; S4 diagonal rule already pre-registered |
| GSA/determinism runs starve the matrix loaders | 8 worker threads reserved for loaders during CP10 |
| Unity render jobs collide with the matrix | all renders sit before CP8 in the GPU queue; any later render waits for CP12 |
