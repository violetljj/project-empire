# Called under the package job's exclusive lease. -RecoverOnly never builds or archives.
[CmdletBinding(DefaultParameterSetName='Build')]
param(
    [Parameter(Mandatory,ParameterSetName='Build')][string]$BuildCheckout,
    [Parameter(Mandatory,ParameterSetName='Build')][string]$SharedTarget,
    [Parameter(Mandatory)][string]$Scratch,
    [Parameter(Mandatory,ParameterSetName='Build')][string]$Destination,
    [Parameter(Mandatory,ParameterSetName='Build')][string]$Python,
    [Parameter(Mandatory,ParameterSetName='Recover')][switch]$RecoverOnly
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$pendingRestore = Join-Path $Scratch 'cleanup.pending'
$journal = Join-Path $Scratch 'cleanup.json'
$baseline = Join-Path $Scratch 'before.json'
$backup = Join-Path $Scratch 'previous'
if ($RecoverOnly) {
    Push-Location -LiteralPath (Join-Path $PSScriptRoot '../..')
    try {
        & node --input-type=module -e "import {requireLease} from './tools/job-lock/queue.mjs'; await requireLease(true)"
        if ($LASTEXITCODE -ne 0) { throw 'Recovery needs a current exclusive job-lock lease.' }
    } finally { Pop-Location }
    $releaseRoot = [IO.File]::ReadAllText($pendingRestore).Trim()
    if (-not [IO.File]::Exists($journal)) { throw 'No sealed post-build inventory. Refusing to infer ownership from the current tree; use the saved baseline/backup for independent reconciliation.' }
} else {
    $targetRoot = [IO.Directory]::CreateDirectory($SharedTarget).FullName
    $releaseRoot = [IO.Path]::GetFullPath((Join-Path $targetRoot 'release'))
}
$prefix = $releaseRoot + [IO.Path]::DirectorySeparatorChar
$stableNames = @('empire-client.exe','empire-client.d','empire_client.pdb')

function Save-Json($path, $value) {
    $bytes = [Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $value -Depth 6 -Compress))
    $draft = $path + '.writing'
    $stream = [IO.File]::Open($draft, 'Create', 'Write', 'None')
    try { $stream.Write($bytes, 0, $bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
    [IO.File]::Move($draft, $path)
}

function Get-Sha($path) {
    $hash = [Security.Cryptography.SHA256]::Create()
    $inputStream = [IO.File]::OpenRead($path)
    try { return [Convert]::ToBase64String($hash.ComputeHash($inputStream)) }
    finally { $inputStream.Dispose(); $hash.Dispose() }
}

function Get-ReleaseChildren {
    if (-not [IO.Directory]::Exists($releaseRoot)) { return }
    $pending = [Collections.Generic.Stack[string]]::new()
    $pending.Push($releaseRoot)
    while ($pending.Count) {
        $dir = [IO.DirectoryInfo]::new($pending.Pop())
        if ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing linked release directory: $dir" }
        foreach ($node in $dir.EnumerateFileSystemInfos()) {
            if ($node.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Refusing linked Cargo artifact: $node" }
            if ($node.Attributes -band [IO.FileAttributes]::Directory) { $pending.Push($node.FullName) }
            $node
        }
    }
}

function Safe-Child($relative) {
    $file = [IO.Path]::GetFullPath((Join-Path $releaseRoot $relative))
    if (-not $file.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) { throw "Not below release: $relative" }
    $check = $file
    while ($check.Length -ge $releaseRoot.Length) {
        if (([IO.Directory]::Exists($check) -or [IO.File]::Exists($check)) -and
            ([IO.File]::GetAttributes($check) -band [IO.FileAttributes]::ReparsePoint)) { throw "Refusing linked path: $check" }
        $check = [IO.Path]::GetDirectoryName($check)
    }
    return $file
}

function Get-LinkPeers($path) {
    $volume = [IO.Path]::GetPathRoot($path)
    if ([IO.DriveInfo]::new($volume).DriveFormat -notin @('NTFS','ReFS')) { return }
    $names = & fsutil.exe hardlink list $path
    if ($LASTEXITCODE -ne 0) { throw "Cannot inventory hard links for $path : $names" }
    foreach ($name in $names) {
        $other = [IO.Path]::GetFullPath((Join-Path $volume $name.TrimStart('\')))
        if ($other -ne $path -and $other.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)) {
            $other.Substring($prefix.Length)
        }
    }
}

function Stamp($node) {
    if ($node -is [IO.DirectoryInfo]) { return @{ path=$node.FullName.Substring($prefix.Length); size=-1; mtime='0' } }
    return @{ path=$node.FullName.Substring($prefix.Length); size=$node.Length; mtime=[string]$node.LastWriteTimeUtc.Ticks }
}

function Set-SavedTimes($file, $old) {
    [IO.File]::SetCreationTimeUtc($file,[datetime]::new([long]$old.creation,[DateTimeKind]::Utc))
    [IO.File]::SetLastWriteTimeUtc($file,[datetime]::new([long]$old.write,[DateTimeKind]::Utc))
    [IO.File]::SetLastAccessTimeUtc($file,[datetime]::new([long]$old.access,[DateTimeKind]::Utc))
}

function Restore-Release {
    $state = ConvertFrom-Json ([IO.File]::ReadAllText($baseline))
    $delta = ConvertFrom-Json ([IO.File]::ReadAllText($journal))
    if ($state.root -ne $releaseRoot -or $delta.root -ne $releaseRoot) { throw 'Journal and release root disagree.' }

    # Reconnection uses a surviving original Cargo peer only if its bytes still match the backup.
    foreach ($old in $state.stable) {
        if ($old.name -notin $stableNames) { throw "Unrecognized stable output: $($old.name)" }
        $file = Safe-Child $old.name
        $saved = Join-Path $backup $old.name
        $savedHash = Get-Sha $saved
        if ($savedHash -cne $old.hash) { throw "Damaged backup: $saved" }
        $currentHash = if ([IO.File]::Exists($file)) { Get-Sha $file }
        $peer = $null
        foreach ($relative in $old.peers) {
            $candidate = Safe-Child $relative
            if ([IO.File]::Exists($candidate) -and (Get-Sha $candidate) -ceq $savedHash) { $peer = $candidate; break }
        }
        $links = @(if ([IO.File]::Exists($file)) { Get-LinkPeers $file })
        $relink = if ($peer) { $peer.Substring($prefix.Length) -notin $links } else { $links.Count -gt 0 }
        if ($currentHash -cne $savedHash -or $relink) {
            if ($currentHash -and $currentHash -cne $savedHash) {
                $post = $delta.stable | Where-Object { $_.path -eq $old.name }
                $now = Stamp ([IO.FileInfo]::new($file))
                if (-not $post -or $now.size -ne $post.size -or $now.mtime -ne $post.mtime) { throw "Stable output changed after the build: $file" }
            }
            if ([IO.File]::Exists($file)) { Remove-Item -LiteralPath $file } # Never write through the new Cargo hard link.
            [void][IO.Directory]::CreateDirectory($releaseRoot)
            if ($peer) {
                & fsutil.exe hardlink create $file $peer | Out-Null
                if ($LASTEXITCODE -ne 0) { throw "Could not reconnect hard link $file to $peer" }
            } else { [IO.File]::Copy($saved, $file) }
        }
        Set-SavedTimes $file $old
    }
    foreach ($entry in $delta.created | Sort-Object { $_.path.Length } -Descending) {
        $file = Safe-Child $entry.path
        if (-not (Test-Path -LiteralPath $file)) { continue } # Already recovered on a prior attempt.
        $now = Stamp (Get-Item -LiteralPath $file -Force)
        if ($now.size -ne $entry.size -or $now.mtime -ne $entry.mtime) { throw "Artifact changed since packaging: $file" }
        if ($entry.size -eq -1 -and [IO.Directory]::EnumerateFileSystemEntries($file).GetEnumerator().MoveNext()) { throw "Directory still occupied: $file" }
        Remove-Item -LiteralPath $file
    }
    if (-not $state.releaseExisted -and [IO.Directory]::Exists($releaseRoot)) {
        if ([IO.Directory]::EnumerateFileSystemEntries($releaseRoot).GetEnumerator().MoveNext()) { throw "Release still occupied: $releaseRoot" }
        Remove-Item -LiteralPath $releaseRoot
    }
    Remove-Item -LiteralPath $pendingRestore
    Write-Host "[desktop-package] Reconciled $($delta.created.Count) new entries with the sealed build inventory."
}

if ($RecoverOnly) { Restore-Release; return }
$before = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
Get-ReleaseChildren | ForEach-Object { [void]$before.Add($_.FullName.Substring($prefix.Length)) }
[void][IO.Directory]::CreateDirectory($backup)
$stable = @(foreach ($name in $stableNames) {
    if (-not $before.Contains($name)) { continue }
    $file = Safe-Child $name
    $info = [IO.FileInfo]::new($file)
    $saved = Join-Path $backup $name
    $entry = @{ name=$name; creation=[string]$info.CreationTimeUtc.Ticks; write=[string]$info.LastWriteTimeUtc.Ticks;
                access=[string]$info.LastAccessTimeUtc.Ticks; peers=@(Get-LinkPeers $file) }
    [IO.File]::Copy($file,$saved)
    $entry.hash = Get-Sha $saved
    Set-SavedTimes $saved $entry
    $entry
})
Save-Json $baseline @{ root=$releaseRoot; releaseExisted=[IO.Directory]::Exists($releaseRoot); paths=@($before); stable=$stable }
[IO.File]::WriteAllText($pendingRestore,$releaseRoot)
try {
    Push-Location -LiteralPath $BuildCheckout
    try {
        & node tools/build-cache/cargo.mjs build --release --locked --no-default-features --features webview2-hud --jobs 8 -p empire-client
        if ($LASTEXITCODE -ne 0) { throw "cargo build failed (exit $LASTEXITCODE); it will not be retried." }
    } finally { Pop-Location }
    Copy-Item -LiteralPath (Join-Path $releaseRoot 'empire-client.exe') -Destination (Join-Path $Scratch 'empire-client.exe')
    $pendingArchive = Join-Path $Scratch 'archive.pending'
    [IO.File]::WriteAllText($pendingArchive,$Destination)
    & $Python -B (Join-Path $PSScriptRoot 'package.py') --archive $Scratch $Destination
    if ($LASTEXITCODE -ne 0) { throw "Portable archive failed (exit $LASTEXITCODE); Cargo will not be run again." }
    Remove-Item -LiteralPath $pendingArchive
} finally {
    $created = @(Get-ReleaseChildren | Where-Object { -not $before.Contains($_.FullName.Substring($prefix.Length)) } | ForEach-Object { Stamp $_ })
    # Seal exact ownership and stable metadata before opening any executable (it may now be locked).
    $post = @(foreach ($old in $stable) {
        $file = [IO.FileInfo]::new((Safe-Child $old.name))
        if ($file.Exists) { Stamp $file }
    })
    Save-Json $journal @{ root=$releaseRoot; created=$created; stable=$post }
    Restore-Release
}
