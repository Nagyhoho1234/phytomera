# W4 Research plant viewport handoff

The Research viewport renders the committed Twiggy Red plant at the selected DAT. The adapter exposes the native per-organ lamina area, stem length and stem diameter. The geometry projection uses the frozen pose declarations and native attachment graph. Fruit size illustrates structural dry mass, and root and truss shapes are illustrative [D]. [Geometry contract](../science/W4_RESEARCH_GEOMETRY_CONTRACT.md)

## Integration

`ResearchPlantView(VisualElement viewport)` owns the camera, mesh, render target and gestures. Wire `SetDay(ResearchDay, ResearchRunMetadata)` to the selected Research timeline day and pass a null day when unloading. Dispose with the panel. The UI Toolkit image is `research-plant-image` and the reset button is `research-plant-reset`. The URP camera is disabled during ordinary scene rendering and draws on an explicit off-screen request only. The render output is available to GPU readback through the image's RenderTexture.

## Verification

The Release managed suite passed 47 checks with the native opening sample, the full REF depth-1 run and the full LOD depth-1 removal run. Tests checked the native one-sided optics area, serialized stem diameter and length, leaf orientations, all three branch axes, changed pose declarations, missing or malformed dimensions, zero-stock births, attached identities and fruit 34 on both sides of DAT 28 thinning. Native inventory snapshots and opening diagnostics were read directly for the expected area. [Managed tests](../../tools/dotnet/CropSim.Core.Tests/ResearchGeometryTests.cs)

The normal test entry point uses the tracked DAT 1 sample and the full REF sample when present. To include the archive checks, point `CROPSIM_RESEARCH_GEOMETRY_FULL` at the accepted REF DAT 80 sample and `CROPSIM_RESEARCH_GEOMETRY_THINNING` at the accepted LOD DAT 80 archive, then run `dotnet run --project tools/dotnet/CropSim.Core.Tests --configuration Release`. The native fixture lineage and independent removal oracle are in the earlier viewer acceptance handoff. [Native fixture lineage](W4_RESEARCH_VIEWER_TESTS.md#native-input-lineage) · [Removal oracle](W4_RESEARCH_VIEWER_TESTS.md#removal-oracle-and-units)
