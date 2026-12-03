# W4 committed Research geometry

This display contract [D] extends the read-only Unity Research interface to 3D geometry for the two version-1 Twiggy Red run families. The selected frame uses the imported committed DAT, including the initialized transplant at DAT 0 and the post-transition snapshot at later dates. [Research playback contract](W4_RESEARCH_UI_CONTRACT.md)

## Dimensions and poses

The viewport accepts `twiggy35-inventory-v1` declarations that match the frozen `equivalent_leaf_geometry` convention. The declaration comes from `implementation.resolved_parameters`. Supported values are a main first azimuth of 90°, phyllotaxis of 137°, branch inclination 30° from vertical, and cotyledon azimuths 0° and 180°. In the order cotyledon, main rank 1, and other foliage, the lamina inclinations from vertical are 90°, 90°, and 70° and the rectangle length-to-width ratios are 5, 1, and 2. The producer's declaration records the literature and design provenance for these values. [Native serializer and parameter provenance](../../core/src/sim/w4_plant_io.cpp)

| Shape | Source |
|---|---|
| Internode | Read the snapshot's `stem_length_m` and `stem_diameter_m`. Each cylinder starts at its native parent internode tip, or at the basal origin for the parent-zero internode. The main axis is vertical. Branch axes 1, 2 and 7 use the heading of their corresponding main-axis rank and rise at the native branch inclination. |
| Cotyledon and leaf | Read `intrinsic_lamina_area_m2` and place the base midpoint at the native parent internode tip. For area A and aspect r the length is √A × √r and width is A / length. Cotyledons and the paired first main leaves face opposite directions. Other leaf azimuths follow the native axis and rank convention. The one-sided rectangular footprint is the optical model geometry. The midrib is color within the plane. |
| Truss support | [D] An illustrative stem starts at the native support organ's parent internode tip. Its length is 0.035 m × (support structural dry mass / 488 mg)^(1/3). Its heading is the rank-derived display azimuth plus 60°, with a downward slope of 0.24. |
| Fruit | [D] Each attached fruit is placed on its own native truss using its slot, in pairs spaced along the support. A short illustrative pedicel leads to the fruit, with radius 0.014 m × (fruit structural dry mass / 1060 mg)^(1/3). Green and red encode attached unripe and ripe fruit. Slots are never compacted after thinning. |
| Root | [D] An illustrative branching root pool starts below the basal shoot origin. Its depth is 0.048 m × (root structural dry mass / 100 mg)^(1/3). The root pool stays one native organ. Its lateral shapes have no individual native IDs. |

All positions are projected from native `(x, y, z)` to Unity `(x, z, y)`, in metres. Only issued, attached organs contribute. Zero-stock births remain available in the inventory and have no biomass surface. Removed organs have no mesh on or after their removal DAT and retain their historical table records. Going back to an earlier DAT restores its committed shape and attachment.

When an organ supplies any of the three native dimension fields, all three must be finite nonnegative numbers. Positive stem dimensions apply to attached positive-stock internodes and positive lamina area to attached positive-stock foliage. Bundles with an omitted or different pose declaration or a selected frame missing dimensions retain their inventory and show a geometry availability message. Geometry uses the serialized dimensions directly. [Native pose implementation](../../core/src/sim/w4_plant_geometry.cpp) · [Native area definition](../../core/src/sim/w4_plant.cpp)

## Presentation and interpretation

The off-screen Research camera draws the attached geometry into a RenderTexture in the viewport. The camera starts fitted to the initially selected snapshot and expands the framing as needed to contain other visited days in that run. Keeping the same framing when scrubbing to a smaller plant makes the modeled change in size visible. Dragging orbits the view, scrolling changes magnification, and Reset view restores the default orientation and fits the current snapshot. The renderer does not execute a native step, rerun optics, change the input or state hashes, or produce a new biological result.

The rectangular leaves follow the admitted model's one-sided optics geometry. The illustrative truss, fruit and root shapes encode identity and dry stock or attachment. Measured canopy morphology, fruit fresh volume, fresh yield, water content, sugar concentration, Brix, and physical root depth are outside the visualization?s claims. Each run keeps its own modeled evidence and provenance. [Scientific limits](W4_RESEARCH_UI_CONTRACT.md#trust-comparison-and-export)
