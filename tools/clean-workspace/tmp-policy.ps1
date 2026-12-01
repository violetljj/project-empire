# Copied source trees may contain uncommitted work. Identify them even when a
# copy excluded .git; their owner can recover changes into an approved worktree.
function Test-TmpRepositoryCopy([string]$Path) {
    [IO.File]::Exists((Join-Path $Path 'Cargo.toml')) -and
        [IO.File]::Exists((Join-Path $Path 'package.json')) -and
        [IO.File]::Exists((Join-Path $Path 'crates/empire-sim/Cargo.toml')) -and
        [IO.File]::Exists((Join-Path $Path 'packages/contracts/package.json'))
}

# Treat one task directory (or one desktop run) as a unit. A nested intake,
# recent edit, Git checkout, junction or open file keeps the whole unit intact.
function Read-OldTmpSnapshot([string]$Root, [string]$Path, [datetime]$Cutoff, [string[]]$Protected) {
    $pending = [Collections.Generic.Stack[string]]::new()
    $items = [Collections.Generic.List[object]]::new()
    $pending.Push($Path)
    while ($pending.Count) {
        $entry = Get-PlainItem $Root ($pending.Pop())
        if (-not $entry) { return }
        if ($entry.PSIsContainer -and (Test-TmpRepositoryCopy $entry.FullName)) {
            Write-Warning "Repository copy in tmp: $($entry.FullName). Use the primary or its -art worktree."
            return
        }
        if ($entry.LastWriteTimeUtc -ge $Cutoff) { return }
        if ($entry.Name -eq '.git') { return }
        if ($entry.PSIsContainer) {
            foreach ($mask in $Protected) { if ($entry.Name -like $mask) { return } }
            foreach ($child in [IO.Directory]::EnumerateFileSystemEntries($entry.FullName)) {
                $pending.Push($child)
            }
        }
        $items.Add($entry)
    }
    return ,$items
}

function Remove-OldTmpDirectory([string]$Root, [string]$Path, $Items) {
    # Reserve every file before removing the first. A live process can keep its
    # data even if its command line doesn't mention this directory.
    $files = @($Items | Where-Object { -not $_.PSIsContainer })
    $streams = [Collections.Generic.List[IO.FileStream]]::new()
    try {
        foreach ($file in $files) {
            $streams.Add([IO.File]::Open($file.FullName, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Delete))
        }
        foreach ($entry in $Items) {
            $now = Get-PlainItem $Root $entry.FullName
            if (-not $now -or $now.PSIsContainer -ne $entry.PSIsContainer -or
                $now.LastWriteTimeUtc -ne $entry.LastWriteTimeUtc -or
                $now.CreationTimeUtc -ne $entry.CreationTimeUtc -or
                (-not $now.PSIsContainer -and $now.Length -ne $entry.Length)) {
                throw "Changed while scanning: $($entry.FullName)"
            }
            if ($now.Attributes -band ([IO.FileAttributes]::ReadOnly -bor [IO.FileAttributes]::Hidden -bor [IO.FileAttributes]::System)) {
                throw "Protected Windows attributes: $($entry.FullName)"
            }
        }
        foreach ($file in $files) {
            $item = Get-PlainItem $Root $file.FullName
            Remove-Item -LiteralPath $item.FullName -ErrorAction Stop
        }
    } finally {
        foreach ($stream in $streams) { $stream.Dispose() }
    }
    foreach ($directory in ($Items | Where-Object PSIsContainer | Sort-Object { $_.FullName.Length } -Descending)) {
        $now = Get-PlainItem $Root $directory.FullName
        if (-not $now.PSIsContainer -or [IO.Directory]::GetFileSystemEntries($now.FullName).Length) {
            throw "Directory changed while cleaning: $($directory.FullName)"
        }
        Remove-Item -LiteralPath $now.FullName -ErrorAction Stop
    }
    if (Test-Path -LiteralPath $Path) { throw "Directory still exists: $Path" }
}

function Invoke-TmpPolicy([string]$Workspace, [switch]$Preview) {
    $workspace = Get-AbsolutePath $Workspace
    $root = Join-Path $workspace 'tmp'
    $result = [ordered]@{ groups = 0; files = 0; bytes = 0L; skipped = 0 }
    if (-not (Get-PlainItem $workspace $root)) { return $result }
    $policy = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'tmp-protect.json') -Raw | ConvertFrom-Json
    if (-not $policy.protectedDirectories.Count) { throw 'The tmp protection list is empty.' }
    $records = @(& git -c core.quotepath=false -C $workspace worktree list --porcelain)
    if ($LASTEXITCODE -ne 0) { throw "Could not enumerate worktrees in $workspace" }
    $trees = @($records | Where-Object { $_.StartsWith('worktree ') } | ForEach-Object { Get-AbsolutePath $_.Substring(9) })
    foreach ($tree in $trees) {
        if (Test-Within $root $tree) {
            Write-Warning "Registered worktree in tmp: $tree. Recover its changes into $workspace or $workspace-art."
        }
    }
    $processes = $null
    $cutoff = [datetime]::UtcNow.AddHours(-48)
    $pending = [Collections.Generic.Queue[string]]::new()
    foreach ($path in [IO.Directory]::EnumerateDirectories($root)) { $pending.Enqueue($path) }
    while ($pending.Count) {
        $path = $pending.Dequeue()
        $removing = $false
        if (@($trees | Where-Object { $_ -eq $path -or (Test-Within $path $_) }).Count) {
            $result.skipped++
            continue
        }
        try {
            $directory = Get-PlainItem $root $path
            if ($directory.Parent.FullName -eq $root -and $directory.Name -in $policy.runContainers) {
                foreach ($run in [IO.Directory]::EnumerateDirectories($path)) { $pending.Enqueue($run) }
                continue
            }
            $items = Read-OldTmpSnapshot $root $path $cutoff $policy.protectedDirectories
            if (-not $items) { $result.skipped++; continue }
            if ($null -eq $processes) { $processes = @(Get-RunningProcesses) }
            if (Test-ProcessReferences $processes $path) { $result.skipped++; continue }
            $files = @($items | Where-Object { -not $_.PSIsContainer })
            $bytes = [long](($files | Measure-Object Length -Sum).Sum)
            if (-not $Preview) {
                $removing = $true
                Remove-OldTmpDirectory $root $path $items
            }
            Write-Host ("{0} {1} ({2:N0} logical bytes)" -f $(if ($Preview) { 'Candidate' } else { 'Removed' }), $path, $bytes)
            $result.groups++
            $result.files += $files.Count
            $result.bytes += $bytes
        } catch {
            if ($removing -and @($items | Where-Object { -not (Test-Path -LiteralPath $_.FullName) }).Count) {
                throw "Cleanup interrupted after paths disappeared in ${path}: $($_.Exception.Message)"
            }
            Write-Warning ("Retaining {0}: {1}" -f $path, $_.Exception.Message)
            $result.skipped++
        }
    }
    return $result
}
