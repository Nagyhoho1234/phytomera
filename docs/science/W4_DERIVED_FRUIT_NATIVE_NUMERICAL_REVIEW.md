# W4-83 · Independent numerical review of the native derived fruit solver

The review compares the opt-in C++ implementation of `derived-fruit/1` against the accepted Python reference `76eed9a64df2bbfc77042f61af9f82daf1cd40e9` and frozen evidence `5f0646a15581b8eef928852712d9427682b85fd4`. Its scientific scope is the same prescribed single-fruit material and event contract. [Reference numerical acceptance](W4_DERIVED_FRUIT_REFERENCE_NUMERICAL_REVIEW.md) · [Material basis](W4_DERIVED_FRUIT_MATERIAL_CONTRACT.md) · [Boundary and event contract](W4_DERIVED_FRUIT_BOUNDARY_CONTRACT.md)

## Arithmetic and advancement

The native helper recovers the exact dyadic value of each binary64 input from its exponent and significand and retains exact rational values for authored material constants and rational events. Its nonrational bounds have a 544-bit dyadic significand with a separate bounded exponent. Directed addition aligns exact integer significands before rounding. Multiplication and division bound the endpoint products and quotients. A nonzero remainder directs each quotient outward. Negative values reverse the appropriate rounding direction. Bounds which straddle zero cannot certify a divisor. The binary64 conversion computes an integer quotient and compares twice the remainder to its divisor, resolving exact midpoints by parity of the significand.

The exponential proof reduces its argument by powers of two to a magnitude at most 1/8. The sum uses enclosed positive Taylor terms, and twice the first omitted upper term bounds the tail by a geometric comparison. A negative argument uses the reciprocal of the positive enclosure before repeated squaring. The logarithm rescales by exact powers of two and sums the atanh series of `|(x−1)/(x+1)| ≤ 1/3`; its similarly geometric tail bounds the omitted terms. The small-argument hydrolysis complements use the alternating first omitted term with an outward enclosure. This preserves representable reaction rates and extents when the effective coefficient itself falls below the public binary64 range.

The reducer carries the water and hexose stocks through the analytic extents. It resolves the maintenance and full-demand hydrolytic thresholds before applying the donor law. The aqueous branch stock is checked at its stationary point and endpoint where applicable. When monotonic crossing needs localization, the helper starts with strict opposite signs and bisects to at most 10⁻⁴⁴ min. Proof of equality is supplied by rational arithmetic or the identity of an already certified physical time. Overlapping enclosures that do not supply a required sign or ordering lead to a numerical diagnostic. Output conversion occurs after semantic event ordering and retention of the accepted-state checkpoint.

The four transactions at the external solvent and sucrose boundaries, the three donor withdrawals and the two gas transfers use the same realized analytic ledger that advances stocks. The source inspection verified the stoichiometric water and gas coefficients on both oxidation routes and the exact molecular water mass. Samples leave the advancements, rate sides, stocks and cumulative transfers unchanged at common physical times. The final row carries the incoming rate and has null outgoing rate. The typed validation also checks the entire forcing and sample grid before even a dry opening can terminate.

## Executed independent checks

The independent supplemental audit executed 14 requests and compared 71 public rows per build with locally rerun Python traces on the admitted scale-aware bounds. The largest discrepancy used 9.973 × 10⁻⁸ of its allowed bound in the positive water-minimum case. The other 13 requests agreed at every compared numeric channel. The raw per-case output hashes and the independent bracket and state measurements matched across MSVC Release, clang-cl Release and MSVC AddressSanitizer Debug. The audit verified exact marker order, both rate sides and the physical sign of each independently recomputed contact bracket. [Supplemental audit](../../research/wave4/derived_fruit/review_checks/native_audit.py)

