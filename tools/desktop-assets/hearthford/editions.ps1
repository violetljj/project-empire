#requires -Version 7.4
# Plan is read-only. Archive verifies and keeps every original. Retire needs
# -Apply and removes only old copies with a matching verified receipt.
# Play uses one private temporary view. Explicit Restore is for writable bakes.
[CmdletBinding()]
param(
    [ValidateSet('Plan','Archive','Verify','Probe','Retire','Play','Restore')]
    [string]$Action = 'Plan',
    [ValidateSet('game','casting','harbour')]
    [string]$Edition = 'game',
    [switch]$Apply
)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/edition-store.ps1"

function Invoke-HearthfordClient([string]$Workspace,[string]$ViewRoot) {
    $client = Join-Path $Workspace 'target/debug/empire-client.exe'
    foreach ($file in @($client,$env:EMPIRE_MATCH_CONFIG,$env:EMPIRE_CONTENT_REGISTRY,"$ViewRoot/assets/manifest.json")) {
        if (!$file -or ![IO.File]::Exists($file)) { throw "Missing demo prerequisite: $file" }
    }
    if ($Edition -eq 'harbour') {
        $scene = [IO.Path]::GetFileName($env:EMPIRE_MATCH_CONFIG)
        $needed = if ($scene -like 'ward-*') { 'patina/assets/models/cross-2.glb' }
                  elseif ($scene -eq 'oaths.json') {
                      if ($env:EMPIRE_FORD_MARKET) { 'patina/town.json' } else { 'ford/town.json' }
                  }
        if ($needed -and ![IO.File]::Exists("$ViewRoot/assets/$needed")) { throw "Missing override: $needed" }
    }
    $info = [Diagnostics.ProcessStartInfo]::new($client)
    $info.UseShellExecute = $false
    $info.WorkingDirectory = $Workspace
    $info.Environment['BEVY_ASSET_ROOT'] = $ViewRoot
    $game = [Diagnostics.Process]::Start($info)
    try {
        $game.WaitForExit()
        if ($game.ExitCode) { throw "Client exit code: $($game.ExitCode)" }
    } finally { $game.Dispose() }
}

function Invoke-ResidentRetirement([string]$Folder,$Index,[switch]$Apply) {
    $resident = @{}
    $reader = New-EditionReader
    $processes = @(Get-RunningProcesses)
    # BEVY_ASSET_ROOT is inherited, so it may not appear on the command line.
    $binary = Join-Path (Get-AbsolutePath (Join-Path $Folder '../..')) 'target/debug/empire-client.exe'
    if ($Apply -and $processes.ExecutablePath -contains $binary) { throw 'Wait for the desktop client to close.' }
    foreach ($name in $Editions) {
        $base = Join-Path $Folder $name
        if (!(Get-PlainItem $Folder $base)) { continue }
        if (Test-ProcessReferences $processes $base) { throw "Busy edition: $name" }
        $tree = Get-EditionTree $base -ForRemoval
        $view = $Index.views[$name]
        # Allow a retry after interruption, but no file outside the sealed set.
        foreach ($entry in $tree.files.GetEnumerator()) {
            $key = $entry.Key
            if (!$key.StartsWith('assets/') -or !$view[$key.Substring(7)] -or
                $reader.Read($entry.Value.FullName) -cne $view[$key.Substring(7)]) {
                throw "Different or unarchived file; retained $name/$key"
            }
        }
        Write-Host "Verified resident $name : $($tree.files.Count) files"
        $resident[$base] = $tree
    }
    if ($Apply) {
        foreach ($entry in $resident.GetEnumerator()) {
            $view = $Index.views[[IO.Path]::GetFileName($entry.Key)]
            Remove-EditionTree $entry.Key $entry.Value $view $reader
            Write-Host "Retired $($entry.Key)"
        }
    } else { Write-Host 'Preview only; no originals removed.' }
}

$workspace = Get-AbsolutePath (Join-Path $PSScriptRoot '../../..')
$folder = Join-Path $workspace 'dist/hearthford'
$live = Join-Path $workspace 'crates/empire-client/assets'
$pack = Join-Path $folder '.editions'
$resident = Join-Path $folder $Edition
if (!(Get-PlainItem $workspace $folder).PSIsContainer) { throw "No Hearthford installation: $folder" }
if ($Apply -and $Action -ne 'Retire') { throw 'Only Retire accepts -Apply.' }
$gate = [Threading.Mutex]::new($false,'Local\Hearthford-' + (Get-Digest $folder.ToUpperInvariant()))
try {
    try { $held = $gate.WaitOne(0) } catch [Threading.AbandonedMutexException] { $held = $true }
    if (!$held) { throw 'Another Hearthford session is active.' }
    if ($Action -in 'Plan','Archive') {
        Save-EditionStore $folder $live -Apply:($Action -eq 'Archive')
        return
    }
    if (!(Get-PlainItem $folder $pack)) {
        if ($Action -ne 'Play') { throw 'Run -Action Archive first.' }
        Invoke-HearthfordClient $workspace $resident
        return
    }
    $index = Read-EditionIndex $pack
    if ($Action -in 'Verify','Retire') {
        Test-EditionPayload $pack $index
        Write-Host 'All archived recipes verified.'
        if ($Action -eq 'Retire') {
            $visible = @(git -C $workspace ls-files --cached --others --exclude-standard -- dist/hearthford/game dist/hearthford/casting dist/hearthford/harbour)
            if ($LASTEXITCODE -or $visible.Count) { throw 'Unignored editions cannot be retired.' }
            Invoke-ResidentRetirement $folder $index -Apply:$Apply
        }
        return
    }
    if ($Action -eq 'Restore' -and (Test-Path -LiteralPath $resident)) { throw "No overwrite: $resident" }
    $stage = New-EditionStage $folder
    try {
        $assets = [IO.Directory]::CreateDirectory("$stage/assets").FullName
        Test-EditionPayload $pack $index @($Edition) $assets -Writable:($Action -eq 'Restore')
        Write-Host "Prepared $Edition : $($index.views[$Edition].Count) files"
        switch ($Action) {
            'Play' { Invoke-HearthfordClient $workspace $stage }
            'Restore' { [IO.Directory]::Move($stage,$resident) }
            'Probe' { Write-Host "$Edition staged and verified; discarding temporary view." }
        }
    } finally { Clear-EditionStage $folder $stage }
} finally {
    if ($held) { $gate.ReleaseMutex() }
    $gate.Dispose()
}
