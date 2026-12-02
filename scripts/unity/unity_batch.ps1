param(
  [Parameter(Mandatory)][string]$Project,
  [Parameter(Mandatory)][string]$Method,
  [string]$Args = '',
  [Parameter(Mandatory)][string]$Log,
  [switch]$NoGraphics,
  [switch]$Quit
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_env.ps1')
New-Item -ItemType Directory -Force (Split-Path $Log) | Out-Null
$a = @('-batchmode')
if ($NoGraphics) { $a += '-nographics' }
$a += @('-quit','-projectPath',$Project,'-executeMethod',$Method,'-logFile',$Log)
if ($Args) { $a += ($Args -split ' (?=-)') | ForEach-Object { $_ -split ' ',2 } | Where-Object { $_ } }
$p = Start-Process -FilePath $UnityExe -ArgumentList $a -Wait -PassThru -NoNewWindow
$code = $p.ExitCode
if (Test-Path $Log) {
  $txt = Get-Content $Log -Raw
  if ($txt -match 'No valid Unity Editor license|Unity has not been activated') { Write-Error 'Unity licence failure, see log'; exit 90 }
  $errs = Select-String -Path $Log -Pattern 'error CS\d+' | Select-Object -First 10
  if ($errs) { $errs | ForEach-Object { Write-Host $_.Line }; if ($code -eq 0) { $code = 91 } }
}
Write-Host "unity_batch exit $code"
exit $code

