# Wave 2 independent review

## SP-05 native geometry

**Accept geometry implementation `ed45c82c81819d9739b9f91a7acda6bdb792012e` and its documentation-only handoff `91447addf50f961591c1f18865f3dd95a51f0167` for integration.** Tomato geometry reads committed areas, growth fractions, radii, poses, maturity and visibility. The senescence lookup reads the effective parameter cache or embedded template without adding parameter evidence. The renderer assigns the existing organ ID to each display surface. Procedural blades, petiole, pedicel, petals and palette carry design provenance [D]. Archived trait values and S dry-matter accounting remain the authorities for biology.

The tests compute one-sided triangle area independently with vertex cross products, counting each pair of blade faces once and excluding singly wound structural supports. They exercise F/B/S, four detail levels and three ages. The exported day-95 measurements across all twelve variant/LOD pairs show maximum absolute per-organ area error below `6.24e-9 m²` and maximum relative error below `0.00362%`. Sampled fruit body extents agreed with stored radius within `2.40e-8 m`. The documented maximum volume deficit grows from 3% at LOD 0 to 23.5% at LOD 3. These checks measure visual geometry and do not establish crop calibration.

At fractional days, newly visible foliage scales its linear size by the fraction and area by its square. An organ hidden by harvest or removal retains its opening pose until the integer commit. The tests check closing-endpoint equality, binary-identical mesh replay, and equality of bundle, parameter-bearing diagnostics and relevant snapshot around mesh calls. Export tests read actual OBJ groups, PLY properties and glTF triangle ranges backed by the binary index stream, including unsigned ID `4000000007`. Empty glTF emits a scene without a mesh. The native case also checks scan return IDs against the committed tomato graph.

I inspected `exact-version.json`, CTest and pytest results, the baseline comparisons and export measurements in `E:/cropsim_wt/sp-w2-geometry/out/logs/sp-w2-geometry`. The Release manifest identifies clean `ed45c82c8181`. All 107 native cases passed. All 34 frozen-baseline checks passed, covering 1,572 day hashes and 27 crop/set/variant combinations. I separately exported day-20 LOD-1 maize and potato meshes with the geometry binary and Wave 1 main binary. The complete glTF geometry buffers matched byte-for-byte for each crop. Both versions share an existing glTF filename limitation. When the basename contains `#`, the exporter writes the raw filename into `buffers[0].uri`, so URI resolution treats the suffix as a fragment and misses the real sidecar.

## SP-03 event runtime

**Hold `173289bcb51b492e201c1e883b39c601a1283342` pending bundle replay corrections.** Independent CLI probes used the unchanged `preview-173289b` executable and the day-43 checkpoint produced by `rx958-top-and-prune.json`.

- Changing only `continuation.cumulative_harvest` from zero to 123 produced a successful resume and 123 g of phantom harvested mass on day 44.
- Adding 1 g to the saved day-43 `removed_dry_g` succeeded on load, leaving the published frame inconsistent with its removed-organ records. Changing an event ID only in `manifest.resolved_inputs.management_events` also succeeded.
- Changing the format to `cropsim-run-2`, setting the run spec to v1, and removing its schedule and related evidence allowed replay with all four committed management records and the v3 continuation still present. The old loader discarded the topping state.
- A management record with target ID `5.0` passed the comparison against the integer target. The schema requires exact integer identity fields at scenario input and the v3 decoder already checks organ graph integer fields explicitly.

The runtime owner received these cases. Exact corrected source, independent adverse-case tests, historical replay and merged geometry/management visibility remain necessary for runtime acceptance.

## SP-04 scenario editor

Inspected `9a898488de6f8bafb9989ff9311f100a66b70fbe` and the handoff `006a3dd065a27f1766c16c288ab88f53614878a3`. The engine-free log `E:/cropsim_wt/sp-w2-editor/out/logs/sp-w2-editor/dotnet-9a89848.log` records 25/25 checks. Input retains submitted order, exact uint32 target IDs and uint64 seeds. The editor rebases field evidence by stable event ID and only switches v1 to v2 when an event is added. A new execution uses a separate scenario request. Graph targeting reads committed playback, verifies matching scenario inputs and checks that external files still resolve the same way. The native Unity integration case checks the sorted plan, affected IDs, checkpoint cursor and resumed day hashes. Unity/native execution evidence and final editor acceptance are pending.
