# W4-83 independent native engineering review

The review covers the opt-in `cropsim derived-fruit` command, versioned request and result handling, and integration into the existing executable. It uses the frozen W4-82 reference and takes numerical parity evidence from the separate verification lane. [W4-82 engineering review](W4_DERIVED_FRUIT_REFERENCE_ENGINEERING_REVIEW.md) · [Frozen reference verification](W4_DERIVED_FRUIT_REFERENCE_VERIFICATION.md) · [Native engineering probes](../../research/wave4/derived_fruit/engineering_checks/probe_native.py)

## Implementation review

The native parser rejects duplicate decoded keys while building the JSON object. The lexical checks limit input bytes and nesting, prohibit BOM and raw NUL, and use the numeric token to distinguish genuine zero from nonzero values erased by binary64 conversion. The full typed request, including future forcing and samples, is validated before advancement. The minimum segment duration compares exact dyadic time differences against the authored decimal threshold. The command keeps usage, validation, numerical and publication failures in their respective exit categories.

The reducer advances physical intervals before querying the output grid. A numerical failure carries the last accepted checkpoint and cumulative ledger. Serialized rows preserve their semantic order when distinct exact instants report the same binary64 minute. The incoming and outgoing rate records use the selected branch on each side. Output serialization preserves the frozen field sets and finite numeric types, and normalizes signed zero.

Publication checks the lexical ancestor chain for links and reparse points, reserves an exclusive stage in the destination directory, and flushes and closes the stage before attempting an atomic no-replace hardlink. The command expects a stable physical output parent on a filesystem that supports hardlinks. The existing CLI dispatcher still supplies UTF-8 argument handling and the shared usage exit code. The module registers its own subcommand and introduces no public C ABI declaration.

## Joint source scope

The initial joint merge is `50f568bc6795fa29489e810d3c3803390638a695`. The MSVC compile identified an ambiguous JSON/string-view comparison in that revision. Commit `26120bde1e9ccada4fa8fdb03b3aa45da62d2e2c` validates the decoded discriminator type before comparing its string view. The build candidate `9fb08061e506f8506f208c44fc0509448b5a5e40` integrates that one-source-file correction. Against reviewed prescribed-architecture base `b9969fd0fe89e882d1e40f26d9381517d123645d`, the diff adds the derived-fruit production files, scoped native tests and parity harness, and supporting documentation. The shared changes declare Boost Multiprecision and register the fruit CLI test. Both the derived fruit and prescribed architecture CTest registrations are present. The initial merge preserves the derived-fruit production blobs from `e9307f7ba3c1a6d3782146889257b04d913dc87c`. The build candidate changes only that discriminator expression relative to the initial merge. The registered parity harness matches `95f78c0`, and the certified arithmetic source and tests match `2d3610b`. The C ABI, crop data, Unity, existing golden fixtures, and prescribed architecture code and evidence are byte-unchanged against the reviewed joint base. Git whitespace validation passed.

## Independent execution

Both Release executables reported clean source `9fb08061e506f` and ABI `0.1`. All 100 independent CLI invocations passed on each compiler. The probes checked decoded duplicate keys, numeric coercion and underflow rejection, malformed UTF-8 and surrogate escape, BOM/NUL and depth rejection, decoded discriminator type, valid escaped discriminator, Unicode paths, and usage/failure exit categories. The combined 4,194,304-byte, 1,024-segment and 16,384-sample request passed. The equally sized requests invalid only in the final segment or sample returned validation failure. The three combined-cap invocations took 0.031–0.032 s each on MSVC and 0.031–0.047 s each on clang-cl.

The two Release binaries emitted identical complete artifacts across both replays of each of the 18 authored success fixtures. The result field sets match the frozen reference. The cross-compiler artifact digest is `9ff9ed2abd622c0b30c33406250e157d674de66c2af45d672bfcd1857cd40a31`. It hashes the fixture-index order as UTF-8 lines with the fixture ID, a space, the SHA-256 of its result, and a line feed. Sparse and irregular sample requests preserved shared rows and event evidence. The two distinct physical times that display as minute 1 retained separate ordered rows, certified `36028797018963968/36028797018963969` for the first contact, and preserved its exact incoming rate `2⁻⁵⁵ µmol/min` and zero outgoing construction. The signed-solvent cancellation witness retained a single subnormal inward xylem transfer at unit duration, and advanced opening water from `2⁻¹⁰⁷⁴ g` to `2 × 2⁻¹⁰⁷⁴ g` while opposing 16 g solvent transfers canceled. The required late-failure fixture returned exit 3 with the unchanged minute-1 wet checkpoint and all cumulative channels zero. Across the failure probes, the tool preserved an occupied destination and left a fresh destination absent.

The file cases preserved existing evidence, direct input/output aliases, case aliases and hardlink aliases. The tool rejected both an actual Windows parent junction and a junction followed by `..`. A real competing writer created its destination after the staged file appeared during a 16,384-sample request. The CLI returned publication failure 4, preserved the competing bytes and cleaned up staging. The Windows session lacked permission to create a file symlink (`WinError 1314`); both junction tests executed.

The two isolated Python regression modules exercised 27 named crop/parameter/variant combinations, nine frozen F/B/S trajectories totaling 1,572 daily hashes, legacy YAML and weather behavior, crop-specific resume and checkpoint replay, and public daily-state invariants. Both binaries passed 45/45 with zero skips, in 58.53 s on MSVC and 56.39 s on clang-cl.

