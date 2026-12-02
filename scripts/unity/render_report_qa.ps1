param(
  [Parameter(Mandatory)][string]$Document,
  [Parameter(Mandatory)][string]$Pdf
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\process_errors.ps1')
$inputPath = (Resolve-Path -LiteralPath $Document).Path
$outputPath = [IO.Path]::GetFullPath($Pdf)
New-Item -ItemType Directory -Force (Split-Path $outputPath) | Out-Null
$word = $null; $opened = $null
try {
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false; $word.DisplayAlerts = 0; $word.AutomationSecurity = 3
  $opened = $word.Documents.Open($inputPath, $false, $true)
  $opened.ExportAsFixedFormat($outputPath, 17)
  Write-Output "Rendered report to $outputPath"
} finally {
  if ($opened) {
    try { $opened.Close() } finally { [Runtime.InteropServices.Marshal]::FinalReleaseComObject($opened) | Out-Null }
  }
  if ($word) {
    try { $word.Quit() } finally { [Runtime.InteropServices.Marshal]::FinalReleaseComObject($word) | Out-Null }
  }
}
if (-not (Test-Path -LiteralPath $outputPath)) { throw 'Report renderer did not write its PDF' }
