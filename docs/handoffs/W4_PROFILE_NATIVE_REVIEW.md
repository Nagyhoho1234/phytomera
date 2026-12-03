# Independent native combined-profile review

The implementation under review is `29e0d448b542c34d0ebb04de05962f4563bf851b`. I compared it with the verifier's combined revision `cdb483d684320899419530f23427e4c3c80f768c` and found identical core, CLI, public C ABI, data and example trees. The profile handles self-contained prescribed-light scenarios and resumable bundles on the native `run` command. The registered production variants remain separate. [Implementation handoff](W4_PROFILE_NATIVE.md) · [Admitted contract and carry amendment](../science/W4_PROFILE_INTEGRATION_CONTRACT.md)

## Code review

- The coordinator validates daily forcing and processes leaf deactivations before looking up patch exposure. It orders intervals by time and patch rows and organs by identity. It takes one opening feedback fraction, integrates each patch with the accepted leaf function, pays maintenance once from daily gross and passes the net and opening reserve to the eligible internode cohort. The admitted scarcity adjustment records any bounded, reconciled positive residue in the daily output while preserving a genuine reserve surplus. Daily and cumulative substrate ledgers and per-organ cumulative structure are checked before a run result is returned.
- I identified a false zero at the upper inhibition threshold in the initial `1380e6e` version. With reserve 3.9 (the binary64 input) and capacity 3, division rounds the ratio to 1.3. The exact fraction of photosynthesis remaining is 1/20266198323167232. The correction scales the two inputs and evaluates the differences from the thresholds using integer weights and fused multiply-add operations. A separate checkpoint correction requires nonempty core version, Git hash, compiler and build type in the stored build record.
- The new CLI path detects duplicate JSON keys in tagged inputs, accepts the two versioned formats, stages output in an exclusively created sibling and replaces the target after a complete write. The typed IO checks integer token types, finite quantities, identifiers, coverage and provenance, and emits scenario arrays in author order so indexed source pointers remain meaningful. Replaying a checkpoint recomputes its canonical prefix and validates the stored state, daily diagnostics and optional hashes. The profile revision and numerical replay determine compatibility across builds.

## Independent executable checks

I ran the verifier's corrected MSVC executable through the regular CLI. My reference used exact rational arithmetic for the quadratic structural target, per-organ competition, remaining fraction, capped leaf rates, unit conversion and daily maintenance. Across 32 scenarios with three days each I checked 864 values covering feedback, substrate fluxes, reserve and per-organ mass. Cases included two simultaneous sinks with different costs, multiple light intervals, mixed dark/lit patches and deactivation on day two in half the cases. The maximum absolute numerical difference was 1.78 × 10⁻¹⁵, rounded up.

I also checked the following separately on Unicode-named scenario and output files.

- The upper-threshold control returned a positive fraction of `4.9343245538895844e-17`. Using a large finite diagnostic patch to amplify that difference gave the independently calculated 53.317030790367426 mg CH₂O gross.
- In the actual two-day example the strict scarcity case recorded 2⁻⁵² mg arithmetic reconciliation, carried zero reserve and passed through day two. Reducing the organ maximum from 8 to 4 mg instead preserved the genuine 2⁻⁵² mg surplus with zero reconciliation. Resuming the day-one checkpoint reproduced the entire uninterrupted two-day bundle.
- Five altered checkpoints independently changed the opening snapshot, day-one roundoff diagnostic, daily hash, final state and required build identification. All five failed with status 2 and empty stdout while preserving an existing destination file. Replacing an existing directory failed with status 3, preserved the directory and left no staging file. A legacy potato run with a scenario-relative template returned the same stdout as the previously accepted leaf Release executable.

The installed MSVC executable matched the one used for my direct checks, with SHA-256 `96e57236c445a3e2f8c9ff33042b9446dbc12f56bea051a089abb83ed50cce23`. I compared the DLL export names recorded for the prior accepted leaf build and this candidate. Both contained exactly the same 93 names. There were 89 undecorated exports (45 `cs_` and 44 `laszip_`) plus four MSVC-decorated exports.

## Verification matrix and extent of acceptance

**Accept W4-25 source `29e0d448b542c34d0ebb04de05962f4563bf851b` and the W4-26 verification on `cdb483d684320899419530f23427e4c3c80f768c`.** The verifier committed the results at `e9a0da3a44a0ef00c4a6626a7de88d63481d1d24` and reconciled the export-name count in final handoff `29c0e08d920aca1cb548233baf37be830a18e866`. I inspected the native and Python JUnit records and the focused assertion logs. The full Python run included all 27 retained named crop/variant combinations and matched all 1,572 frozen legacy hashes. [Independent verification handoff](W4_PROFILE_TESTS.md)

| Verification on combined revision `cdb483d` | Outcome |
|---|---|
| MSVC Release and clang-cl Release with warnings as errors | 145 of 145 CTest cases passed per configuration |
| MSVC AddressSanitizer Debug, focused profile and A2-008 coverage | 25 of 25 CTest cases passed |
| Focused native suite, each configuration | All 1,463 assertions across 24 cases passed |
| Full Python suite | 420 of 420 passed, zero skips or errors |

This is executable progress on W4-06 and W4-07 for one plant with a fixed set of represented source surfaces and main-axis internodes. The next light integration is W4-28's geometry-resolved input. W4-31 retains the separate compatible plant inventory and biological reference requirements for the demand/source comparison. Standalone reserve, source and structure arithmetic cannot establish whole-plant yield or cultivar transfer.
