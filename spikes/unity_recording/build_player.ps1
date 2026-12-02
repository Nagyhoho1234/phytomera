Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
# Creates the settings/scene (Configure) and builds the Mono player. Never uses -nographics.
$unity = 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe'
$proj  = 'E:\cropsim\spikes\unity_recording\RecSpike'
$out   = 'E:\cropsim\spikes\unity_recording\out\player'
New-Item -ItemType Directory -Force E:\cropsim\out\logs | Out-Null
foreach ($step in @(
    @{ m = 'RecSpike.Editor.RecSpikeSetup.Configure';   l = 'E:\cropsim\out\logs\s3_setup.log' },
    @{ m = 'RecSpike.Editor.RecSpikeSetup.BuildPlayer';  l = 'E:\cropsim\out\logs\s3_build.log' })) {
    $p = Start-Process -FilePath $unity -ArgumentList @('-batchmode', '-quit', '-projectPath', $proj, '-executeMethod', $step.m, '-logFile', $step.l, '-out', $out) -Wait -PassThru
    Write-Host ("{0} -> exit {1}" -f $step.m, $p.ExitCode)
    if ($p.ExitCode -ne 0) {
        if (Select-String -Path $step.l -Pattern 'No valid Unity Editor license|Access token is unavailable' -Quiet) { Write-Host 'LICENSE PROBLEM'; exit 3 }
        exit $p.ExitCode
    }
}
exit 0
