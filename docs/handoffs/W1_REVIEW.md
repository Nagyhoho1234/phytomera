# Wave 1 independent review

The review worktree started at `a0098b1`. Native extraction `06949dd` moves development, resources and state storage into separate translation units. The coordinator computes daily forcing, calls development and resource realization, applies harvest, totals stocks and selects the lifecycle endpoint in the existing order. The reduced S calculation still uses opening leaf area and biomass. New organs retain their prior append order, ID, parent and birth.

The prospective day owns its organ vector, all six continuation values and staged parameter-cache/evidence updates. New evidence is allocated before inserting the day. Successful publication merges the preallocated cache nodes and swaps the prepared evidence object. The failure cases in independent test commit `f1a5762` cover repeated validation failure after proposed initiation, daily memory refusal, forcing coverage, and observation immutability. Full checks also need the assembled runtime and independent test source compiled together.

The legacy weather correction `7629237` validates supplied hashes against the original stored row representation before loading frames and keeps earlier hash-free input readable. Accounting change `eb97ee2` uses the organ count and serialized event size for both live and decoded committed days. Helper correction `0b1111f` restores the selected literature path after DevShell initializes.

## Review findings under verification

- The initial decoder exempted all day-zero frames from the store charge. Only the canonical empty initialization warrants this exemption.
- Maize can resolve unknown `root_depth_m` to 1.5 m at primary-root emergence. A weekly lateral-root calculation asks for the same key with a 0.8 m fallback. The original decoder restored parameter evidence while dropping the cached effective value. A checkpoint immediately before the first lateral-root day exercises the divergent lookup order.
- In the early editor draft, replacing one schedule cell removed evidence on unchanged cells and accepted unknown v1 controls when saving. The editor owner received both findings before submission.
- The native snapshot and diagnostics read optional clock metadata through unchecked const JSON subscripts. Read a valid crop with the optional simulation block or leaf-clock record absent, exercise a successful step, and verify the resulting snapshot and diagnostics. The extracted read path should preserve the effective fallback without mutating the resolved template.
- If native construction or bundle loading fails before the editor assigns its candidate handle, the early controller pauses the existing timeline and restores playback only when a candidate handle exists. Verify this failure path with a previous run already playing.

## Preliminary disposition

The clean MSVC extraction binary identified `06949dd` in `out/logs/sp-w1-state/extraction-version.json`. Its 92 native tests and 32 legacy fixture cases passed, including the 1,572 frozen daily hashes. The extraction-only run reproduced both known historical serialization failures. The helper test log reproduced the Unicode path issue and verified restoration of an explicit and a default corpus path.

Reviewed follow-up `f16cd55` restricts the day-zero exemption to an empty graph and an empty events array. Follow-up `09ceabd` restores finite cached SI values when present and validates explicit configured values against the resolved crop template. Historical records without cached SI values remain readable. The added maize test crosses a fallback lookup with a different default immediately after resume. Acceptance awaits the optional-clock check, final native and independent tests on the assembled revision, and editor evidence.
