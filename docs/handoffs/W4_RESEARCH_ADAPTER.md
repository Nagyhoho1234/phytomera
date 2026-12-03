# W4 research data adapter

The opt-in adapter reads committed native Twiggy Red structural runs for Unity playback. The implementation is in `442d008` with strict JSON and range checks in `6d00e83` on `feature/w4-research-adapter`. The admitted format, units and presentation scope are specified in the [Unity Research contract](../science/W4_RESEARCH_UI_CONTRACT.md).

## Import, playback and export

- `ResearchRunImporter.Load(path, cancellationToken)` accepts local UTF-8 plant and controlled v1 JSON, plain or gzip by file signature. It opens the source read-only and computes SHA-256 over both stored and decoded bytes. It checks gzip size and CRC, including truncated archives. Native case and state digests are retained as producer declarations.
- The parser retains structurally relevant records and streams past optical arrays. Strict JSON lexical checks and duplicate-property checks apply to the entire input. A committed day is indexed directly by DAT. DAT 0 holds the initialized inventory, with an empty event list and unavailable daily flux. Subsequent DATs contain the corresponding native closing inventory and daily fluxes. Organ IDs are scoped to each run. Detached historical records retain their removal date and exported mass.
- The importer checks native discriminators, duplicated metadata, chronological snapshots and ledgers, stable parentage and attachment, identity transitions, growth references, event delivery and committed closing state. It reconciles displayed totals and flux records against their native inventory and bookkeeping fields. The tolerance for duplicated numerical quantities and sums is 10⁻¹⁰ in the quantity's unit plus 10⁻¹⁰ times the larger absolute operand. No native simulation or replay is called.
- The input limit is 32 MiB for stored bytes and 32 MiB for decoded bytes, counted while reading. The display reader also bounds forcing and committed horizons at 4,096 days, organs at 256 per snapshot, growth rows at 256 per day, diagnostics events at 768 per day, JSON nesting at 32 levels, retained JSON subtrees at 100,000 tokens and individual strings at 16,384 characters. The native depth range remains supported within those resource limits. A depth-4 native DAT 1 prefix was verified.
- `ResearchRunComparison.Create(A, B)` aligns compatible runs on common committed DAT and displays their case, build and optics differences. `ResearchRunExport.DailyTsv`, `ComparisonTsv` and `OrganTsv` include provenance, DAT and separately labeled structural DM and carbohydrate quantities. Signed deltas are B minus A. A blank declared state hash means the plant producer omitted its optional hash array. Blank DAT 0 flux cells mean no daily ledger applies to the opening inventory. The export is a modeled structural analysis extract. Fresh yield, Brix, geometry, experimental acceptance and fine-resolution stability are outside the imported record interpretation.

## Managed verification

The final `.NET 8` suite passed **45/45** checks with the optional native fixtures enabled. Eight always-on adapter checks cover independent fixture values and inventory transitions, read-only collections, same-DAT differences, units and invariant formatting, plant and controlled metadata, corrupt records, malformed JSON, gzip integrity and resource bounds. The legacy timeline, scenario, organ and comparison checks all passed.

The three optional checks read existing files and require no simulation. They checked the accepted geometric plant run, all twelve independently audited depth-1 direct gzip archives, the restored raw controlled pilot, a verified native plant DAT 0 prefix, a prescribed-absorbed DAT 80 plant run and a verified depth-4 DAT 1 controlled prefix. The accepted LOD D1S1 direct archive retained fruit 34 on DAT 27 and its DAT 28 thinning event at 14.349531557212245 mg structural DM and zero mg CH₂O. These were display and format checks. The [controlled host review](W4_CONTROLLED_RESULTS_HOST_REVIEW.md), [native runtime verification](W4_CONTROLLED_VERIFIED_RUNTIME.md) and [plant verification](W4_PLANT_TESTS.md) supply the independent native evidence.

Run from the software repository with PowerShell profiles disabled. The environment assignments are optional and point to retained review outputs.

```powershell
$execution = 'E:/cropsim_wt/w4-controlled-tooling/out/w4-depth1-execution-20261203'
$experiment = Join-Path $execution 'experiment'
$plant = 'E:/cropsim_wt/sp-w4-plant-tests/out/logs/w4-plant-tests'
$controlled = 'E:/cropsim_wt/sp-w4-controlled-tests/out/logs/w4-controlled-tests'

$archives = Get-ChildItem (Join-Path $experiment 'runs') -Directory |
    Where-Object Name -like '*--direct' |
    ForEach-Object { Get-ChildItem -LiteralPath $_.FullName -Recurse -Filter 'receipt.json' } |
    ForEach-Object {
        $receipt = Get-Content -LiteralPath $_.FullName -Raw | ConvertFrom-Json
        Join-Path $experiment $receipt.artifacts.bundle.path
    }

$env:CROPSIM_W4_PLANT_FIXTURE = Join-Path $plant 'example-whole.csrun'
$env:CROPSIM_W4_CONTROLLED_FIXTURE = Join-Path $experiment 'archives/0471bfec1b145a22609b24161690e4a08472678a87609f6c12f84e028a72877e.csrun.gz'
$extra = @(
    (Join-Path $plant 'example-prefix-0.csrun'),
    (Join-Path $plant 'example-prescribed.csrun'),
    (Join-Path $controlled 'control-day-one.csrun'),
    (Join-Path $execution 'audit-restored-pilot-d7cd203547e04f98aaf52375145db7b8.csrun')
)
$env:CROPSIM_W4_NATIVE_FIXTURES = ($archives + $extra) -join [IO.Path]::PathSeparator
dotnet run --project tools/dotnet/CropSim.Core.Tests
```
