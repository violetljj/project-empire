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
$drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($primary))
$before = $drive.AvailableFreeSpace
Write-Host ("{0} ({1}) | volume free before {2:N0} bytes" -f $Mode, $primary, $before)
try {
    if ($Mode -eq 'cache') {
        . (Join-Path $PSScriptRoot 'cache-policy.ps1')
        $result = Invoke-CachePolicy -Workspace $primary -Preview:$Preview -BuildTrace $BuildTrace
    } else {
        . (Join-Path $PSScriptRoot 'tmp-policy.ps1')
        $result = Invoke-TmpPolicy -Workspace $primary -Preview:$Preview
    }
    $action = if ($Preview) { 'Candidates' } else { 'Removed' }
    Write-Host ("{0}: {1} groups, {2} files, {3:N0} logical bytes; skipped {4}" -f
        $action, $result.groups, $result.files, $result.bytes, $result.skipped)
    if ($Mode -eq 'cache' -and ($result.busyProfiles -or $result.lockedUnits)) {
        Write-Host "Deferred: $($result.busyProfiles) busy Cargo profiles, $($result.lockedUnits) in-use units."
        exit 75
    }
} finally {
    $after = $drive.AvailableFreeSpace
    Write-Host ("Volume free after {0:N0} bytes; change {1:N0} bytes (includes concurrent volume writes)." -f $after, ($after - $before))
}
