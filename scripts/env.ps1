# Constants only. Dot-sourced by the other scripts. ASCII only (Windows PowerShell 5.1 reads BOM-less files as ANSI).
Set-StrictMode -Version Latest
. (Join-Path $PSScriptRoot 'process_errors.ps1')
$script:CropsimRoot = 'E:\cropsim'
$script:ProjectRoot = 'E:\Paradicsom_fejl' + [char]0x0151 + 'd' + [char]0x00E9 + 's'
$script:RealRoot    = Join-Path $script:ProjectRoot 'software'
$script:VcpkgRoot   = 'E:\tools\vcpkg'
$script:VsRoot      = 'C:\Program Files\Microsoft Visual Studio\18\Community'
$script:LlvmBin     = 'C:\Program Files\LLVM\bin'
$script:CMakeBin    = 'C:\Program Files\CMake\bin'
$script:UnityExe    = 'C:\Program Files\Unity\Hub\Editor\6000.3.28f1\Editor\Unity.exe'
$script:PythonExe   = Join-Path $script:ProjectRoot '.venv\Scripts\python.exe'
$script:OutputRoot  = if ($env:CROPSIM_OUTPUT_ROOT) { $env:CROPSIM_OUTPUT_ROOT } else { Join-Path $script:ProjectRoot 'outputs' }
$script:Suffix      = if ($env:CROPSIM_BUILD_SUFFIX) { $env:CROPSIM_BUILD_SUFFIX } else { '' }
$script:Triplet     = 'x64-windows-static'
function Get-PresetDirName([string]$Preset) { return "$Preset$script:Suffix" }
function Get-BuildDir([string]$Preset) { return Join-Path $script:CropsimRoot ('out\build\' + (Get-PresetDirName $Preset)) }
function Get-InstallDir([string]$Preset, [string]$Config) { return Join-Path $script:CropsimRoot ('out\install\' + (Get-PresetDirName $Preset) + '\' + $Config) }
