param(
  [Parameter(Mandatory)][ValidateSet('msvc', 'clang', 'msvc-asan', 'vs2026', 'ci-msvc', 'ci-clang')][string]$Preset,
  [ValidateSet('Debug', 'Release', 'RelWithDebInfo')][string]$Config = 'Release',
  [string]$Label = '',
  [ValidateRange(1,128)][int]$Jobs = 1,
  [switch]$UpdateGolden,
  [switch]$Python,
  [switch]$DotNet
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
$requestedLiterature = $env:CROPSIM_LITERATURE
. (Join-Path $PSScriptRoot 'devshell.ps1')
Set-Location $script:CropsimRoot
if ($UpdateGolden) { $env:CROPSIM_UPDATE_GOLDEN = '1' }
$bd = Get-BuildDir $Preset
$rc = 0
New-Item -ItemType Directory -Force (Join-Path $script:CropsimRoot 'out\test-results') | Out-Null
$junit = Join-Path $script:CropsimRoot ('out\test-results\{0}-{1}.xml' -f (Get-PresetDirName $Preset), $Config)
$ctestArgs = @('--test-dir', $bd, '-C', $Config, '--parallel', $Jobs, '--output-on-failure', '--no-tests=error', '--output-junit', $junit)
if ($Label) { $ctestArgs += @('-L', $Label) }
& ctest @ctestArgs
if ($LASTEXITCODE -ne 0) { $rc = $LASTEXITCODE }
if ($Python) {
  # Visual Studio's environment import can alter Unicode paths.
  $env:CROPSIM_LITERATURE = if ($requestedLiterature) { $requestedLiterature } else {
    Join-Path $script:ProjectRoot 'literature'
  }
  if ($Preset -notmatch 'asan') {
    $env:CROPSIM_NATIVE_EXE = Join-Path (Get-InstallDir $Preset $Config) 'bin\cropsim.exe'
    if (-not (Test-Path $env:CROPSIM_NATIVE_EXE)) { throw "Build and install native CLI before evidence tests: $env:CROPSIM_NATIVE_EXE" }
  }
  if (Test-Path (Join-Path $script:CropsimRoot 'tools\py')) {
    & $script:PythonExe -I -X utf8 -m pytest (Join-Path $script:CropsimRoot 'tools\py\tests') -q
    if ($LASTEXITCODE -ne 0) { $rc = $LASTEXITCODE }
  } else { Write-Host 'tools\py not present, skipping Python tests' }
}
if ($DotNet) {
  if (Test-Path (Join-Path $script:CropsimRoot 'tools\dotnet')) {
    Get-ChildItem (Join-Path $script:CropsimRoot 'tools\dotnet') -Filter *.csproj -Recurse | ForEach-Object {
      if ($_.Name -eq 'CropSim.Core.Tests.csproj') { & dotnet run --project $_.FullName -c Release --no-launch-profile }
      else { & dotnet test $_.FullName }
      if ($LASTEXITCODE -ne 0) { $rc = $LASTEXITCODE }
    }
  } else { Write-Host 'tools\dotnet not present, skipping .NET tests' }
}
exit $rc
