# Cargo emits the promoted exe/DLL path in its JSON, even though the compiler
# wrote it under build/<package>/<hash>/out. Enumerate that file's actual NTFS
# names, since a check-only hash of the same crate may be more recent.
function Get-TraceFamily([string]$Profile, [string]$Path) {
    $relative = [IO.Path]::GetRelativePath($Profile, $Path).Replace('\','/')
    if ($relative -match '^(build/[^/]+/[0-9a-f]{16})(?:/|$)') {
        return Get-AbsolutePath (Join-Path $Profile $Matches[1])
    }
}

function Get-PromotedFamilies([string]$Profile, [string]$Promoted) {
    $links = @(& fsutil.exe hardlink list $Promoted)
    if ($LASTEXITCODE) { throw "Could not locate the Cargo unit for $Promoted" }
    $matched = $false
    foreach ($link in $links) {
        if (-not $link.StartsWith('\')) { continue }
        $full = Join-Path ([IO.Path]::GetPathRoot($Profile)) $link.TrimStart('\')
        $family = Get-TraceFamily $Profile $full
        if ($family) { $family; $matched = $true }
    }
    if (-not $matched) { throw "Promoted Cargo artifact has no matching hash directory: $Promoted" }
}

# Each ancestor is inspected once per trace under the debug Cargo locks.
function Assert-CacheTracePath([string]$Profile, [string]$Path, $Visited) {
    for ($p = $Path; $p -ne $Profile -and $Visited.Add($p); $p = [IO.Path]::GetDirectoryName($p)) {
        try { $attrs = [IO.File]::GetAttributes($p) }
        catch { throw "Stale desktop build trace, missing or unreadable path: $p" }
        if ($attrs.HasFlag([IO.FileAttributes]::ReparsePoint)) { throw "Reparse point in desktop trace: $p" }
    }
}

function Get-DesktopBuildFamilies([string]$Profile, [string]$BuildTrace, [hashtable]$Checkout) {
    $families = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $promotions = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $visited = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $localPromotions = @{}
    $localUnits = @{}
    $finished = $false
    $client = $false
    if (-not [IO.File]::Exists($BuildTrace)) { throw "Missing successful desktop build trace: $BuildTrace" }
    foreach ($line in [IO.File]::ReadLines($BuildTrace)) {
        if (-not $line.TrimStart().StartsWith('{')) { continue }
        if ($finished) { throw "Unexpected Cargo messages after build-finished: $BuildTrace" }
        $event = ConvertFrom-Json -AsHashtable -InputObject $line
        $paths = switch ($event.reason) {
            'compiler-artifact' {
                if ($event.executable -and $event.target.kind -contains 'bin' -and -not $event.profile.test -and
                    $event.target.name -eq 'empire-client' -and (Get-AbsolutePath $event.executable) -eq (Join-Path $Profile 'empire-client.exe')) {
                    $client = $true
                    if ($Checkout) { $Checkout.clientId = $event.package_id }
                }
                $event.filenames
                if ($event.executable) { $event.executable }
            }
            'build-script-executed' {
                $event.out_dir
                foreach ($link in $event.linked_paths) {
                    $path = $link -replace '^[a-z]+=', ''
                    if (Test-Within $Profile $path) { $path }
                }
            }
            'build-finished' { $finished = $event.success -eq $true; if (-not $finished) { throw 'Desktop build failed.' } }
        }
        foreach ($path in $paths) {
            if (-not (Test-Within $Profile $path)) { throw "Foreign output in desktop build trace: $path" }
            $full = Get-AbsolutePath $path
            Assert-CacheTracePath $Profile $full $visited
            $family = Get-TraceFamily $Profile $full
            if ($family) {
                [void]$families.Add($family)
                if ($event.package_id -like 'path+file:*') { $localUnits[$family] = $event.package_id }
                continue
            }
            if ([IO.Path]::GetDirectoryName($full) -ne $Profile) { throw "Unrecognized Cargo artifact layout: $full" }
            [void]$promotions.Add($full)
            if ($event.package_id -like 'path+file:*') { $localPromotions[$full] = $event.package_id }
        }
    }
    if (-not $finished -or -not $client) { throw 'Trace must contain a successful native debug empire-client binary build.' }
    foreach ($promoted in $promotions) {
        foreach ($family in Get-PromotedFamilies $Profile $promoted) {
            [void]$families.Add($family)
            if ($localPromotions.ContainsKey($promoted)) { $localUnits[$family] = $localPromotions[$promoted] }
        }
    }

    # A successful last line alone cannot prove that earlier messages weren't
    # dropped or a different worktree hasn't since replaced the promoted exe.
    # Cargo stores each dependency fingerprint as a u64 and its own checksum
    # as hex-encoded little-endian bytes in the file beside the JSON.
    $observed = [Collections.Generic.HashSet[uint64]]::new()
    $required = [Collections.Generic.HashSet[uint64]]::new()
    foreach ($family in $families) {
        $dir = [IO.DirectoryInfo]::new([IO.Path]::Combine($family,'fingerprint'))
        Assert-CacheTracePath $Profile $dir.FullName $visited
        $descriptors = @($dir.EnumerateFiles('*.json'))
        if (-not $descriptors.Count) { throw "Empty Cargo fingerprint under $family" }
        foreach ($descriptor in $descriptors) {
            $sumFile = [IO.Path]::ChangeExtension($descriptor.FullName,$null)
            Assert-CacheTracePath $Profile $sumFile $visited
            if ($descriptor.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { throw "Unusable Cargo fingerprint: $descriptor" }
            $hex = [IO.File]::ReadAllText($sumFile).Trim()
            if ($hex -notmatch '^[0-9a-f]{16}$') { throw "Invalid Cargo checksum: $sumFile" }
            if ($null -ne $Checkout -and $localUnits.ContainsKey($family)) {
                $Checkout.units += @{ packageId = $localUnits[$family]; path = [IO.Path]::GetRelativePath($Profile,$sumFile); sum = $hex }
            }
            [void]$observed.Add([BitConverter]::ToUInt64([Convert]::FromHexString($hex), 0))
            $record = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($descriptor.FullName))
            foreach ($dep in $record.deps) { [void]$required.Add([uint64]$dep[3]) }
        }
    }
    $required.ExceptWith($observed)
    if ($required.Count) { throw "Desktop trace misses $($required.Count) current dependency fingerprints; capture a fresh build." }
    return ,$families
}

# Only the primary and a checked out art tree keep a previous workspace build. Cargo's
# path package_id distinguishes their own crates; registry crates do not enter
# these receipts. Both writers serialize under the native debug profile lock.
function Merge-CheckoutFamilies([string]$Workspace, [string]$Profile, $Keep, [hashtable]$Checkout, [switch]$Preview) {
    $store = Join-Path $Workspace 'target/.desktop-cache'
    $statePath = Join-Path $store 'workspace-units.json'
    $state = @{}
    if (Get-PlainItem $Workspace $statePath) { $state = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($statePath)) }
    foreach ($tree in $Workspace,($Workspace + '-art')) {
        if ($tree -ne $Workspace -and !(Test-Path -LiteralPath (Join-Path $tree '.git') -PathType Leaf)) { continue }
        $prefix = 'path+' + ([uri]([IO.Path]::Combine($tree,'crates') + '\')).AbsoluteUri
        $key = [IO.Path]::GetFileName($tree)
        $found = $Checkout.clientId -and $Checkout.clientId.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase)
        if ($found) {
            $state[$key] = @($Checkout.units | Where-Object { $_.packageId.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) })
        }
        foreach ($unit in $state[$key]) {
            if ($unit.packageId -notlike "$prefix*" -or
                $unit.path -notmatch '^build[\\/]([^\\/]+)[\\/][a-f0-9]{16}[\\/]fingerprint[\\/][a-z0-9_-]+$') { continue }
            $crate = $Matches[1]
            $idPath = ([uri]($unit.packageId.Substring(5).Split('#')[0])).LocalPath
            if ((Get-AbsolutePath $idPath) -ne [IO.Path]::Combine($tree,'crates',$crate)) { continue }
            $marker = Get-PlainItem $Profile ([IO.Path]::Combine($Profile,$unit.path))
            if ($marker -and [IO.File]::ReadAllText($marker.FullName).Trim() -eq $unit.sum) {
                [void]$Keep.Add($marker.Directory.Parent.FullName)
            }
        }
        if ($found -and -not $Preview) {
            if (-not (Get-PlainItem $Workspace $store)) { [void][IO.Directory]::CreateDirectory($store) }
            $temp = Join-Path $store ([Guid]::NewGuid().ToString('n') + '.tmp')
            try { [IO.File]::WriteAllText($temp, (ConvertTo-Json -Depth 5 -InputObject $state)); [IO.File]::Move($temp,$statePath,$true) }
            finally { if ([IO.File]::Exists($temp)) { Remove-Item -LiteralPath $temp } }
        }
    }
}

function New-MissingClientFingerprint([string]$Message) {
    $failure = [InvalidOperationException]::new($Message)
    $failure.Data['MissingClientFingerprint'] = $true
    return $failure
}

function Get-PresentBuildFamilies([string]$Profile) {
    $keep = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $client = Join-Path $Profile 'empire-client.exe'
    if (-not (Get-PlainItem $Profile $client)) { return ,$keep }
    $roots = @(Get-PromotedFamilies $Profile $client)
    $sums = @{}
    $units = @{}
    $build = Get-PlainItem $Profile (Join-Path $Profile 'build')
    foreach ($pkg in $build.EnumerateDirectories()) {
        if ($pkg.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { continue }
        foreach ($variant in $pkg.EnumerateDirectories()) {
            if ($variant.Name -notmatch '^[0-9a-f]{16}$' -or $variant.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { continue }
            $fp = [IO.DirectoryInfo]::new([IO.Path]::Combine($variant.FullName,'fingerprint'))
            if (-not $fp.Exists -or $fp.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { continue }
            foreach ($json in $fp.EnumerateFiles('*.json')) {
                $marker = [IO.FileInfo]::new([IO.Path]::ChangeExtension($json.FullName,$null))
                if ($json.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint) -or -not $marker.Exists -or
                    $marker.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { continue }
                $hex = [IO.File]::ReadAllText($marker.FullName).Trim()
                if ($hex -notmatch '^[0-9a-f]{16}$') { continue }
                $sum = [BitConverter]::ToUInt64([Convert]::FromHexString($hex),0)
                if (-not $sums.ContainsKey($sum)) { $sums[$sum] = [Collections.Generic.List[string]]::new() }
                $sums[$sum].Add($variant.FullName)
                $units[$variant.FullName] = $json.FullName
            }
        }
    }
    $todo = [Collections.Generic.Stack[string]]::new()
    foreach ($family in $roots) { $todo.Push($family) }
    while ($todo.Count) {
        $family = $todo.Pop()
        if (-not $keep.Add($family)) { continue }
        if (-not $units.ContainsKey($family)) {
            throw (New-MissingClientFingerprint "Missing fingerprint for currently promoted client unit: $family")
        }
        $fp = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($units[$family]))
        foreach ($dep in $fp.deps) {
            $sum = [uint64]$dep[3]
            if (-not $sums.ContainsKey($sum)) {
                throw (New-MissingClientFingerprint "Missing fingerprint for $($dep[1]) ($sum), required by $family. Rebuild the desktop client before trimming.")
            }
            foreach ($dependency in $sums[$sum]) { $todo.Push($dependency) }
        }
    }
    return ,$keep
}
