# Stored organ inspector

The inspector reads one committed day for one run. Open **Organ inspector**, search by numeric ID (with an optional `#`) or organ type, and select a row. The type filter also applies to the selected parent's children. The parent button returns to the stored attachment. The list includes retained removed and harvested organs, which can still be inspected after they disappear from the mesh.

The selected ID survives timeline scrubbing within its run. A previously selected organ shows **not born yet** on days before its recorded birth. An ID that is missing on another day shows **unavailable**. Loading an independent run resets the selection, even if it has an organ with the same numeric ID.

## Reading the values

The panel displays committed simulation traits and the state graph. The native mesh/TLS class code describes the organ's type. Several organs can share the same class. The compound leaf's leaflets, the flower's petals, and the fruit's pedicel belong to their organ's procedural mesh [D]. They do not appear as separate organ records.

Birth day uses the scenario's calendar origin. Developmental age is the stored clock in reference days at 20 °C. The two values can differ, and a retained history record shows the value committed on the displayed day. **Attached** means both recorded removal flags are false. A tomato leaf can be attached and receive the senescent tint [D] based on the resolved age threshold. Older records with missing flags show **status unknown**.

Positions, radius and width are shown in metres. Start and end are the native Z-up state coordinates, and foliage end and width are the stored potential dimensions. Lamina area is one-sided in m². Fresh mass is in g fresh and dry mass is in gDM. Maturity for fruit, tubers and kernels is the stored fraction displayed as a percentage. Missing values appear as **unknown**. A stored zero is displayed as zero. A synthetic scan observes sampled returns and has separate measurements. [Native geometry contract](SINGLE_PLANT_GEOMETRY.md)

The **Run parameter evidence** foldout shows related resolved parameter records and their available notes and source references. `[M]` is mapped, `[L]` is located in the source registry, `[E]` is estimated, `[D]` is a design choice, and `[?]` is unknown. A mapped parameter's citation applies to that parameter. The resulting organ value is a model output. In older bundles the evidence may be incomplete or unavailable. The **Stored day events** foldout shows the recorded stop reason and events on that day, including available management phase, target, affected IDs, and fresh and dry amounts. These amounts come from the event record. [Management event fields](SINGLE_PLANT_EVENTS.md)

## Unity integration

- Construct `new OrganInspectorPanel(Action<uint?> onSelectionChanged = null)` and add it to the host's UI Toolkit controls.
- Call `Load(string runKey, JObject snapshot, JObject provenance = null, string runLabel = null)` after selecting a committed day. Pass its snapshot and the diagnostics for that run, including `used_parameters` when available. Create a distinct key for each successfully published run and keep that key while changing days. A label such as `A · Reference tomato` can name the active comparison slot.
- Read `SelectedId` to identify the inspected record. `HighlightId` is non-null only for an attached organ on the current day. The host can highlight vertices with exactly that `organ_id` in the active run's mesh. `Select(uint? organId)` accepts a present ID, the retained selection, or `null` to clear. It returns `false` for an ID outside those cases. A changed selection invokes the callback. `Load` and `ClearRun` never invoke it, so render processing reads `HighlightId` after a change of frame.
- `ClearRun()` empties the inspector data. Parse errors use field paths and preserve the previous decoded state. The panel can be constructed without a native session and performs no simulation or mesh calls.
