# Host custody review of the W4 controlled depth-5 campaign

**Accept the custody of the actual depth-5 matrix delivered at
`60b4e190004ad2b61e1446b6aee6c4e9024d5d6c`.** The durable evidence supports
twelve DAT-80 cases and the complete 235-receipt comparison recipe. The
remaining four physical receipts are separately executed REF preflights for
the LOD recipes. This review covers source identity, archive integrity,
receipt coverage and re-audit after release. Scientific acceptance and
interpretation are evaluated separately.

[Execution handoff](W4_CONTROLLED_DEPTH5_EXECUTION.md) ·
[Durable campaign](<E:/cropsim_wt/w4-controlled-tooling/out/w4-depth5-native-ram-20261203>)

## Retained evidence

I read the actual campaign with a one-process SHA-256 checker running from the
host review worktree. It matched the aggregate manifest, **13 indexed source
manifests** (twelve completed recipes and the historical planned-only snapshot),
**all 239 physical receipts**, and **660 distinct receipt and source artifact
paths**. Each path resolved inside its original durable root. The check covered
all **139 physical gzip archives** and **2,282,622,959 compressed bytes**. The
authenticated descriptors specify 135 distinct raw hashes and 102,067,481,824
expanded physical bytes. The earlier twelve case audits verified the full
expanded sizes and hashes. The host checks below expanded a selected subset.

The aggregate index pins the original manifest, artifact root and receipt
bytes of each of the 235 selected runs. It matches the report's receipt
references. The selected paths refer to 138 stored archives, with the
remaining physical duplicate also checked. Every physical receipt records
valid validation, successful exit and its intended committed horizon. The
four extra DAT-27 REF preflights match their selected counterparts on build,
input, stored and raw bundle identity, and all three digest vectors. All
twelve direct/clang pairs match the recorded day, snapshot and biology digest
vectors. That is 80 day entries and 81 snapshots and biology digests per pair.

| Canonical receipt mode | Count |
|---|---:|
| Preflight | 4 |
| Direct | 12 |
| Repeat | 12 |
| Checkpoint | 60 |
| No-op | 72 |
| Continuation | 60 |
| Plant-v1 projection | 3 |
| Cross-compiler | 12 |

I verified the twelve durable scenario inputs, nested input manifests and
archived scenario copies against their indexed SHA-256 values, and matched
the frozen base input hash
`4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083`.
I hashed both installed executables and the installed MSVC DLL. The receipts
identify clean Release builds at tested native revision
`93eee1d7aa49cd5258d836703181a02275f51895`. The external tooling commit records
the experiment and the installed binary identities.

| Artifact | Verified SHA-256 |
|---|---|
| Depth-5 aggregate | `ad5ae19896cc49464cece2b83097b425f59008cb6ac7549bf1a7e542455a3bea` |
| MSVC 19.51.36263.0 executable | `7c78d635b801a94f26dadc693c38de38ea228300a7a8782e74e92ce472e37508` |
| clang-cl 23.1.7 executable | `de28e00cc114cfc196b2e7700c226f900e2dfcd5344747861552369895012d88` |
| Installed MSVC native DLL | `17e949683bd1b9996f3f9534708b1536542f8fa32c99612f4c0c5f665b1c58fb` |
| Archived validator in nine case roots | `8d6a0915a02081ecb547b568804e2021d64239dc1a99aeb05ce8ac42d51efede` |
| Archived validator in three case roots | `f607ee2e35754d99773018f7845347d3c9b42d1387b694aa2dd3923965e90efe` |
| Execution code manifest | `a9391730a97ba50613c204ca127fb53856c192331e3f2a47c89f5aae04b7d1d7` |

All 30 code-manifest entries matched size and SHA-256. The retained resource
reconciliation pins the three independent audit summaries and the refinement
report. The final execution summary pins the depth-5 report, aggregate and
resource reconciliation.

## Audit reuse and failure recovery

I checked all **135 archive inspection cache entries** against their index,
current archived-auditor source digest
`3c77de01970fa74a3a68954c8a7b64f87937f3d5b8e2e62025eacf4de5802c18`,
and retained archive descriptors. Every accepted case audit lists the exact
cache entry digest for each of its archive identities. The cached inspection
supplies parsed record summaries. The final custody auditor still streams
each physical gzip to verify the stored and expanded hashes, then checks
receipt identity, horizon, replay controls and telemetry.

