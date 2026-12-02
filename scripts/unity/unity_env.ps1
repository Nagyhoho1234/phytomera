Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot '..\process_errors.ps1')
$script:UnityExe     = 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe'
$script:CropSimRoot  = 'E:\cropsim'
$script:UnityProject = 'E:\cropsim\unity\CropSim'
$script:LogDir       = 'E:\cropsim\out\logs'
if (-not (Test-Path $script:LogDir)) { New-Item -ItemType Directory -Force $script:LogDir | Out-Null }
