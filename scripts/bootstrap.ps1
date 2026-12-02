Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'env.ps1')
$script:fail = 0
function Test-Item([string]$what, [bool]$ok, [string]$info) {
  if ($ok) { Write-Host ('[ok]   {0,-10} {1}' -f $what, $info) }
  else { Write-Host ('[FAIL] {0,-10} {1}' -f $what, $info); $script:fail = 1 }
}
Test-Item 'junction' (Test-Path (Join-Path $script:CropsimRoot 'CMakeLists.txt')) $script:CropsimRoot
$vcpkg = Join-Path $script:VcpkgRoot 'vcpkg.exe'
if (Test-Path $vcpkg) { Test-Item 'vcpkg' $true ((& $vcpkg version | Select-Object -First 1)) } else { Test-Item 'vcpkg' $false "missing $vcpkg" }
try { . (Join-Path $PSScriptRoot 'devshell.ps1') } catch { Test-Item 'devshell' $false $_.Exception.Message }
$cl = Get-Command cl.exe -ErrorAction SilentlyContinue
if ($cl) {
  $o = (& cmd /c 'cl.exe 2>&1' | Select-Object -First 1)
  Test-Item 'cl' $true (($o -replace '\s+', ' ') + '  [' + $env:VCToolsVersion + ']')
} else { Test-Item 'cl' $false 'cl.exe not found' }
$cc = Get-Command clang-cl.exe -ErrorAction SilentlyContinue
if ($cc) { Test-Item 'clang' $true ((& clang-cl.exe --version | Select-Object -First 1)) } else { Test-Item 'clang' $false 'clang-cl not found' }
$cm = Get-Command cmake.exe -ErrorAction SilentlyContinue
if ($cm) { Test-Item 'cmake' $true ((& cmake.exe --version | Select-Object -First 1)) } else { Test-Item 'cmake' $false 'cmake not found' }
$nj = Get-Command ninja.exe -ErrorAction SilentlyContinue
if ($nj) { Test-Item 'ninja' $true ('{0} ({1})' -f (& ninja.exe --version), $nj.Source) } else { Test-Item 'ninja' $false 'ninja not found' }
$gt = Get-Command git.exe -ErrorAction SilentlyContinue
if ($gt) { Test-Item 'git' $true ((& git.exe --version)) } else { Test-Item 'git' $false 'git not found' }
Test-Item 'python' (Test-Path $script:PythonExe) $script:PythonExe
exit $script:fail
