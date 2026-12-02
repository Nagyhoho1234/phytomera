param(
    [string]$Out = 'E:\cropsim\out\nuget',
    [string]$Dest = 'E:\cropsim\spikes\unity_docx\DocxSpike\Assets\Plugins\Managed\OpenXml'
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.IO.Compression.FileSystem

$lockPath = Join-Path $PSScriptRoot 'packages.lock.json'
$packages = @(
    @{ id = 'documentformat.openxml';           version = '3.5.1' },
    @{ id = 'documentformat.openxml.framework'; version = '3.5.1' },
    @{ id = 'system.io.packaging';              version = '8.0.1' }
)

$lock = @{}
$firstRun = -not (Test-Path $lockPath)
if (-not $firstRun) {
    $obj = Get-Content $lockPath -Raw | ConvertFrom-Json
    foreach ($p in $obj.packages) { $lock["$($p.id)/$($p.version)"] = $p.sha512 }
}

# new empty directory under out\nuget
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$work = Join-Path $Out "docx_$stamp"
if (Test-Path $work) { throw "directory exists: $work" }
New-Item -ItemType Directory -Force $work | Out-Null

New-Item -ItemType Directory -Force $Dest | Out-Null
Get-ChildItem $Dest -File -ErrorAction SilentlyContinue | Where-Object { $_.Extension -ne '.meta' } | Remove-Item -Force

$result = @()
foreach ($p in $packages) {
    $id = $p.id; $ver = $p.version
    $file = Join-Path $work "$id.$ver.nupkg"
    Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/$id/$ver/$id.$ver.nupkg" -OutFile $file -UseBasicParsing
    $sha = [System.Security.Cryptography.SHA512]::Create()
    $stream = [System.IO.File]::OpenRead($file)
    try { $hash = [Convert]::ToBase64String($sha.ComputeHash($stream)) } finally { $stream.Dispose() }
    Write-Output "$id $ver sha512 = $hash"
    $key = "$id/$ver"
    if ($firstRun) { } elseif (-not $lock.ContainsKey($key)) { throw "no lock entry for $key" }
    elseif ($lock[$key] -ne $hash) { throw "SHA-512 mismatch for $key" }
    $result += [ordered]@{ id = $id; version = $ver; sha512 = $hash }

    $ex = Join-Path $work "$id.$ver"
    [System.IO.Compression.ZipFile]::ExtractToDirectory($file, $ex)
    $lib = Join-Path $ex 'lib\netstandard2.0'
    Copy-Item (Join-Path $lib '*.dll') $Dest -Force
    $xml = Join-Path $lib '*.xml'
    # licence files
    foreach ($lic in 'LICENSE', 'LICENSE.TXT', 'LICENSE.md', 'THIRD-PARTY-NOTICES.TXT', 'PACKAGE.md') {
        $src = Join-Path $ex $lic
        if (Test-Path $src) { Copy-Item $src (Join-Path $Dest "$id.$lic.txt") -Force }
    }
    $nuspec = Join-Path $ex "$id.nuspec"
    if (Test-Path $nuspec) { Copy-Item $nuspec (Join-Path $Dest "$id.nuspec.txt") -Force }
}

if ($firstRun) {
    [ordered]@{ source = 'https://api.nuget.org/v3-flatcontainer'; packages = $result } |
        ConvertTo-Json -Depth 4 | Set-Content $lockPath -Encoding UTF8
    Write-Output "created $lockPath"
} else {
    Write-Output 'all hashes match packages.lock.json'
}
Get-ChildItem $Dest -File | Select-Object Name, Length | Format-Table -AutoSize | Out-String | Write-Output
exit 0
