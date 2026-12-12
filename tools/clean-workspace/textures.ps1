param([switch]$Apply)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'texture-policy.ps1')
& node (Join-Path $PSScriptRoot 'verify-lease.mjs')
if ($LASTEXITCODE -ne 0) { throw 'Exclusive job-lock required.' }
$repo = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$root = Join-Path $repo 'crates/empire-client/assets'
if ($env:EMPIRE_DESKTOP_ASSET_ROOT) { throw 'Unset EMPIRE_DESKTOP_ASSET_ROOT. Cleanup only supports the checkout-local cache.' }
if (!(Get-PlainItem $repo $root).PSIsContainer) { throw 'Missing desktop asset root' }
$tracked = & git -C $repo ls-files --cached --others --exclude-standard -- 'crates/empire-client/assets/textures/v2'
if ($LASTEXITCODE -or $tracked) { throw 'Texture directory contains tracked or non-ignored paths. No cleanup.' }
$result = Invoke-TextureCleanup $root -Apply:$Apply
$action = if ($Apply) { 'Removed' } else { 'Preview (use --apply to remove)' }
Write-Host "$action : $($result.files) files, $($result.bytes) logical bytes; $($result.embedded) embedded copies, $($result.obsolete) obsolete, $($result.skipped) skipped."
