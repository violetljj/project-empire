# desktop-probe/runtime.py writes this receipt after readiness and releases
# the staged client on close. A UUID-shaped folder alone proves neither.
function Test-ClosedDesktopRun([string]$Root, [string]$Run, [datetime]$Cutoff, [object[]]$Processes, [switch]$WithStage) {
    $id = [IO.Path]::GetFileName($Run)
    if ($id -cnotmatch '^[0-9a-f]{32}$') { return $false }
    $log = Join-Path $Run 'game.log'
    $receipt = Join-Path $Run 'run.json'
    foreach ($path in $Run, $log, $receipt) {
        $entry = Get-PlainItem $Root $path
        if (-not $entry -or $entry.PSIsContainer -ne ($path -eq $Run) -or $entry.LastWriteTimeUtc -ge $Cutoff) { return $false }
        if ($path -eq $receipt -and $entry.Length -gt 16384) { return $false }
    }
    if (!$WithStage -and (Get-PlainItem $Root (Join-Path $Run 'empire-client.exe'))) { return $false }
    if (Get-PlainItem $Root (Join-Path $Run '.keep')) { return $false }
    if (Get-PlainItem $Root (Join-Path $Run 'run.failed')) { return $false }
    $data = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($receipt))
    if ($data -isnot [Collections.IDictionary] -or $data.run -cne $id -or $data.log -ne $log -or
        $data.pid -isnot [long] -or $data.pid -le 0 -or $data.hwnd -isnot [long] -or $data.hwnd -le 0) { return $false }
    if ($Processes.ProcessId -contains $data.pid -or (Test-ProcessReferences $Processes $Run)) { return $false }
    return $true
}

# Downloaded WebView components in an isolated probe profile. Never touch
# cookies, databases, Local Storage, or the user's Edge profile.
$probeDownloads = @{
    'SmartScreen/RemoteData' = '^(?:topTraffic(?:_\d+)?|edgeSettings(?:_2\.0-(?:0|[a-f0-9]{64}))?|customSettings(?:_[0-9A-F]{32})?)$'
    'component_crx_cache' = '^(?:metadata\.json|[a-f0-9]{64})$'
    'Subresource Filter' = '^(?:Indexed Rules/\d+/\d+(?:\.\d+){3}/(?:Ruleset Data|LICENSE)|Unindexed Rules/\d+(?:\.\d+){3}/(?:Filtering Rules(?:-[A-Z]{2})?|Part-[A-Z]{2}|LICENSE|adblock_snippet\.js))$'
}