## Release regression and ABI

The fixture directory matches frozen verification commit `749d6fd97fabdc1a178207647d4133e1be651076` at Git tree `61c084ae3f611a0f50eb70448d8943ef69273dba`.

The full Release CTest logs for exact source `9fb08061e506f8506f208c44fc0509448b5a5e40` report both research CLI registrations and the existing C API suite. I checked the executable and DLL bytes in the private build outputs.

| Configuration | Full CTest | CLI SHA-256 | C API DLL SHA-256 |
| --- | ---: | --- | --- |
| MSVC 19.51.36263.0 Release | 209/209, 54.12 s | `a13a74a2bd8e02ea8e4623c9e6f5f4b006db68ace2e296833eb29ada19e4a7a7` | `356de7c83fcaacec77a5872f2cbd0d3c4fb3a856f7550f770e70251da51687b3` |
| clang-cl 23.1.7 Release | 209/209, 52.91 s | `095c2489b4889e8b559a0353fd842bf48b56eb8626c3154478e4367896cf8096` | `cae08fdb1a5d1e1df036ce90d327673f381668bef35542ae0bafed33934862fa` |

I matched all 93 COFF export ordinal/name pairs for each DLL against the accepted Research `061f513` stage DLL from producer `93eee1d` using `llvm-readobj --coff-exports`. These include all 45 `cs_` entries. The baseline DLL SHA-256 is `17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb`. The entire `capi` source and declaration tree matches the accepted producer commit.

The targeted MSVC Debug AddressSanitizer log for the same source records 22/22 in 94.93 s, including both registered CLI tests. That binary has SHA-256 `4989d88d84746d91f150f428bc31c3bd1a7ff641ddc6e30a149be3d25890d2a0`. The private builder used vcpkg registry baseline `d7174ea7ca8398c3aa270ce7d8e48470913fd71b`, `x64-windows-static` target and `x64-windows` host triplets, and Boost Multiprecision 1.92.0.

## Reproduction

Use the exact source checkout and private Release executables whose hashes are listed above. Run the independent harness with a fresh artifact directory under a physical parent. The harness verifies CLI build identity before testing.

```powershell
& 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe' -E -s -B -X utf8 `
  research/wave4/derived_fruit/engineering_checks/probe_native.py `
  --candidate $fruitSource `
  --fixtures "$fruitSource/examples/research/derived_fruit/fixtures" `
  --binary $fruitCli --output $fruitFreshProbeDirectory
```

For the legacy tests, run CPython 3.12.6 with `-I -B -X utf8` in the exact source checkout. Add its `tools/py` to `sys.path`, verify `cropsim_tools.__file__` resolves inside it, and set `CROPSIM_NATIVE_EXE` to the corresponding absolute Release CLI. Run pytest with `-q -rxXs -p no:cacheprovider --basetemp <fresh-private-directory>` and the two test files `tools/py/tests/test_single_plant_baseline.py` and `tools/py/tests/test_single_plant_state.py`.

The host retained per-probe diagnostics, replay bytes, and the isolated pytest transcripts under `E:/cropsim_wt/derived-fruit-engineering-review/out/native-engineering/` in `msvc-9fb0806` and `clang-9fb0806`. Build receipts and complete CTest logs are under `E:/cropsim_wt/derived-fruit-native-candidate/out/verification/`.

**Engineering accepts exact source `9fb08061e506f8506f208c44fc0509448b5a5e40` and the pinned builds for W4-83.** The checks cover strict request handling, deterministic serialization, publication and checkpoint preservation, legacy regression behavior, and preservation of the released C ABI. The W4-83 numerical parity and evidence freeze have separate receipts.

## Final evidence custody

Read-only verification accepted the [native evidence freeze](W4_DERIVED_FRUIT_NATIVE_VERIFICATION.md) at `077ca2ab9109b2da8afd7db50115293dd9ee5a7f`, with harness `95f78c02c24caf7a4cb85b9efc148c4f27f09817` and source `9fb08061e506f8506f208c44fc0509448b5a5e40`. I independently hashed 40 historical inputs and 48 build source references from Git, and 32 on-disk artifact pins plus the three build receipts. The disk checks covered executables, companion binaries, compiler command databases, build and test logs, package inventory and vcpkg client, and both AddressSanitizer runtime libraries.

| Frozen bundle file | SHA-256 |
| --- | --- |
| `manifest.json` | `228259c3ab57f7a50fe27242669eb44981459ce48d89d1eafee6107f1323c6dd` |
| `trajectories.json` | `080d22d779ad44598d7942126c7d1a3991e7cb4ba331f73e79c78668049304d4` |
| `verification.json` | `7a883a4b88f2cd370e43c6981d1a19b472cdc39e4f69cc29aa77b471b169bc87` |

Each build's receipt accounts for 18 cases, 83 invocations, 100 trace rows, 12 event certificates and 99 conservation windows. The 18 raw-output digests and serialized trajectories agree across the three labels. I matched every digest and parsed trajectory to the independently retained MSVC and clang-cl Release replays. The custody records agree on 24 invalid requests, eight publication refusals including a Windows parent junction, and the unchanged minute-1 checkpoint with no partial output. This acknowledgment used the committed bundle and retained local artifacts in read-only mode.
