# Dot-source: . E:\cropsim\scripts\devshell.ps1   (idempotent)
. (Join-Path $PSScriptRoot 'env.ps1')
if (-not $env:CROPSIM_DEVSHELL) {
  $dll = Join-Path $script:VsRoot 'Common7\Tools\Microsoft.VisualStudio.DevShell.dll'
  if (-not (Test-Path $dll)) { throw "DevShell module not found: $dll" }
  Import-Module $dll
  Enter-VsDevShell -VsInstallPath $script:VsRoot -SkipAutomaticLocation -DevCmdArguments '-arch=x64 -host_arch=x64' | Out-Null
  $env:Path = "$script:LlvmBin;$script:CMakeBin;$env:Path"
  $env:VCPKG_ROOT = $script:VcpkgRoot
  $env:VCPKG_DISABLE_METRICS = '1'
  $env:CROPSIM_ROOT = $script:CropsimRoot
  $env:CROPSIM_PYTHON = $script:PythonExe
  $env:CROPSIM_DEVSHELL = '1'
}
