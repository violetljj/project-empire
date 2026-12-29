# Only retire verified, ignored physical copies after deploying the checkout-aware client.
[CmdletBinding()]
param([switch]$Apply, [switch]$Worker)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath "$PSScriptRoot/../..").Path
if (!$Worker) {
    $flags = @(if ($Apply) { '-Apply' })
    & node "$root/tools/job-lock/cli.mjs" run --name checkout-png --exclusive -- pwsh.exe -NoProfile -File $PSCommandPath -Worker @flags
    if ($LASTEXITCODE) { throw "PNG migration failed ($LASTEXITCODE)" }
    return
}
if (!$env:EMPIRE_JOB_LOCK_LEASE) { throw 'Use the queued entry point.' }
. "$root/tools/clean-workspace/filesystem.ps1"
$prefix = 'crates/empire-client/assets/'
$base = Join-Path $root $prefix
$cache = Get-PlainItem $root (Join-Path $base '.desktop-cache/checkout-png.json')
if (!$cache) { throw 'Run pnpm assets:desktop first.' }
if ($Apply -and (Get-Process -Name empire-client -ErrorAction SilentlyContinue)) { throw 'Close the game before migrating.' }
$ignored = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
git -C $root ls-files --others --ignored --exclude-standard -- "$($prefix)vat" "$($prefix)materials" |
    ForEach-Object { [void]$ignored.Add($_) }
if ($LASTEXITCODE) { throw 'Cannot verify ignored outputs' }
$lease = [IO.File]::OpenRead($cache.FullName)
try {
    $index = Get-Content -Raw -LiteralPath $cache.FullName | ConvertFrom-Json -AsHashtable
    if ($index.version -ne 1 -or !$index.files.Count) { throw 'Empty or incompatible PNG index' }
    $count = 0
    $bytes = 0L
    foreach ($key in $index.files.Keys) {
        if (!$ignored.Contains($prefix + $key)) { continue }
        if ($key -cmatch '^vat/v2_[a-z0-9_]+/(positions|normals)\.png$') {
            $relative = 'blender/v2/authoring/desktop/' + $key
        } elseif ($key -cmatch '^materials/([a-z0-9_]+/[a-z_]+\.png)$') {
            $relative = 'materials/shared/' + $Matches[1]
        } elseif ($key -cmatch '^materials/trims/[a-z0-9_]+/[a-z_]+\.png$') {
            $relative = $key
        } else { throw "Unknown PNG key $key" }

        $original = Get-PlainItem $root (Join-Path "$root/packages/assets-gen" $relative)
        $copy = Get-PlainItem $root (Join-Path $base $key)
        if (!$copy -or $copy.LinkType -or !$original -or $original.LinkType) { continue }
        $record = $index.files[$key]
        $source = [IO.File]::OpenRead($original.FullName)
        try {
            $expected = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($source))
            $ns = ($original.LastWriteTimeUtc.Ticks - [DateTime]::UnixEpoch.Ticks) * 100L
            if ($expected -ne $record.sha256 -or "$ns" -cne $record.mtimeNs -or $record.bytes -ne $source.Length) {
                throw "Source changed, regenerate assets: $relative"
            }
            $snap = Read-Snapshot $root $copy.FullName -Content
            if ($snap.sha256 -ne $expected) { Write-Warning "Retaining override: $key"; continue }
            if ($Apply) { Remove-ApprovedSnapshot $root @($snap) }
            $count++
            $bytes += $snap.bytes
        } finally { $source.Dispose() }
    }
    [pscustomobject]@{ applied = $Apply.IsPresent; copies = $count; logicalBytes = $bytes }
} finally { $lease.Dispose() }
