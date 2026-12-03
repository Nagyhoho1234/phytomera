# Independent public-data admission review

The decisions below authorize prospective comparisons against the frozen model at `0a547c6`. Each decision applies to a particular measured quantity and native operator. Numerical performance belongs to W4-72. I inspected the deposited bytes and native source before reviewing the authors' machine-readable contracts. No model–measurement residual was computed for this review.

## Custody and scope

| Retained archive | Independently recomputed SHA-256 |
|---|---|
| Šalagovič et al. Mendeley v1 ZIP | `2cbe3ab35aea801321aa00d999addb8bb7b7343436e02c76fc982ec3b63ee332` |
| Righini et al. 4TU v1 7z | `45a9897791d5655f0a695ce4f64287e15ffa3edf6cb59e4a00dffb2d336492da` |
| Hemming et al. AGC edition 2 7z | `b889e9ab1663fe3b8a90a3dab71d4340a6ecd49492532c43784cc82d799708ca` |

I read workbook cells directly from the ZIP and streamed CSV members from the 7z archives. I compared the published dictionaries to their headers, sample keys and units, the dwarf trial allocation to Table 3 on physical PDF page 6, and the model terms to `core/src/sim/{w4_plant.cpp,w4_plant_io.cpp,resources.cpp,simulation.cpp}` and the tomato template. All three are public trials outside the Twiggy Red source experiments. A new component result has no automatic effect on the existing W4-30/31, W4-68/69 or BIO gates.

## Leuven individual foliage

**Accept conditional transfer screening at `4e0788ecb77f40f364dec3ba8afa6ecbd6bdbdb1`.** The deposit distinguishes gram weights from percentage fields. Its 51 area/mass rows occupy 13 plant-by-date groups and four planting ages (16, 10, 12 and 13 rows). The independent extraction found 39 exact leaf keys and corresponding matching gram pairs in the companion mass workbook. The other 12 area observations have different recorded leaf IDs at DAP 71. Use the area workbook once and repeat without that date. No observation enters fitting.

Native one-sided area uses 21.72114 mm² per mg of whole-leaf structural mass. Total dry weight constrains that structural mass only under a tissue mapping. If all blades producing the measured area were weighed but supporting axes were discarded, the native minimum blade fraction 0.75 supplies a more permissive bound. Preserving both tissue fractions and both area conventions prevents an assumed dissection or surface convention from deciding the result alone. DAT0/DAT1 native readback must recover the slope for multiple attached foliage masses and zero area on nonfoliar organs before applying it as a linear operator.

Report observed minus upper area and its positive part in m². Preserve plant-group equal weighting, raw results, last-digit adverse rounding and additional ±10% design stress. A replicated conditional excess must persist above 10⁻¹² m² on at least two plants at two DAPs in the two-surface, 0.75-blade, adverse-stress case both with and without DAP 71. Otherwise the robust outcome is inconclusive. The deposit alone cannot establish cultivar identity, true leaf structural mass, dissection or area method. Direct leaf allometry validation and ranked internode allometry remain held. [Frozen leaf contract](../science/public_validation/LEAF_ADMISSION.md)
## Hoogstraten individual fruit

**Accept conditional S diameter and shared F/B total-DW transfer at `593be81ec118ffc5fea70c8109933df3d4782d71`.** The archived workbook and 2020 dictionary hashes match the frozen JSON. I found 429 unique date/DAA/zone/position/random-sample keys, 365 positive diameter/FW pairs and 166 complete triplets. Date minus DAA identifies two anthesis waves. June has 82 eligible fruits over seven dates and supplies reference diagnostics. September has 84 over seven dates and supplies the held-out comparison. No fitting is authorized. The two zones share the greenhouse and the sample numbers recur. Keep the CSV copies and 2021 foliage out of the denominator.

The generic S code uses realized fresh mass to set radius, clipped at the template's 26 mm and 75 g. The target is a caliper maximum compared to one modeled spherical diameter. The F/B branch multiplies realized fresh mass by the template's 0.056 dry fraction, which supplies a total fruit DW proxy. Both tests condition on measured fresh mass. The preregistered method requires native reproduction at multiple positive masses before the adapter applies either rule. Native synthetic probes are controls, with their inputs and stock template identities recorded. Report native-reachable support separately and mark cap exceedances. No measured target is a permitted probe input or parameter-selection variable. Any intentionally conditional fixture with modified inputs must still be accompanied by conventional default-model parity.

Use signed prediction minus measurement. The held-out date-balanced MAE and absolute bias limits are respectively 5 and 3 mm for diameter and 0.5 and 0.3 g for DW. Diameter additionally requires at least 80% of held-out samples within 75 g. Report date and zone results, row-pooled RMSE, seven leave-one-date-out summaries and DW sensitivities at 0.047 and 0.065. Cultivar, detailed shape and assay precision remain unresolved. These comparisons cannot validate structural dry mass, longitudinal fruit growth, transfer fluxes or a trajectory under Belgian forcing. [Frozen fruit contract](../science/public_validation/FRUIT_ADMISSION.md)
