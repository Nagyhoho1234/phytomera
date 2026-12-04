<#
Runs every guided lesson once in batch mode (-batchmode, graphics enabled, no -nographics) and checks the
lesson_selftest.json each run writes: both runs complete, A and B differ in the key metric, the camera path moves,
the EN and HU text carry 3-5 sentences and the not-validated-for-yield statement, and the paired DOCX/TSV exists.
Optional -Shots saves one off-screen shell PNG per lesson (RenderTexture composite; never screen capture).
Usage: ./scripts/unity/lesson_matrix.ps1 -PlayerDirectory E:\cropsim\out\players\single-plant-release-mono -Output E:\cropsim\out\lessons
#>
param(
  [Parameter(Mandatory)][string]$PlayerDirectory,
  [Parameter(Mandatory)][string]$Output,
  [string[]]$Lessons = @('temperature','light','resources','topping','ripe-fruit','tomato-maize','tomato-potato','model-profiles','yield-season'),
  [switch]$Shots,
  [int]$TimeoutSeconds = 240
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
$exe = Join-Path $PlayerDirectory 'CropSim.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw "Build player first: $exe" }
New-Item -ItemType Directory -Force $Output | Out-Null
$report = @()
foreach ($id in $Lessons) {
  $folder = Join-Path $Output $id
  Remove-Item -Recurse -Force $folder -ErrorAction SilentlyContinue
  New-Item -ItemType Directory -Force $folder | Out-Null
  $log = Join-Path $folder 'player.log'
  $arguments = @('-batchmode','-selftest','-lesson',$id,'-output',"`"$folder`"",'-logFile',"`"$log`"")
  if ($Shots) { $arguments += @('-shot',"`"$(Join-Path $folder 'shell.png')`"",'-shotProgress','0.6') }
  $process = Start-Process -FilePath $exe -ArgumentList $arguments -WindowStyle Hidden -PassThru
  if (-not $process.WaitForExit($TimeoutSeconds * 1000)) { Stop-Process -Id $process.Id -Force; throw "Lesson $id timed out; see $log" }
  if ($process.ExitCode -ne 0) { throw "Lesson $id exit $($process.ExitCode); see $log" }
  $result = Get-Content -LiteralPath (Join-Path $folder 'lesson_selftest.json') -Raw -Encoding UTF8 | ConvertFrom-Json
  if (-not $result.ok -or -not $result.differs -or $result.a_days -lt 2 -or $result.b_days -lt 2) { throw "Lesson $id failed its checks: $($result | ConvertTo-Json -Compress)" }
  if ($result.sentences_en -lt 3 -or $result.sentences_en -gt 5 -or $result.sentences_hu -lt 3 -or $result.sentences_hu -gt 5) { throw "Lesson $id text length is outside 3-5 sentences." }
  if (-not $result.honesty_en -or -not $result.honesty_hu) { throw "Lesson $id lacks a statement of its limits (not validated for yield, or not calibrated to a cultivar)." }
  foreach ($artifact in @('comparison\comparison.docx','comparison\comparison.tsv')) {
    if ((Get-Item -LiteralPath (Join-Path $folder $artifact)).Length -le 0) { throw "Lesson $id wrote an empty $artifact." }
  }
  $report += [pscustomobject]@{ lesson = $id; metric = $result.metric; a_max = $result.a_max; b_max = $result.b_max; a_hash = $result.a_hash; b_hash = $result.b_hash; adapter = $result.adapter }
  Write-Output ("PASS lesson {0,-15} metric={1} A_max={2:N4} B_max={3:N4}" -f $id, $result.metric, $result.a_max, $result.b_max)
  $process.Dispose()
}
[IO.File]::WriteAllText((Join-Path $Output 'lessons.json'), (ConvertTo-Json -InputObject @($report) -Depth 4))
Write-Output ("All {0} lessons passed." -f $report.Count)
