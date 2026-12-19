param(
    [Parameter(Mandatory)][ValidateSet('cache', 'tmp')][string]$Mode,
    [switch]$Preview,
    [switch]$AfterBuild,
    [string]$BuildTrace
)
$ErrorActionPreference = 'Stop'
if (-not $IsWindows) { throw 'Windows is required to check the shared Cargo locks.' }
if ($AfterBuild -and ($Mode -ne 'cache' -or $Preview)) { throw '-AfterBuild is only for live cache maintenance.' }
if ($BuildTrace -and $Mode -ne 'cache') { throw '-BuildTrace is only valid in cache mode.' }
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'target.ps1')

$checkout = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$common = & git -C $checkout rev-parse --path-format=absolute --git-common-dir
if ($LASTEXITCODE -ne 0 -or [IO.Path]::GetFileName($common) -ne '.git') {
    throw 'Could not resolve the primary checkout.'
}
$primary = Get-AbsolutePath ([IO.Path]::GetDirectoryName($common))
if (-not $AfterBuild) {
    & node (Join-Path $PSScriptRoot 'verify-lease.mjs')
    if ($LASTEXITCODE -ne 0) { throw 'Could not verify the exclusive repository job lock.' }
}
# Cargo artifacts are shared; desktop-probe stages each run in the invoking checkout.
$workspace = if ($Mode -eq 'tmp') { $checkout } else { $primary }
$drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($workspace))
$before = $drive.AvailableFreeSpace
Write-Host ("{0} ({1}) | volume free before {2:N0} bytes" -f $Mode, $workspace, $before)
try {
    if ($Mode -eq 'cache') {
        # A live sweep also settles older deferred requests. Requests registered
        # after this snapshot belong to a later build and stay pending.
        $requests = @()
        if (-not $Preview) {
            $pending = Get-PlainItem $primary (Join-Path $primary 'target/.desktop-cache/pending')
            if ($pending) {
                $requests = @($pending.EnumerateFiles('*.json') | Where-Object {
                    $_.Name -match '^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\.json$' -and
                        -not $_.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)
                })
            }
        }
        . (Join-Path $PSScriptRoot 'cache-policy.ps1')
        $result = Invoke-CachePolicy -Workspace $primary -Preview:$Preview -BuildTrace $BuildTrace
    } else {
        . (Join-Path $PSScriptRoot 'tmp-policy.ps1')
        $result = Invoke-TmpPolicy -Workspace $workspace -Preview:$Preview
    }
    $action = if ($Preview) { 'Candidates' } else { 'Removed' }
    Write-Host ("{0}: {1} groups, {2} files, {3:N0} logical bytes; skipped {4}" -f
        $action, $result.groups, $result.files, $result.bytes, $result.skipped)
    if ($Mode -eq 'cache' -and ($result.busyProfiles -or $result.lockedUnits)) {
        Write-Host "Deferred: $($result.busyProfiles) busy Cargo profiles, $($result.lockedUnits) in-use units."
        exit 75
    }
    foreach ($request in $requests) {
        try { Remove-Item -LiteralPath $request.FullName -ErrorAction Stop }
        catch [System.Management.Automation.ItemNotFoundException] { } # Already settled by another sweep.
    }
    if ($Mode -eq 'cache' -and -not $Preview) {
        $cache = Join-Path $primary 'target/.desktop-cache'
        if (-not (Get-PlainItem $primary $cache)) { [void][IO.Directory]::CreateDirectory($cache) }
        $marker = Join-Path $cache 'last-successful-sweep'
        $temp = Join-Path $cache ([Guid]::NewGuid().ToString('N') + '.tmp')
        try { [IO.File]::WriteAllText($temp, [DateTimeOffset]::UtcNow.ToString('O')); [IO.File]::Move($temp, $marker, $true) }
        finally { if ([IO.File]::Exists($temp)) { Remove-Item -LiteralPath $temp } }
    }
} catch {
    # Only an automatic sweep may remember these two proven incomplete graphs.
    # Explicit maintenance and every other error retain their normal diagnostics.
    $missing = $_.Exception.Data['MissingClientFingerprint']
    if (-not $AfterBuild -or -not $missing) { throw }
    Write-Host ('[desktop-cache-missing] ' + $_.Exception.Message)
    exit 76
} finally {
    $after = $drive.AvailableFreeSpace
    Write-Host ("Volume free after {0:N0} bytes; change {1:N0} bytes (includes concurrent volume writes)." -f $after, ($after - $before))
}
