# All path inspection and removal use this single Windows provider.
function Get-AbsolutePath([string]$Path) {
    if (-not [IO.Path]::IsPathFullyQualified($Path)) { throw "Expected an absolute path: $Path" }
    return [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($Path))
}

function Test-Within([string]$Root, [string]$Path) {
    if (-not [IO.Path]::IsPathFullyQualified($Path)) { return $false }
    $rootPrefix = $Root.TrimEnd('\', '/') + [IO.Path]::DirectorySeparatorChar
    return (Get-AbsolutePath $Path).StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase)
}

function Get-PlainItem([string]$Root, [string]$Path) {
    $full = Get-AbsolutePath $Path
    if ($full -ne $Root -and -not (Test-Within $Root $full)) { throw "Path escapes scope: $full" }
    # No ancestor cache: a junction may appear between snapshot, lease and removal.
    # Only the leaf needs provider metadata (PSIsContainer, LinkType and streams).
    $components = [Collections.Generic.Stack[string]]::new()
    for ($part = [IO.Path]::GetDirectoryName($full); $part; $part = [IO.Path]::GetDirectoryName($part)) { $components.Push($part) }
    try {
        foreach ($part in $components) {
            if ([IO.File]::GetAttributes($part).HasFlag([IO.FileAttributes]::ReparsePoint)) { throw "Reparse point: $part" }
        }
        $item = Get-Item -LiteralPath $full -Force -ErrorAction Stop
    } catch [IO.FileNotFoundException], [IO.DirectoryNotFoundException], [System.Management.Automation.ItemNotFoundException] { return $null }
    if ($item.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { throw "Reparse point: $full" }
    return $item
}

function Measure-Target([string]$Workspace) {
    $root = Join-Path $Workspace 'target'
    $pending = [Collections.Generic.Stack[string]]::new()
    $issues = 0
    if (Get-PlainItem $Workspace $root) { $pending.Push($root) }
    $bytes = 0L
    $files = 0
    while ($pending.Count) {
        try { $children = [IO.Directory]::GetFileSystemEntries($pending.Pop()) }
        catch [IO.IOException] { $issues++; continue }
        catch [UnauthorizedAccessException] { $issues++; continue }
        foreach ($path in $children) {
            try { $attributes = [IO.File]::GetAttributes($path) }
            catch [IO.IOException] { $issues++; continue }
            catch [UnauthorizedAccessException] { $issues++; continue }
            if ($attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { $issues++; continue }
            if ($attributes.HasFlag([IO.FileAttributes]::Directory)) { $pending.Push($path); continue }
            try { $bytes += [IO.FileInfo]::new($path).Length; $files++ }
            catch [IO.IOException] { $issues++ }
        }
    }
    return [ordered]@{ bytes = $bytes; files = $files; skipped = $issues }
}

function Read-Snapshot([string]$Root, [string]$Path, [switch]$Content) {
    $item = Get-PlainItem $Root $Path
    if (-not $item) { throw "Path disappeared: $Path" }
    if ($item.LinkType -eq 'HardLink') { throw "Hard link: $Path" }
    if ($item.Attributes -band ([IO.FileAttributes]::ReadOnly -bor [IO.FileAttributes]::Hidden -bor [IO.FileAttributes]::System)) {
        throw "Read-only, hidden or system path: $Path"
    }
    if (-not $item.PSIsContainer -and @(Get-Item -LiteralPath $item.FullName -Stream * | Where-Object Stream -ne ':$DATA').Count) {
        throw "Alternate data stream: $Path"
    }
    $sha = if ($Content -and -not $item.PSIsContainer) { (Get-FileHash -LiteralPath $item.FullName).Hash } else { $null }
    return [ordered]@{
        path = $item.FullName; directory = [bool]$item.PSIsContainer
        bytes = if ($item.PSIsContainer) { 0L } else { $item.Length }
        created = $item.CreationTimeUtc.Ticks; modified = $item.LastWriteTimeUtc.Ticks; sha256 = $sha
    }
}

function Read-TreeSnapshot([string]$Root, [string]$Path) {
    $first = Read-Snapshot $Root $Path -Content
    $all = [Collections.Generic.List[object]]::new()
    $all.Add($first)
    if ($first.directory) {
        $pending = [Collections.Generic.Stack[string]]::new()
        $pending.Push($first.path)
        while ($pending.Count) {
            foreach ($childPath in [IO.Directory]::EnumerateFileSystemEntries($pending.Pop())) {
                $child = Read-Snapshot $Root $childPath -Content
                $all.Add($child)
                if ($child.directory) { $pending.Push($child.path) }
            }
        }
    }
    return @($all | Sort-Object { $_.path })
}

function Get-Digest([string]$Value) {
    return [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($Value)))
}

function Get-CompactJson($Value) { return ConvertTo-Json -InputObject $Value -Depth 32 -Compress }

function Open-ArtifactLock([string]$Root, [string]$Path) {
    $item = Get-PlainItem $Root $Path
    if (-not $item -or $item.PSIsContainer -or $item.LinkType -eq 'HardLink') { throw "Unknown lock file: $Path" }
    $stream = [IO.File]::Open($item.FullName, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::ReadWrite)
    try { $stream.Lock(0, 1); return $stream }
    catch { $stream.Dispose(); throw }
}

function Get-RunningProcesses {
    return @(Get-CimInstance Win32_Process -ErrorAction Stop | Select-Object ProcessId, ParentProcessId, Name, ExecutablePath, CommandLine)
}

function Test-ProcessReferences([object[]]$Processes, [string]$Path) {
    $slashPath = $Path.Replace('\', '/')
    $ancestors = [Collections.Generic.HashSet[uint32]]::new()
    for ($cursor = [uint32]$PID; $cursor -and $ancestors.Add($cursor);) {
        $cursor = [uint32](@($Processes | Where-Object ProcessId -eq $cursor | Select-Object -First 1).ParentProcessId)
    }
    foreach ($process in $Processes) {
        if ($ancestors.Contains([uint32]$process.ProcessId)) { continue }
        if ($process.ExecutablePath -and (Test-Within $Path $process.ExecutablePath)) { return $true }
        if ($process.CommandLine -and $process.CommandLine.Replace('\', '/').Contains($slashPath, [StringComparison]::OrdinalIgnoreCase)) {
            return $true
        }
    }
    return $false
}

function Remove-ApprovedSnapshot([string]$Root, [object[]]$Snapshot) {
    # Recheck every file under the held build/session locks before touching it.
    foreach ($entry in ($Snapshot | Where-Object { -not $_.directory })) {
        $item = Get-PlainItem $Root $entry.path
        if (-not $item) { throw "File disappeared after revalidation: $($entry.path)" }
        $stream = [IO.File]::Open($item.FullName, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Delete)
        try {
            $now = Read-Snapshot $Root $entry.path
            if ($now.bytes -ne $entry.bytes -or $now.created -ne $entry.created -or $now.modified -ne $entry.modified) {
                throw "File changed after revalidation: $($entry.path)"
            }
            $sha = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($stream))
            if ($sha -ne $entry.sha256) { throw "File content changed after revalidation: $($entry.path)" }
            Remove-Item -LiteralPath $item.FullName -ErrorAction Stop
        } finally { $stream.Dispose() }
        if (Test-Path -LiteralPath $entry.path) { throw "File still exists: $($entry.path)" }
    }
    foreach ($entry in ($Snapshot | Where-Object directory | Sort-Object { $_.path.Length } -Descending)) {
        $item = Get-PlainItem $Root $entry.path
        if (-not $item.PSIsContainer -or [IO.Directory]::EnumerateFileSystemEntries($item.FullName).GetEnumerator().MoveNext()) {
            throw "Directory changed after revalidation: $($entry.path)"
        }
        Remove-Item -LiteralPath $item.FullName -ErrorAction Stop
        if (Test-Path -LiteralPath $entry.path) { throw "Directory still exists: $($entry.path)" }
    }
}
