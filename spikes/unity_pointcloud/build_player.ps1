Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. 'E:\cropsim\scripts\process_errors.ps1'
# Builds the S2 point-cloud spike player (Mono, D3D12) to spikes\unity_pointcloud\out\player\PcSpike.exe
$unity = 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe'
$proj  = 'E:\cropsim\spikes\unity_pointcloud\PcSpike'
New-Item -ItemType Directory -Force 'E:\cropsim\out\logs' | Out-Null
# no -nographics: shader variants must really compile
$p = Start-Process -FilePath $unity -ArgumentList @('-batchmode', '-projectPath', $proj, '-executeMethod', 'PcBuild.BuildPlayer', '-logFile', 'E:\cropsim\out\logs\s2_build.log') -Wait -PassThru -WindowStyle Hidden
Write-Host "unity exit code $($p.ExitCode)"
exit $p.ExitCode
