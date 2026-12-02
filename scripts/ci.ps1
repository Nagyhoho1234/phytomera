param([switch]$Asan, [switch]$Tidy, [switch]$Perf)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'devshell.ps1')
Set-Location $script:CropsimRoot
$logDir = Join-Path $script:CropsimRoot 'out\logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$script:log = Join-Path $logDir ('ci_{0}.md' -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
"# CI run $(Get-Date -Format s)`n" | Set-Content $script:log
$ps = 'powershell'
$psArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File')
function Invoke-Stage([string]$name, [scriptblock]$body) {
  Write-Host "=== $name"
  $global:LASTEXITCODE = 0
  & $body
  $ok = ($LASTEXITCODE -eq 0)
  Add-Content $script:log ('- {0}: {1}' -f $name, $(if ($ok) { 'ok' } else { 'FAILED' }))
  if (-not $ok) { Write-Host "stage failed: $name"; exit 1 }
}
Invoke-Stage 'format check' {
  $files = @(Get-ChildItem core, capi, cli, tests\cpp, tests\capi -Recurse -Include *.cpp, *.hpp, *.h -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })
  if ($files.Count -gt 0) { & clang-format --dry-run -Werror @files }
}
Invoke-Stage 'build ci-msvc Release' { & $ps @psArgs (Join-Path $PSScriptRoot 'build.ps1') -Preset ci-msvc -Config Release }
Invoke-Stage 'test ci-msvc Release' { & $ps @psArgs (Join-Path $PSScriptRoot 'test.ps1') -Preset ci-msvc -Config Release }
Invoke-Stage 'build ci-clang Release' { & $ps @psArgs (Join-Path $PSScriptRoot 'build.ps1') -Preset ci-clang -Config Release }
Invoke-Stage 'test ci-clang Release' { & $ps @psArgs (Join-Path $PSScriptRoot 'test.ps1') -Preset ci-clang -Config Release }
if ($Asan) {
  Invoke-Stage 'build msvc-asan Debug' { & $ps @psArgs (Join-Path $PSScriptRoot 'build.ps1') -Preset msvc-asan -Config Debug }
  Invoke-Stage 'test msvc-asan Debug' { & $ps @psArgs (Join-Path $PSScriptRoot 'test.ps1') -Preset msvc-asan -Config Debug }
}
if ($Tidy) {
  Invoke-Stage 'clang-tidy' {
    $src = @(Get-ChildItem core\src, capi\src, cli\src -Recurse -Filter *.cpp | ForEach-Object { $_.FullName })
    & clang-tidy -p (Get-BuildDir 'ci-clang') @src
  }
}
if (Test-Path (Join-Path $script:CropsimRoot 'tools\py')) {
  Invoke-Stage 'python tests' { & $script:PythonExe -I -m pytest (Join-Path $script:CropsimRoot 'tools\py\tests') -q }
}
if (Test-Path (Join-Path $script:CropsimRoot 'tools\dotnet')) {
  Invoke-Stage 'dotnet tests' {
    foreach ($p in (Get-ChildItem tools\dotnet -Filter *.csproj -Recurse)) { & dotnet test $p.FullName; if ($LASTEXITCODE -ne 0) { break } }
  }
}
if (Test-Path (Join-Path $PSScriptRoot 'unity\unity_tests.ps1')) {
  Invoke-Stage 'unity editmode' { & $ps @psArgs (Join-Path $PSScriptRoot 'unity\unity_tests.ps1') -Platform EditMode }
}
Write-Host "CI ok, summary: $script:log"
exit 0
