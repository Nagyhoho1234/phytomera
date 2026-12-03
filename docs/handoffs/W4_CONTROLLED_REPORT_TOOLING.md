# W4 controlled report tooling

The report reads `controlled-experiment-1` manifests, verifies receipt and artifact identities, and writes a new directory containing `index.html`, `report.json`, and CSV tables for DAT 0–80, DAT-80 endpoints, contrasts, refinement, events and maximum daily discrepancies.

```powershell
$python = 'E:/Paradicsom_fejlődés/.venv/Scripts/python.exe'
& $python research/wave4/controlled_report.py --manifest E:/w4-evidence/manifest.json --out E:/w4-report
& $python -m pytest -q research/wave4/controlled_tests/test_report.py
```

The report enumerates all canonical cells and all 23 signed contrasts per estimand at each depth. An unavailable value is empty in CSV and null in JSON. Parsed depth-4 and depth-5 values may be shown with their evidence status, while quantitative verdicts require complete valid operands. Invalid integrity, accounting, preflight or replay takes precedence over missing evidence. The report links receipt files and lists their artifact hashes. Keep the report and receipt tree in relative position for the HTML links.

Raw bundles from earlier receipts remain readable. For a content-addressed gzip bundle the report verifies the stored container SHA-256 and size, then streams decompression to verify the complete original byte SHA-256 and size. Identical archive metadata can appear in both bundle and checkpoint roles. Exact same-build complete replays compare original byte identities across raw and archived artifacts.

The independent accounting audit streams native bundle diagnostics one day at a time through the runner parser. It retains compact day summaries and snapshots, checks native digest bytes with the case verifier, integrates alternate leaf gross from patch inputs, derives incident energy from the prescribed beam and Beer interception from live area, checks the selected gross, reconstructs the common carbohydrate pool and all formation-cost conversions, and verifies each material prefix including exports by class and reason. Leaf-response verification uses the modeled absorbed patch PPFD as input. Geometric re-solving belongs to native verification. The report reuses the read-only reliability auditor’s independent decimal beta function and published curve lookup. Its plant-v1 audit loop assumes D1S1, so controlled source routing, D0 demand, and the per-reason ledger are audited here.

Exact same-build replay, plant-v1 parity and any requested cross-compiler comparisons are checked by the runner and carried through their linked receipts. The report independently checks the REF target, matching pre-intervention snapshots, day diagnostics and biology hashes, and the management export and tombstone in the LOD bundle. It preserves discrete event changes and descriptive maximum daily differences without inferring continuous trajectory agreement from endpoints.

The unit suite distinguishes synthetic estimand arithmetic from a fabricated native-shaped DAT 0/1 accounting fixture, a batch-export control, and parser and receipt integrity faults. The data in those fixtures are synthetic. Controlled depth-4/5 runs, replay evidence and measured numerical verdicts remain pending a verified native executable.
