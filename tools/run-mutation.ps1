<#
.SYNOPSIS
Runs fermut mutation testing on a clone of the committed code.

.DESCRIPTION
fermut copies the project it tests. Run in the repository, it could copy
untracked files such as api_key.txt. This script runs it in a clone of the
committed code instead, which never holds untracked files. Commit a change
before testing it: uncommitted changes are not in the clone.

The repository root is a ComfyUI package whose __init__.py imports ComfyUI
modules. In fermut's copy, pytest imports that package before any conftest.py
runs, so the script puts empty stand-ins for those modules on PYTHONPATH.

See docs/mutation-testing.md for when to run which mode and how to sort the
survivors.

.PARAMETER Mode
Diff: the lines changed since -Base, in __init__.py and jev_backend.py.
Full: every line of __init__.py.

.PARAMETER Base
The commit that Diff mode compares with. Defaults to the upstream branch, so
it tests the commits not pushed yet.

.EXAMPLE
pwsh tools/run-mutation.ps1 -Python C:\venv\Scripts\python.exe -Fermut C:\venv\Scripts\fermut.exe
#>
[CmdletBinding()]
param(
    [ValidateSet('Diff', 'Full')]
    [string]$Mode = 'Diff',
    [string]$Base = '@{upstream}',
    [string]$Python = 'python',
    [string]$Fermut = 'fermut',
    [string]$WorkRoot = (Join-Path ([IO.Path]::GetTempPath()) 'scriptflow-mutation')
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path $PSScriptRoot -Parent

function Invoke-Git {
    & git @args
    if ($LASTEXITCODE -ne 0) { throw "git $($args -join ' ') failed" }
}

if (Invoke-Git -C $repo status --porcelain --untracked-files=no) {
    Write-Warning 'Uncommitted changes are not tested. Commit them first.'
}
$head = Invoke-Git -C $repo rev-parse HEAD
$baseCommit = if ($Mode -eq 'Diff') { Invoke-Git -C $repo rev-parse "$Base^{commit}" } else { $null }

# The clone is reused between runs so that fermut can reuse its result cache.
$clone = Join-Path $WorkRoot 'clone'
if (-not (Test-Path (Join-Path $clone '.git'))) {
    New-Item -ItemType Directory -Force $clone | Out-Null
    Invoke-Git -C $clone init --quiet
}
Invoke-Git -C $clone fetch --quiet --no-tags $repo `
    '+refs/heads/*:refs/remotes/source/*' '+refs/remotes/*:refs/remotes/source-remotes/*'
Invoke-Git -C $clone checkout --quiet --force --detach $head

if (Test-Path (Join-Path $clone 'api_key.txt')) {
    throw "api_key.txt is in $clone. It must never be committed; remove it from the commit first."
}

$stubs = Join-Path $WorkRoot 'stubs'
$stubFiles = @{
    'comfy/__init__.py'            = ''
    'comfy/model_management.py'    = ''
    'folder_paths.py'              = "models_dir = `"`"`n`n`ndef get_folder_paths(_key):`n    return []`n"
    'llama_cpp/__init__.py'        = ''
}
foreach ($entry in $stubFiles.GetEnumerator()) {
    $path = Join-Path $stubs $entry.Key
    New-Item -ItemType Directory -Force (Split-Path $path -Parent) | Out-Null
    [IO.File]::WriteAllText($path, $entry.Value)
}

$report = Join-Path $WorkRoot "report-$($Mode.ToLower()).json"
$fermutArgs = if ($Mode -eq 'Diff') {
    @('run', '.', '--diff-only', $baseCommit)
} else {
    @('run', '__init__.py')
}
$fermutArgs += @('--tests', 'tests', '--python', $Python, '--json', $report)

$savedPythonPath = $env:PYTHONPATH
$env:PYTHONPATH = $stubs
Push-Location $clone
try {
    Write-Host "Testing $head in $clone ($Mode$(if ($baseCommit) { " since $baseCommit" }))"
    & $Fermut @fermutArgs
    $fermutExit = $LASTEXITCODE
} finally {
    Pop-Location
    $env:PYTHONPATH = $savedPythonPath
}
Write-Host "Report: $report"

# fermut has no option to leave a file out, so Diff mode also mutates the root
# conftest.py when it changed. Its survivors are not node code; leave them out.
if (Test-Path $report) {
    $outcomes = (Get-Content $report -Raw | ConvertFrom-Json).outcomes
    $outcomes |
        Where-Object { $_.status -in 'killed', 'survived' } |
        Group-Object { Split-Path $_.mutant.file -Leaf } |
        Where-Object Name -ne 'conftest.py' |
        ForEach-Object {
            $survived = @($_.Group | Where-Object status -eq 'survived').Count
            Write-Host ("{0}: {1} survived, {2} killed" -f $_.Name, $survived, ($_.Count - $survived))
        }
}
exit $fermutExit
