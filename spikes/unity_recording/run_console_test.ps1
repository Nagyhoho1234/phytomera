param(
    [string]$Label = 'console',        # use 'console' at the physical machine, 'rdp' over Remote Desktop
    [int]$Frames = 1800,               # 60 s at 30 fps: long enough to disconnect/reconnect during the render
    [string]$OutDir = 'E:\cropsim\out\spikes\console_test'
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
# Manual test for plan section 7 item 11 (run once at the physical console, once over RDP and disconnect the RDP
# window while it renders). Pass criteria: exit code 0, ffprobe frame count equals $Frames, log names the NVIDIA adapter,
# r_frame_rate 30/1. Output files are labelled so the runs can be compared.
$exe = 'E:\cropsim\spikes\unity_recording\out\player\RecSpike.exe'
New-Item -ItemType Directory -Force $OutDir, E:\cropsim\out\logs | Out-Null
$session = (query session 2>$null | Where-Object { $_ -match '^>' }) -join ' '
Write-Host "Session: $session"
$log = "E:\cropsim\out\logs\s3_manual_$Label.log"
$mp4 = Join-Path $OutDir "manual_$Label.mp4"
$png = Join-Path $OutDir "manual_${Label}_png"
Write-Host "Starting a $Frames frame render. For the RDP test: disconnect the RDP window now (do not log off), wait ~1 minute, reconnect."
$p = Start-Process -FilePath $exe -Wait -PassThru -ArgumentList @('-batchmode', '-logFile', $log, '-frames', $Frames, '-width', 1920, '-height', 1080, '-fps', 30, '-codec', 'h264_nvenc', '-format', 'nv12', '-out', $mp4)
Write-Host "exit code: $($p.ExitCode)"
Select-String -Path $log -Pattern 'graphicsDeviceName|graphicsDeviceType|GPU GATE|SESSIONNAME|THROUGHPUT|FAIL' | ForEach-Object { $_.Line }
& ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=codec_name,width,height,r_frame_rate,nb_read_frames -of csv=p=0 $mp4
# Raw-frame equality check: render 60 frames to PNG as well and compare with the PNG run recorded on the other session
$p2 = Start-Process -FilePath $exe -Wait -PassThru -ArgumentList @('-batchmode', '-logFile', "E:\cropsim\out\logs\s3_manual_${Label}_png.log", '-frames', 60, '-width', 1280, '-height', 720, '-fps', 30, '-codec', 'png', '-format', 'rgba', '-out', $png, '-nochart')
Write-Host "png run exit code: $($p2.ExitCode)"
$h = (Get-ChildItem "$png\*.png" | Get-FileHash | ForEach-Object { $_.Hash }) -join ''
$hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::ASCII.GetBytes($h))) -replace '-', ''
Write-Host "combined PNG hash ($Label): $hash   (compare with the other session; also with E:\cropsim\out\spikes\s3_d1 if same 1280x720/60 frames)"
exit $p.ExitCode