The independently constructed witnesses distinguish contacts just above and below the binary64 midpoint below minute 1. They also give exact water contacts at `1.5 ± 2^-53` min. Both rational contacts round to 1.5. The sample at 1.5 occurs only in the later-contact run, immediately before the terminal row carrying the same reported minute. The mandatory construction witness at 2⁻⁵⁵ µmol/min retains the strictly positive incoming construction and cumulative extent. The rational triple tie retains simultaneous water, hexose and forcing markers, with the original construction rate on its incoming side.

The decreasing-donor case independently verified strict hexose root signs across a bracket 5.022 × 10⁻⁴⁵ min wide at 0.6058599779190004 min. It verified maintenance priority after construction ceased. The empty equilibrium case confirmed a release at the forcing knot, even though its immediate right stock derivative was zero. A 17.25 °C wet trajectory checked a nonintegral Q10 exponent with opposing signed solvent terms, feed, construction and oxidation. The subnormal case recomputed positive and negative water signs across a 7.007 × 10⁻⁴⁵ min bracket at 6.776037330002776 min for an exact 2⁻¹⁰⁷⁶ min⁻¹ effective hydrolysis coefficient.

The two interior-water minimum cases gave approximately ±10⁻⁸ g at minute 1 despite nominally positive water at the proposed horizon. The negative case terminated at 0.9601634368934675 min with the independent signs straddling its reported contact bracket. The positive case completed. Separate rational cases checked a true contact at 2⁻¹⁰⁷⁸ min with a public report time of zero, and positive sucrose whose dry-mass projection rounds to zero. The public time and mass projections use the same selective output-underflow rules as the frozen reference.

The primary parity suite compared 18 trajectories, 100 rows, 12 physical event certificates and 99 stock-change windows per build. It ran 83 CLI invocations per build, covering alternative sample grids, amount and unit transformations, invalid requests, and artifact preservation through initial, late numerical and publication failures. The output hashes for all 18 nominal traces matched across the three builds. The largest localized certificate width was 5.606 × 10⁻⁴⁵ min. The largest distance between an independent oracle event time and its native certificate was 9.466 × 10⁻⁸¹ min. [Primary parity receipt](W4_DERIVED_FRUIT_NATIVE_VERIFICATION.md)

The reviewer compared the committed native rows again against the frozen Python trajectories and recomputed free-water, carbon, dry-mass and total-mass balances from native endpoint stocks and frozen reference transfers across all 297 windows. The largest independent stock-change residual used 3.548 × 10⁻⁶ of its allowed bound. The largest public row difference used 9.973 × 10⁻⁸ of its bound. The four nominal cases shared by the primary suite and the reviewer supplement had identical raw trace hashes in both runs for all three builds.

## Source and build custody

| Reviewed component | Exact Git revision |
| --- | --- |
| Joint native source | `9fb08061e506f8506f208c44fc0509448b5a5e40` |
| Reducer and typed request | `1c28293a100166c7f0b67d161e657e4bbe680593` |
| Certified arithmetic | `2d3610b4c1e94ccba72f56df5396cd79de54f770` |
| Strict JSON and CLI I/O | `76a48ba5e2b80e399c0538d59f57bee717863269`, followed by `26120bde1e9ccada4fa8fdb03b3aa45da62d2e2c` |
| Independent primary native parity | `95f78c02c24caf7a4cb85b9efc148c4f27f09817` |
| Primary native evidence | `077ca2ab9109b2da8afd7db50115293dd9ee5a7f` |
| Supplemental numerical audit | `2ffedcb66001fa5b4f07c6bf62b3b0c3250f46b1` |

The final joint tree retains the reviewed native fruit model, with the explicit JSON string check added after an ambiguous overload stopped the first MSVC build. The reducer and arithmetic blobs are byte-identical to their author commits. The joint tree retains the separately reviewed prescribed architecture delivery. Its differences from that delivery are additive fruit source and tests plus the shared CMake and Boost dependency registration.

