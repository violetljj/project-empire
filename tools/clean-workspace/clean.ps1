param(
    [Parameter(Mandatory)][ValidateSet('target', 'stale', 'stamp')][string]$Mode,
    [string]$Evidence,
    [string]$PlanPath,
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
if (-not $IsWindows) { throw 'Cleanup requires the Windows file-lock provider' }
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'target.ps1')
. (Join-Path $PSScriptRoot 'stale.ps1')

function Make-Plan([string]$Workspace, [string]$Kind, [string]$EvidenceFile, [object[]]$Processes, [switch]$ProfilesLocked) {
    $state = if ($Kind -eq 'target') {
        Get-TargetGroups $Workspace $EvidenceFile $Processes -ProfilesLocked:$ProfilesLocked
    } else { Get-StaleGroups $Workspace $Processes }
    return [ordered]@{ version = 1; mode = $Kind; workspace = $Workspace; proof = $state.proof; busy = $state.busy; groups = $state.groups }
}

function Write-NewPlan([string]$Path, [string]$Json) {
    $here = [IO.Path]::GetDirectoryName($Path)
    if (-not (Get-PlainItem $here $here).PSIsContainer) { throw "Plan directory does not exist: $here" }
    $stream = [IO.File]::Open($Path, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try {
        $bytes = [Text.Encoding]::UTF8.GetBytes($Json + "`n")
        $stream.Write($bytes, 0, $bytes.Length)
    }
    finally { $stream.Dispose() }
}

function Show-Plan($Plan, [string]$Action) {
    $files = @($Plan.groups | ForEach-Object items | Where-Object { -not $_.directory })
    $size = [long](($files | Measure-Object -Property bytes -Sum).Sum)
    if ($Plan.busy) { Write-Host 'An active compiler or target consumer is using the shared cache.' }
    Write-Host ("{0}: {1} paths in {2} candidate groups, {3:N0} logical bytes" -f $Action, $files.Count, $Plan.groups.Count, $size)
    foreach ($group in $Plan.groups) { Write-Host ("  {0} | {1}" -f $group.items[0].path, $group.reason) }
}

$workspace = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
if (-not (Get-PlainItem $workspace $workspace).PSIsContainer) { throw "Unknown workspace: $workspace" }
if ($Mode -eq 'stamp') { Get-CompactJson (Get-WorktreeStamps $workspace); exit 0 }
$target = Join-Path $workspace 'target'
if ($Mode -eq 'target') {
    $size = Measure-Target $workspace
    Write-Host ("target: {0:N2} GB logical file size across {1:N0} files, {2:N0} reparse or unreadable entries skipped" -f ($size.bytes / 1e9), $size.files, $size.skipped)
    if ($size.bytes -gt 35000000000L) { Write-Warning 'Shared target exceeds the 35 GB threshold' }
    if (-not $Evidence) { Write-Host 'Cargo variants are retained until complete reference evidence is provided.' }
}

if (-not $Apply) {
    $preview = Make-Plan $workspace $Mode $Evidence (Get-RunningProcesses)
    Show-Plan $preview 'Preview'
    if ($PlanPath) {
        Write-NewPlan $PlanPath (Get-CompactJson $preview)
        Write-Host "Saved preview to $PlanPath"
    }
    exit 0
}

if (-not $PlanPath) {
    throw 'Applying requires an explicit preview plan under the exclusive job-lock wrapper.'
}
& node (Join-Path $PSScriptRoot 'verify-lease.mjs')
if ($LASTEXITCODE -ne 0) { throw 'Applying requires the exclusive job-lock wrapper.' }
$approvedFile = Get-PlainItem ([IO.Path]::GetDirectoryName($PlanPath)) $PlanPath
if (-not $approvedFile -or $approvedFile.PSIsContainer) { throw "Could not read preview: $PlanPath" }
$approved = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($PlanPath))
$processes = @(Get-RunningProcesses)
$profileLocks = [Collections.Generic.List[IO.FileStream]]::new()
try {
    if ($Mode -eq 'target') {
        if (Test-TargetBusy $processes $target) { throw 'An active compiler or workspace process may still be using target.' }
        foreach ($profile in (Get-TargetProfiles $target)) {
            foreach ($lock in (Get-ProfileLockPaths $target $profile)) { $profileLocks.Add((Open-ArtifactLock $target $lock)) }
        }
    }
    $current = Make-Plan $workspace $Mode $Evidence (Get-RunningProcesses) -ProfilesLocked:($Mode -eq 'target')
    if ((Get-CompactJson $approved) -cne (Get-CompactJson $current)) { throw 'Candidates or their evidence changed. Generate a new preview.' }
    $scope = if ($Mode -eq 'target') { $target } else { $workspace }
    foreach ($group in $current.groups) {
        $sessionLock = if ($group.lock) { Open-ArtifactLock $scope $group.lock } else { $null }
        try {
            $actual = @(Read-TreeSnapshot $scope $group.items[0].path)
            if ((Get-CompactJson $actual) -cne (Get-CompactJson $group.items)) { throw 'Paths changed during apply.' }
            Remove-ApprovedSnapshot $scope $actual
        } finally { if ($sessionLock) { $sessionLock.Dispose() } }
    }
    Show-Plan $current 'Removed'
} finally { foreach ($lock in $profileLocks) { $lock.Dispose() } }