# Never infer disposability from age. Keep a whole cache on unfamiliar
# Chromium layouts, user files, nested repositories, links or recent writes.
function Read-OldTmpSnapshot([string]$Root, [string]$Path, [datetime]$Cutoff) {
    $metrics = [IO.Path]::GetFileName($Path) -ceq 'BrowserMetrics'
    $component = $probeDownloads[[IO.Path]::GetRelativePath($Root,$Path).Replace('\','/')]
    $pending = [Collections.Generic.Stack[string]]::new()
    $items = [Collections.Generic.List[object]]::new()
    $pending.Push($Path)
    while ($pending.Count) {
        $entry = Get-PlainItem $Root ($pending.Pop())
        if (-not $entry -or $entry.LastWriteTimeUtc -ge $Cutoff) { return }
        if ($component) {
            $relative = [IO.Path]::GetRelativePath($Path,$entry.FullName).Replace('\','/')
            if ($entry.PSIsContainer) {
                if ($relative -ne '.' -and ($Path -cnotlike '*\Subresource Filter' -or
                    $relative -cnotmatch '^(?:Indexed Rules(?:/\d+(?:/\d+(?:\.\d+){3})?)?|Unindexed Rules(?:/\d+(?:\.\d+){3})?)$')) { return }
                foreach ($child in $entry.EnumerateFileSystemInfos()) { $pending.Push($child.FullName) }
            } elseif ($relative -cnotmatch $component -or $entry.LinkType -or
                @(Get-Item -LiteralPath $entry.FullName -Stream * | Where-Object Stream -ne ':$DATA').Count) { return }
        } elseif ($entry.PSIsContainer) {
            if ($entry.FullName -ne $Path -and ($metrics -or
                $entry.Name -cnotmatch '^(Cache_Data|No_Vary_Search|js|wasm|index-dir|DawnGraphiteCache|[A-Z2-7]{32})$')) { return }
            foreach ($child in [IO.Directory]::EnumerateFileSystemEntries($entry.FullName)) {
                $pending.Push($child)
            }
        } elseif ($entry.FullName -eq $Path -or $entry.LinkType -eq 'HardLink' -or
                  ($metrics -and $entry.Name -cnotmatch '^BrowserMetrics-[0-9a-fA-F]+-[0-9a-fA-F]+\.pma$') -or
                  (!$metrics -and $entry.Name -cnotmatch '^(index|the-real-index|data_[0-3]|f_[0-9a-f]{6}|[0-9a-f]{16}_[01s]|cache\.(db(-wal|-shm)?|journal))$') -or
                  @(Get-Item -LiteralPath $entry.FullName -Stream * | Where-Object Stream -ne ':$DATA').Count) {
            return
        }
        $items.Add($entry)
    }
    return ,$items
}

function Remove-OldTmpDirectory([string]$Root, [string]$Path, $Items, [switch]$Preview) {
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
        if ($Preview) { return }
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

# Caller establishes successful close. Never walk sibling runs in the hot path.
function Invoke-DesktopRunCaches([string]$Run, [datetime]$Cutoff, [switch]$Preview) {
    $run = Get-AbsolutePath $Run
    $result = [ordered]@{ groups = 0; files = 0; bytes = 0L; skipped = 0 }
    if ($run -cnotmatch '\\tmp\\desktop-runs\\[a-f0-9]{32}$') { throw 'Not a desktop probe directory' }
    if (Get-PlainItem $run (Join-Path $run 'run.failed')) { $result.skipped++; return $result }
    $policy = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'tmp-protect.json') -Raw | ConvertFrom-Json
    if ($policy.desktopWebViewCaches -isnot [array] -or -not $policy.desktopWebViewCaches.Count) {
        throw 'Missing WebView cache allowlist.'
    }
    foreach ($cache in $policy.desktopWebViewCaches) {
        if ($cache -isnot [string] -or $cache -cnotmatch '^(BrowserMetrics|(Default/)?[A-Za-z ]*Cache)$') { throw "Unsafe cache name: $cache" }
    }
    $removing = $false
    try {
        $profile = Join-Path $run 'webview/EBWebView'
        foreach ($cache in ($policy.desktopWebViewCaches + @($probeDownloads.Keys))) {
            $path = Get-AbsolutePath (Join-Path $profile $cache)
            if (-not (Get-PlainItem $profile $path)) { continue }
            $items = Read-OldTmpSnapshot $profile $path $cutoff
            if (-not $items) { $result.skipped++; continue }
            $files = @($items | Where-Object { -not $_.PSIsContainer })
            $bytes = [long](($files | Measure-Object Length -Sum).Sum)
            $removing = -not $Preview
            Remove-OldTmpDirectory $profile $path $items -Preview:$Preview
            $removing = $false
            Write-Host ("{0} {1} ({2:N0} logical bytes)" -f $(if ($Preview) { 'Candidate' } else { 'Removed' }), $path, $bytes)
            $result.groups++
            $result.files += $files.Count
            $result.bytes += $bytes
        }
    } catch {
        if ($removing -and @($items | Where-Object { -not (Test-Path -LiteralPath $_.FullName) }).Count) {
            throw "Cleanup interrupted after paths disappeared in ${path}: $($_.Exception.Message)"
        }
        Write-Warning ("Retaining remaining caches in {0}: {1}" -f $run, $_.Exception.Message)
        $result.skipped++
    }
    return $result
}

function Invoke-TmpPolicy([string]$Workspace, [switch]$Preview, [switch]$RetireProfiles) {
    $workspace = Get-AbsolutePath $Workspace
    $root = Join-Path $workspace 'tmp/desktop-runs'
    $result = [ordered]@{ groups = 0; files = 0; bytes = 0L; skipped = 0; profiles = 0 }
    if (-not (Get-PlainItem $workspace $root)) { return $result }
    $records = @(& git -c core.quotepath=false -C $workspace worktree list --porcelain)
    if ($LASTEXITCODE -ne 0) { throw "Could not enumerate worktrees in $workspace" }
    $trees = @($records | Where-Object { $_.StartsWith('worktree ') } | ForEach-Object { Get-AbsolutePath $_.Substring(9) })
    if (-not $trees.Count) { throw 'Missing worktree records.' }
    $processes = $null
    $cutoff = [datetime]::UtcNow.AddHours(-12)
    if ($RetireProfiles) { . (Join-Path $PSScriptRoot 'probe-profile.ps1') }
    $cacheNames = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'tmp-protect.json') -Raw | ConvertFrom-Json).desktopWebViewCaches + @($probeDownloads.Keys)
    foreach ($run in [IO.Directory]::EnumerateDirectories($root)) {
        if (@($trees | Where-Object { $_ -eq $run -or (Test-Within $run $_) -or
            ((Test-Within $workspace $_) -and (Test-Within $_ $run)) }).Count) {
            $result.skipped++
            continue
        }
        try {
            # Old runs usually contain only evidence. Check for actual work before
            # matching every PID/command line; no cache contents are trusted here.
            if ([IO.Directory]::GetLastWriteTimeUtc($run) -ge $cutoff) { continue }
            $profile = Join-Path $run 'webview/EBWebView'
            if (!(Get-PlainItem $root $profile).PSIsContainer) { continue }
            if ($null -eq $processes -or ($RetireProfiles -and [datetime]::UtcNow -gt $refresh)) {
                $processes = @(Get-RunningProcesses)
                $refresh = [datetime]::UtcNow.AddSeconds(20)
            }
            if (-not (Test-ClosedDesktopRun $root $run $cutoff $processes) -or
                (Select-String -LiteralPath (Join-Path $run 'game.log') -Pattern '\bERROR\b|panicked at' -CaseSensitive -Quiet)) { $result.skipped++; continue }
            if ($RetireProfiles) {
                $retired = Invoke-ExpiredProbeProfile $root $run $cutoff -Preview:$Preview
                if ($retired) {
                    $result.profiles++
                    $result.groups++
                    $result.files += $retired.files
                    $result.bytes += $retired.bytes
                    continue
                }
            }
            $found = $false
            foreach ($name in $cacheNames) {
                $path = Join-Path $profile $name
                if (![IO.Directory]::Exists($path) -or !(Get-PlainItem $profile $path).PSIsContainer) { continue }
                foreach ($entry in [IO.Directory]::EnumerateFileSystemEntries($path)) { $found = $true; break }
                if ($found) { break }
            }
            if (!$found) { continue }
            $stats = Invoke-DesktopRunCaches -Run $run -Cutoff $cutoff -Preview:$Preview
            foreach ($key in $stats.Keys) { $result[$key] += $stats[$key] }
        } catch {
            if ($_.Exception.Message -like 'Cleanup interrupted*') { throw }
            Write-Warning ("Skipping {0}: {1}" -f $run, $_.Exception.Message)
            $result.skipped++
        }
    }
    return $result
}
