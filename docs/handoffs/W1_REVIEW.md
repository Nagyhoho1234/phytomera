# Wave 1 independent review

The review worktree started at `a0098b1`. Native extraction `06949dd` moves development, resources and state storage into separate translation units. The coordinator computes daily forcing, calls development and resource realization, applies harvest, totals stocks and selects the lifecycle endpoint in the existing order. The reduced S calculation still uses opening leaf area and biomass. New organs retain their prior append order, ID, parent and birth.

The prospective day owns its organ vector, all six continuation values and staged parameter-cache/evidence updates. New evidence is allocated before inserting the day. Successful publication merges the preallocated cache nodes and swaps the prepared evidence object. The failure cases in independent test commit `f1a5762` cover repeated validation failure after proposed initiation, daily memory refusal, forcing coverage, and observation immutability.

The legacy weather correction `7629237` validates supplied hashes against the original stored row representation before loading frames and keeps earlier hash-free input readable. Accounting change `eb97ee2` uses the organ count and serialized event size for both live and decoded committed days. Helper correction `0b1111f` restores the selected literature path after DevShell initializes.

## Findings during review

- The initial decoder exempted all day-zero frames from the store charge. Only the canonical empty initialization warrants this exemption.
- Maize can resolve unknown `root_depth_m` to 1.5 m at primary-root emergence. A weekly lateral-root calculation asks for the same key with a 0.8 m fallback. The original decoder restored parameter evidence while dropping the cached effective value. A checkpoint immediately before the first lateral-root day exercises the divergent lookup order.
- In the early editor draft, replacing one schedule cell removed evidence on unchanged cells and accepted unknown v1 controls when saving. The editor owner received both findings before submission.
- The native snapshot and diagnostics read optional clock metadata through unchecked const JSON subscripts. The requested regression omitted the simulation block or leaf-clock record and exercised a successful step and replay.
- If native construction or bundle loading failed before the editor assigned its candidate handle, the early controller paused the existing timeline. The requested controller regression used a previous run already playing.

## Extraction evidence

The clean MSVC extraction binary identified `06949dd` in `out/logs/sp-w1-state/extraction-version.json`. Its 92 native tests and 32 legacy fixture cases passed, including the 1,572 frozen daily hashes. The extraction-only run reproduced both known historical serialization failures. The helper test log reproduced the Unicode path issue and verified restoration of an explicit and a default corpus path.

Reviewed follow-up `f16cd55` restricts the day-zero exemption to an empty graph and an empty events array. Follow-up `09ceabd` restores finite cached SI values when present and validates explicit configured values against the resolved crop template. Historical records without cached SI values remain readable. The added maize test crosses a fallback lookup with a different default immediately after resume.

## Final native source

Accepted native revision `725c8f6f102d072dbae515681e3fdf7c5877547b` and documentation tip `c1afff5` for combined verification. The final change centralizes the effective leaf-clock selection, uses a checked lookup in diagnostics, and preserves the original named-set clock records. The regression omits either the whole optional simulation section or only the clock record, checks day zero and day 30, and compares continuous and resumed bundles without changing the source template. Clean MSVC Release logs under `E:/cropsim_wt/sp-w1-state/out/logs/sp-w1-state` identify the tested revision, 97 passing native checks, both historical defect probes passing as ordinary assertions, 13 selected baseline cases with all 1,572 frozen hashes, and 24 passing v1 Python checks.

**Accept native state and independent tests for integration.** Combined test tip `879bd5738f9474c5dcdbc9fdc2ab2f76213c490a` includes the native source above. Clean binary `b3916380b485` passed 101 CTest cases, including all four independent rollback, forcing and observation cases. Both new replay probes failed on the frozen Wave 0 executable and passed on this runtime. Test revision `bdc8b5f` removes the expected-failure markers and retains the assertions. The two complete Python modules passed 45/45, including all 27 crop/parameter-set/variant combinations, 1,572 frozen day hashes for nine reference trajectories, resource closure computed from individual organs, repeated event-boundary resumes, and an original v2 fixture at its historical budget. Evidence is in `E:/cropsim/out/logs/sp-w1-verification`.

## Editor and integration decision

