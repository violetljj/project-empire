# Reuse the desktop delivery transform without replacing a single authoring PNG.
[CmdletBinding()]
param([switch]$Refresh, [switch]$Worker)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$relative = 'crates/empire-client/assets/.desktop-cache/vat2'
Push-Location -LiteralPath $root
try {
    if (!$Worker) {
        $flags = if ($Refresh) { @('-Refresh') } else { @() }
        & node tools/job-lock/cli.mjs run --name motion-cache --resource light --threads 2 --output $relative -- pwsh.exe -NoProfile -File $PSCommandPath -Worker @flags
        if ($LASTEXITCODE) { throw "Motion cache failed ($LASTEXITCODE)" }
        return
    }
    if (!$env:EMPIRE_JOB_LOCK_LEASE) { throw 'Run motion-cache.ps1 without -Worker.' }
    $cache = $root
    foreach ($part in $relative.Split('/')) {
        $cache = Join-Path $cache $part
        if ((Test-Path -LiteralPath $cache) -and
            ((Get-Item -LiteralPath $cache -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Not a local cache: $cache"
        }
    }
    $pointer = Join-Path $cache 'current.json'
    if (Test-Path -LiteralPath $pointer) {
        $prior = (Get-Content -LiteralPath $pointer -Raw | ConvertFrom-Json -AsHashtable).generation
    }
    $env:OPENBLAS_NUM_THREADS = '1'
    $env:OMP_NUM_THREADS = '1'
    $options = if ($Refresh) { @('--refresh') } else { @() }
    & python -B -X utf8 tools/desktop-package/motion_cache.py @options
    if ($LASTEXITCODE) { throw "Previous generation retained. Build failed ($LASTEXITCODE)." }
    $active = (Get-Content -LiteralPath $pointer -Raw | ConvertFrom-Json -AsHashtable).generation
    if (!$prior -or $prior -eq $active) { return }

    # Only retire the generation directly replaced by this invocation. Do not
    # follow links or delete anything outside its known generated member set.
    if ($prior -cnotmatch '^[0-9a-f]{32}$' -or $active -cnotmatch '^[0-9a-f]{32}$') { throw 'Unexpected cache ID' }
    $old = Join-Path $cache $prior
    if (!(Test-Path -LiteralPath $old -PathType Container)) { return }
    if ((Resolve-Path -LiteralPath $old).Path -cne $old -or
        ((Get-Item -LiteralPath $old -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unsafe path: $old" }
    $entries = @(Get-ChildItem -LiteralPath $old -Recurse -Force)
    foreach ($entry in $entries) {
        $member = [IO.Path]::GetRelativePath($old, $entry.FullName).Replace('\','/')
        if (($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            $member -cnotmatch '^(contents\.json|index\.json|vat(/[\w-]+(/(vat\.json|(positions|normals)(\.evat|\.[0-9a-f]{64}\.evp)))?)?)$') {
            Write-Warning "Unexpected member, retaining $old"; return
        }
    }
    # A corrupt or modified file is not silently deleted.
    $ledger = Join-Path $old 'contents.json'
    if (!(Test-Path -LiteralPath $ledger -PathType Leaf)) { return }
    $hashes = Get-Content -LiteralPath $ledger -Raw | ConvertFrom-Json -AsHashtable
    foreach ($entry in $entries) {
        if ($entry.PSIsContainer -or $entry.FullName -eq $ledger) { continue }
        $member = [IO.Path]::GetRelativePath($old, $entry.FullName).Replace('\','/')
        if ($hashes[$member] -ne (Get-FileHash -LiteralPath $entry.FullName).Hash) {
            Write-Warning "Changed member, retaining $old"; return
        }
    }
    foreach ($entry in ($entries | Sort-Object { $_.FullName.Length } -Descending)) {
        Remove-Item -LiteralPath $entry.FullName
    }
    Remove-Item -LiteralPath $old
    if (Test-Path -LiteralPath $old) { throw "Could not retire $old" }
} finally {
    Pop-Location
}
