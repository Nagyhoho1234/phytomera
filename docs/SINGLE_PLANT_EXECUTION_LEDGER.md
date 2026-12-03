# Single-plant execution ledger

Started 2026-12-02. Orchestrator owns coordination, review, clean merges and this ledger only; all implementation is delegated.

## Starting inspection

- Main: 487d65e, branch main, clean (including untracked status). Runtime checkpoint claimed by prior records: 99b1233; new verification pending.
- Preserved clean worktrees: E:/cropsim_wt/core-completion at c8917b2; E:/cropsim_wt/crop-parameters at e8c5b64.
- Initial agent inventory: root only. No Unity Editor, compiler, CTest or Python jobs found; existing Codex processes, Unity Hub and licensing service preserved.
- No applicable AGENTS.md found in project/software ancestry or software tree. literature/now/AGENTS.md is retrieval-suite specific; no retrieval authorized by these assignments.
- Explicit worker model overrides accepted by delegation API; current coordinator model is not changed or claimed changed.
- Build helpers hardcode E:/cropsim. Workers warned to use explicit isolated source/build paths. Baseline worker initially owns native build/test slot. No Unity/GPU job assigned.

## Active ownership

| Package/subtask | Status | Owner; model/effort | Branch/worktree | Exact owned paths | Dependencies / contract | Tested commit / evidence | Next action |
|---|---|---|---|---|---|---|---|
| SP-01 contracts | merged | /root/w0_contracts; gpt-6.2-sol high | sp/w0-contracts; E:/cropsim_wt/sp-w0-contracts | data/schema/run_spec.schema.json; data/schema/model_profile.schema.json; core/src/sim/config.cpp; core/src/sim/simulation.cpp (opt-in constructor/diagnostics only); core/CMakeLists.txt (schema embedding only); capi/src/cs_sim.cpp (v1 validation before context budget clamp only); tests/capi/single_plant_contract_abi.cpp; core/include/cropsim/sim/simulation.hpp (additive config only); tools/py/cropsim_tools/run_spec.py; tools/py/tests/test_run_spec_contract.py; tests/cpp/sim/test_run_spec_contract.cpp; tests/data/single_plant/contracts/**; docs/SINGLE_PLANT_CONTRACT_V1.md; docs/handoffs/W0_CONTRACTS.md | 487d65e; v1 candidate, not frozen | 29f4a2; integrated d2a8c24; docs/handoffs/W0_CONTRACTS.md | V1 frozen; begin Wave1 |
| SP-01 independent baseline | merged | /root/w0_baseline; gpt-6.2-sol high | sp/w0-baseline; E:/cropsim_wt/sp-w0-baseline | tests/cpp/sim/test_single_plant_baseline.cpp; tools/py/tests/test_single_plant_baseline.py; tests/data/single_plant/baseline/**; docs/SINGLE_PLANT_BASELINE.md; docs/handoffs/W0_BASELINE.md | 487d65e; existing runtime behavior | d59adb4; merge a599cbb; docs/handoffs/W0_BASELINE.md; out/logs/sp-w0-baseline | Integrated Python confirmation, then Wave1 defect regressions |
| SP-07 scientific audit | merged | /root/w0_science; gpt-6.2-astra xhigh | sp/w0-science; E:/cropsim_wt/sp-w0-science | docs/SINGLE_PLANT_SCIENTIFIC_AUDIT.md; docs/handoffs/W0_SCIENCE.md | Local evidence, production read-only | 294fb61; merged d6190c3; docs/handoffs/W0_SCIENCE.md | Four coupled profiles held; isolated equation checks only |
| SP-02 / SP-04 shell | planned | Unassigned | Unassigned | Assign after v1 freeze | Wave 0 acceptance | None | Behavior-preserving extraction and editor |
| SP-03 / SP-05 | planned | Unassigned | Unassigned | Assign after state contract | Wave 1 | None | Events/forcing and geometry |
| SP-06 / SP-08 | planned | Unassigned | Unassigned | Assign after scenario integration | Waves 2-3 | None | Comparison and independent acceptance |
| Optional SP-07 physiology | held | Unassigned | Unassigned | No production paths assigned | Source equation/units/supplement gates | No adoption | Must not block baseline release |
| Release verification | planned | Unassigned | Main merged commit | Explicit build/output owner at milestone | Baseline acceptance gates | None | Compiler/sanitizer, Python/C#, Unity/player and workflow evidence |

## Binding constraints

Preserve both project scopes and research assets; Project 1 first. No biological algorithm changes in Wave 0. Keep current S gDM comparator, crop-specific origins/endpoints and named sets/F/B/S. A2-008, A2-012, A2-014 and A2-026 holds persist until supported by evidence. No parameter promotion from candidate tables. Four agents maximum including coordinator. All worker handoffs must be saved before reassignment.
## Wave 0 verification checkpoint

Baseline worker rebuilt main runtime at 487d65e. Inspected out/logs/sp-w0-baseline/main-msvc-test.log: native 80/80, Python 196 passed, C# 14 functional checks passed. These are current baseline results, not acceptance of pending SP-01 changes. Independent frozen fixtures and isolated new-test verification remain running. Native compute slot remains with baseline worker until its handoff. Contract owner additionally authorized a narrow run_to forcing-coverage preflight for opt-in v1 only; no step algorithm edits.

Scientific audit preliminary finding: A2-026 Table 1 physical p. 2 and Fig. 2A caption physical p. 5 disagree (g/root versus g/plant). Full mechanism stays held; final audit pending.
## Independent review allocation

/root/w0_science completed and saved handoff; merged documentation-only 294fb61 through d6190c3. /root/w0_review (gpt-6.2-astra high) now occupies that worker slot on sp/w0-review, E:/cropsim_wt/sp-w0-review. Owns only docs/handoffs/W0_REVIEW.md; all implementation read-only. Reviewing candidate schemas/config and baseline fixtures before exact final-commit review. No native/Unity/GPU compute slot allocated to reviewer.
## Wave 0 baseline findings and compute handoff

Baseline worker reports isolated native 84/84 including four new tests; main 80/196/14 evidence remains at runtime 487d65e. Nine complete crop/F-B-S trajectories match MSVC 487d65e and clang 99b1233 (runtime-equivalent source). Logs and final fixture commit pending. Native build slot transferred to /root/w0_contracts; baseline may run its Python tests against existing binaries only.

Two pre-existing v2 defects need bounded Wave 1 serialization work: changed future embedded weather can retain a stale weather_hash; day-10 checkpoint saved at exact state budget 5520 bytes cannot reload, replay accounting reports 5946 under default budget. Baseline worker saves independent repros. No fix is claimed. V1 contract verifies its weather hash, but legacy validation and state-budget correction require explicit review and regression tests before release.
## Candidate contract review blockers

Astra high review identified unsigned-max schema narrowing in the C++ validator, Python/native integer and YAML decoding differences, provenance requirements for newly mapped overrides, and ABI budget clamping before v1 validation. Contract owner is correcting these with targeted edge cases. Owns capi/src/cs_sim.cpp only for v1 pre-clamp validation and tests/capi/single_plant_contract_abi.cpp; ABI signatures/layout and legacy semantics stay unchanged. Interface remains candidate until final-commit review and integrated verification.
## Baseline acceptance and merge

Astra high reviewer accepted exact d59adb4: eight owned files, source/fixture hashes verified, 1572 cross-compiler hashes equal, isolated 84 native / 228 Python plus two explicit known-defect expected failures. Merged a599cbb. Baseline worker assigned verification-only integrated Python check against merged sources and unchanged main runtime binary; no compile slot. Final production-integrated build follows contract merge.
## Wave 0 accepted; v1 interface frozen

Freeze decision: contract v1 as implemented in 29f4a2 and documented in docs/SINGLE_PLANT_CONTRACT_V1.md is frozen for Wave1, despite historical candidate labels. Astra high acceptance b90a3cd is merged. Main tested runtime d2a8c24: native92/92, C#14/14, Python252 passing checks across full run and targeted recovery, plus two documented pre-existing v2 expected failures. Logs: out/logs/sp-w0-integrated. All1572 frozen day hashes and27 named crop/variant combinations pass. Final evidence commits7fb14da and3067342 are merged; scientific audit294fb61 remains accepted. Full compiler/sanitizer/Unity matrix belongs to later changed-code milestones.

DevShell changed the external Unicode literature path during integrated test setup, skipping six checks. Explicit restoration after DevShell recovered all six. Assign a narrow test-helper correction in Wave1; do not silently accept future skips.

Next Wave1 ownership: native state extraction plus serialization defects (Sol high); engine-free scenario editor/UI shell (Sol high); independent graph/rollback/resume tests (Sol high). No biology changes in extraction. State graph/interface changes need coordinator review. Scientific coupled profiles remain held.
## Wave 1 active assignments (base 311b151)

| Subtask | Status | Owner/model | Branch/worktree | Exact owned paths | Contract/dependencies | Evidence/next action |
|---|---|---|---|---|---|---|
| SP-02 extraction and serialization | running | /root/w0_contracts; Sol high | sp/w1-state; E:/cropsim_wt/sp-w1-state | core/include/cropsim/sim/simulation.hpp; core/src/sim/{simulation.cpp,development.cpp,resources.cpp,state.cpp,simulation_detail.hpp}; core/CMakeLists.txt (registration only); scripts/test.ps1 (literature setup only); docs/SINGLE_PLANT_STATE.md; docs/handoffs/W1_STATE.md | Frozenv1; preserve daily order and hashes | Exclusive native build slot; propose seams, small extraction/fix commits |
| SP-04 editor shell | running | /root/w1_editor; Sol high | sp/w1-editor; E:/cropsim_wt/sp-w1-editor | unity/CropSim/Assets/CropSim/Core/{ScenarioModel.cs,ScenarioPresets.cs,RunData.cs,CropSim.Core.asmdef}; Runtime/{ScenarioEditorPanel.cs,SimulationController.cs}; Tests/EditMode/ScenarioEditorTests.cs; new-file .meta companions; tools/dotnet/CropSim.Core.Tests/{ScenarioTests.cs,Program.cs,CropSim.Core.Tests.csproj}; docs/SCENARIO_EDITOR.md; docs/handoffs/W1_EDITOR.md | Frozenv1 fixtures; no generic events yet | .NET allowed; Unity/GPU slot not yet allocated |
| SP-02 independent tests | running | /root/w0_baseline; Sol high | sp/w1-tests; E:/cropsim_wt/sp-w1-tests | tests/cpp/sim/test_single_plant_state.cpp; tools/py/tests/test_single_plant_state.py; tests/data/single_plant/state/**; tools/py/tests/test_single_plant_baseline.py (retire known-defect markers after proven fix only); docs/handoffs/W1_STATE_TESTS.md | Frozenv1 and legacy artifacts; production read-only | No compile slot yet; graph, rollback, resume and independent closure |

Reviewer /root/w0_review has completed with saved handoff; no review worker active. Wave1 compiler/sanitizer and application checks follow accepted commits; preserve all earlier worktrees.
Wave1 ownership additions: editor owns Tests/EditMode/CropSim.Tests.EditMode.asmdef for Core/Newtonsoft references and Native/SimulationSession.cs only to expose existing RunToAsync(day) and keep RunUntilEndAsync wrapper. Partial day is an execution request, separate from persisted management/safety. Native owner approved speculative continuation and parameter/evidence transaction rollback within assigned files. No schema/ABI changes authorized in this wave.
## Wave1 review and discovered failure cases

Independent initial testsf1a5762 saved; author /root/w0_baseline idle awaiting combined verification. /root/w0_review (Astra high) occupies freed slot on sp/w1-review (E:/cropsim_wt/sp-w1-review), owns only docs/handoffs/W1_REVIEW.md. Reviews native extraction06949dd and separate weather7629237/accountingeb97ee2/helper0b1111f commits plus editor work.

Independent probes reproduced D35 potato rollback defects: memory refusal leaks nine parameter provenance entries; late validation retry can skip tuber initiation. Native draft transactions address these, verification pending. Reviewer found day-zero accounting exemption must exclude populated frames and cached effective fallback values must survive resume (maize null root_depth_m). Native owner additionally owns tests/cpp/sim/test_state_accounting.cpp for focused regressions. All successful biological trajectories must remain frozen.

Editor owns exclusive Unity EditMode slot for E:/cropsim_wt/sp-w1-editor/unity/CropSim, using main frozen d2a8c24 DLL read-only. Native compile slot remains state worker. Editor review requires unchanged schedule-cell provenance survive editing and unsupported v1 controls fail save/validation.
## Wave1 merges and current integration gates (2026-12-03)

Native state c1afff5 and independent tests879bd57 accepted and merged through966b96b. Independent101 native and45 Python pass, no skips/xfail; all1572 frozen hashes preserved. Editor6573999/d142355 accepted after21 managed and20 Unity tests with frozen DLL; merged through e1cba30 together with Python budget parity21556c9. Main currentnative966b96b DLL fixed while editor owner runs merged .NET/Unity/Mono player checks.

Fresh main966b96b compiler evidence: clang101/101 and frozen9 cases pass; Python265 pass no skips. ASan98/99 had no sanitizer finding: one fixture imposed recorded Release usage5520 as a Debug budget. Independent expected charge5344 Release /5712 Debug. C++ test-only correctionf2fe342 and Python21556c9 now verify genuine archive, active exact budget, one-byte-under and historical threshold explicitly without skips. C++ fix rerun pending.

MSVC100/101 exposed a real pre-existing async completion race: wait returned success before scanner mutex release, immediate result read returned busy. Native owner authorized capi/src/cs_sim.cpp scanner/sim publication ordering and tests/capi/simulation_abi.cpp regressions on sp/w1-state; main unchanged until correction reviewed. Astra reviewer active for lock/cancellation/lifetime audit; owns only W1_REVIEW.md. Initial failure retained in logs out/logs/sp-w1-integrated. Do not claim final Wave1 gate passed yet.
## Wave1 accepted; advance Wave2

Final tested clean runtime171e71d: MSVC102/102, clang102/102, ASan100/100, all exit0 with no sanitizer finding. Installed Python31 selected checks pass including generated ABI/state/defects/frozen1572 hashes; earlier full265 pass at966b96b remains scoped. Editor final6 targeted Unity cases pass against correctedDLL; prior merged21.NET/20.Unity and4.Mono smokes preserved (224 player daily states matched CLI,172 plant TLS returns, reports validated). Evidence fc95563/2649bdf merged through9e1bcb9. Native state and v1 scenario editor gates accepted. Scientific coupled physiology remains held.

Wave2 next: SP03 versioned prescribed management execution (Sol high native owner), SP04 event/preset integration (Sol high editor owner), SP05 geometry fidelity in separate native files (Sol high geometry owner). V1 and legacy biology/hash contracts remain frozen; new scheduler requires an explicit versioned scenario/bundle continuation contract. Main is not a worker edit tree.
## Wave2 active assignments (base 9e479dc)

| Subtask | Status | Owner/model | Branch/worktree | Exact owned paths | Dependencies / next gate |
|---|---|---|---|---|---|
| SP03 versioned events | running | /root/w0_contracts; Sol high | sp/w2-events; E:/cropsim_wt/sp-w2-events | core/include/cropsim/sim/simulation.hpp; core/src/sim/{simulation.cpp,development.cpp,resources.cpp,state.cpp,simulation_detail.hpp,management.cpp}; configuration loader exact path pending; data/schema/{run_spec.schema.json,run_spec_v2.schema.json,event schema if needed}; Python run_spec validator exact path pending; tests/cpp/sim/test_management_events.cpp; tools/py/tests/test_management_events.py; tests/data/single_plant/events/**; docs/SINGLE_PLANT_EVENTS.md; docs/handoffs/W2_EVENTS.md | Propose explicit new scenario/bundle contract before dependent work; exclusive native compile slot |
| SP04 event editor | running | /root/w1_editor; Sol high | sp/w2-editor; E:/cropsim_wt/sp-w2-editor | W1 editor owned paths plus Core/ScenarioEvents.cs and Runtime/ScenarioEventsPanel.cs with .meta; docs/handoffs/W2_EDITOR.md | Coordinate v2 contract; managed tests allowed; Unity slot pending |
| SP05 native geometry | running | /root/w2_geometry; Sol high | sp/w2-geometry; E:/cropsim_wt/sp-w2-geometry | core/src/sim/geometry.cpp; tests/cpp/sim/test_organ_geometry.cpp; docs/SINGLE_PLANT_GEOMETRY.md; docs/handoffs/W2_GEOMETRY.md | Read-only graph; measured trait agreement/stable IDs; compile slot queued |

Reviewer /root/w0_review remains idle until a worker slot frees. Legacy/v1 biological hashes and current reduced S remain frozen. No production edits in main. New native public headers/config/schema registration beyond the listed ownership must be coordinated; geometry cannot change biological state. Worktrees and prior evidence are preserved.

## Wave2 event contract decision

Approved bounded proposal: run_spec_version 2 adds management.events with unique ASCII id, integer day, start_of_day/end_of_day phase, action and typed target. Supported tomato actions are primary_shoot top at start (zero-mass apex arrest, D), live leaf/cotyledon/inflorescence-subtree pruning at either phase, and attached ripe-fruit harvest at end. No invented arbitrary axis support. Existing cohorts retain development after topping. New events use cropsim-run-3 with explicit schedule hash/cursor/topped continuation and audited per-day action records; old bundle2/v1 behavior stays frozen. Preserve submitted event ordering for evidence pointers and separately sort execution. Unsupported actions, duplicate/descendant conflicts and repeated topping reject; future organ applicability is checked atomically on its actual day. V2 without events preserves daily biology.

Native ownership clarified/extended: core/src/sim/config.cpp; tools/py/cropsim_tools/run_spec.py; core/CMakeLists.txt only schema embedding; cli/src/cmd_simulation.cpp and capi/src/cs_sim.cpp only bundle3 recognition. No public ABI layout/signature change. Editor additions approved: Core/ScenarioEvents.cs and Runtime/ScenarioEventsPanel.cs with .meta companions.

Acceptance requires independent checks for opening-source effects after pruning, existing-cohort growth after topping, eligible harvesting, descendant mass closure, deterministic same-day ordering, failure/retry atomicity, exactly-once resume before/on/after actions and malformed continuation rejection. F/B procedural masses remain distinguished from S gDM closure. Geometry tests measure one-sided leaf area, exclude labelled structural rachis area and account for duplicated backface triangles. Geometry/scanner outputs may change; biological frozen day hashes must not.

Wave2 refinements: geometry owns additive organ/class metadata in existing OBJ/PLY/glTF mesh exporters within geometry.cpp; physical leaf area tests exclude structural support and double-sided duplication. Senescent display reads effective parameters without cache/provenance mutation. Native legacy invalid-version test tests/cpp/sim/test_run_spec_contract.cpp may change unsupported version2 to3 only. Geometry holds the exclusive native build slot while events owner implements; events will request a transfer. Existing automatic harvest ignores removed flags, so v2 must prevent pruned-descendant harvest and preserve harvested tombstone history; source and maintenance use post-start-event opening tissue. Reviewer must audit these explicit hazards.

## Wave2 candidate evidence and independent gates

Geometry implementation ed45c82 and handoff91447ad are isolated candidates, not merged: exact MSVC107/107 and Python34/34 (27 named combinations, all1572 frozen day hashes) passed. Export measurements report maximum leaf area error0.00362%, coarse fruit volume0.7684681 of analytical sphere, radius extent error2.40e-8m. Native build slot returned to events owner.

Editor candidate9a89848 with handoff006a3dd has exact25/25 managed checks; Unity/native event integration remains pending. /root/w1_editor and /root/w2_geometry are idle with saved handoffs. /root/w0_review (Astra high) owns only docs/handoffs/W2_REVIEW.md on sp/w2-review, E:/cropsim_wt/sp-w2-review, reviewing geometry/editor now and event candidate next. /root/w2_acceptance (Sol high) owns tests/cpp/sim/test_management_acceptance.cpp, tools/py/tests/test_management_acceptance.py, tests/data/single_plant/event_acceptance/** and docs/handoffs/W2_ACCEPTANCE.md on sp/w2-acceptance, E:/cropsim_wt/sp-w2-acceptance. Production is read-only for independent tester; isolated candidate merges allowed, no compile slot until events owner releases. Root plus nativeowner/reviewer/tester are the three active worker assignments; no Unity process allocated yet.

## Wave2 independent replay blockers

Native feature173289b is not accepted. Astra review reproduced phantom future harvest by changing continuation.cumulative_harvest, accepted corrupted removed_dry_g, a contradictory manifest event plan, and run3/v2-to-run2/v1 downgrade retaining management frame records but losing topped continuation. Native owner corrects existing owned state/management files and regressions; independent acceptance owner adds separate corruption checks. Genuine historical bundle2 must remain loadable. Geometry review reports no runtime blocker; formal scoped acceptance/merge pending. Editor Unity integration stays pending corrected native candidate.

Geometry accepted ed45c82 and merged through32bed3b. Reviewer4988cc7 records native107/Python34 evidence and independent maize/potato unchanged binary geometry. Pre-existing glTF raw URI basenames containing # require geometry-owner follow-up before release. Main runtime is not rebuilt yet; integrated native/compiler/Unity validation follows event integration.

Reviewer released its worker slot. Editor now has exclusive isolated Unity slot against immutable173289b preview and will rerun affected cases against corrected preview. Independent acceptance holds nativecompile slot for combined event+geometry+newtest build while nativeowner hardens replay. Nativefix rebuild will be queued; no overlapping native builds or main installs.

## Wave2 reviewed implementation merged; integration gate

Main now contains accepted corrected events4702252 (handoffc08426e), independent native/CLI tests from0549879, editor9a89848 (preview handoff101a26e), geometryed45c82 and URI fixbb94cd9. Reviewer accepts each component. Independent combined0549879 passed116 native and113 Python checks, no skips; all1572 frozen hashes and27 named combinations retained. Owner108native/48Python and editor25managed/21Unity are separately scoped overlapping evidence. URI correction108native plus independent encoded-basename byte-identical readback accepted. Final merged compiler/sanitizer/fullPython/managed/Unity gate is next; Wave2 not yet fully accepted.

User requested a detailed maintained HTML roadmap. /root/w1_editor (Sol high) owns docs/roadmap.html, docs/roadmap-status.json, scripts/update_roadmap.py and docs/handoffs/ROADMAP.md in docs/sp-roadmap at E:/cropsim_wt/sp-roadmap. Local offline artifact with deterministic generator; root will maintain status data and regenerate after accepted package/wave milestones. This does not replace Project1 delivery. Original instruction and decoded meaning saved in root initialization record. No hosted publication requested.

## Wave3 isolated preparation and roadmap maintenance

The requested offline HTML roadmap is delivered at docs/roadmap.html with status data and deterministic generator (c49d631; Windows console correctione016adf). Root updates data and regenerates the artifact at acceptance milestones and material status changes. User received the canonical main file link; native verification does not block roadmap delivery. Main runtime585c4c1 passed MSVC117, clang117, Python309 (no skips), .NET25; ASan and Unity remain pending. Subsequent commits only add documentation/roadmap tooling.

/root/w2_geometry (Sol high) owns new Core/OrganInspectionModel.cs, Runtime/OrganInspectorPanel.cs, optional OrganPicking.cs, their .meta, Tests/EditMode/OrganInspectionTests.cs, tools/dotnet/CropSim.Core.Tests/OrganInspectionTests.cs and inspector docs in sp/w3-presentation at E:/cropsim_wt/sp-w3-presentation. Core/tests98f1e9 passed30 managed checks. Program.cs test registration ownership now transfers to comparison owner after merging98f1e9; csproj unchanged.

/root/w1_editor (Sol high) owns Runtime/SimulationController.cs; Core/RunData.cs and ReportWriter.cs; new Core/{ComparisonModel,ComparisonReportWriter}.cs, Runtime/{ComparisonPanel,ComparisonRun}.cs and .meta; ComparisonTests.cs in Unity/.NET; narrow ScenarioEditorPanel integration; docs/SCENARIO_COMPARISON.md and W3_COMPARISON.md in sp/w3-comparison at E:/cropsim_wt/sp-w3-comparison. Inspector files are read-only to this owner. Approved two independent session owners, staged per-run publication, exact union alignment, explicit missing days, selected-run compatibility and paired portable bundle manifests. Inspector Load receives distinct runKey, actual stored snapshot and provenance; selection never advances biology.

Native observation_seed support is a queued narrow Wave3 task: current TLS inherits biological seed. Comparison must not claim independent observation seeding until an additive exact uint64 scanner option lands. No ABI/layout change planned. Main compiler/Unity slots remain exclusively /root/w0_contracts for the existing gate; UI workers only run isolated managed checks.

## Wave2 accepted; Wave3 active

Integrated clean runtime585c4c16c83b passed MSVC117/117, clang117/117, ASan115/115 (no reports), Python309/309 (zero skips), .NET25/25 and Unity21/21. Root inspected XML/logs and unchanged DLL SHA25662598e0193f45c3c2fb9fc154a658631f93aea0c2698e2a291b64e89c3ea7f45. All1572 frozen day hashes,27 named combinations and46 Unity replay hashes match. Handoffb066185 is merged. Later main changes during verification were documentation/roadmap-only and explicitly recorded. SP03/SP04 and Wave2 are accepted; native geometry component already accepted, inspector remains SP05 work.

The living roadmap now marks Wave2/SP03/SP04 accepted and Wave3 active. Inspector receives the exclusive isolated Unity slot against immutable585c4c1 DLL. Its public reset is ClearRun(), avoiding VisualElement.Clear; comparison owner was notified. Native observation-seed implementation is next in a separate worktree, preserving this accepted runtime checkpoint.

Wave3 native observation owner: /root/w0_contracts (Sol high), sp/w3-observation at E:/cropsim_wt/sp-w3-observation. Exact files core/src/sim/geometry.cpp only scanner option/seed handling, new tests/cpp/sim/test_observation_seed.cpp, tests/capi/observation_seed_abi.cpp, optional tools/py/tests/test_observation_seed.py, docs/OBSERVATION_SEEDS.md and W3_OBSERVATION.md. Optional observation_seed is exact uint64 and changes observation noise/dropout only; absent option preserves legacy bytes. Native compile slot allocated; main installed DLL stays immutable for inspector Unity. CLI/API changes beyond this list require bounded ownership assignment.

## Wave3 inspector component accepted

Inspector Core98f1e9 and panelf8a5702 with located-source correction9ea85f2 are independently accepted and merged throughb7b815b; review116c32e merged. Original component30managed/24Unity passed, followed by30managed with the L correction. The new Unity label assertion and actual controller mounting/highlighting remain comparison integration gates. Program.cs ownership has transferred to comparison owner. Exact limited L correction ownership was delegated to that active owner in model/panel, .NET/Unity inspector tests and guide, with original owner idle. SP05 remains active rather than prematurely accepted. Roadmap regenerated with the component milestone.

Observation owner additionally owns private scanner result metadata/successful worker publication/cs_scan_stats in capi/src/cs_sim.cpp and CLI scan success summary only in cli/src/cmd_simulation.cpp. effective_observation_seed acknowledges a successfully published explicit option and returned pointset; no public ABI change. Candidatee3886e9 is under independent review and verification.

## Wave3 observation component and acceptance allocation

Reviewed observation component5031b8d (productione3886e9) and handoffc1dac1e merged; review449d569 accepted8 focused native/18 Python, all1572 frozen day hashes and byte-identical legacy401-point noisy/dropout output. Full native matrix is delegated separately to /root/w0_contracts on sp/w3-native-gate, E:/cropsim_wt/sp-w3-native-gate at1fa4dd8, owning only docs/handoffs/W3_NATIVE_GATE.md. Isolated MSVC/clang/ASan builds, full Python/.NET, no main installs. Comparison owns the exclusive Unity slot; verifier must not launch Unity concurrently.

/root/w2_acceptance (Sol high) owns examples/single-plant/**, tools/py/tests/{test_single_plant_workflow.py,test_comparison_artifacts.py}, scripts/verify_single_plant_workflow.py, docs/SINGLE_PLANT_ACCEPTANCE.md and W3_WORKFLOW.md on sp/w3-acceptance, E:/cropsim_wt/sp-w3-acceptance at1fa4dd8. Approved six v2 RX958/S exploratory fixtures with existing20/24/16C, PAR6/3, water0.6/N0.8, maxuint64 paired biological seed and topday43. A caller --days42 baseline is an explicit nonterminal partial horizon. Validate with immutable5031b8d CLI; production read-only. Actual comparison artifacts must be checked against independent CLI sources.

Comparison owner is authorized a bounded production player -comparisonA/-comparisonB driver, optional horizons/alignment/observation seeds/scans and existing selftest/output. It must route through actual interactive staging/export methods, preserving single-run flags; no alternate simulation implementation. Reviewer is idle pending exact comparison candidate. Roadmap regenerated with observation acceptance and current workflow work.

## Wave3 full native gate and scenario pack accepted

Accepted/merged handoffcdd9d27: clean native checkpoint1fa4dd8 passed MSVC120/120, clang120/120, ASan118/118 with no reports, fullPython318/318 without skips and.NET30/30. All1572 frozen day hashes and27 named combinations retained. Root inspected ASan log and scoped handoff; Unity/player remain separate. Immutable packaged native candidate E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin has SHA9e5d6e26ef97206a78aeeb77ded86621131515cd57c9781767d0be4e4305636a. No further full native repetition is needed absent code/test changes, failures or unresolved concerns.

Accepted/merged scenario pack7bcf369 after root inspected inputs, CLI invocation/path resolution, independent graph/daily/cumulative S closure tests and actual14/14 XML. Six RX958/S exploratory cases use existing D inputs and maxuint64 seed; all six relocated day42 checkpoints replay identically. Topday43 retains all three initiated trusses, which later produce harvested ripe fruit without new primary stems. Examples/guide explicitly reject calibration claims and distinguish partial horizon from managed211/safety280 settings. Production paired-output verifier is still owned by acceptance worker and pending actual artifacts. Roadmap regenerated immediately with accepted native/fixture milestones.

## Wave3 comparison candidate and independent blockers

Candidate96e30d9 compiled and passed34 managed/27 Unity checks against native1fa4dd8; root inspected the actual log and zero-failure/skip XML. Astra reviewer /root/w0_review resumed in sp/w3-review with only W3_REVIEW.md ownership. Independent artifact worker already matched actual Unity pair native bundles66+43 and70 emergence-aligned rows, but full production driver artifacts remain pending.

Two release blockers are delegated to comparison owner: resolved forcing summaries omit numeric PAR, so executed differences/reporting require a trustworthy frozen native-input projection; and cancellation during stored-bundle readback (busy with no active native job) can publish a replacement despite cancellation. Correct both with focused live/load/tamper and deterministic single/pair staged-cancellation regressions. Do not equate the prior34/27 successes with these new cases passing. Roadmap now shows candidate status and both open gates. Native gate and scenario pack remain accepted.

## Wave3 implementation merged; final release allocation

Merged final comparisonf412ea8/handoff93de8cf, review128617f and independent acceptance5e26228 through97f1308. Root verified no Unity/.NET source differences fromf412 and no native/core/ABI/data/C++test differences from full-gate1fa4dd8. Final candidate34managed/29Unity pass; productionMono652b9d5 differed only by unused legacy-label correction and independently matched364 hashes,282 aligned rows, portablepaired/per-runreports and4scans. Word read all6DOCX;34 populated pages inspected. Post-merge application gate is required before Wave3 acceptance. OptionalWave4/SP07 remains held without blocking baseline.

Final allocation from97f1308: /root/w1_editor (Sol high), sp/w5-player, E:/cropsim_wt/sp-w5-player, owns only W5_PLAYER.md initially; exclusive Unity/GPU builds/tests, finalMono/IL2CPP18retained cases plus2comparison cases/backend, offscreenvideo and packaging. /root/w2_acceptance (Sol high), sp/w5-acceptance, E:/cropsim_wt/sp-w5-acceptance, owns W5_ACCEPTANCE.md, SINGLE_PLANT_PERFORMANCE.md, optional performanceJSON and scripts/measure_single_plant_performance.py; fullPython, independent finalartifactreadback and later reservedquietperformancewindow. /root/w2_geometry (Sol high), sp/w5-guide, E:/cropsim_wt/sp-w5-guide, owns SINGLE_PLANT_GUIDE.md, USAGE.md, IMPLEMENTATION_STATUS.md, narrowREADMEentry links and W5_GUIDE.md. All production fixes require bounded reassignment; root remains orchestration-only. Reviewer idle until a release-audit slot frees.

Automatic approval rejected the proposed replacement of canonical E:/cropsim/out/install/msvc/Release, citing no direct user authorization for that shared-target mutation. Command did not execute; no backup/stage/install writes occurred. Do not retry/bypass. Safer complete delivery uses final packaged players and immutable tested CLI E:/cropsim_wt/sp-w3-native-gate/out/install/msvc/Release/bin (native1fa4dd8). Canonical developer install remains585c4c1. Guide/players must use explicit verified paths; no additional confirmation is required for delivery without overwriting the shared install. User was informed in a separate commentary paragraph.

## Wave3 and SP05/SP06 accepted

Exact merged application97f1308 passed34/34 managed and29/29 Unity, no failures/skips, against immutable native1fa4dd8. Root inspected main out/logs/sp-w5-player/editmode-97f1308.xml. Together with independent source review, actual364statehash/282alignedrow/4scan/6DOCX production readback, this closes Wave3 and SP05/SP06. Baseline feature packagesSP01–SP06 are accepted. The roadmap immediately reflects this milestone and currentWave5. Wave4/SP07 remains optional evidence-held; existing reducedS and namedprofiles stay unchanged.

Final release still requires allMono/IL2CPP retained/playercomparisons, final independentartifactreadback, offscreenvideo, quietperformance andguide/releaseaudit. Do not equate feature acceptance with release completion. Canonicaldeveloperinstall remains unchanged after auto-review rejection; explicittestedreleasepaths remain the deliveryroute.

## Final release artifacts passed; closure review active

Player handoff8fc56a2 merged: exact97f1308 .NET34/Unity29, both packaged Windows backends,18/18 retained cases and3144 daily player/native matches. Four paired workflows passed independent728-state/564-row readback,8 seeded plant scans and12 report XML matches to previously Word-rendered bodies. FullPython350/350 passed without skips after isolated fixture-path environment recovery. Offscreenvideo decoded300 frames at720p30; root inspected the saved contact sheet and confirms sparse reducedS morphology. No desktop capture was used.

Quiet performance window completed and released. Acceptance owner is finalizing measured evidence; guide owner is updating final release paths and tables. Astra high reviewer /root/w5_review owns only docs/handoffs/W5_REVIEW.md in sp/w5-review at E:/cropsim_wt/sp-w5-review, based26a86c2, for independent evidence and release closure audit. User explicitly said finish the current baseline before Wave4; no Wave4 worker has been started. Roadmap updated immediately, SP08 remains active until final audit/guide integration.

## Project 1 baseline complete — Wave 5 and SP08 accepted

Independent Astra high release review4df1c9a accepts the baseline with no open defect. Final player evidence8fc56a2, independent acceptance/performance53a2b1c and reproduced guide03831ed are cleanly merged through6c39570. All implementation and substantive verification artifact work was delegated. Root inspected the handoffs, source equivalence, final Python log, saved offscreen image and reviewed evidence before integration.

Final runtime97f1308/native1fa4dd8: MSVC120/120, clang120/120, ASan118/118 with no reports; Python350/350 with zero skips; managed34/34; Unity29/29; both Windows builds;18 retained player cases and3144 daily native/player matches. Four comparison cases match728 stored hashes and564 aligned rows; eight seeded scans,12 paired/individual reports, relocated bundles, glTF and LAS/LAZ readbacks passed. Offscreenvideo decoded300 frames at1280x720/30fps. Quiet performance and resource scopes are recorded in SINGLE_PLANT_PERFORMANCE.md. The final guide and scenario README use the immutable tested CLI; root merged the corrected stale PATH instructions.

Wave5/SP08 are accepted and the HTML roadmap now marks baseline completion. Wave4/SP07 remains unstarted and evidence-held, per user priority to finish this first; scientific assumptions and lack of yield calibration remain explicit. Project2 is preserved and deferred. The old canonical developer install remains585c4c1 after automatic approval rejected replacing that shared target for lack of direct authorization. Delivered Mono/IL2CPP packages contain the tested native DLL; no bypass or overwrite occurred. No required baseline work remains.

## Wave 4 parallelism assessment after baseline commit

User request: "commit, then check if there is any reason to parallelize w4". Verified baseline commit2f9c2cf and clean main before the assessment. Project-root EXECUTION_STATUS.md and initialization records are saved outside the software Git repository; no new parent repository was initialized.

Read SINGLE_PLANT_PLAN.md sections6/9, SINGLE_PLANT_SCIENTIFIC_AUDIT.md, ADDENDUM_2_RECONCILIATION.md and the preserved model-improvement/stop handoff. Useful parallelism exists in evidence resolution and independently scoped reproduction. Proposed initial allocation, not started:

- Astra xhigh: A2-008 publication-version, thermal-step, carbohydrate stock/rate and growth/respiration reconciliation; produce a source-specific units/resource contract and explicit unresolved holds. Production read-only.
- Sol high: independent isolated potential-curve checks within the already-cleared thermal-age domain; inventory rank-specific mass/allometry reference data and boundary cases. Arithmetic checks must remain distinct from empirical model validation. Do not select unresolved allocation or clock conventions.
- Optional third Sol high slot: audit source-scene optical/LED/boundary inputs and missing A2-012/A2-014 supplemental evidence. This yields evidence readiness, not a second production mechanism. Retrieval, if subsequently tasked, uses only the authorized NOW suite; archived packages remain inert pending their separate readiness checks.

The first two tracks can proceed independently on separate owned files; a third is worthwhile only with a bounded evidence target. No speedup is expected from concurrent edits to the shared allocator, native coordinator or profile/schema integration before contracts freeze. After a mechanism clears its evidence gate, use one Sol high implementation owner, one Sol high independent reproduction/closure/stability owner and Astra high review. Retain the current S comparator and a separate named dwarf profile. The 12-case demand/source experiment follows compatible reference reproduction and cannot begin with invented missing coefficients. Builds/Unity/GPU jobs remain serialized; maximum concurrency remains root plus three workers. Wave4/SP07 stays unstarted and held after this assessment.

## Wave4 started: user medium-reasoning override

User: "start with medium reasoning each, then run a validation on high if necessary" and "also update html with subtasks". Start two evidence workers at medium; retain conditional high validation before a proposed scientific contract clears. No coupled production implementation authorized through an unresolved evidence gate.

/root/w4_audit, Astra medium, sp/w4-audit at E:/cropsim_wt/sp-w4-audit (c80076c), owns only docs/science/W4_A2_008_CONTRACT.md and docs/handoffs/W4_AUDIT.md. Local A2-008 publication/equation/unit/clock audit, production read-only; no downloads/archive execution.

/root/w4_reproduction, Sol medium, sp/w4-reproduction at E:/cropsim_wt/sp-w4-reproduction (c80076c), owns research/wave4/potential_reproduction.py, potential_reference.json, docs/science/W4_POTENTIAL_REPRODUCTION.md and docs/handoffs/W4_REPRODUCTION.md. Independent cleared-domain potential arithmetic and allometry evidence; no production/default changes.

/root/w4_roadmap, Sol medium, docs/w4-roadmap at E:/cropsim_wt/sp-w4-roadmap, owns only scripts/update_roadmap.py and W4_ROADMAP.md. Add optional subtasks rendering. Root owns actual JSON/status and regeneratedHTML. Current root+3 capacity respected. Planned high validation depends on findings, not an automatic silent reasoning upgrade.

Roadmap renderer d48a5c5 plus correctionef7d309 merged and eight real subtask cards published6701f4f. Existing-data and real-subtask generation checks passed. The freed slot is now /root/w4_validation, Astra high, sp/w4-validation at E:/cropsim_wt/sp-w4-validation, owning only docs/handoffs/W4_VALIDATION.md. Trigger: medium audit reports paper units conflict and snapshot ASR mapping/version discrepancy. Validator independently checks exact committed candidates and sources; production physiology remains held.

W4-01 accepted after Astra high independently confirmed audit75cc402 against physical PDF and static archive-member evidence. Audit merged; roadmap marks only the audit subtask accepted. Contradictions, version mismatch and endpoint-crossing behavior remain documented production holds. Independent reproduction and final combined review remain active.

User supplied E:/Paradicsom_fejlődés/diaf024_supplementary_data.pdf during final initial review:18 physical pages,3,372,303 bytes,SHA256e8d4132ba7724d4749cd3117f6d224f6eb32c3b0b78591c3281ed56f53e88d44. Preserved in place. Initial reproduction525d69a passed independent high validation and root merged rerun. Initial audit75cc402 already merged. Both medium workers reactivated to inspect the new supplement and correct prior missing-input conclusions; high validator extends exact-hash review. PDFskill applies: rendered page inspection is required for corrupted extracted symbols. Audit adds only docs/science/W4_A2_008_SUPPLEMENT.md to its ownership; reproduction may add research/wave4/allometry_reproduction.py, allometry_reference.json and docs/science/W4_ALLOMETRY_REPRODUCTION.md if supported. No production/source-default changes. HTML now tracks W4-09 and W4-10 as well as reopened evidence tasks.

## Wave4 first evidence pass complete, including supplied supplement

Accepted and merged supplement auditf0471f2, revised reproductiond6efb42 and independent high reviewaed04b6 throughd6cb45d. All production code/defaults unchanged. Medium initial work plus high validation completed as requested. Root inspected the cited supplement page render, reviewed the evidence docs and reran the merged checker:4105 thermal-age grid points,nine mass/slope pairs,five increments, invalid-domain and nonfinite cases passed. High validator separately verified all reference values using70-digit arithmetic.

The supplied18-page PDF recovers S2 parameter values, S3 minimal seedling and S5 sampling schedule; allometry inventory now includes published coefficient pairs and explicitly scoped static archive conventions. Published ASRs and example thermal ages differ from the candidate archive inputs. Missing source-run identification, paired empirical allometry/age-mass data, thermal-edge and growth-respiration/reserve traces still hold production physiology. W4-01–04 andW4-09 are accepted as bounded evidence work; W4-05–08 andW4-10 remain held. HTML regenerated and checked immediately. No active work is implied after this bounded pass; next tasks must target the documented missing evidence. Baseline release remains accepted.

## Live upstream repository checked after user link

User supplied https://github.com/Micbut/FSP-model-dwarf-tomato . Read-only live check on2026-12-03: `git ls-remote https://github.com/Micbut/FSP-model-dwarf-tomato.git HEAD refs/heads/* refs/tags/*` returned2d727a3364f87392b3f8b74d8ff7127cc5090c3a for HEAD, main, v1.0.0 andv1.0.1. This exactly matches the local ARCHIVE_RECORD.json and snapshot used for the high-validated source audit. No newer advertised branch/tag resolves the documented discrepancies. Repository, README, releases and issue1 were read; no clone/install/build/model execution or external comment occurred.

The releases page https://github.com/Micbut/FSP-model-dwarf-tomato/releases points both tags to2d727a3. Issue1 https://github.com/Micbut/FSP-model-dwarf-tomato/issues/1 concerns static-model file/index errors and includes a third-party report of dynamic execution. It provides no paper-run stock/flux trace or coefficient/initial-state reconciliation. The reviewed implementation remains useful evidence for snapshot thermal differencing, carbohydrate-cost division and allometry scaling/rank routing, as already documented in W4_VALIDATION.md. Live repository identity is verified; production scientific holds remain unchanged.

## GroIMP reference resources and retained Unity/C++ architecture

User supplied https://grogra.de/ and https://gitlab.com/grogra/groimp, then explicitly clarified: "we stick to unity and c++, so consider that". Unity remains the application/rendering layer; native C++ remains the sole production simulation owner. GroIMP and the dwarf-model code are source/reference evidence for interpretation and C++ validation design. This investigation creates no GroIMP runtime dependency, platform migration, installation or model execution.

Read-only reference checks on2026-12-03: A2-008 physicalp2 section2.1.1 names GroIMP2.1.7. Official download page currently advertises3.0.0, so latest-platform semantics must not silently stand in for the paper's environment. GitLab tag2_1_7 peels to027032731f93faeeb5a54ae0f802e7e4159d0313 (tagobjectd0d52721331f716c44b51f8ebda99c271b58312b). The tagged pom.xml targets Java17 and uses a version range for groimp.core.version, so the tag alone is not a full plugin/dependency lock. Release metadata lists a2.1.7 all-plugins ZIP and Windowspackage; neither was downloaded or executed. Tagged LICENSE containsGPLv3 text; this does not supply a standalone licence for the separate dwarf-tomato repository or authorize copying it into production. Official documentation describes headless execution, but its existence does not establish a validated tomato reference run.

Sources: https://gitlab.com/grogra/groimp/-/tags/2_1_7 ; https://gitlab.com/grogra/groimp/-/raw/2_1_7/pom.xml ; https://gitlab.com/grogra/groimp/-/raw/2_1_7/LICENSE ; https://download.grogra.de/ ; https://dokuwiki.grogra.de/doku.php?id=01_user_documentation%3A10_additional_interfaces%3Aheadless . The concrete value is a pinned platform source for static semantics checks. Future admitted physiology belongs in separately versioned native C++ modules with independent reference/closure checks, preserving Unity playback and the current S comparator. Scientific source-run/input/flux holds remain unchanged.

## Active gap resolution after user challenge

User: "can you solve the missing gap, or totally gave up?". Resume substantive resolution rather than merely restating holds. Keep Unity/C++, medium initial workers and high validation. New clean worktrees fromfbec837: sp/w4-resolution, sp/w4-evidence, sp/w4-admission.

Astra medium /root/w4_audit owns only W4_RESOLVED_CONTRACT.md and W4_RESOLUTION.md in resolutiontree: propose dimensionally sound bounded original native functionality and explicitlylabelled design conventions; distinguish correct implementation from unavailable empiricalcalibration/exactpaper reproduction. Sol medium /root/w4_reproduction owns W4_EVIDENCE_RECOVERY.md andhandoff in evidencetree, retrievaloutputs onlyliterature/work/w4_recovery_2026-12-03: focused additionalprimarysources throughNOW, noauthorcontact. Astra high /root/w4_validation owns only W4_ADMISSION.md in admissiontree: independently challenge overbroadholds, freeze an implementablecontract and recommend scoped code/tests ownership. No productionadmission until actualcontractreview; nofabricatedobservations or silentbaselinechanges. Roadmap W4-13–15 nowactive.

Contractd1eb68a high-admitted and merged2df666f. /root/w4_kernel Solmedium started on sp/w4-kernel at E:/cropsim_wt/sp-w4-kernel. Owns only core/include/cropsim/research/a2_008_internode.hpp, core/src/research/a2_008_internode.cpp, cli/src/cmd_a2_008_internode.cpp, W4_KERNEL.md, W4_KERNEL_USAGE.md and examples/research/a2_008_internode_v1.json. Exactcontract defines original bounded daily internode experiment; additivefunction/researchCLI withoutSimulation/ABI/Unity/default changes. Implementation owns isolatednativebuildslot initially. Independentteststreeprepared sp/w4-kernel-tests; highreviewer releaseslot afteradmissionhandoff thenreturnsforcodereview. Maininstalledruntime mustnotbeoverwritten.

User reaffirmed delegation and requested clear titles/DOIs for inaccessible documents. Source recovery remainsdelegated; root provided copyable fulltitle/DOI for PhD10.18174/682055 and followuparticle10.1093/insilicoplants/diag030 plusdirectPDF/supplementlinks. Publisher retrieval currentlyblocked400/403; accessible primaryrecords continuebeing investigated throughNOW.

Highadmissionbdc04ed merged. IndependentSolmedium /root/w4_kernel_tests on sp/w4-kernel-tests at E:/cropsim_wt/sp-w4-kernel-tests owns only tests/cpp/research/test_a2_008_internode.cpp, tools/py/tests/test_research_internode_cli.py and W4_KERNEL_TESTS.md. Analytic/nativeandCLI tests against frozencontract; no nativebuilduntilimplementationreleaseslot. Thenisolatedcompiler/sanitizer and relevantbaselinecompatibility, no maininstalloverwrite. Rootnowcoordinatesimplementation, verifier and source-recovery workers; highreviewreturnsaftercandidate.

User supplied E:/Paradicsom_fejlődés/diag030.pdf and diag030_supplementary_data.pdf. Solmedium evidenceowner continues sameownedtwo documents after initialcandidatef78ac78 to inspect identity and rendered equations, comparefollowupdefinitions and assessactualcontractimpact. Rootdoesnotimplement/extractthepaper; delegatedresearchcontinues. Admitted C++ implementation and independenttests continue frozenv1 until highreviewapproves anyneededamendment. RoadmapW4-19active.

High-accepted source recovery14ccfa6 merged. Supplied diag030 supplement resolves author-intended structural conversionA/ASR and persistentCH2O reserve units/carryover; model-equivalent growth cost remainsdistinctfrommeasuredCO2. Heuvelink1995 and Bertin/Heuvelink1993 sourcechaptervariants explainroot/fruit costlineage. W4-13/W4-19accepted immediatelyinroadmap. Nativecandidate333cb8d compiled/smokedbyowner, nowindependenttest/highreviewpending; no prematureacceptedruntimeclaim.

Astra medium /root/w4_audit assigned docs/w4-science-update E:/cropsim_wt/sp-w4-science-update, owns only W4_A2_008_CONTRACT.md, SINGLE_PLANT_SCIENTIFIC_AUDIT.md and W4_SCIENCE_UPDATE.md: supersede stale currentgrowth/stock holds with later-sourcefindings whilepreservinghistoricalaudit. No frozenAPI/equationchanges. All research/implementation/testing substantivelydelegated.

User: "if free agent slot is available, lets use them on oter subtasks!". Free slot assigned /root/w4_leaf_source Solmedium, sp/w4-leaf-source at E:/cropsim_wt/sp-w4-leaf-source based23a984f. Owns only research/wave4/leaf_source_reproduction.py, leaf_source_reference.json, docs/science/W4_LEAF_SOURCE_CONTRACT.md and W4_LEAF_SOURCE.md. Independent sourceprimitive/units/oracle, no nativebuild/GPU orproductionedits. Currentthreeworkers: independentkerneltester, highreviewer and leafsourceworker. Correctedkernel9f31f82 nowpassesMSVC128 andCLI28; clang/ASan/fullPythonpending. Highreview independentlyconfirmed allfourrepresentabilityrejections and two-dayexample. Scientificdocupdate8b167ad alreadyreviewed/merged.

## First substantive Wave4 native component accepted

Source9f31f82, independentverifier48880e2 (testedcombinede117741) andhighreviewf0610c0 cleanlymerged throughf91623c. MSVC128/128, clang128/128, ASan126/126 nofindings,693researchassertions, focusedCLI28 andfullPython378noskips;27named and1572dailylegacyhashesmatch. Rootverified no core/CLI/CAPI/data/tests/Python differences againsttestedcombinedcommit andran testedisolatedCLI on maincheckedinexample:6.945197569413265mg structuralgain,9.929463524350766mgCH2O reserve. Canonicalsharedinstall remainsunchanged. W4-16–18accepted andHTMLupdatedimmediately.

This is a usable opt-in originalC++researchkernel/CLI, not a promotedfullcultivarprofile orUnitycontrol. Threefloatingpointrepresentationfailureclasses found byhighreviewandindependenttests werefixedbyimplementationowner withregressions. Sourceformationcost andreservestock units are supportedbylaterauthorpaper; residualempirical/couplinglimitsexplicit. Leafsourceoracleff4c859 completeawaitinghighadmission, keeps parallelWave4progressactive.

## Next native leaf-source component admitted

Leafcontract/oracleff4c859 merged8071dde andHIGHadmission27690fd mergedthroughc46193e. Independentbisectionchecked95outputs; reproductioncovered19cases/2001points/plantfloorcontrols. Solmedium /root/w4_kernel nowsp/w4-leaf-native at E:/cropsim_wt/sp-w4-leaf-native owns only core/include/cropsim/research/a2_008_leaf_source.hpp, core/src/research/a2_008_leaf_source.cpp, cli/src/cmd_a2_008_leaf_source.cpp, W4_LEAF_NATIVE.md, W4_LEAF_SOURCE_USAGE.md andexamples/research/a2_008_leaf_source_v1.json. Initialnativebuildslotowner.

Solmedium /root/w4_kernel_tests in sp/w4-leaf-tests at E:/cropsim_wt/sp-w4-leaf-tests owns only tests/cpp/research/test_a2_008_leaf_source.cpp, tools/py/tests/test_research_leaf_source_cli.py and W4_LEAF_TESTS.md. Buildslottransfersaftercandidate; targetedASanresearchtests suffice unlessfailures/changesjustifyanotherfulllegacyASan. Include independenttest-sideone-debit source/maintenance/internodehandoff. Astrahigh /root/w4_validation owns only W4_LEAF_NATIVE_REVIEW.md fornewcodegate inexistingadmissiontree. No source/ABI/Unity overlaps orcanonicalinstallwrites.

Finalinternodecurrentstatusdocse1ab43a merged; sourcecorrectnessaccepted9f31/testse117/highf061, usableisolatedCLIexplicitlylinked. No wholeplantcalibration ordefaultprofilepromotionclaimed. Userfree-slotinstruction fulfilled withallthreeusefulworkersactive. W4-20accepted;W4-21–23activeinHTML.

Leaf source candidate7597cd7 committed; developer MSVC/Werror and19 reference cases pass, with high-review subnormal-amplification correction and minimum-subnormal midpoint control. Native slot released to independent verifier. Implementation owner now additionally owns IMPLEMENTATION_STATUS.md for current usage/status synchronization, stays available for fixes, and performs no competing build. W4-21 candidate; W4-22/23 active. All three worker slots remain usefully occupied.


User flagged stale W4-04..10 and absent follow-up information. Reconciled original parents: W4-04/09 accepted, W4-05 partial evidence hold, W4-06/07 active component/integration work, W4-08 queued experiment, W4-10 empirical hold. Added explicit W4-24..35 follow-ups with deliverables, dependencies, owner queues, next actions and gates; removed stale blanket unit/fruit-supplement blocks on independent A2-008 work. Native leaf source46e4592 independently accepted9a6bac6, testedcombinedf073972, handoff11645ff; integration next.

