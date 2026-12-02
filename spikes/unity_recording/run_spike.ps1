param([string[]]$Runs = @('a', 'b', 'c', 'd1', 'd2', 'e', 'f1', 'f2'))
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
# Runs the S3 matrix. All runs are -batchmode WITHOUT -nographics. Results go to out\spikes and out\logs.
$exe = 'E:\cropsim\spikes\unity_recording\out\player\RecSpike.exe'
$spk = 'E:\cropsim\out\spikes'; $logs = 'E:\cropsim\out\logs'
New-Item -ItemType Directory -Force $spk, $logs | Out-Null
$session = (query session 2>$null | Where-Object { $_ -match '^>' }) -join ' '
Write-Host "session: $session"

function Invoke-Run([string]$name, [string[]]$extra) {
    $log = Join-Path $logs "s3_$name.log"
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $p = Start-Process -FilePath $exe -ArgumentList (@('-batchmode', '-logFile', $log) + $extra) -Wait -PassThru
    $sw.Stop()
    Write-Host ("run {0}: exit {1} wall {2:F1}s" -f $name, $p.ExitCode, $sw.Elapsed.TotalSeconds)
    return $p.ExitCode
}

$Runs = @($Runs | ForEach-Object { $_ -split ',' })
$rc = 0
foreach ($r in $Runs) {
    switch ($r) {
        'a'  { $rc = Invoke-Run 'a' @('-frames', '300', '-width', '1920', '-height', '1080', '-fps', '30', '-codec', 'h264_nvenc', '-format', 'nv12', '-out', "$spk\s3_a.mp4") }
        'b'  { $rc = Invoke-Run 'b' @('-force-d3d11', '-frames', '300', '-width', '1920', '-height', '1080', '-fps', '30', '-codec', 'h264_nvenc', '-format', 'nv12', '-out', "$spk\s3_b.mp4", '-nochart') }
        'c'  { $rc = Invoke-Run 'c' @('-frames', '600', '-width', '3840', '-height', '2160', '-fps', '60', '-codec', 'hevc_nvenc', '-format', 'nv12', '-out', "$spk\s3_c.mp4", '-nochart') }
        'd1' { Remove-Item "$spk\s3_d1" -Recurse -Force -ErrorAction SilentlyContinue; $rc = Invoke-Run 'd1' @('-frames', '60', '-width', '1280', '-height', '720', '-fps', '30', '-codec', 'png', '-format', 'rgba', '-out', "$spk\s3_d1", '-nochart') }
        'd2' { Remove-Item "$spk\s3_d2" -Recurse -Force -ErrorAction SilentlyContinue; $rc = Invoke-Run 'd2' @('-frames', '60', '-width', '1280', '-height', '720', '-fps', '30', '-codec', 'png', '-format', 'rgba', '-out', "$spk\s3_d2", '-nochart') }
        'e'  { Remove-Item "$spk\s3_e" -Recurse -Force -ErrorAction SilentlyContinue; $rc = Invoke-Run 'e' @('-force-d3d11', '-force-driver-type-warp', '-frames', '10', '-width', '640', '-height', '360', '-fps', '30', '-codec', 'png', '-format', 'rgba', '-out', "$spk\s3_e") }
        'f1' { $rc = Invoke-Run 'f_nv12' @('-frames', '600', '-width', '1920', '-height', '1080', '-fps', '60', '-codec', 'h264_nvenc', '-format', 'nv12', '-out', "$spk\s3_f_nv12.mp4", '-nochart') }
        'f2' { $rc = Invoke-Run 'f_rgba' @('-frames', '600', '-width', '1920', '-height', '1080', '-fps', '60', '-codec', 'h264_nvenc', '-format', 'rgba', '-out', "$spk\s3_f_rgba.mp4", '-nochart') }
    }
}
exit 0
