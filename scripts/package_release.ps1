<#
Builds the single CropSim release ZIP from a finished Windows player directory (B4).

  ./scripts/package_release.ps1 -PlayerDirectory E:\cropsim\out\players\release-il2cpp -OutputZip E:\cropsim\out\release\CropSim-1.0.0-win64.zip

The ZIP holds: the player (no Unity back-up / Burst debug folders), the LGPL ffmpeg used for off-screen video encoding in
`ffmpeg\` (the app looks there when CROPSIM_FFMPEG is unset), README_FIRST.txt (EN + HU), Install-CropSim.ps1 (optional
per-user install with a Start Menu shortcut), VERSION.txt, SHA256SUMS.txt over every file, and the licence set (LICENSE, NOTICE, THIRD_PARTY.md, LICENSES\, ffmpeg\SOURCE.txt, UNITY_NOTICE.txt). The ZIP also runs unpacked
anywhere; nothing is written outside the folder except per-user logs and the first-run flag in the Unity persistent data path.
No machine-wide settings are touched. Run the G1 acceptance demo on the result with scripts/unity/g1_demo.ps1 -Zip <zip>.
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$PlayerDirectory,
  [Parameter(Mandatory)][string]$OutputZip,
  [string]$Version = '1.0.0',
  [string]$FfmpegBin = 'E:\tools\ffmpeg-lgpl\ffmpeg-n8.1.4-win64-lgpl-shared-8.1\bin',
  [string]$Stage
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
$player = (Resolve-Path -LiteralPath $PlayerDirectory).Path
if (-not (Test-Path -LiteralPath (Join-Path $player 'CropSim.exe'))) { throw "No CropSim.exe in $player" }
foreach ($required in 'data', 'examples') { if (-not (Test-Path -LiteralPath (Join-Path $player $required))) { throw "Player lacks the '$required' folder: $player" } }
$ffmpegExe = Join-Path $FfmpegBin 'ffmpeg.exe'
if (-not (Test-Path -LiteralPath $ffmpegExe)) { throw "ffmpeg not found: $ffmpegExe" }
if (-not $Stage) { $Stage = Join-Path ([IO.Path]::GetTempPath()) ("cropsim_stage_" + [guid]::NewGuid().ToString('N')) }
if (Test-Path -LiteralPath $Stage) { throw "Stage folder already exists: $Stage" }
$root = Join-Path $Stage ("CropSim-$Version")
New-Item -ItemType Directory -Force $root | Out-Null

# Player without development-only folders.
$null = robocopy $player $root /E /NFL /NDL /NJH /NJS /NP /XD '*_BackUpThisFolder_ButDontShipItWithYourGame' '*_BurstDebugInformation_DoNotShip'
if ($LASTEXITCODE -ge 8) { throw "robocopy failed ($LASTEXITCODE)" }
# ffmpeg (LGPL shared build) for the off-screen recorder.
$ffDest = Join-Path $root 'ffmpeg'
New-Item -ItemType Directory -Force $ffDest | Out-Null
Copy-Item -LiteralPath $ffmpegExe -Destination $ffDest
Get-ChildItem -LiteralPath $FfmpegBin -Filter *.dll | Copy-Item -Destination $ffDest
$ffLicense = Join-Path (Split-Path -Parent $FfmpegBin) 'LICENSE.txt'
if (Test-Path -LiteralPath $ffLicense) { Copy-Item -LiteralPath $ffLicense -Destination (Join-Path $ffDest 'LICENSE.txt') }

# Licence files (Apache-2.0 code, CC BY 4.0 data/docs, third-party texts), ffmpeg source pointer, Unity notice.
$repoRoot = Split-Path -Parent $PSScriptRoot
foreach ($f in 'LICENSE', 'NOTICE', 'THIRD_PARTY.md') {
  $src = Join-Path $repoRoot $f
  if (-not (Test-Path -LiteralPath $src)) { throw "Licence file missing: $src" }
  Copy-Item -LiteralPath $src -Destination $root
}
$licSrc = Join-Path $repoRoot 'LICENSES'
if (-not (Test-Path -LiteralPath $licSrc)) { throw "LICENSES folder missing: $licSrc" }
Copy-Item -LiteralPath $licSrc -Destination (Join-Path $root 'LICENSES') -Recurse
if (-not (Test-Path -LiteralPath (Join-Path $ffDest 'LICENSE.txt'))) { Copy-Item -LiteralPath (Join-Path $licSrc 'ffmpeg-LGPL-3.0.txt') -Destination (Join-Path $ffDest 'LICENSE.txt') }
$utf8 = [Text.UTF8Encoding]::new($true)
[IO.File]::WriteAllText((Join-Path $ffDest 'SOURCE.txt'), "FFmpeg 8.1.4 LGPL shared build, unmodified, shipped as a separate executable with its DLLs.`r`nLicence: LGPL-3.0, see LICENSE.txt in this folder.`r`nCorresponding source: https://ffmpeg.org/releases/ffmpeg-8.1.4.tar.xz (https://ffmpeg.org/download.html).`r`nYou may replace these files with your own build; set CROPSIM_FFMPEG to point to it.`r`n", $utf8)
[IO.File]::WriteAllText((Join-Path $root 'UNITY_NOTICE.txt'), "CropSim player: built with Unity 6000.3.28f1 (Personal licence).`r`nThe Unity runtime, engine libraries and Unity packages in this player are proprietary software of Unity Technologies, used under Unity's terms (https://unity.com/legal). They are not covered by CropSim's Apache-2.0 licence.`r`nCropSim's own code: Apache-2.0 (LICENSE). Third-party components: THIRD_PARTY.md.`r`nCopyright 2026 Fehér Zsolt Zoltán.`r`n", $utf8)

[IO.File]::WriteAllText((Join-Path $root 'VERSION.txt'), "CropSim $Version`r`nPackaged $([DateTime]::UtcNow.ToString('o'))`r`n", $utf8)
$readme = @"
CropSim $Version - virtual crop plant growth simulator (Windows 10/11, 64-bit)
===============================================================================

Start
  Double-click CropSim.exe. A short welcome card appears on the first launch.
  Pick a crop (tomato is the main one), a model profile and a scenario in the top bar, press Run, then play,
  pause or scrub the days. The Lessons menu has guided A/B comparisons; "Termesmodell / Y" adds the yield model.
  Language: Language / Nyelv in the left sidebar (en, hu).

Requirements
  A hardware graphics adapter (a software adapter is refused). Video export uses the bundled ffmpeg in .\ffmpeg
  (NVENC on NVIDIA GPUs with a recent driver; set CROPSIM_ENCODER=h264_mf to force the Media Foundation encoder).
  Set CROPSIM_FFMPEG to use a different ffmpeg.

Install (optional)
  powershell -ExecutionPolicy Bypass -File .\Install-CropSim.ps1        copies to %LOCALAPPDATA%\CropSim and adds a Start Menu shortcut
  powershell -ExecutionPolicy Bypass -File .\Install-CropSim.ps1 -Uninstall

What the numbers are
  Everything is simulated from published models; nothing is measured. Tomato yield comes from the Vanthoor (2011) model and is
  not calibrated to a cultivar. Each parameter carries its provenance flag in the app: [M] mapped from a paper, [E] estimate,
  [D] design decision, [?] unknown.

Unattended use (batch)
  CropSim.exe -batchmode -selftest -lesson yield-season -language hu -output <folder>
  See docs\SINGLE_PLANT_GUIDE.md in the source repository for every switch. Logs: pass -logFile <file>.

Licence
  CropSim code: Apache-2.0 (LICENSE); dataset, documentation, figures: CC BY 4.0. Third-party licences: THIRD_PARTY.md and LICENSES\.
  Copyright 2026 Fehér Zsolt Zoltán. Unity runtime: Unity's terms (UNITY_NOTICE.txt). ffmpeg: LGPL (ffmpeg\LICENSE.txt, SOURCE.txt).

Integrity
  SHA256SUMS.txt lists every file in this package.

------------------------------------------------------------------------------------------------------------------------

CropSim $Version - virtuális növényfejlődési szimulátor (Windows 10/11, 64 bites)

Indítás
  Kattintson duplán a CropSim.exe fájlra. Az első indításkor rövid üdvözlőkártya jelenik meg.
  Válasszon növényt (a fő növény a paradicsom), modellprofilt és forgatókönyvet a felső sávban, nyomja meg a Futtatás gombot,
  majd játssza le, szüneteltesse vagy görgesse a napokat. A Leckék menüben vezetett A/B összehasonlítások vannak; az Y profil
  a termésmodellt adja.
  Nyelv: Language / Nyelv a bal oldalsávban (en, hu).

Követelmények
  Hardveres grafikus kártya (szoftveres adaptert a program elutasít). A videóexport a mellékelt ffmpeg-et használja (.\ffmpeg).
  Más ffmpeg a CROPSIM_FFMPEG környezeti változóval adható meg.

Telepítés (nem kötelező)
  powershell -ExecutionPolicy Bypass -File .\Install-CropSim.ps1        a %LOCALAPPDATA%\CropSim mappába másol és Start menü parancsikont ad
  powershell -ExecutionPolicy Bypass -File .\Install-CropSim.ps1 -Uninstall

Mit jelentenek a számok
  Minden adat publikált modellekből szimulált, nem mért. A paradicsom termése a Vanthoor (2011) modellből származik,
  fajtára nincs kalibrálva. Minden paraméter megadja az eredetét: [M] cikkből átvett, [E] becslés, [D] tervezési döntés,
  [?] ismeretlen.
"@
[IO.File]::WriteAllText((Join-Path $root 'README_FIRST.txt'), $readme, $utf8)

$install = @'
[CmdletBinding()]
param([string]$Target = (Join-Path $env:LOCALAPPDATA 'CropSim'), [switch]$Uninstall)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'CropSim.lnk'
if ($Uninstall) {
  if (Test-Path -LiteralPath $Target) { Remove-Item -LiteralPath $Target -Recurse -Force }
  if (Test-Path -LiteralPath $menu) { Remove-Item -LiteralPath $menu -Force }
  Write-Output "Removed $Target and the Start Menu shortcut."; return
}
$source = $PSScriptRoot
if ($source.TrimEnd('\') -ieq $Target.TrimEnd('\')) { throw 'Run the installer from the unpacked ZIP, not from the install folder.' }
New-Item -ItemType Directory -Force $Target | Out-Null
$null = robocopy $source $Target /MIR /NFL /NDL /NJH /NJS /NP
if ($LASTEXITCODE -ge 8) { throw "Copy failed ($LASTEXITCODE)" }
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($menu)
$link.TargetPath = Join-Path $Target 'CropSim.exe'; $link.WorkingDirectory = $Target; $link.Description = 'CropSim crop growth simulator'
$link.Save()
Write-Output "Installed to $Target; Start Menu shortcut: $menu"
'@
[IO.File]::WriteAllText((Join-Path $root 'Install-CropSim.ps1'), $install, $utf8)

# Checksums over every file (sorted, forward slashes).
$files = Get-ChildItem -LiteralPath $root -File -Recurse | Where-Object { $_.Name -ne 'SHA256SUMS.txt' }
$lines = $files | ForEach-Object {
  $rel = $_.FullName.Substring($root.Length + 1).Replace('\', '/')
  "{0}  {1}" -f (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToLowerInvariant(), $rel
} | Sort-Object { $_.Substring(66) }
[IO.File]::WriteAllText((Join-Path $root 'SHA256SUMS.txt'), (($lines -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))

New-Item -ItemType Directory -Force (Split-Path -Parent $OutputZip) | Out-Null
if (Test-Path -LiteralPath $OutputZip) { Remove-Item -LiteralPath $OutputZip -Force }
Compress-Archive -LiteralPath $root -DestinationPath $OutputZip -CompressionLevel Optimal
Remove-Item -LiteralPath $Stage -Recurse -Force
$zip = Get-Item -LiteralPath $OutputZip
Write-Output ("Wrote {0} ({1:N1} MB, {2} files)" -f $zip.FullName, ($zip.Length / 1MB), $files.Count)
