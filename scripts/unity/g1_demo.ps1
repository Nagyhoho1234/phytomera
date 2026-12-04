<#
Gate G1 (product acceptance), unattended. Runs the shipped player through the user flow in -batchmode (graphics on, no
-nographics, off-screen capture only, no windows to click) and fails on the first broken step:

  1. unzip the release ZIP (or use -PlayerDirectory) and verify SHA256SUMS.txt
  2. tomato, Y yield profile, spring greenhouse (A) against the cooler greenhouse (B) over the whole season in Hungarian:
     plant with trusses and fruit visible, cumulative harvested-yield curve (A and B differ, yield > 0),
     paired DOCX + aligned TSV in Hungarian, lesson video (off-screen, ffprobe-checked), shell screenshot
  3. tomato single run with the full architecture model (B) and a Hungarian DOCX report
  4. the same single-run flow for maize and potato (architecture models; Y is tomato only)
  5. EN spot check of the tomato lesson (text language independent of the run numbers)

Writes g1_report.json beside the evidence. Exit code 0 only when every check passes.

  ./scripts/unity/g1_demo.ps1 -Zip E:\cropsim\out\release\CropSim-1.0.0-win64.zip -Output E:\cropsim\out\g1
  ./scripts/unity/g1_demo.ps1 -PlayerDirectory E:\cropsim_b\out\players\b-il2cpp -Output E:\cropsim_b\out\g1 -FfmpegBin <dir with ffmpeg.exe, ffprobe.exe>
