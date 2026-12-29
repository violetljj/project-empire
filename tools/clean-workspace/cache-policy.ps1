. (Join-Path $PSScriptRoot 'cache-trace.ps1')

function Get-CacheTreeInfo([IO.DirectoryInfo]$Directory, [switch]$CollectFiles) {
    $bytes = 0L
    $count = 0
    $latest = $Directory.LastWriteTimeUtc
    $paths = [Collections.Generic.List[string]]::new()
    $directories = [Collections.Generic.List[string]]::new()
    $pending = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $pending.Push($Directory)
    $unsafe = [IO.FileAttributes]::ReparsePoint -bor [IO.FileAttributes]::Hidden -bor
        [IO.FileAttributes]::System -bor [IO.FileAttributes]::ReadOnly
    while ($pending.Count) {
        $dir = $pending.Pop()
        if ($dir.Attributes -band $unsafe) { return $null }
        if ($CollectFiles) { $directories.Add($dir.FullName) }
        foreach ($item in $dir.EnumerateFileSystemInfos()) {
            if ($item.Attributes -band $unsafe) { return $null }
            if ($item.LastWriteTimeUtc -gt $latest) { $latest = $item.LastWriteTimeUtc }
            if ($item -is [IO.DirectoryInfo]) { $pending.Push($item); continue }
            $bytes += $item.Length
            $count++
            if ($CollectFiles) { $paths.Add($item.FullName) }
        }
    }
    return @{ path = $Directory.FullName; name = $Directory.Name; modified = $latest; bytes = $bytes; files = $count; paths = $paths; directories = $directories }
}

function Test-CacheLockError([Exception]$Error) {
    $cause = $Error.GetBaseException()
    return $cause -is [IO.IOException] -and ($cause.HResult -band 0xffff) -in 32,33
}

function Get-CompletedUnitStamp([IO.DirectoryInfo]$Variant) {
    $fp = [IO.DirectoryInfo]::new([IO.Path]::Combine($Variant.FullName,'fingerprint'))
    if (-not $fp.Exists) { return [datetime]::MinValue }
    foreach ($json in $fp.EnumerateFiles('*.json')) {
        $marker = [IO.FileInfo]::new([IO.Path]::ChangeExtension($json.FullName,$null))
        if (-not $marker.Exists -or $marker.Length -ne 16) { continue }
        try { $null = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($json.FullName)) }
        catch { continue }
        if ($json.Name.StartsWith('run-')) {
            if ([IO.File]::Exists([IO.Path]::Combine($Variant.FullName,'run','stdout'))) { return $marker.LastWriteTimeUtc }
        } else {
            $out = [IO.DirectoryInfo]::new([IO.Path]::Combine($Variant.FullName,'out'))
            if ($out.Exists) {
                foreach ($file in $out.EnumerateFiles()) {
                    if ($file.Extension -ne '.d') { return $marker.LastWriteTimeUtc }
                }
            }
        }
    }
    return [datetime]::MinValue
}

