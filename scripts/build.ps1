param(
  [Parameter(Mandatory)][ValidateSet('msvc', 'clang', 'msvc-asan', 'vs2026', 'ci-msvc', 'ci-clang')][string]$Preset,
  [ValidateSet('Debug', 'Release', 'RelWithDebInfo')][string]$Config = 'Release',
  [switch]$Clean
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'devshell.ps1')
Set-Location $script:CropsimRoot
$bd = Get-BuildDir $Preset
if ($Clean -and (Test-Path $bd)) { Remove-Item -Recurse -Force $bd }
$extra = @()
if ($script:Suffix) { $extra += '-B'; $extra += $bd }
& cmake --preset $Preset @extra
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$bp = if ($script:Suffix) { @('--build', $bd, '--config', $Config) } else { @('--build', '--preset', ('{0}-{1}' -f $Preset, $Config.ToLower())) }
& cmake @bp
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$id = Get-InstallDir $Preset $Config
& cmake --install $bd --config $Config --prefix $id
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "installed to $id"
exit 0
