# Derived fruit reference examples

`derived-fruit/1` runs one modeled fruit with prescribed sucrose and solvent exchange and temperature. Use an authored request from the independently maintained `fixtures` directory. From the repository root, run

```powershell
python -m research.wave4.derived_fruit.reference --input examples/research/derived_fruit/fixtures/coupled_refill.json --output "$env:TEMP/derived-fruit-coupled.json"
```

Choose a new output filename in an existing directory. The command stages a complete artifact beside the destination and atomically publishes it with no clobbering. It accepts both normal horizon completion and early terminal water depletion as successful results. Input errors, numerical failures and publication failures appear as JSON on stderr, with exit codes 2, 3 and 4, respectively.

The trace gives per-fruit constituent states, modeled mass and carbon, accepted cumulative transactions, event markers and one-sided rates. Preserve the row order even when two distinct mathematical event times display the same binary64 minute. [Reference methods and scope](../../../docs/science/W4_DERIVED_FRUIT_REFERENCE.md)
