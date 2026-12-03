# W4-82 · Executable derived fruit reference

The standard-library Python reference advances the authored `derived-fruit/1` material and rate laws analytically within each forcing and donor mode. The opening, terminal handling, exact numerical basis and result fields follow the W4-81 contracts. This source is submitted for independent execution and review. [Material](W4_DERIVED_FRUIT_MATERIAL_CONTRACT.md) · [Rate and boundary](W4_DERIVED_FRUIT_BOUNDARY_CONTRACT.md) · [Numerical verification](W4_DERIVED_FRUIT_NUMERICAL_CONTRACT.md)

## Advancement and certificates

Forcing knots are exact rational representations of the submitted binary64 minutes. The exact authored 0.000001 min minimum forcing duration applies to their differences. Rational arithmetic preserves constant-rate donor and water contacts, including exact coincident events and distinct contacts whose reported binary64 minutes coincide. Nonrational quantities use 160-significant-digit Decimal enclosures with directed arithmetic. The Decimal `exp` and `ln` evaluations bound each endpoint with adjacent representable numbers around the correctly rounded result. An alternating-series enclosure evaluates the small-argument hydrolysis complements. The rational formula mass for free water is 18015/10⁹ g per µmol.

Within forcing, analytic hydrolysis delivery is monotone or constant. The solver partitions at maintenance and full-withdrawal delivery thresholds. The stock-backed branch consumes both requests. Upon a certified hexose contact, the subsequent empty branch assigns hydrolysis delivery first to maintenance and then to paired construction and growth oxidation. Equality can hold the donor at zero even while fulfilling the entire demand. A positive-duration empty branch followed by a positive branch marks release at the boundary.

Each active branch has analytic reaction extents and a constant or single-exponential water derivative. The solver evaluates the water stock at a stationary point where present and at the branch end. For a varying decreasing stock crossing, a strict positive/negative bracket is bisected up to 192 times and narrowed to at most 10⁻⁴⁴ min. Constant-rate contacts can use an exact rational time. An unresolved comparison fails with a channel, time bracket and last accepted stocks and cumulative ledger. Root-confirmed terminal W and exhausted H are zero by their event definition. Other amount updates use their analytic stock changes. Closure checks and independently integrated rates belong to verification of the committed solution.

For example, the exact triple contact at 62.5 min uses rational rates and molecular water mass. A different case exhausts hexose at `1/(1+2^-55)` min, strictly before a forcing knot at 1 min. The two rows both report binary64 minute 1. The true contact retains its incoming construction rate of 2⁻⁵⁵ µmol/min. The exact rational certificate and separate row order preserve that difference. A late-failure example accepts an opening water amount of 2⁻¹⁰⁷⁴ g and a first unchanged segment through minute 1. Evaporation at that same numerical rate in g/min during the next 0.75 min leaves mathematically positive water that binary64 would round to zero. The reference reports a numerical failure with its accepted minute-1 checkpoint.

Valid input ranges bound the scenario but do not guarantee that each time, comparison or stock can be certified at this precision and reported on the wire. The reference retains no oxygen or carbon-dioxide stocks. The independent sealed oxidation test accounts for both gases within its enclosing test volume.

## Read-only dense output

The public Python module is `research.wave4.derived_fruit.reference`.

| API | Result |
| --- | --- |
| `load_request(path)` or `parse_request(bytes)` | A validated immutable request |
| `simulate(request)` | A trace of accepted intervals and state boundaries before output sampling |
| `trace.to_dict()` | A JSON-compatible trace using the request's sample times |
| `trace.to_dict(sample_minutes)` | A read-only resampling using an ordered iterable of built-in `int` or `float` times, strictly increasing in binary64 within the requested horizon, with at most 16384 entries |
| `trace.intervals` | Read-only intervals with Decimal `start_min` and `end_min`, `mode`, and `hydrolysis_per_min` |
| `interval.rates(time_min)` | Rate dictionary on that interval's own incoming or outgoing side |
| `NumericalFailure.to_dict()` | Failure diagnostic with prior accepted checkpoint |

Use the Decimal interval bounds for dense queries at their exact returned sides. Positional row order and event brackets retain distinctions hidden by binary64 reported times. Each row gives the constituent and projected mass/retained-carbon fields, markers, left/right rates and cumulative accepted transfers, reaction extents and shortfalls. Event evidence excludes sample markers so changing the output grid does not change it.

The command-line wrapper validates the whole request before advancing and publishes one deterministic UTF-8 JSON artifact. The destination must be new and its ancestors must be directories without aliases through symbolic links or Windows reparse points. The tool stages and flushes the complete artifact before an atomic no-clobber publication in the destination directory. [Command example](../../examples/research/derived_fruit/README.md)

## Author execution

The author ran all 18 authored request trajectories from fixture input revision `cfa70de9be3724565b18578dfc87c70f34e45f7b`. Additional tests exercised decreasing supply through both donor thresholds, a positive-duration empty equilibrium followed by knot release, nonintegral-temperature regime thresholds, and an exact temperature-scaled coefficient of 2⁻¹⁰⁷⁶ min⁻¹ that still depleted water at 6.776037330002776 min. Sparse and irregular dense queries gave identical shared rows and event evidence for the coupled case. Two separate CLI outputs reproduced the coupled artifact SHA-256 `d6f0b491060ebd0d4ec70889bd87219390a33b2c0c718c36a38075f1eb78fa78`. A malformed request, a genuinely late underflow and an occupied output path returned their respective diagnostic statuses and preserved that artifact. These tests are separate from the independent trajectories, quadrature and refinement required for W4-82 acceptance.
