[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$InstallDir,
  [Parameter(Mandatory)][string]$OutputDir
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'process_errors.ps1')

$repo = Split-Path -Parent $PSScriptRoot
$packageName = 'cropsim-w4-research'
$acceptedBinaries = [ordered]@{
  'cropsim.exe' = 'ceb605f70acedb3e2f9135f93af14fa4c1a3fa34e56f450bc52570a76e8bc1cc'
  'cropsim_native.dll' = 'e50a90a58e2f80f6dabd22d84514c81dffd106ac7025d1881b7d7001bdb66ae4'
}
$acceptedExamples = [ordered]@{
  'a2_008_internode_v1.json' = '7b55efffd426d4fa7da4f0d872dc349a9ab332d1ba9bc983ce867b56e6edffd7'
  'a2_008_leaf_source_v1.json' = '94932b1a7b063c8de638a0341ff2e93e4deca87b9bb73cc245f92038fd0c1b42'
  'w4_profile_v1.json' = 'b4e19f8dea1d4e3211a7f60a85f739a015a73f181d9373c99cc4f7c49c38434d'
  'w4_light_geometry_v1.json' = 'fd3ecc0d3ec86e189330813efdd805a4701581ce8bb6097e10ff984eae9a780f'
  'w4_plant_v1.json' = '4761581a568ede7cc996ca84770d386cea09e03e42abb0442d4dd84f45279083'
  'w4_reliability_v1.json' = 'b231d2afdd27663f25b7734531203e0251c3902ee1c07c761f52a600aebc69a2'
}
$acceptedData = 'e5f4fd299715991e54b4a798ec630c04b2727b850130f49a4249fbb61cdd4317'
$utf8 = [System.Text.UTF8Encoding]::new($false)

function Get-Sha256([string]$Path) {
  (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
}

function Assert-Sha256([string]$Path, [string]$Expected) {
  if (-not [IO.File]::Exists($Path)) { throw "Missing accepted file: $Path" }
  $actual = Get-Sha256 $Path
  if ($actual -cne $Expected) { throw "SHA-256 mismatch for '$Path' (expected $Expected, got $actual)" }
}

function Copy-PayloadFile([string]$Source, [string]$Destination) {
  [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Destination))
  [IO.File]::Copy($Source, $Destination)
}