The x64 Release builds used Boost.Multiprecision 1.92.0, nlohmann-json 3.12.0 and Catch2 3.16.1 in a private vcpkg installation pinned to `d7174ea7ca8398c3aa270ce7d8e48470913fd71b`. The installation status SHA-256 was `e8cda22c0c2d8a63170d2dd23aec71ee212deee65244163b888b9c8e29de0895`. The reviewer independently checked the binary and receipt log hashes and read both complete CTest logs. MSVC passed 209/209 in 54.12 s and clang-cl passed 209/209 in 52.91 s, including the two separate research CLIs in both builds.

| Release compiler | Executable SHA-256 | Build receipt SHA-256 |
| --- | --- | --- |
| MSVC 19.51.36263.0 | `a13a74a2bd8e02ea8e4623c9e6f5f4b006db68ace2e296833eb29ada19e4a7a7` | `3412ae5b38e2a8860d077c001ae2cf71918b3f1aa59f8f357331333fa2dabfc0` |
| clang-cl 23.1.7 | `095c2489b4889e8b559a0353fd842bf48b56eb8626c3154478e4367896cf8096` | `f04fb3d6c1429c0c7b35198ae4a973c2f4a6cc14e25bc170c9c840db0546e5b0` |

The separately checked MSVC AddressSanitizer Debug receipt records 22/22 targeted tests passing in 94.93 s. Its executable and receipt hashes are `4989d88d84746d91f150f428bc31c3bd1a7ff641ddc6e30a149be3d25890d2a0` and `0382f9a2d548a9855bf6bd83480eb22deea0488ac754e3b0f26664c3c98a0c64` respectively.

| Supplemental audit output | SHA-256 |
| --- | --- |
| MSVC Release | `b6bd0955589931306198308a773ce82c79ca7722a8f6f6e2bf13ad21db840d26` |
| clang-cl Release | `43f13a830beab8172575902f46c38bba387e13ada0bc9ba8c153616da0e283c0` |
| MSVC AddressSanitizer Debug | `3ff6e4280fc5a239de651e9e6c6067cf5d6521944da9aee383a49c06b8acab87` |

Run the supplement from a repository root containing the frozen reference and the pinned audit script. The executable must report the accepted Git source and requested configuration. The recorded AddressSanitizer run used its compiler runtime directory on the process-local PATH with `ASAN_OPTIONS=halt_on_error=1:abort_on_error=0`.

```powershell
python -B -m research.wave4.derived_fruit.review_checks.native_audit --source-revision 9fb08061e506f8506f208c44fc0509448b5a5e40 --executable $binary --configuration $configuration --output $auditOutput
```

The reviewer validated 88 input and source pins in the primary bundle against exact Git blobs and verified its three committed output hashes. Its recorded native environment, source revision and binary hash matched the independently executed supplements.

| Committed evidence artifact | SHA-256 |
| --- | --- |
| [Manifest](../../examples/research/derived_fruit/native_evidence/manifest.json) | `228259c3ab57f7a50fe27242669eb44981459ce48d89d1eafee6107f1323c6dd` |
| [Trajectories](../../examples/research/derived_fruit/native_evidence/trajectories.json) | `080d22d779ad44598d7942126c7d1a3991e7cb4ba331f73e79c78668049304d4` |
| [Verification](../../examples/research/derived_fruit/native_evidence/verification.json) | `7a883a4b88f2cd370e43c6981d1a19b472cdc39e4f69cc29aa77b471b169bc87` |

The model remains a declared numerical experiment. The arithmetic diagnoses some nominally valid requests that cannot be certified or whose required public stock, rate or transfer sign would be lost during conversion. The native module and research CLI have no coupling to prescribed architecture, the default physiology or Unity. Empirical validation and the original full-fruit gates retain their published disposition.

## Independent decision

**Accept W4-83 for numerical parity of the isolated native `derived-fruit/1` model at joint source `9fb08061e506f8506f208c44fc0509448b5a5e40` and evidence `077ca2ab9109b2da8afd7db50115293dd9ee5a7f`.** The margin, event-certificate and failure checks support the declared numerical scope on the recorded builds. The verified source and evidence are ready for bounded W4-84 reporting.