#>
[CmdletBinding()]
param(
  [string]$Zip,
  [string]$PlayerDirectory,
  [Parameter(Mandatory)][string]$Output,
  [string]$FfmpegBin = 'E:\tools\ffmpeg-lgpl\ffmpeg-n8.1.4-win64-lgpl-shared-8.1\bin',
  [string[]]$Crops = @('maize', 'potato'),
  [int]$TimeoutSeconds = 420
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
if (-not $Zip -and -not $PlayerDirectory) { throw 'Give -Zip or -PlayerDirectory.' }
New-Item -ItemType Directory -Force $Output | Out-Null
$Output = (Resolve-Path -LiteralPath $Output).Path
$checks = New-Object System.Collections.Generic.List[object]
function Check([string]$Name, [bool]$Ok, [string]$Detail = '') {
  $checks.Add([pscustomobject]@{ check = $Name; ok = $Ok; detail = $Detail })
  Write-Host ("{0} {1}{2}" -f $(if ($Ok) { 'PASS' } else { 'FAIL' }), $Name, $(if ($Detail) { ' - ' + $Detail } else { '' }))
  if (-not $Ok) { Finish $false }
}
function Finish([bool]$Ok) {
  $report = [ordered]@{ gate = 'G1'; ok = $Ok; time = [DateTime]::UtcNow.ToString('o'); checks = $checks }
  [IO.File]::WriteAllText((Join-Path $Output 'g1_report.json'), ($report | ConvertTo-Json -Depth 6), [Text.UTF8Encoding]::new($false))
  if (-not $Ok) { Write-Host 'G1 FAILED'; exit 1 }
}

# 1. unpack and verify
if ($Zip) {
  $unpacked = Join-Path $Output 'unpacked'
  Remove-Item -Recurse -Force $unpacked -ErrorAction SilentlyContinue
  Expand-Archive -LiteralPath $Zip -DestinationPath $unpacked
  $player = (Get-ChildItem -LiteralPath $unpacked -Directory | Select-Object -First 1).FullName
  $sums = Join-Path $player 'SHA256SUMS.txt'
  Check 'zip has SHA256SUMS.txt' (Test-Path -LiteralPath $sums)
  $bad = @()
  foreach ($line in Get-Content -LiteralPath $sums -Encoding UTF8) {
    if (-not $line) { continue }
    $hash = $line.Substring(0, 64); $rel = $line.Substring(66)
    $file = Join-Path $player $rel
    if (-not (Test-Path -LiteralPath $file) -or (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant() -ne $hash) { $bad += $rel }
  }
  Check 'every packaged file matches SHA256SUMS' ($bad.Count -eq 0) ($bad -join ', ')
  Check 'README_FIRST and bundled ffmpeg present' ((Test-Path (Join-Path $player 'README_FIRST.txt')) -and (Test-Path (Join-Path $player 'ffmpeg\ffmpeg.exe')))
  $FfmpegBin = Join-Path $player 'ffmpeg'
} else { $player = (Resolve-Path -LiteralPath $PlayerDirectory).Path }
$exe = Join-Path $player 'CropSim.exe'
Check 'CropSim.exe present' (Test-Path -LiteralPath $exe)
$env:CROPSIM_FFMPEG = Join-Path $FfmpegBin 'ffmpeg.exe'
$ffprobe = Join-Path $FfmpegBin 'ffprobe.exe'
if (-not (Test-Path -LiteralPath $ffprobe)) { $ffprobe = 'E:\tools\ffmpeg-lgpl\ffmpeg-n8.1.4-win64-lgpl-shared-8.1\bin\ffprobe.exe' }

function Invoke-Player([string]$Name, [string[]]$PlayerArgs) {
  $folder = Join-Path $Output $Name
  Remove-Item -Recurse -Force $folder -ErrorAction SilentlyContinue
  New-Item -ItemType Directory -Force $folder | Out-Null
  $log = Join-Path $folder 'player.log'
  $all = @('-batchmode') + $PlayerArgs + @('-output', "`"$folder`"", '-logFile', "`"$log`"")
  $process = Start-Process -FilePath $exe -ArgumentList $all -WindowStyle Hidden -PassThru
  if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
    Stop-Process -Id $process.Id -Force
    Check "$Name finished" $false "timed out after $TimeoutSeconds s; see $log"
  }
  $code = $process.ExitCode; $process.Dispose()
  Check "$Name exit code 0" ($code -eq 0) "exit $code; log $log"
  $folder
}
function Read-Json([string]$Path) { Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json }
function Docx-Text([string]$Path) {
  $archive = [IO.Compression.ZipFile]::OpenRead($Path)
  try {
    $entry = $archive.GetEntry('word/document.xml')
    $reader = New-Object IO.StreamReader($entry.Open(), [Text.Encoding]::UTF8)
    try { $reader.ReadToEnd() } finally { $reader.Dispose() }
  } finally { $archive.Dispose() }
}
function Png-Ok([string]$Path) { (Test-Path -LiteralPath $Path) -and ((Get-Item -LiteralPath $Path).Length -gt 20000) }
$huLetters = '[\u00e1\u00e9\u00ed\u00f3\u00f6\u0151\u00fa\u00fc\u0171]'

# 2. tomato Y lesson, Hungarian, with video
$shot = Join-Path $Output 'tomato_lesson_hu.png'; $video = Join-Path $Output 'tomato_lesson_hu.mp4'
$folder = Invoke-Player 'tomato-yield-hu' @('-selftest', '-lesson', 'yield-season', '-language', 'hu', '-shot', "`"$shot`"", '-shotProgress', '1', '-lessonVideo', "`"$video`"")
$r = Read-Json (Join-Path $folder 'lesson_selftest.json')
Check 'lesson ran on both seasons' ($r.ok -and $r.a_days -ge 100 -and $r.b_days -ge 100) "A $($r.a_days) d, B $($r.b_days) d"
Check 'hardware adapter (no software renderer)' ($r.adapter -and $r.adapter -notmatch 'Microsoft Basic|Software|WARP|llvmpipe') "$($r.adapter)"
Check 'cumulative harvested yield curve (spring vs cooler differ, yield > 0)' ($r.metric -match 'yield' -and $r.a_max -gt 0 -and $r.b_max -gt 0 -and $r.differs) ("{0} A_max={1:N1} B_max={2:N1}" -f $r.metric, $r.a_max, $r.b_max)
Check 'lesson text 3-5 sentences with honesty note (EN+HU)' ($r.sentences_en -ge 3 -and $r.sentences_en -le 5 -and $r.sentences_hu -ge 3 -and $r.sentences_hu -le 5 -and $r.honesty_en -and $r.honesty_hu)
Check 'shell screenshot (plants + yield panel)' (Png-Ok $shot) $shot
$docx = Join-Path $folder 'comparison\comparison.docx'
Check 'paired DOCX written' ((Test-Path -LiteralPath $docx) -and (Get-Item -LiteralPath $docx).Length -gt 2000)
$text = Docx-Text $docx
Check 'paired DOCX text is Hungarian' (([regex]::Matches($text, $huLetters)).Count -ge 20) "$([regex]::Matches($text, $huLetters).Count) Hungarian letters"
Check 'aligned TSV written' ((Get-Item -LiteralPath (Join-Path $folder 'comparison\comparison.tsv')).Length -gt 500)
Check 'lesson video exists' ((Test-Path -LiteralPath $video) -and (Get-Item -LiteralPath $video).Length -gt 100000) $video
$probe = (& $ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=codec_name,width,height,nb_read_packets -of json $video | ConvertFrom-Json).streams[0]
Check 'video decodes (H.264, 1280x720, 300 frames)' ($probe.codec_name -eq 'h264' -and $probe.width -eq 1280 -and $probe.height -eq 720 -and [int]$probe.nb_read_packets -ge 290) "$($probe.codec_name) $($probe.width)x$($probe.height) packets=$($probe.nb_read_packets)"

# 3-4. single runs: tomato, maize, potato (architecture model B), Hungarian DOCX
foreach ($crop in @('tomato') + $Crops) {
  $png = Join-Path $Output "$crop`_run_hu.png"
  $folder = Invoke-Player "$crop-run-hu" @('-selftest', '-crop', $crop, '-variant', 'B', '-language', 'hu', '-shot', "`"$png`"", '-shotProgress', '1')
  $s = Read-Json (Join-Path $folder 'player_selftest.json')
  Check "$crop daily run completed" ($s.ok -and $s.days -ge 100 -and $s.crop -eq $crop) "days=$($s.days) hash=$($s.hash)"
  Check "$crop screenshot" (Png-Ok $png)
  $report = Join-Path $folder 'report_hu.docx'
  Check "$crop Hungarian DOCX report" ((Test-Path -LiteralPath $report) -and (([regex]::Matches((Docx-Text $report), $huLetters)).Count -ge 20))
  Check "$crop metrics.tsv" ((Get-Item -LiteralPath (Join-Path $folder 'metrics.tsv')).Length -gt 1000)
}

# 5. English spot check of the same lesson (numbers must not depend on the UI language)
$en = Invoke-Player 'tomato-yield-en' @('-selftest', '-lesson', 'yield-season', '-language', 'en')
$re = Read-Json (Join-Path $en 'lesson_selftest.json')
Check 'EN lesson numbers equal HU lesson numbers' ($re.a_hash -eq $r.a_hash -and $re.b_hash -eq $r.b_hash) "$($re.a_hash) / $($re.b_hash)"
Finish $true
Write-Host 'G1 PASSED'
