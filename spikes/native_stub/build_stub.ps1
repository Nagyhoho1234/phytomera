param([string[]]$Tags = @('A','B'))
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
$cmake = 'C:\Program Files\CMake\bin\cmake.exe'
$root = $PSScriptRoot
foreach ($t in $Tags) {
  $b = Join-Path $root "out\build_$t"
  & $cmake -S $root -B $b -G 'Visual Studio 18 2026' -A x64 "-DSTUB_TAG=$t"
  if ($LASTEXITCODE) { exit 1 }
  & $cmake --build $b --config Release
  if ($LASTEXITCODE) { exit 1 }
}
# default bin dir used by the spike: tag A
$bin = Join-Path $root 'out\bin\Release'
New-Item -ItemType Directory -Force $bin | Out-Null
Copy-Item (Join-Path $root 'out\bin_A\Release\cropsim_native.dll') $bin -Force
Get-ChildItem (Join-Path $root 'out\bin_A\Release\*.pdb') -ErrorAction SilentlyContinue | Copy-Item -Destination $bin -Force
Write-Host "stub built: $bin"