**Accept editor `65739993d128444c2a44fd8e56b7be77d3b25181` for integration.** Source inspection covered the v1 model, five exploratory presets, UI fields and callbacks, controller publication, native session wrapper, managed tests and Unity tests. The draft keeps imported supported fields and exact uint64 seeds. A requested day from zero through 5,000 is a separate execution argument. Saving a relative template elsewhere preserves its target and replaces the file only after writing a separate temporary file. Native execution resolves crop-specific values and validates weather content and coverage.

Edits preserve mapped evidence for unchanged schedule cells, replace changed values with design evidence, and invalidate obsolete weather hashes. The editor rejects unsupported properties, including extra keys in scenario metadata. An immutable request supplies a separate native simulation. The controller reads the result and mesh before replacing current playback. Failed creation, missing bundles, uncovered horizons and cancellation retain the previously loaded simulation, report, selected day, hash and playing state.

Exact-revision logs `dotnet-6573999.log`, `editmode-6573999.log` and `editmode-6573999.xml` in `E:/cropsim_wt/sp-w1-editor/out/logs/sp-w1-editor` show 21/21 engine-free checks, 20/20 Unity EditMode checks, zero skips and Unity exit 0. The suite exercised the real controller and native session, three resolved F/B/S fixtures, and edited-weather replay. This isolated editor verification used the frozen Wave 0 native DLL. The coordinator owns merged-native compiler/sanitizer and integrated Unity/player verification. Scientific calibration and general scheduled management remain separate work.

## Debug sanitizer budget finding

The integrated MSVC ASan Debug run at `966b96b` passed 98/99 CTest cases. The failing test changed a genuine Release checkpoint's configured budget from 512 MiB to its recorded Release usage of 5,520 bytes. The loader reported a budget refusal. The log shows no sanitizer memory error. The documented store charge depends on the active native type sizes, so a Debug build can legitimately need more than the artificial 5,520-byte limit for the same frames.

A test-only correction is warranted. Independent inspection of the original fixture found ten charged days, sixteen organ records across those days and 48 UTF-8 bytes of serialized event arrays. The expected charge on the target build is therefore `10 * sizeof(Day) + 16 * sizeof(Organ) + 48`. On every build, verify the unmodified archive's frames and continuation, the independently calculated charge, successful replay at that charge, and refusal one byte below it. Verify the 5,520-byte historical threshold too, with success when it fits the calculated target layout and a specific budget refusal otherwise. This preserves the historical Release requirement.

Accepted test-only change `f2fe3428e7928a331882601c87b6937e603fa68a`. Its three threshold checks and the unmodified replay use the independent formula above. The observed charge on the merged runtime was 5,344 bytes on Release and 5,712 bytes on the ASan Debug build.

## Async completion and immediate readback

On integrated MSVC Release `966b96b`, the scanner ABI case observed `CS_OK` from `cs_job_wait` followed immediately by `CS_E_BUSY` from `cs_scan_points`. The scanner worker published success while it held the scanner mutex. The simulation worker had the same ordering. Both workers also changed the condition-variable predicate outside the waiter mutex, allowing a waiter to miss the completion notification. The recorded failure is in `E:/cropsim/out/logs/sp-w1-integrated/msvc-release-test.log`. A separate pre-fix probe observed zero failures in 2,048 iterations per worker.

**Accept `ca027df92daecaac7846e2b32a6ddb39d86b711c` for integration.** On every exit path, both workers drop their target lock, commit the error, final progress and terminal status under the job mutex, then notify waiters. An atomic terminal status makes the once-written error visible to status pollers. Completion publication acquires neither the registry lock nor the target lock while holding the job mutex. The worker retains its shared job and target through notification. Context teardown still requests cancellation and joins its worker pool before releasing registered resources.

The new ABI regression alternates `cs_job_wait` and `cs_job_status` over 64 scanner jobs and 64 simulation jobs. Each first read requires success, and each completed simulation reports progress one. Simulation jobs exercise one day advance followed by 63 fast completions at that day. Existing cases cover full simulation, worker error diagnostics, handle invalidation and context teardown. Independent review covered source and tests. In `E:/cropsim_wt/sp-w1-state/out/logs/sp-w1-state/matrix-fix`, both version manifests identify clean `ca027df92dae`. The seven targeted CTest cases passed on MSVC Release and MSVC ASan Debug, including the corrected historical budget case on both builds. The immediate-read regression also passed 20 consecutive MSVC Release runs. The coordinator owns the full merged matrix.
