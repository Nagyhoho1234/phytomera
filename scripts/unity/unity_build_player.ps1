param(
  [Parameter(Mandatory)][ValidateSet('Mono','IL2CPP')][string]$Backend,
  [Parameter(Mandatory)][string]$Out,
  [string]$Project = 'E:\cropsim\unity\CropSim',
  [string]$Log,
  [string]$ResearchNativeDir
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_env.ps1')
if (-not $Log) { $Log = Join-Path $LogDir ("unity_build_{0}.log" -f $Backend.ToLower()) }
New-Item -ItemType Directory -Force $Out | Out-Null
if ($ResearchNativeDir) { $env:CROPSIM_RESEARCH_NATIVE_DIR = $ResearchNativeDir }
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'unity_batch.ps1') `
  -Project $Project -Method CropSim.Editor.BuildScript.BuildWindowsPlayer -Log $Log -NoGraphics `
  -Args "-backend $Backend -out $Out"
exit $LASTEXITCODE
