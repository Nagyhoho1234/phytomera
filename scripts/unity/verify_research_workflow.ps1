param(
    [Parameter(Mandatory)] [ValidateSet('EditMode', 'Visual', 'Build')] [string] $Mode,
    [Parameter(Mandatory)] [string] $Output,
    [Parameter(Mandatory)] [string] $Revision,
    [Parameter(Mandatory)] [string] $BaselineDirectory,
    [Parameter(Mandatory)] [string] $ResearchDirectory,
    [Parameter(Mandatory)] [string] $ViewerInputs,
    [string] $ExecutionFixtures,
    [string] $WorkflowFixtures,
    [ValidateRange(1, 7200)] [int] $TimeoutSeconds = 1800,
    [string] $Unity = 'C:/Program Files/Unity/Hub/Editor/6000.3.28f1/Editor/Unity.exe'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
. "$root/scripts/process_errors.ps1"
$actualRevision = git -C $root rev-parse HEAD
if ($LASTEXITCODE -ne 0 -or $actualRevision -cne $Revision) {
    throw "Expected exact source $Revision, found $actualRevision."
}
$changes = @(git -C $root status --porcelain --untracked-files=normal)
if ($LASTEXITCODE -ne 0 -or $changes.Count -gt 0) {
    throw "Expected a clean checkout before $Mode. $($changes -join ' ')"
}
$env:CROPSIM_NATIVE_DIR = (Resolve-Path -LiteralPath $BaselineDirectory).Path
$env:CROPSIM_RESEARCH_NATIVE_DIR = (Resolve-Path -LiteralPath $ResearchDirectory).Path
$inputs = Get-Content -Raw -LiteralPath $ViewerInputs | ConvertFrom-Json
$env:CROPSIM_W4_CONTROLLED_FIXTURE = $inputs.'lod-full'.path
$env:CROPSIM_W4_PLANT_FIXTURE = $inputs.'plant-prefix'.path
$output = [IO.Path]::GetFullPath($Output)
if (Test-Path -LiteralPath $output) { throw "Evidence directory already exists. $output" }

$arguments = @('-batchmode', '-projectPath', "$root/unity/CropSim", '-logFile', "$output/editor.log")
switch ($Mode) {
    'EditMode' {
        $arguments += @('-runTests', '-testPlatform', 'EditMode', '-testResults', "$output/results.xml")
    }
    'Visual' {
        $arguments += @('-executeMethod', 'CropSim.Editor.ResearchVisualAcceptance.Run',
            '-output', "$output/runtime", '-visualOutput', "$output/frames", '-visualRemoval', $inputs.'lod-full'.path,
            '-visualExecutionFixtures', (Resolve-Path -LiteralPath $ExecutionFixtures).Path,
            '-researchWorkflowFixtures', (Resolve-Path -LiteralPath $WorkflowFixtures).Path)
    }
    'Build' {
        $arguments += @('-quit', '-executeMethod', 'CropSim.Editor.BuildScript.BuildWindowsPlayer',
            '-backend', 'IL2CPP', '-out', "$output/CropSim-Research")
    }
}
[void][IO.Directory]::CreateDirectory($output)
$record = [ordered]@{
    unity = $Unity
    unity_version = (Get-Item -LiteralPath $Unity).VersionInfo.ProductVersion
    revision = $actualRevision
    clean_before_launch = $true
    timeout_seconds = $TimeoutSeconds
    baseline_native = $env:CROPSIM_NATIVE_DIR
    research_native = $env:CROPSIM_RESEARCH_NATIVE_DIR
    arguments = $arguments
}
ConvertTo-Json -InputObject $record | Set-Content -LiteralPath "$output/editor-command.json"
$quoted = $arguments | ForEach-Object { '"' + $_ + '"' }
$process = Start-Process -FilePath $Unity -ArgumentList $quoted -WindowStyle Hidden -PassThru
if ($process.WaitForExit($TimeoutSeconds * 1000)) {
    $code = $process.ExitCode
} else {
    $process.Kill()
    $process.WaitForExit()
    $code = 124
    Write-Error -ErrorAction Continue "Unity $Mode exceeded $TimeoutSeconds seconds. See $output/editor.log."
}
$code | Set-Content -LiteralPath "$output/editor.exit"
@(git -C $root status --porcelain --untracked-files=normal) | Set-Content -LiteralPath "$output/editor-source-changes.txt"
exit $code
