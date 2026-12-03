# W4 complete fine-resolution Research import

The Research reader opens complete native plant and controlled bundles through the existing `ResearchRunImporter.Load(path, cancellationToken)` entry point. Production changes are `5cd8dd168469819edb4f145a9629209049afea88` and `820428a7df72e55c819e12a3653342aeeea31ebd`. Raw files use one forward pass for parsing and identity. Gzip files use a bounded source-digest pass followed by one forward decoding pass. The decoder counts and hashes the consumed bytes and checks the final gzip trailer's length and CRC-32. No decoded file or complete decoded buffer is created.

The importer reads producer-only optical arrays through the same strict token checks as retained records. It rejects duplicate decoded keys, excessive nesting and container sizes, malformed lexemes and nonfinite numeric tokens. It keeps all committed playback frames, each native state hash, ordered events, daily display flux, native geometry dimensions and traceable build and scenario provenance. The existing stable identity, event, inventory, flux balance and closing snapshot checks apply. The opened archive remains the source for full optical diagnostics. The execution service can additionally validate the complete embedded scenario, including forcing intervals, before publishing a result. [Research UI contract](../science/W4_RESEARCH_UI_CONTRACT.md) · [Execution contract](../science/W4_RESEARCH_EXECUTION_CONTRACT.md)

The documented limits are 512 MiB stored gzip, 3 GiB decoded JSON or raw source, 32 nesting levels, 1,048,576 generic array items, 4,096 properties per object, 16,384 UTF-16 code units per decoded string and 128 characters per numeric lexeme. Active keys share 524,288 code units across open objects. A retained value is limited to 100,000 tokens, and the total retained budget is 2,000,000 tokens and 8,388,608 code units. Forcing and committed horizons remain bounded at 4,096 days, with up to 256 organs and growth rows and 768 applied events per day.

## Managed verification

The .NET 8 Release runner passed **52/52** checks at `820428a` with the full accepted depth-4 LOD direct archive enabled. This import took **5.02 seconds**. The entire suite peaked at **176,521,216 bytes working set** and **134,086,656 bytes private commit** as recorded by Windows process counters. Those peaks include the synthetic malformed-input checks and managed runner overhead.

The native input was the `CTRLPLANT-LOD-D1S1` direct attempt `bb8d967953d0431f8ebedf5fbf668f93` from the accepted W4 depth-4 campaign, producer `93eee1d7aa49`. The loader returned all 81 committed inventories and hashes. The managed check matched DAT 28's first event and fruit 34's tombstone against the accepted campaign tables. It checked the **13.767899332902012 mg structural DM** thinning export and the **204.0518935250132 mg CH₂O** selected gross that day. DAT 80 had **12,106.833607464881 mg** attached structural DM, **8,585.235205248353 mg** attached fruit structural DM and 16 ripe attached fruits. Its geometry contained exactly the attached organ IDs. [Depth-4 host review](W4_CONTROLLED_DEPTH4_HOST_REVIEW.md)

| Input identity | Value |
|---|---|
| Stored size | 11,034,562 bytes |
| Decoded size | 404,042,835 bytes |
| Stored SHA-256 | `bc5631f52381880530131e81ca4882817ec155b2377ad5597aa731dfcf1d490f` |
| Decoded SHA-256 | `25e26893f9131c1e6834d5c4022a918cca8c51f50e9fed1ea78104861cc9d4e1` |

A synthetic bundle over 34 MiB returned matching committed playback and decoded SHA-256 in raw and gzip encodings. A late escaped duplicate in its skipped optics failed import. Other checks covered rolling CRC and byte-limit equality, one-byte oversize rejection, cancellation after a successful read, corrupted/truncated gzip, the skipped subtree limits, the retained forcing-key budget and complete embedded-scenario validation. The original source archives were opened read-only. This component run used no Unity Editor, GPU or native experiment.

The managed compatibility matrix passed **55/55**. It opened all twelve retained depth-4 direct archives and all twelve retained depth-1 direct archives one at a time, along with DAT 0 and DAT 1 native prefixes, the prescribed-absorbed plant run and the restored raw pilot. The dedicated baseline checks also opened the complete geometric plant fixture and rechecked the depth-1 LOD thinning. The direct archive paths came from the corresponding original source receipts. [Prior fixture setup](W4_RESEARCH_ADAPTER.md#managed-verification)

Reproduce the targeted managed suite from the pinned worktree. The logs are `out/fine-import/dotnet-depth4-final.log` and `out/fine-import/dotnet-matrix.log`.

```powershell
. ./scripts/process_errors.ps1
$depth4 = 'E:/cropsim_wt/w4-controlled-tooling/out/w4-depth4-execution-20261203'
$archive = '25e26893f9131c1e6834d5c4022a918cca8c51f50e9fed1ea78104861cc9d4e1.csrun.gz'
$env:CROPSIM_W4_DEPTH4_LOD_FIXTURE = Join-Path $depth4 "parallel-cases/CTRLPLANT-LOD-D1S1/archives/$archive"
dotnet run --configuration Release --project tools/dotnet/CropSim.Core.Tests
```

W4-62 establishes display support for the tested full depth-4 native results. The external W4-52 review owns the matched refinement decision.
