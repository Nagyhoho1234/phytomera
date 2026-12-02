param(
  [Parameter(Mandatory)][string]$Id,
  [Parameter(Mandatory)][string]$Slug
)
Set-StrictMode -Version Latest; $ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'env.ps1')
$dir = "E:\cropsim_wt\wp$Id"
$branch = "wp/$Id-$Slug"
if (Test-Path $dir) { Write-Host "$dir already exists"; exit 1 }
New-Item -ItemType Directory -Force 'E:\cropsim_wt' | Out-Null
& git -C $script:CropsimRoot worktree add -b $branch $dir main
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "worktree $dir on branch $branch"
exit 0
