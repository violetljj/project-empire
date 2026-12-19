param([switch]$Apply)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'share-policy.ps1')
& node (Join-Path $PSScriptRoot 'verify-lease.mjs')
if ($LASTEXITCODE) { throw 'Exclusive job-lock required.' }
if ($env:EMPIRE_DESKTOP_ASSET_ROOT) { throw 'Only checkout-local generated assets can be shared.' }
$checkout = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$common = & git -C $checkout rev-parse --path-format=absolute --git-common-dir
if ($LASTEXITCODE -or [IO.Path]::GetFileName($common) -ne '.git') { throw 'Missing Git directory' }
$primary = Get-AbsolutePath ([IO.Path]::GetDirectoryName($common))
$art = $primary + '-art'
$registered = @(& git -C $primary worktree list --porcelain)
if ($LASTEXITCODE -or $checkout -notin @($primary,$art)) { throw 'Cannot identify the checked out workspace.' }
if ($registered -notcontains ('worktree ' + $art.Replace('\','/'))) {
    if ($checkout -ne $primary) { throw 'Unregistered checkout.' }
    Write-Host 'Single checkout: no duplicate art exports to share.'
    return
}
if (!(Get-PlainItem $art $art).PSIsContainer) { throw 'Missing art checkout.' }
$peerCommon = & git -C $art rev-parse --path-format=absolute --git-common-dir
if ($LASTEXITCODE -or (Get-AbsolutePath $peerCommon) -ne (Get-AbsolutePath $common)) { throw 'Different Git workspaces.' }
$result = Invoke-ExportSharing $primary $art -Apply:$Apply
$action = if ($Apply) { 'Shared' } else { 'Preview (use --apply to share)' }
Write-Host "$action : $($result.files) of $($result.candidates) matching paths, $($result.logicalBytes) duplicate logical bytes; $($result.busy) busy."
