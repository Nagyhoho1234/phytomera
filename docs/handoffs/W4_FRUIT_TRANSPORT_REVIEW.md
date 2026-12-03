# W4-44 independent conditional fruit transport review

## Initial decision

**REVISE** source `431e209795dbe31811e4a7caf8b435598d19c1db`. It admits the prescribed exchange and stock bookkeeping on ordinary controls, but silently accepts a proven breach of a physical bound in three binary64 examples. These examples exercise the committed CLI from the independent verifier at `75d1d39559b454fac642923b01ba4415ef0b4931`, with identical production files. The [normative admission](W4_FRUIT_NUMERICAL_ADMISSION.md) explicitly requires failure for a demonstrated excursion, including excursions small compared with the reporting or closure tolerance.

## Reproduced failures

Start from the frozen synthetic evaporation fixture. Use 21 °C, no active uptake, no hydraulic flow, zero respiratory transfers unless indicated, RH=.99 to turn off evaporation, and equal Cp=Cf=.08 unless indicated.

| Probe | Result on the submitted CLI | Independently required result |
|---|---|---|
| One minute, F=W₀=1 g, C₀=0, respiratory water 2⁻⁵⁴ g/min | Success. The exported transfer is positive, reported W=1 and residual=0. | F−W is exactly −2⁻⁵⁴ g after the minute. Reject and preserve a previous output file. Rw=0 at the same opening is valid. |
| Zero-minute opening with F=12×10⁻⁶ g, C₀=1 µmol C, W₀=2⁻⁷¹ g | Success. The carbon alone occupies F on the implementation's nominal carbon basis. | The positive water already exceeds available capacity. W₀=0 with the same F and C is valid. |
| One minute, F=1 g, W₀=.5 g, C₀=0, Cp=.08, Cf=0, skin area 1 cm² | The passive-only run yields binary64 import `0x1.cc2cd138104f0p-16` µmol C/min. With growth loss equal to this rate and maintenance set to 2⁻⁷⁴ µmol C/min, the CLI succeeds and reports C=0. | An independent compensated sum of the three *emitted* transfers gives −2⁻⁷⁴ µmol C. Reject. The paired run with maintenance zero is admissible. |

The initial mass predicate first rounds F−W before multiplying and subtracting the carbon mass. The trial state and knot checks also collapse the compensated stock to a single binary64 value before computing headroom. Instantaneous net water/carbon sum the terms in ordinary floating-point order, and interval-rate bounds can make the same cancellation. Conservation tolerances allow normal numerical error in reported ledgers. A strictly positive transfer into an already full fruit and a strictly negative net rate at an empty carbon stock have a definite sign. Preserve signed information before subtracting near-equal stocks or fluxes across the instantaneous evaluator, rate bounds and trial/committed inventory checks. On an unresolvable sign, refine or reject with pool and interval. The verifier added two regressions and feasible counterparts at `5d1541c`. Do not change the nominal physical domain or add an arbitrary deadband.

## Other source and runtime checks

- The submitted evaluator normalizes hour/minute and Pa/MPa once, and derives named-sine saturation pressure from instantaneous temperature in kelvin. The active source's one glucose and one fructose describe the same 12-carbon transfer. Advection uses the solvent-only conversion, records the uncorrected and corrected raw values, caps once, attributes excess externally and retains passive diffusion as a distinct inward flux. Both respiratory carbon components and returned water have separate owners.
- The clock starts at anthesis. Synthetic temperature knots integrate on the left hold. The named sinusoidal activity integral uses the Bessel mean and eight Fourier harmonics with the prescribed phase. The named inventory is restricted to the 4–55/46 DAA windows. Output samples use the right-side driver, and integration passes its previous held drivers to each segment's closing side until the knot. The integrator segments at knots, performs per-transfer Simpson step doubling and examines derivative signs for water, carbon and mass headroom. This structure handles smooth and discontinuous tests but does not rectify the certified-sign defects above.
- Source inspection found a single tagged research subcommand, per-driver input validation, strict duplicate and unknown-key rejection, exact-byte request SHA-256, and the previous staged output writer. I invoked the capped example and verified the input hash independently with Python hashlib. Opening accepted advective sucrose was 0.0000085575 g/min. The exact counterexamples all returned exit zero before a source correction.
- The measured quantity is retained carbohydrate-origin carbon within a clamped exchange experiment. No coupled fresh mass, sugar composition, original full-model trajectory or Unity integration is supported here.

The first-pass review used the tester's existing binary. No new native build, production file or test was created by the reviewer. Final disposition awaits repaired source, independent regressions and the new integrated matrix. [Implementation handoff](W4_FRUIT_TRANSPORT_NATIVE.md)
