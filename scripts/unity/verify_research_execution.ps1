param(
    [Parameter(Mandatory)] [ValidateSet('EditMode', 'Visual', 'Build')] [string] $Mode,
    [Parameter(Mandatory)] [string] $Output,
    [Parameter(Mandatory)] [string] $BaselineDirectory,
    [Parameter(Mandatory)] [string] $ResearchDirectory,
    [Parameter(Mandatory)] [string] $ViewerInputs,
    [string] $ExecutionFixtures,
    [string] $Unity = 'C:/Program Files/Unity/Hub/Editor/6000.3.28f1/Editor/Unity.exe'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../..").Path
. "$root/scripts/process_errors.ps1"
$output = [IO.Path]::GetFullPath($Output)
New-Item -ItemType Directory -Path $output | Out-Null
$env:CROPSIM_NATIVE_DIR = (Resolve-Path $BaselineDirectory).Path
$env:CROPSIM_RESEARCH_NATIVE_DIR = (Resolve-Path $ResearchDirectory).Path
$inputs = Get-Content -Raw -LiteralPath $ViewerInputs | ConvertFrom-Json
$env:CROPSIM_W4_CONTROLLED_FIXTURE = $inputs.'lod-full'.path
$env:CROPSIM_W4_PLANT_FIXTURE = $inputs.'plant-prefix'.path
$arguments = @('-batchmode', '-projectPath', "$root/unity/CropSim", '-logFile', "$output/editor.log")
switch ($Mode) {
    'EditMode' {
        $arguments += @('-runTests', '-testPlatform', 'EditMode', '-testResults', "$output/results.xml")
    }
    'Visual' {
        $arguments += @('-executeMethod', 'CropSim.Editor.ResearchVisualAcceptance.Run',
            '-output', "$output/runtime", '-visualOutput', "$output/frames", '-visualRemoval', $inputs.'lod-full'.path,
            '-visualExecutionFixtures', (Resolve-Path $ExecutionFixtures).Path)
    }
    'Build' {
        $arguments += @('-quit', '-executeMethod', 'CropSim.Editor.BuildScript.BuildWindowsPlayer',
            '-backend', 'IL2CPP', '-out', "$output/CropSim-Research")
    }
}
$record = [ordered]@{
    unity = $Unity
    revision = (git -C $root rev-parse HEAD)
    baseline_native = $env:CROPSIM_NATIVE_DIR
    research_native = $env:CROPSIM_RESEARCH_NATIVE_DIR
    arguments = $arguments
}
ConvertTo-Json -InputObject $record | Set-Content -LiteralPath "$output/editor-command.json"
$quoted = $arguments | ForEach-Object { '"' + $_ + '"' }
$process = Start-Process -FilePath $Unity -ArgumentList $quoted -WindowStyle Hidden -Wait -PassThru
$process.ExitCode | Set-Content -LiteralPath "$output/editor.exit"
exit $process.ExitCode