function Open-CacheDeleteLease([string]$Path) {
    if (-not ('EmpireCache.Lease' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using Microsoft.Win32.SafeHandles;
namespace EmpireCache {
    public static class Lease {
        [DllImport("kernel32", CharSet=CharSet.Unicode, SetLastError=true)]
        static extern SafeFileHandle CreateFileW(string path, uint access, uint share,
            IntPtr security, uint disposition, uint flags, IntPtr template);
        public static SafeFileHandle Open(string path) {
            // DELETE access, share DELETE alone. Two names of one hard-linked file
            // can hold our leases together; any outside reader/writer excludes it.
            var handle = CreateFileW(@"\\?\" + path, 0x10000, 4, IntPtr.Zero, 3, 0x00200000, IntPtr.Zero);
            if (!handle.IsInvalid) return handle;
            int error = Marshal.GetLastWin32Error();
            handle.Dispose();
            throw new Win32Exception(error);
        }
    }
}
'@
    }
    return [EmpireCache.Lease]::Open($Path)
}

function Remove-CacheUnit([string]$Target, [hashtable]$Info, [switch]$Preview) {
    # Hold every prospective file before unlinking the first one. A pending Cargo
    # process is already excluded by the profile locks; a launched exe or outside
    # reader can still have a handle to an artifact through another hard link.
    $dir = Get-PlainItem $Target $Info.path
    if (-not $dir.PSIsContainer) { return 'changed' }
    $state = Get-CacheTreeInfo $dir -CollectFiles
    if (-not $state -or $state.bytes -ne $Info.bytes -or $state.files -ne $Info.files -or $state.modified -ne $Info.modified) {
        return 'changed'
    }
    $leases = [Collections.Generic.List[IDisposable]]::new()
    $sessionLock = $null
    try {
        if ($Info.sessionLock) {
            try { $sessionLock = Open-ArtifactLock $Target $Info.sessionLock }
            catch { if (Test-CacheLockError $_.Exception) { return 'locked' }; throw }
        }
        foreach ($path in $state.paths) {
            try { $leases.Add((Open-CacheDeleteLease $path)) }
            catch {
                $cause = $_.Exception.GetBaseException()
                if ($cause -is [ComponentModel.Win32Exception] -and $cause.NativeErrorCode -in 5,32,33) { return 'locked' }
                throw
            }
        }
        if (-not $Preview) {
            foreach ($path in $state.paths) { Remove-Item -LiteralPath $path -ErrorAction Stop }
        }
    } finally {
        foreach ($lease in $leases) { $lease.Dispose() }
        if ($sessionLock) { $sessionLock.Dispose() }
    }
    if (-not $Preview) {
        for ($i = $state.directories.Count - 1; $i -ge 0; $i--) {
            $path = $state.directories[$i]
            if ([IO.Directory]::EnumerateFileSystemEntries($path).GetEnumerator().MoveNext()) { throw "Cargo directory changed: $path" }
            Remove-Item -LiteralPath $path -ErrorAction Stop
        }
        if (Test-Path -LiteralPath $state.path) { throw "Cargo directory still exists: $($state.path)" }
        if ($Info.sessionLock) {
            $bucket = [IO.Path]::GetDirectoryName($Info.sessionLock)
            $prefix = [IO.Path]::GetFileNameWithoutExtension($Info.sessionLock)
            if (-not [IO.Directory]::EnumerateDirectories($bucket, "$prefix-*").GetEnumerator().MoveNext()) {
                Remove-Item -LiteralPath $Info.sessionLock -ErrorAction Stop
            }
            if (-not [IO.Directory]::EnumerateFileSystemEntries($bucket).GetEnumerator().MoveNext()) {
                Remove-Item -LiteralPath $bucket -ErrorAction Stop
            }
        }
    }
    return 'ok'
}

function Get-CacheVolumeFreeBytes([string]$Target) {
    return [IO.DriveInfo]::new([IO.Path]::GetPathRoot($Target)).AvailableFreeSpace
}

function Get-CacheRetention([string]$Target) {
    # Same decimal GB as cargo-build.mjs. Only debug incremental *sessions*
    # receive a byte budget. Never chase a disk-space goal by dropping units
    # from the active desktop graph or a still-hot test/Clippy graph.
    $freeBytes = Get-CacheVolumeFreeBytes $Target
    if ($freeBytes -lt 4000000000L) {
        return @{ level='emergency'; hours=2; slots=1; sessions=0; bytes=0L }
    }
    if ($freeBytes -lt 8000000000L) {
        return @{ level='critical'; hours=6; slots=2; sessions=1; bytes=1500000000L }
    }
    if ($freeBytes -lt 12000000000L) {
        return @{ level='tight'; hours=24; slots=3; sessions=1; bytes=2500000000L }
    }
    $size = if ($freeBytes -ge 20000000000L) { Get-CacheSizeHint $Target }
    if ($freeBytes -lt 20000000000L -or $size -gt 35000000000L) {
        $level = if ($null -ne $size) { 'large-target' } else { 'low' }
        return @{ level=$level; hours=72; slots=4; sessions=2; bytes=4000000000L }
    }
    # A missing or stale measurement proves neither headroom nor overage.
    return @{ level='normal'; slots=0; extended=($null -ne $size) }
}

function Add-PressuredSessions($Crates, $Limits, $Expired, $Stats) {
    # Sort across crates, not by directory enumeration order. A cold crate's
    # last session is expendable. Unsafe trees cannot displace a safe one.
    $since = [datetime]::UtcNow.AddHours(-$Limits.hours)
    $recent = [Collections.Generic.List[hashtable]]::new()
    foreach ($crate in $Crates.Keys) {
        foreach ($unit in $Crates[$crate]) {
            $info = Get-CacheTreeInfo $unit.dir
            if (-not $info) { $Stats.skipped++; continue }
            $info.sessionLock = $unit.sessionLock
            if (!$Limits.sessions -or $unit.finalized -lt $since) { $Expired.Add($info); continue }
            $info.crate = $crate
            $info.finalized = $unit.finalized
            $recent.Add($info)
        }
    }
    $kept = @{}
    $remaining = $Limits.bytes
    foreach ($unit in ($recent | Sort-Object @{Expression='finalized';Descending=$true},path)) {
        if ($kept[$unit.crate] -ge $Limits.sessions -or $unit.bytes -gt $remaining) {
            $Expired.Add($unit)
            continue
        }
        $remaining -= $unit.bytes
        $kept[$unit.crate]++
    }
}

function Get-CacheSizeHint([string]$Target) {
    # cargo-build.mjs decides when to sweep. Reuse its size hint here, never
    # start a second target scan or relax either of the forced-sweep limits.
    try {
        $cache = Join-Path $Target '.desktop-cache'
        $hint = Get-PlainItem $Target (Join-Path $cache 'target-size.json')
        if (-not $hint) { return $null }
        $record = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($hint.FullName))
        if ($record.bytes -isnot [string] -or $record.bytes -notmatch '^\d+$' -or $record.at -isnot [long] -or
            $record.generation -isnot [string] -or -not $record.generation -or
            ($record.sweep -isnot [long] -and $record.sweep -isnot [double])) { throw 'Invalid target size receipt' }
        $age = [datetimeoffset]::UtcNow.ToUnixTimeMilliseconds() - $record.at
        if ($age -lt 0 -or $age -ge 600000) { return $null }
        $sweep = Get-PlainItem $Target (Join-Path $cache 'last-successful-sweep')
        $generation = Get-PlainItem $Target (Join-Path $cache 'target-size-generation')
        if (-not $sweep -or -not $generation) { return $null }
        # Node reports fractional mtimeMs, DateTimeOffset truncates to milliseconds.
        if ([math]::Floor($record.sweep) -ne ([datetimeoffset]$sweep.LastWriteTimeUtc).ToUnixTimeMilliseconds() -or
            $record.generation -cne [IO.File]::ReadAllText($generation.FullName)) { return $null }
        return [long]$record.bytes
    } catch {
        Write-Warning "Cannot read target size, keeping only two incremental sessions per crate: $($_.Exception.Message)"
        return $null
    }
}

function Add-OrdinarySessions([bool]$Headroom, $Crates, $Expired, $Stats) {
    $hotSince = [datetime]::UtcNow.AddHours(-6)
    foreach ($crate in $crates.Keys) {
        $units = $crates[$crate]
        if ($units.Count -le 2) { continue }
        $ordered = $units | Sort-Object @{Expression='finalized';Descending=$true},name
        # Keep the original two even when both belong to one bucket. A
        # second checkout's lib/test/clippy sessions use different hashes.
        $keep = @{}
        $buckets = @{}
        foreach ($unit in $ordered) {
            if ($keep.Count -ge 2) {
                if ($crate -notlike 'empire_*' -or $keep.Count -ge 6 -or $unit.finalized -lt $hotSince) { break }
                if ($buckets[$unit.bucket]) { continue }
                if (-not $headroom) { break }
            }
            $keep[$unit.dir.FullName] = $true
            $buckets[$unit.bucket] = $true
        }
        if ($keep.Count -eq $ordered.Count) { continue }
        # Only if there are evictions, prove the two newest *safe*
        # sessions are retained. A nested junction must not cost a slot.
        $safe = 0
        foreach ($unit in $ordered) {
            if ($safe -ge 2 -and $keep[$unit.dir.FullName]) { continue }
            $info = Get-CacheTreeInfo $unit.dir
            if (-not $info) { $stats.skipped++; continue }
            if ($safe -lt 2) { $safe++; continue }
            $info.sessionLock = $unit.sessionLock
            $expired.Add($info)
        }
    }
}

function Invoke-CachePolicy {
    param([Parameter(Mandatory)][string]$Workspace, [switch]$Preview, [string]$BuildTrace)
    $target = Get-AbsolutePath (Join-Path $Workspace 'target')
    $profile = Join-Path $target 'debug'
    $stats = @{ groups = 0; files = 0; bytes = 0L; skipped = 0; busyProfiles = 0; lockedUnits = 0 }
    if (-not (Get-PlainItem $target $profile).PSIsContainer) { return $stats }
    if (-not [IO.Directory]::Exists([IO.Path]::Combine($profile,'build')) -and
        -not [IO.Directory]::Exists([IO.Path]::Combine($profile,'incremental'))) { return $stats }
    $locks = [Collections.Generic.List[IO.FileStream]]::new()
    try {
        try {
            foreach ($path in Get-ProfileLockPaths $target $profile) { $locks.Add((Open-ArtifactLock $target $path)) }
        } catch {
            if (-not (Test-CacheLockError $_.Exception)) { throw }
            Write-Host "Deferred cache cleanup: Cargo holds the debug profile."
            $stats.skipped++
            $stats.busyProfiles++
            return $stats
        }
        $build = Get-PlainItem $profile (Join-Path $profile 'build')
        $expired = [Collections.Generic.List[hashtable]]::new()
        $limits = Get-CacheRetention $target
        $graphArgs = @()
        if ($limits.slots) {
            $graphArgs = @($limits.slots, $limits.hours)
            Write-Host ("Cache pressure {0}: {1} recent graphs/action/tree, {2} sessions/crate, {3:N0} incremental bytes, {4}h." -f
                $limits.level, $limits.slots, $limits.sessions, $limits.bytes, $limits.hours)
        }
        $checkGraph = & node (Join-Path $PSScriptRoot 'check-trace.mjs') $Workspace @graphArgs
        if ($LASTEXITCODE) { throw 'Could not read the native check/test/Clippy receipts.' }
        $checked = ConvertFrom-Json -AsHashtable -InputObject $checkGraph
        if ($checked.publishing) {
            Write-Host 'Deferred cache cleanup: a Cargo command is publishing its native unit graph.'
            $stats.busyProfiles++
            $stats.skipped++
            return $stats
        }
        if ($build) {
            $protected = $null
            $checkout = @{clientId=$null; units=@()}
            if ($BuildTrace) {
                $protected = Get-DesktopBuildFamilies $profile $BuildTrace $checkout
            } else {
                $canonical = Join-Path $target '.desktop-cache/client-debug.jsonl'
                if ([IO.File]::Exists($canonical)) {
                    try { $protected = Get-DesktopBuildFamilies $profile $canonical $checkout }
                    catch { Write-Warning $_.Exception.Message; $checkout = @{clientId=$null; units=@()} }
                }
                if ($null -eq $protected) { $protected = Get-PresentBuildFamilies $profile }
            }
            Merge-CheckoutFamilies $Workspace $profile $protected $checkout -Preview:$Preview
            Write-Host "Desktop build references $($protected.Count) Cargo units."
            foreach ($id in $checked.families) { [void]$protected.Add([IO.Path]::GetFullPath([IO.Path]::Combine($profile, 'build', $id))) }
            foreach ($pkg in $build.EnumerateDirectories()) {
                if ($pkg.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { $stats.skipped++; continue }
                $usedByBuild = $false
                $unused = [Collections.Generic.List[hashtable]]::new()
                foreach ($variant in $pkg.EnumerateDirectories()) {
                    if ($variant.Name -notmatch '^[0-9a-f]{16}$') { continue }
                    if ($protected.Contains($variant.FullName)) { $usedByBuild = $true; continue }
                    $info = Get-CacheTreeInfo $variant
                    if ($info) { $unused.Add($info) } else { $stats.skipped++ }
                }
                # Keep all variants referenced by the current build and retained worktree
                # graphs. Only packages outside every graph fall back to their newest variant.
                $keep = if ($usedByBuild) { 0 } else { 1 }
                if ($keep -eq 1 -and $unused.Count -gt 1) {
                    foreach ($unit in $unused) { $unit.success = Get-CompletedUnitStamp ([IO.DirectoryInfo]::new($unit.path)) }
                }
                foreach ($old in ($unused | Sort-Object @{Expression='success';Descending=$true},@{Expression='modified';Descending=$true},name | Select-Object -Skip $keep)) {
                    $expired.Add($old)
                }
            }
        }
        $incremental = Get-PlainItem $profile (Join-Path $profile 'incremental')
        if ($incremental) {
            $crates = @{}
            $unsafe = [IO.FileAttributes]::ReparsePoint -bor [IO.FileAttributes]::Hidden -bor
                [IO.FileAttributes]::System -bor [IO.FileAttributes]::ReadOnly
            foreach ($dir in $incremental.EnumerateDirectories()) {
                if ($dir.Name -notmatch '^([a-z0-9_]+)-[a-z0-9]+$') { continue }
                $crate = $Matches[1]
                if ($dir.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { $stats.skipped++; continue }
                if (-not $crates.ContainsKey($crate)) { $crates[$crate] = [Collections.Generic.List[hashtable]]::new() }
                foreach ($session in $dir.EnumerateDirectories()) {
                    if ($session.Name -notmatch '^(s-[a-z0-9]+-[a-z0-9]+)-([a-z0-9]+)$') { continue }
                    $marker = [IO.FileInfo]::new([IO.Path]::Combine($dir.FullName,$Matches[1] + '.lock'))
                    $working = $Matches[2] -eq 'working'
                    if (-not $marker.Exists -or $marker.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { $stats.skipped++; continue }
                    if ($session.Attributes -band $unsafe) { $stats.skipped++; continue }
                    if ($working) {
                        $info = Get-CacheTreeInfo $session
                        if (-not $info) { $stats.skipped++; continue }
                        $info.sessionLock = $marker.FullName
                        $expired.Add($info)
                    } else {
                        $crates[$crate].Add(@{ dir = $session; name = $session.Name; bucket = $dir.Name
                            finalized = $session.LastWriteTimeUtc; sessionLock = $marker.FullName })
                    }
                }
            }
            if ($limits.slots) {
                Add-PressuredSessions $crates $limits $expired $stats
            } else {
                Add-OrdinarySessions $limits.extended $crates $expired $stats
            }
        }
        foreach ($unit in $expired) {
            $outcome = Remove-CacheUnit $target $unit -Preview:$Preview
            if ($outcome -ne 'ok') {
                $stats.skipped++
                if ($outcome -eq 'locked') { $stats.lockedUnits++ }
                continue
            }
            $stats.groups++
            $stats.files += $unit.files
            $stats.bytes += $unit.bytes
            if ($Preview) { Write-Host ("  cache {0}  ({1:N0} logical bytes)" -f $unit.path, $unit.bytes) }
        }
        return $stats
    } finally { foreach ($lock in $locks) { $lock.Dispose() } }
}