function Get-RelativeFiles([string]$Root) {
  [string[]]$paths = @(Get-ChildItem -LiteralPath $Root -File -Force -Recurse | ForEach-Object {
    $_.FullName.Substring($Root.Length + 1).Replace('\', '/')
  })
  [Array]::Sort($paths, [StringComparer]::Ordinal)
  $paths
}

function Assert-UnaliasedDirectory([IO.DirectoryInfo]$Directory, [string]$Role) {
  for ($ancestor = $Directory; $null -ne $ancestor; $ancestor = $ancestor.Parent) {
    if ($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint) {
      throw "$Role traverses a reparse-point directory: $($ancestor.FullName)"
    }
  }
}

$install = Get-Item -LiteralPath $InstallDir
if ($install -isnot [IO.DirectoryInfo]) { throw "InstallDir must be a filesystem directory: $InstallDir" }
Assert-UnaliasedDirectory $install 'InstallDir'
$installBin = Join-Path $install.FullName 'bin'
$allowedBin = @($acceptedBinaries.Keys) + @('cropsim.pdb', 'cropsim_native.pdb')
foreach ($entry in Get-ChildItem -LiteralPath $installBin -Force) {
  if ($entry -isnot [IO.FileInfo] -or $entry.Name -cnotin $allowedBin) {
    throw "Unexpected entry in accepted install bin: $($entry.FullName)"
  }
}
foreach ($name in $acceptedBinaries.Keys) {
  Assert-Sha256 (Join-Path $installBin $name) $acceptedBinaries[$name]
}

$resolvedOutput = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDir)
$output = [IO.Path]::GetFullPath($resolvedOutput).TrimEnd('\', '/')
$parentPath = [IO.Path]::GetDirectoryName($output)
if (-not $parentPath -or -not [IO.Directory]::Exists($parentPath)) {
  throw "OutputDir requires an existing filesystem parent: $OutputDir"
}
# An alias can send a lexically separate destination into the input install.
Assert-UnaliasedDirectory (Get-Item -LiteralPath $parentPath) 'OutputDir parent'
if (Test-Path -LiteralPath $output) { throw "OutputDir already exists: $output" }
if ($output.StartsWith(($install.FullName.TrimEnd('\') + '\'), [StringComparison]::OrdinalIgnoreCase)) {
  throw "OutputDir must be outside InstallDir: $output"
}

$stage = Join-Path $parentPath ('.w4-research-stage-' + [guid]::NewGuid().ToString('N'))
$payload = Join-Path $stage $packageName
[void][IO.Directory]::CreateDirectory($payload)

try {
  foreach ($name in $acceptedBinaries.Keys) {
    $target = Join-Path $payload "bin/$name"
    Copy-PayloadFile (Join-Path $installBin $name) $target
    Assert-Sha256 $target $acceptedBinaries[$name]
  }

  $installData = Join-Path $install.FullName 'share/cropsim/data'
  $payloadData = Join-Path $payload 'share/cropsim/data'
  $dataEntries = foreach ($path in Get-RelativeFiles $installData) {
    $target = Join-Path $payloadData $path
    Copy-PayloadFile (Join-Path $installData $path) $target
    "$path $(Get-Sha256 $target)`n"
  }
  # Fingerprint the installed data files by ordinal relative path, a space, lowercase SHA-256 and LF.
  $dataIndex = Join-Path $stage 'data-index.txt'
  [IO.File]::WriteAllText($dataIndex, ($dataEntries -join ''), $utf8)
  Assert-Sha256 $dataIndex $acceptedData
  [IO.File]::Delete($dataIndex)

  foreach ($name in $acceptedExamples.Keys) {
    $path = "examples/research/$name"
    $target = Join-Path $payload $path
    Copy-PayloadFile (Join-Path $repo $path) $target
    Assert-Sha256 $target $acceptedExamples[$name]
  }

  # Preserve the legacy example's relative ../../data reference beside the installed data.
  $legacyTarget = Join-Path $payload 'share/cropsim/examples/single-plant/baseline.json'
  Copy-PayloadFile (Join-Path $repo 'examples/single-plant/baseline.json') $legacyTarget
  Assert-Sha256 $legacyTarget 'f69c9dbf12072bccc06c783ff810dc35636413f19a2519b646adec106f1aefc1'
  Copy-PayloadFile (Join-Path $repo 'examples/research/package/README.md') (Join-Path $payload 'README.md')
  Copy-PayloadFile (Join-Path $PSScriptRoot 'process_errors.ps1') (Join-Path $payload 'scripts/process_errors.ps1')
  $notices = Join-Path $repo 'LICENSES'
  foreach ($notice in Get-ChildItem -LiteralPath $notices -File) {
    Copy-PayloadFile $notice.FullName (Join-Path $payload "LICENSES/$($notice.Name)")
  }

  $paths = @(Get-RelativeFiles $payload)
  $manifest = [ordered]@{
    format = 'cropsim-w4-research-package-1'
    producer = [ordered]@{
      path = 'scripts/package_w4_research.ps1'
      sha256 = Get-Sha256 $PSCommandPath
    }
    platform = 'Windows x64'
    configuration = 'MSVC Release'
    native = [ordered]@{
      accepted_source_commit = 'eacdaa2788df10fcd69fe3d8251fa84eaa64422b'
      tested_build_commit = '503500591124280a19e5a4fe34ea9bf4d273f5d0'
      tested_build_dirty = $false
      acceptance_integration_commit = '819999c8962cb6469f49abc65545c1bfcb90f2eb'
      verification_handoff_commit = '870d535e5e81f638e84727e1353941f2d3485c39'
      direct_imports = [ordered]@{
        'bin/cropsim.exe' = @('SHELL32.dll', 'KERNEL32.dll')
        'bin/cropsim_native.dll' = @('KERNEL32.dll')
      }
    }
    reference = [ordered]@{
      scenario = 'examples/research/w4_plant_v1.json'
      subdivision_depth = 1
      checkpoint_day = 25
      final_day = 80
      whole_and_resumed_sha256 = '52a5535b105547b87d6420fd4985820874b5b521563c3383ce2d10ba034c6857'
      refined_control = [ordered]@{
        scenario = 'examples/research/w4_reliability_v1.json'
        acceptance_integration_commit = '9244893201c5c4f969f58bce04be20047f24c177'
        subdivision_depth = 4
        final_day = 80
        whole_sha256 = 'f30aa704374541d7e58a6f69e1e09e3746fca94f4e0988f8d40acea7cb2d5f35'
        comparison_depth = 5
        standing_structural_mass_difference_pct = 0.359
        fruit_structural_mass_difference_pct = 0.416
        scope = 'Comparison uses depth five as the denominator for this scenario. Check refinement separately for each treatment and contrast.'
      }
    }
    scope = [ordered]@{
      accepted = 'Controlled native structural dry matter under declared inputs and simplified leaf-only direct-light optics.'
      method_controls = 'Twelve CTL cells accepted as software controls.'
      open = @('Published-scene reproduction', 'Empirical calibration and twelve BIO cases', 'Fresh yield and fruit sugar physiology', 'W4-35 Unity promotion and release gate')
    }
    files = @($paths | ForEach-Object {
      $file = Get-Item -LiteralPath (Join-Path $payload $_)
      [ordered]@{ path = $_; bytes = $file.Length; sha256 = Get-Sha256 $file.FullName }
    })
  }
  $manifestPath = Join-Path $payload 'manifest.json'
  [IO.File]::WriteAllText($manifestPath, (($manifest | ConvertTo-Json -Depth 8) + "`n"), $utf8)

  Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
  $archiveName = "$packageName.zip"
  $archivePath = Join-Path $stage $archiveName
  $archive = [IO.Compression.ZipFile]::Open($archivePath, [IO.Compression.ZipArchiveMode]::Create)
  try {
    foreach ($path in ($paths + @('manifest.json'))) {
      $entry = $archive.CreateEntry("$packageName/$path", [IO.Compression.CompressionLevel]::Optimal)
      $entry.LastWriteTime = [DateTimeOffset]::new(1980, 1, 1, 0, 0, 0, [TimeSpan]::Zero)
      $source = [IO.File]::OpenRead((Join-Path $payload $path))
      try {
        $target = $entry.Open()
        try { $source.CopyTo($target) } finally { $target.Dispose() }
      } finally {
        $source.Dispose()
      }
    }
  } finally {
    $archive.Dispose()
  }

  $sums = "$(Get-Sha256 $archivePath)  $archiveName`n$(Get-Sha256 $manifestPath)  $packageName/manifest.json`n"
  [IO.File]::WriteAllText((Join-Path $stage 'SHA256SUMS.txt'), $sums, $utf8)
  [IO.Directory]::Move($stage, $output)
} finally {
  if ([IO.Directory]::Exists($stage)) {
    $ownedStage = Get-Item -LiteralPath $stage -Force
    if ($ownedStage.FullName -eq $stage -and $ownedStage.Parent.FullName -eq $parentPath -and
        -not ($ownedStage.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
      [IO.Directory]::Delete($stage, $true)
    }
  }
}

Write-Output "Package: $(Join-Path $output $packageName)"
Write-Output "Archive: $(Join-Path $output $archiveName)"
Write-Output "Checksums: $(Join-Path $output 'SHA256SUMS.txt')"
