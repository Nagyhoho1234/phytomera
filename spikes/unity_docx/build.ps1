param(
    [ValidateSet('mono', 'il2cpp')][string]$Backend = 'mono',
    [ValidateSet('Disabled', 'Minimal', 'Low', 'Medium', 'High')][string]$Stripping = 'Low',
    [string]$OutDir = '',
    [switch]$NoLinkXml
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
$UNITY = 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe'
$proj = 'E:\cropsim\spikes\unity_docx\DocxSpike'
if (-not $OutDir) { $OutDir = "E:\cropsim\spikes\unity_docx\out\$Backend" }
$tag = "$Backend`_$Stripping" + $(if ($NoLinkXml) { '_nolink' } else { '' })
$log = "E:\cropsim\out\logs\s4_build_$tag.log"
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null

# keep the shared builder in sync with the dotnet project
Copy-Item 'E:\cropsim\spikes\dotnet_docx\SpikeDocx.cs' "$proj\Assets\Scripts\SpikeDocx.cs" -Force

$link = "$proj\Assets\link.xml"; $linkMeta = "$link.meta"; $off = "$proj\link.xml.off"; $offMeta = "$proj\link.xml.meta.off"
if ($NoLinkXml) { Move-Item $link $off -Force; if (Test-Path $linkMeta) { Move-Item $linkMeta $offMeta -Force } }
try {
    $p = Start-Process $UNITY -ArgumentList @('-batchmode', '-nographics', '-quit', '-projectPath', $proj, '-executeMethod', 'DocxBuild.Build',
        '-backend', $Backend, '-stripping', $Stripping, '-outDir', $OutDir, '-logFile', $log) -Wait -PassThru
    $code = $p.ExitCode
} finally {
    if ($NoLinkXml) { Move-Item $off $link -Force; if (Test-Path $offMeta) { Move-Item $offMeta $linkMeta -Force } }
}
Write-Output "build $tag exit $code (log $log)"
exit $code
