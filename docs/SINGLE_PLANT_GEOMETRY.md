# Single-plant geometry

Native meshes read the committed plant graph. The crop template and resolved parameter records remain the source of each organ's pose, size, timing, and provenance. The renderer uses the same inputs for F, B, and S. The S comparator still accounts in gDM, and mesh measurements never feed resource allocation or development.

## Tomato morphology and provenance

| Organ | Committed inputs | Procedural display decisions [D] |
|---|---|---|
| Compound leaf | Attachment, potential rachis end and width, realized growth fraction and area | Basal petiole and narrower rachis, four paired lateral blades and one terminal blade. The blade outline tapers at both ends and arches slightly. LOD 0 adds shallow lobes. All levels retain the same blade count and organ ID. |
| Cotyledon | Attachment, potential end and width, realized growth fraction and area | One simple unlobed blade. Cotyledon area follows its individual record. The plant's `leaf_area_m2` metric sums true leaves. |
| Truss and flower | Separate inflorescence axis and, after anthesis, the existing flower with its own pose and radius | A truss axis and one stylized five-petal ornament for the flower record. The five petals are display components of that record. |
| Fruit cohort | Each fruit's stored center, radius, maturity and parent truss | A tessellated sphere and a narrow pedicel from the truss endpoint to the fruit surface. The pedicel shares the fruit's ID. Fruit color runs from green through amber to red with maturity. Every attached fruit has its own mesh ID. |

For example, the generic tomato template marks reference leaf length and width, senescence age, and fruit radius as estimates [E]. The compound blade outline, fruit pedicels, and palettes are procedural [D] geometry. They have no cultivar calibration. The renderer creates no latent buds, extra flowers, fruit transitions, or axes. Existing stem, root, maize, and potato primitives retain their geometry. [Tomato template](../data/crops/tomato/tomato.yaml) [Parameter decisions](CROP_PARAMETER_DECISIONS.md)

## Measurement and detail levels

For tomato foliage, the realized tip lies at `start + growth × (end − start)`. The mesh uses the committed area to size blade widths at each level of detail. Each blade strip's stations have a fixed centerline and parallel cross-sections, so its faceted area is linear in width. The renderer sums the unscaled one-sided areas and multiplies blade widths by the ratio of target to unscaled area. This sets surface area without changing the state or the committed axial growth fraction. The stored width informs the blade layout. The outer width of the final projected compound silhouette can vary with pose, curvature and tessellation.

The tests measure area with cross products on float32 mesh vertices. They count each face pair once and exclude the singly wound petiole and rachis. The measured area sums all laminae, including parts that overlap from a particular viewpoint. The test allows a relative tolerance of 0.01% or an absolute tolerance of 0.00000002 m² for small leaves. LOD 0–3 use 8, 6, 4 and 3 intervals per blade. Zero-area foliage has no surface.

Fruit body measurements exclude the pedicel. The tessellation samples the poles and all four equatorial cardinal points. For the audited fruit, each bounding extent agrees with the committed radius within 0.0000002 m. Volume measured by signed tetrahedra on the inscribed mesh underestimates `4πr³/3` by design. LOD 0–3 use 24, 16, 12 and 8 azimuthal segments and half as many polar segments. The maximum test deficits are 3.0%, 6.5%, 11.2% and 23.5% respectively. These are geometric tolerances. The model's mass convention remains independent of the polygonal volume.

## Playback and identity

At an integer day, only attached, unharvested organs contribute triangles. A tomato leaf past its existing calendar-age senescence threshold remains visible with an increasing ochre tint over the existing 30-day decline interval. The renderer reads the already resolved threshold or its recorded template value for older bundles. If the threshold is unavailable in both records, the ordinary leaf color is used. A removed leaf, pruned organ or harvested fruit stays identifiable in the committed graph and disappears from the mesh at the closing commit.

Fraction 1 yields the closing day's mesh. Within a tomato day interval, retained foliage area interpolates linearly, and a newly visible foliage organ scales its linear growth by the fraction and its area by the fraction squared. An organ due to leave the mesh keeps its opening pose and size until the next commit. Fractional geometry is for playback. Trait and event records belong to the immutable integer days.

Every triangle carries the stable ID of its organ and the scientific class mapping through its vertices. A leaf's blade and rachis share one leaf ID. A class can cover several organs. For instance, all fruits use class 5 and all inflorescences use class 14. Masking filters triangles by the existing groups without renumbering IDs. OBJ adds groups named `organ_<id>_class_<code>`. PLY adds `uint organ_id` and `ushort organ_class` vertex properties. glTF records `organ_id`, `organ_class`, `first_triangle` and `triangle_count` in `meshes[0].primitives[0].extras.organ_ranges`. Each range covers consecutive triangles in index order starting at a zero-based triangle offset. Point exports keep their existing ID and class fields. A synthetic scan observes the visible triangulation and may return different positions or organ counts as geometry and detail level change.

A glTF export references its adjacent `.bin` file with a relative URI. The URI percent-encodes reserved characters and non-ASCII UTF-8 bytes. The sidecar keeps the output's original basename and the `.bin` extension.
