param(
  [Parameter(Mandatory)][ValidateSet('EditMode','PlayMode')][string]$Platform,
  [Parameter(Mandatory)][string]$Results,
  [string]$Project = 'E:\cropsim\unity\CropSim',
  [string]$Log,
  [string]$Filter = ''
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'unity_env.ps1')
if (-not $Log) { $Log = Join-Path $LogDir ("unity_tests_{0}.log" -f $Platform.ToLower()) }
New-Item -ItemType Directory -Force (Split-Path $Results) | Out-Null
$a = @('-batchmode','-projectPath',$Project,'-runTests','-testPlatform',$Platform,'-testResults',$Results,'-logFile',$Log)
if ($Platform -eq 'EditMode') { $a = @('-nographics') + $a }
if ($Filter) { $a += @('-testFilter',$Filter) }
$p = Start-Process -FilePath $UnityExe -ArgumentList $a -Wait -PassThru -NoNewWindow
$code = $p.ExitCode
if (Test-Path $Log) {
  if ((Get-Content $Log -Raw) -match 'No valid Unity Editor license|Unity has not been activated') { Write-Error 'Unity licence failure'; exit 90 }
}
Write-Host "unity_tests exit $code (results: $Results)"
exit $code

