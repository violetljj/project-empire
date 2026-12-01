# Cargo's unit cache uses <profile>/build/<package>/<16 hex digits>/{fingerprint,out}.
# The promoted exe, DLL and PDB in the profile root may be hard links to those outputs.
function Get-CacheProfiles([string]$Target) {
    Get-TargetProfiles $Target
    foreach ($platform in [IO.DirectoryInfo]::new($Target).EnumerateDirectories()) {
        # Additional --target triples, e.g. wasm32-unknown-unknown. A lane or
        # review output placed beside the shared target is a different build root.
        if ($platform.Name -notmatch '^[a-z0-9_]+-(?:[a-z0-9_.]+-)+[a-z0-9_.]+$' -or
            $platform.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { continue }
        foreach ($profile in Get-TargetProfiles $platform.FullName) {
            if (Get-PlainItem $Target (Join-Path $profile '.cargo-lock')) { $profile }
        }
    }
}

function Get-CacheTreeInfo([IO.DirectoryInfo]$Directory) {
    $bytes = 0L
    $files = 0
    $latest = $Directory.LastWriteTimeUtc
    $pending = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $pending.Push($Directory)
    $unsafeAttributes = [IO.FileAttributes]::ReparsePoint -bor [IO.FileAttributes]::Hidden -bor
        [IO.FileAttributes]::System -bor [IO.FileAttributes]::ReadOnly
    while ($pending.Count) {
        $dir = $pending.Pop()
        if ($dir.Attributes -band $unsafeAttributes) { return $null }
        foreach ($item in $dir.EnumerateFileSystemInfos()) {
            if ($item.Attributes -band $unsafeAttributes) { return $null }
            if ($item.LastWriteTimeUtc -gt $latest) { $latest = $item.LastWriteTimeUtc }
            if ($item -is [IO.DirectoryInfo]) { $pending.Push($item); continue }
            # Inspect file metadata without opening file contents. Enumerating a directory
            # can touch its own atime, so only count file atime as evidence of consumption.
            if ($item.LastAccessTimeUtc -gt $latest) { $latest = $item.LastAccessTimeUtc }
            $bytes += $item.Length
            $files++
        }
    }
    return @{ path = $Directory.FullName; used = $latest; bytes = $bytes; files = $files }
}

function Test-CacheAccessTimes([string]$Target) {
    if ([IO.DriveInfo]::new([IO.Path]::GetPathRoot($Target)).DriveFormat -ne 'NTFS') { return $false }
    # fsutil's numeric output also covers Windows-managed mode: 0/2 enabled, 1/3 disabled.
    $setting = (& fsutil.exe behavior query disablelastaccess 2>$null) -join ''
    return $LASTEXITCODE -eq 0 -and $setting -match '=\s*[02]\b'
}

function Invoke-CachePolicy {
    param([Parameter(Mandatory)][string]$Workspace, [switch]$Preview)
    $target = Get-AbsolutePath (Join-Path $Workspace 'target')
    $stats = @{ groups = 0; files = 0; bytes = 0L; skipped = 0; busyProfiles = 0 }
    if (-not (Get-PlainItem $Workspace $target).PSIsContainer) { return $stats }
    $members = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $records = @(& git -c core.quotepath=false -C $Workspace worktree list --porcelain)
    if ($LASTEXITCODE -ne 0) { throw 'Could not list worktrees sharing the Cargo cache.' }
    foreach ($record in $records) {
        if (-not $record.StartsWith('worktree ')) { continue }
        $checkout = Get-AbsolutePath $record.Substring(9)
        $manifest = Join-Path $checkout 'Cargo.toml'
        if (-not (Get-PlainItem $checkout $manifest)) { continue }
        $metadata = & cargo metadata --offline --no-deps --format-version 1 --manifest-path $manifest
        if ($LASTEXITCODE -ne 0) {
            if ($checkout -eq $Workspace) { throw "Could not list Cargo workspace packages in $Workspace" }
            Write-Warning "Could not classify additional packages from $checkout."
            continue
        }
        foreach ($pkg in (ConvertFrom-Json -InputObject ($metadata -join "`n")).packages) {
            [void]$members.Add($pkg.name)
        }
    }
    $profiles = @(Get-CacheProfiles $target | Sort-Object -Unique)
    $idle = [Collections.Generic.List[string]]::new()
    $locks = [Collections.Generic.List[IO.FileStream]]::new()
    $project = @{}
    $expired = [Collections.Generic.List[hashtable]]::new()
    $now = [DateTime]::UtcNow
    $thirdPartyCutoff = $now.AddDays(-14)
    $incrementalCutoff = $now.AddDays(-7)
    $trackReads = Test-CacheAccessTimes $target
    if (-not $trackReads) { Write-Host 'Third-party units retained: NTFS last-access updates are unavailable.' }

    try {
        # Cargo serializes writes/links in these profiles. A consuming executable may
        # outlive Cargo, so also inspect processes referencing this specific target.
        $processes = @(Get-RunningProcesses)
        foreach ($profile in $profiles) {
            $reason = if (Test-ProcessReferences $processes $profile) { 'active process' }
            if (-not $reason) {
                $partial = [Collections.Generic.List[IO.FileStream]]::new()
                try {
                    foreach ($lock in Get-ProfileLockPaths $target $profile) {
                        $partial.Add((Open-ArtifactLock $target $lock))
                    }
                    $locks.AddRange($partial)
                    $partial.Clear()
                    $idle.Add($profile)
                } catch {
                    $cause = $_.Exception.GetBaseException()
                    # Windows ERROR_SHARING_VIOLATION and ERROR_LOCK_VIOLATION.
                    if ($cause -isnot [IO.IOException] -or ($cause.HResult -band 0xffff) -notin 32,33) { throw }
                    $reason = 'held Cargo lock'
                } finally { foreach ($handle in $partial) { $handle.Dispose() } }
            }
            if ($reason) {
                Write-Host "  skipped busy profile ($reason): $profile"
                $stats.skipped++
                $stats.busyProfiles++
            }
        }
        foreach ($profile in $idle) {
            $build = Get-PlainItem $target (Join-Path $profile 'build')
            if ($build) {
                foreach ($pkg in [IO.DirectoryInfo]::new($build.FullName).EnumerateDirectories()) {
                    if ($pkg.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { $stats.skipped++; continue }
                    $owned = $members.Contains($pkg.Name)
                    if (-not $owned -and -not $trackReads) { continue }
                    foreach ($variant in $pkg.EnumerateDirectories()) {
                        if ($variant.Name -notmatch '^[a-f0-9]{16}$') { continue }
                        if ($variant.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { $stats.skipped++; continue }
                        if (-not $owned -and $variant.LastWriteTimeUtc -ge $thirdPartyCutoff) { continue }
                        if (-not [IO.Directory]::Exists((Join-Path $variant.FullName 'fingerprint'))) { continue }
                        $info = Get-CacheTreeInfo $variant
                        if (-not $info) { $stats.skipped++; continue }
                        if ($owned) {
                            if (-not $project.ContainsKey($pkg.Name)) { $project[$pkg.Name] = [Collections.Generic.List[hashtable]]::new() }
                            $project[$pkg.Name].Add($info)
                        } elseif ($info.used -lt $thirdPartyCutoff) { $expired.Add($info) }
                    }
                }
            }
            $incremental = Get-PlainItem $target (Join-Path $profile 'incremental')
            if (-not $incremental) { continue }
            foreach ($dir in [IO.DirectoryInfo]::new($incremental.FullName).EnumerateDirectories()) {
                if ($dir.Name -notmatch '^[a-z0-9_]+-[a-z0-9]+$' -or $dir.LastWriteTimeUtc -ge $incrementalCutoff) { continue }
                $info = Get-CacheTreeInfo $dir
                if (-not $info) { $stats.skipped++; continue }
                if ($info.used -lt $incrementalCutoff) { $expired.Add($info) }
            }
        }
        foreach ($units in $project.Values) {
            foreach ($info in ($units | Sort-Object @{Expression={ $_.used };Descending=$true}, { $_.path } | Select-Object -Skip 8)) {
                $expired.Add($info)
            }
        }
        foreach ($info in $expired) {
            # Recheck ancestors, containment and every descendant while holding Cargo locks.
            # Deleting a Cargo hard link drops only this candidate pathname.
            $current = Get-PlainItem $target $info.path
            if (-not $current.PSIsContainer) { $stats.skipped++; continue }
            $state = Get-CacheTreeInfo $current
            if (-not $state -or $state.bytes -ne $info.bytes -or $state.files -ne $info.files -or $state.used -ne $info.used) {
                $stats.skipped++; continue
            }
            Write-Host ("  cache {0}  ({1:N0} logical bytes)" -f $state.path, $state.bytes)
            if (-not $Preview) {
                Remove-Item -LiteralPath $state.path -Recurse -ErrorAction Stop
                if (Test-Path -LiteralPath $state.path) { throw "Cargo directory still exists: $($state.path)" }
            }
            $stats.groups++
            $stats.bytes += $state.bytes
            $stats.files += $state.files
        }
        return $stats
    } finally { foreach ($lock in $locks) { $lock.Dispose() } }
}
