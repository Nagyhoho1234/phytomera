param(
  [Parameter(Mandatory)][ValidateSet('msvc', 'clang', 'msvc-asan', 'vs2026', 'ci-msvc', 'ci-clang')][string]$Preset,
  [ValidateSet('Debug', 'Release', 'RelWithDebInfo')][string]$Config = 'Release',
  [Parameter(Mandatory)][string]$Target
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'env.ps1')
$bin = Join-Path (Get-InstallDir $Preset $Config) 'bin'
if (-not (Test-Path (Join-Path $bin 'cropsim_native.dll'))) {
  Write-Host "cropsim_native.dll not found in $bin (run build.ps1 first)"
  exit 1
}
New-Item -ItemType Directory -Force $Target | Out-Null
Copy-Item (Join-Path $bin 'cropsim_native.dll') $Target -Force
$pdb = Join-Path $bin 'cropsim_native.pdb'
if (Test-Path $pdb) { Copy-Item $pdb $Target -Force }
Write-Host "deployed to $Target"
exit 0
