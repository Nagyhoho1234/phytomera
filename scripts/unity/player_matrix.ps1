param(
  [ValidateSet('Mono','IL2CPP')][string]$Backend = 'Mono',
  [string]$PlayerDirectory = '',
  [string]$Output = ''
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_env.ps1')
$tag = $Backend.ToLowerInvariant()
if (-not $PlayerDirectory) { $PlayerDirectory = Join-Path $script:CropSimRoot ('out\players\production-' + $tag) }
if (-not $Output) { $Output = Join-Path $script:CropSimRoot ('out\test-results\player-matrix-' + $tag) }
$executable = Join-Path $PlayerDirectory 'CropSim.exe'
if (-not (Test-Path -LiteralPath $executable)) { throw "Build player first: $executable" }
New-Item -ItemType Directory -Force $Output | Out-Null
$report = @()
$ends = @{ tomato = 211; maize = 150; potato = 160 }
foreach ($crop in @('tomato','maize','potato')) {
  foreach ($variant in @('B','F','S')) {
    $folder = Join-Path $Output ($crop + '-' + $variant)
    New-Item -ItemType Directory -Force $folder | Out-Null
    $log = Join-Path $folder 'player.log'
    $arguments = '-batchmode -selftest -crop ' + $crop + ' -variant ' + $variant + ' -output "' + $folder + '" -logFile "' + $log + '"'
    $timer = [Diagnostics.Stopwatch]::StartNew()
    $process = Start-Process -FilePath $executable -ArgumentList $arguments -WindowStyle Hidden -PassThru
    if (-not $process.WaitForExit(120000)) { Stop-Process -Id $process.Id; throw "Owned player timed out: $crop/$variant; see $log" }
    if ($process.ExitCode -ne 0) { throw "Player exit $($process.ExitCode): $crop/$variant; see $log" }
    $result = Get-Content -LiteralPath (Join-Path $folder 'player_selftest.json') -Raw | ConvertFrom-Json
    $spec = Get-Content -LiteralPath (Join-Path $folder 'run_spec.json') -Raw | ConvertFrom-Json
    if (-not $result.ok -or $result.crop -ne $crop -or $spec.variant -ne $variant -or $result.last_day -ne $ends[$crop]) { throw "Unexpected player result for $crop/$variant" }
    foreach ($artifact in @('report_en.docx','metrics.tsv','provenance.json')) {
      $file = Get-Item -LiteralPath (Join-Path $folder $artifact)
      if ($file.Length -le 0) { throw "Empty artifact: $($file.FullName)" }
    }
    $entry = [ordered]@{ backend=$Backend; crop=$crop; variant=$variant; last_day=$result.last_day; hash=$result.hash; adapter=$result.adapter; seconds=$timer.Elapsed.TotalSeconds; ok=$true }
    $report += [pscustomobject]$entry
    [IO.File]::WriteAllText((Join-Path $Output 'matrix.json'), (ConvertTo-Json -InputObject @($report) -Depth 8))
    Write-Output ("PASS {0} {1}/{2} end={3} hash={4}" -f $Backend,$crop,$variant,$result.last_day,$result.hash)
    $process.Dispose()
  }
}
Write-Output ("All {0} {1} player scenarios passed." -f $report.Count,$Backend)