I checked the digests and raw, stored and scenario identities of all **16
primary bundle caches** (twelve direct runs and four preflights) and **12
independent equation caches** (one direct run per case). The equation caches
also carry the matching original direct receipt hashes. Comparing Python
syntax trees confirmed equality between the retained cache source and its
publication source outside `report_html` for the primary report and outside
`check_exports` for the independent results audit. The final publications
record their cache index and source hashes. The standalone depth-5 audit
covers the depth-5 reports and controls. The separate paired audit addresses
the depth-4/5 comparisons.

Three earlier case audit files are empty with stderr showing missing nested
`inputs/manifest.json` in REF-D0S0, REF-D1S0 and the REF-D1S1 pilot. Three more
are empty with stderr showing a transient archive cache index sharing error
in SHA-D0S0, SHA-D0S1 and SHA-D1S0. Each affected case has a completed
replacement audit with empty stderr and the correct final source manifest
hash. All twelve accepted case audits have zero receipt exclusions. The
earlier supervisor state records an interrupted status-file replacement on
`R:`. The durable tree retains the resumed supervisor and the separate
archive index for eight interrupted scratch outputs totaling 14,147,169,842
declared raw bytes. I checked the existence and stored lengths of the eight
quarantine files and their exclusion from the accepted archive index.

## Release and independent readback

The final mirror records 1,024 source/destination SHA-256 matches and
2,302,457,048 mirrored bytes. The separate dismount script required completed
audits, confirmed the expected 32 GiB OSFMount disk, compared size and hash
for every mirrored file, checked the separate 128 MiB benchmark sample
against its retained digest, and verified the signed OSFMount CLI before
releasing the disk. Its transcript and release result confirm 1,024
durable matches, and the current host reports no `R:` via PowerShell or CIM.
The durable inventory contains 1,024 corresponding files totaling exactly
2,302,457,048 bytes, plus the later aggregate manifest. The historical
source-side comparison is supported by the retained script and records.
The released volume is unavailable for another two-sided comparison.
[Release transcript](<E:/cropsim_wt/w4-controlled-tooling/out/native-ram-setup-20261203/release-transcript.txt>)

I ran the following checks after release with the project Python virtual
environment and PowerShell profiles disabled. Audit output is under
`E:/cropsim_wt/depth5-host-custody/out/host-review/`.

- `python -B out/host-review/verify-durable.py <campaign>` exited 0.
  It read the durable tree, verified the hashes and provenance above,
  and wrote `verify-durable.json`.
- `python -B <campaign>/complete-preaudited-evidence.py --manifest
  <campaign>/evidence/parallel-cases/CTRLPLANT-REF-D1S0/manifest.json
  --base examples/research/w4_plant_v1.json --depth 5 --budget-gib 6
  --wire-reader research/wave4/controlled_runner.py` exited 0, with empty
  stderr. It checked the complete 20-receipt case and streamed
  **7,478,214,079 expanded bytes** across 11 physical archives, using the
  hash-bound wire inspection summaries. The resulting parsed JSON matches
  the durable REF-D1S0 audit exactly.
- I ran the archived `check-wire-equivalence.py` logic on the durable
  pilot DAT-27 preflight using the host checkout's pinned readers. I
  substituted the durable campaign path and omitted the final file write.
  All **94 wire records** matched, including exact daily bytes for all
  27 days. A separate gzip read confirmed the **336,201,247** raw bytes
  and SHA-256
  `36cb8424d0be5da55828c200b35e55772d2e34905c109d97edba156e75c6ffee`.

The retained `R:` paths in receipt command lines, release transcripts and
launch/mirroring scripts document execution. Retained case reads resolve
through source-relative artifact descriptors under `evidence/` on E:.
The stock `execution_audit.py` aggregate CLI branch remains depth-4-specific.
Depth-5 custody uses the twelve case audits and separately verifies the
aggregate's source links. These host checks required zero native runs,
builds or mounts, and expanded about 7.81 GB of selected raw evidence.
