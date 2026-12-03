# Conditional single-fruit transport

The research command integrates water and retained carbohydrate-origin carbon for one fruit under prescribed conditions. Water is in g per fruit. Retained carbon is the opening assigned carbon plus carbohydrate imports less the two prescribed carbon losses, in µmol C per fruit. Carbon remains in that ledger through internal chemical transformations. Fresh mass, skin area, turgor, osmotic pressures and receiving-side concentration are independently prescribed. The command produces exchange and stock ledgers without estimating fresh mass, sugar partition, dry matter or Brix. [Numerical contract](W4_FRUIT_NUMERICAL_CONTRACT.md) · [Independent admission](../handoffs/W4_FRUIT_NUMERICAL_ADMISSION.md)

## Run the examples

From the repository root with a built `cropsim` on PATH:

```powershell
cropsim research fruit-transport --input examples/research/a2_012_fruit_transport_capped_v1.json --output fruit-capped-ledger.json
cropsim research fruit-transport --input examples/research/a2_012_fruit_transport_v1.json --output fruit-evaporation-ledger.json
```

The capped example admits xylem and phloem water, passive sucrose, cap-limited sucrose advection and active hexose. Its beginning phloem water rate is 0.000229341 g/min, and the solvent-ratio sucrose rate is approximately 0.00001994269565 g/min. The accepted advective rate is 0.0000085575 g/min. Accepted sucrose and active hexose contribute carbon once, and the two prescribed respiratory losses remove carbon separately. The evaporation fixture has constant carbon at 100 µmol C with water declining from 0.8 to 0.7998848 g over 60 min.

The command writes the complete ledger to the required destination. Exit code 2 reports request validation, 3 reports file I/O, and 4 reports a physical-domain or numerical integration failure. A failed request preserves a previous destination file.

## Request

Supply strict UTF-8 JSON with `experiment_id` equal to `a2-012/conditional-fruit-transport/1`. The two examples give all synthetic driver names and required unit strings. `start_minute` and `end_minute` are integer minutes since anthesis. Opening water and retained carbon each require an explicit amount in the `opening` object together with its provenance. Every driver series has a case-sensitive `unit`, nonblank `provenance` and a list of `knots` containing numeric `minute` and `value` fields.

- `synthetic-piecewise-constant` requires all five `climate` series, including prescribed saturation vapour pressure in Pa. Temperature coverage starts at minute zero even for a later inventory opening. The remaining climate and tissue series must cover the inventory window.
- `s2-sine21` and `s2-sine25` derive temperature, sap sucrose fraction, xylem potential, ambient humidity and saturation vapour pressure. Omit the `climate` member. The allowed inventory windows lie within day 4 through day 55 and day 4 through day 46 after anthesis respectively. The clocks include the full prescribed sine history from anthesis.
- Include all nine `tissue` series. Supply measured or explicitly synthetic provenance and enter zero losses and respiratory water when those exchanges are absent. A receiving-side mass fraction uses grams sucrose per gram receiving solution.
- Each knot holds through the interval until the next knot. Times are strictly ordered and may be subminute. Include a final knot at `end_minute` for every series. A record at a knot shows the new forcing. The rate integral approaching that knot uses the previous forcing and transfers no impulse at the knot.
- Set `parameters.active_b` to `0.9799` for the printed active plateau or `0` for the synthetic inactive control. The plateau requires strictly positive sap sucrose fraction and assumes a clamped external hexose supply.
- Optionally supply all three `controls` fields to tighten the defaults. The default `max_step_min` is 1, `absolute_tolerance` is 1e-10 in each integrated channel's native unit, and `relative_tolerance` is 1e-8. For convergence verification use 0.5 min with 1e-11 and 1e-9, then 0.25 min with 1e-12 and 1e-10. The output samples remain on the same integer minutes.

The solver requires water and retained carbon to remain nonnegative and their combined water and nominal carbon mass to stay at or below prescribed fresh mass. A prescribed mass jump adds no water or carbon. An unresolved interval near a physical boundary rejects with the interval and affected stock. A resolved zero, including exact terminal depletion, is allowed.

## Ledger

`input_sha256` hashes the exact request-file bytes. Whitespace changes affect this digest. UTF-8 JSON numbers round-trip at binary64 precision. The ledger records source and design provenance, the applied parameters, units and forcing-series coverage.

`records` holds the prescribed driver values, activity hours and diagnostic degree-days since anthesis. `exchange.per_minute` gives instantaneous rate magnitudes in their named directions, with reflection, phloem hydrostatic pressure and branch flags alongside. `cumulative` gives integrated transfers since the opening. The uncorrected advective mass, solvent-ratio raw mass, cap-accepted mass and rejected mass are separate fields. Only cap-accepted advection contributes carbon. Active sucrose equivalents and the equal glucose and fructose amounts describe the same import.

`whole_window` and `daily_and_partial_balances` contain opening and closing stocks, transfers and reconstructed residuals. Daily balances split at anthesis-aligned multiples of 1,440 min and include partial days. Check water from opening water plus xylem, phloem and respiratory water minus evaporation. Check carbon from opening carbon plus twelve times the sum of accepted advective and passive sucrose in µmol and active sucrose equivalents, minus maintenance and growth carbon losses. Convert sucrose grams using 342.3 g/mol.
