# Derived fruit examples

`derived-fruit/1` runs one modeled fruit under prescribed sucrose and solvent exchange and temperature. The requests in `fixtures` are authored synthetic scenarios for numerical verification.

## Run a verified native build

From the repository root, choose `msvc`, `clang` or `asan`. These private executables were built and tested from `9fb08061e506f8506f208c44fc0509448b5a5e40`. The installed CLI on PATH was preserved. For `asan`, use the Visual Studio x64 developer PowerShell so the AddressSanitizer runtime is available.

```powershell
$fruitBinaries = @{
    msvc  = 'E:/cropsim_wt/derived-fruit-native-candidate/out/build/ci-msvc/bin/Release/cropsim.exe'
    clang = 'E:/cropsim_wt/derived-fruit-native-candidate/out/build/ci-clang/bin/Release/cropsim.exe'
    asan  = 'E:/cropsim_wt/derived-fruit-native-candidate/out/build/msvc-asan/bin/Debug/cropsim.exe'
}
$fruitBuild = 'msvc'
$fruitInput = Join-Path (Get-Location).Path 'examples/research/derived_fruit/fixtures/coupled_refill.json'
$fruitOutput = Join-Path $env:TEMP ("derived-fruit-$fruitBuild-$([Guid]::NewGuid().ToString('N')).json")
if ($fruitBuild -eq 'asan') {
    $env:ASAN_OPTIONS = 'halt_on_error=1:abort_on_error=0'
}
& ($fruitBinaries[$fruitBuild]) derived-fruit --input $fruitInput --output $fruitOutput
if ($LASTEXITCODE -eq 0) { $fruitOutput }
```

The output must be a fresh filename in an existing physical directory. If your TEMP directory is reached through a junction or symbolic link, choose another existing physical directory for `$fruitOutput`. Both horizon completion and early terminal water depletion publish a complete trace. Input, numerical and publication failures appear as JSON on stderr with exit codes 2, 3 and 4, respectively.

## Run the Python reference

From the same repository root, use a separate fresh output path.

```powershell
$fruitInput = Join-Path (Get-Location).Path 'examples/research/derived_fruit/fixtures/coupled_refill.json'
$fruitReference = Join-Path $env:TEMP ("derived-fruit-reference-$([Guid]::NewGuid().ToString('N')).json")
python -m research.wave4.derived_fruit.reference --input $fruitInput --output $fruitReference
if ($LASTEXITCODE -eq 0) { $fruitReference }
```

The trace gives per-fruit constituent states, modeled mass and carbon, accepted cumulative transactions, event markers and one-sided rates. Preserve the row order when distinct mathematical events report the same binary64 minute. Verification covers the authored numerical cases and their declared inventories. Empirical validation, BIO promotion, and adoption in default or Unity workflows are outside this delivery. [Reference verification](../../../docs/science/W4_DERIVED_FRUIT_REFERENCE_VERIFICATION.md) · [Native verification](../../../docs/science/W4_DERIVED_FRUIT_NATIVE_VERIFICATION.md) · [Final report](report/index.html) · [Handoff](../../../docs/handoffs/W4_DERIVED_FRUIT.md)
