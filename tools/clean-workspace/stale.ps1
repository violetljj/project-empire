function Get-DeliveryProof([string]$Workspace, [string]$Folder, [string]$Final) {
    if (!$Final -or $Final -match '[\\/:*?"<>|]|^\.|[ .]$') { return }
    $path = Join-Path $Folder $Final
    $file = Get-PlainItem $Workspace $path
    if (!$file -or $file.PSIsContainer -or !$file.Length -or $file.LinkType -or $file.Name -cne $Final) { return }
    if ($file.Extension -in '.html','.htm','.md','.json','.svg','.css','.js','.txt' -and
        (Select-String -LiteralPath $path -SimpleMatch '_scratch' -Quiet)) { return }
    return Read-Snapshot $Workspace $path -Content
}

function Test-ProtectedScratch([string]$Relative) {
    return $Relative -match '(^|/)(\.git|\.keep|\.completed\.json|run\.failed|saves)(/|$)|\.(empiresave|empirereview|save|replay|blend\d*|key)$'
}

function Read-ManagedScratch([string]$Workspace, [string]$Container, [object[]]$Processes, [long]$Cutoff) {
    $task = [IO.Path]::GetFileName($Container) -ceq '_scratch'
    if (!$task -and [IO.Path]::GetFileName($Container) -notmatch '^[a-f0-9]{32}$') { return }
    $marker = Join-Path $Container '.completed.json'
    $receipt = Get-PlainItem $Workspace $marker
    if (-not $receipt -or $receipt.LastWriteTimeUtc.Ticks -gt $Cutoff -or (Test-ProcessReferences $Processes $Container)) { return }
    $document = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($marker))
    if ($document.version -ne 1 -or $document.kind -ne 'empire-disposable-scratch' -or $document.id -ne [IO.Path]::GetFileName($Container)) { return }
    if ($document.ownerPid -isnot [int] -and $document.ownerPid -isnot [long]) { return }
    if ($document.ownerPid -lt 1 -or @($Processes | Where-Object ProcessId -eq $document.ownerPid).Count) { return }
    if ($task) {
        $folder = [IO.Path]::GetDirectoryName($Container)
        if ($document.final -isnot [string] -or $document.finalSha256 -isnot [string] -or
            (Test-ProcessReferences $Processes $folder) -or (Get-PlainItem $Workspace (Join-Path $folder '.keep')) -or
            (Get-PlainItem $Workspace (Join-Path $folder '.git'))) { return }
        $proof = Get-DeliveryProof $Workspace $folder $document.final
        if (!$proof -or $proof.modified -gt $Cutoff -or $proof.sha256 -cne $document.finalSha256) { return }
    }
    $items = @(Read-TreeSnapshot $Workspace $Container)
    if ($task -and @($items | Where-Object {
        $_.path -ne $marker -and (Test-ProtectedScratch ([IO.Path]::GetRelativePath($Container,$_.path).Replace('\','/')))
    }).Count) { return }
    $files = @($items | Where-Object { -not $_.directory -and $_.path -ne $marker })
    if ($document.files -isnot [System.Collections.IDictionary] -or $files.Count -ne $document.files.Count -or @($items | Where-Object modified -gt $Cutoff).Count) { return }
    foreach ($item in $files) {
        $relative = [IO.Path]::GetRelativePath($Container, $item.path).Replace('\', '/')
        if ($document.files[$relative] -ne $item.sha256) { return }
    }
    return [ordered]@{ reason = 'completed disposable scratch with exact inventory'; profile = $null; lock = $null; items = $items; finalProof = $(if ($task) { $proof }) }
}

function Read-FixedRulesScratch([string]$Workspace, [string]$Container, [object[]]$Processes, [long]$Cutoff, $Manifest) {
    if ([IO.Path]::GetFileName($Container) -notmatch '^run-[a-zA-Z0-9]{6}$') { return }
    # Nearly all completed runs have already retired scratch in finally.
    if (![IO.Directory]::Exists([IO.Path]::Combine($Container,'scratch'))) { return }
    $resultPath = Join-Path $Container 'result.json'
    $resultFile = Get-PlainItem $Workspace $resultPath
    if (-not $resultFile -or $resultFile.LastWriteTimeUtc.Ticks -gt $Cutoff -or (Test-ProcessReferences $Processes $Container)) { return }
    $scratch = Join-Path $Container 'scratch'
    if (-not (Get-PlainItem $Workspace $scratch).PSIsContainer) { return }
    $result = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($resultPath))
    if ($result.passed -ne $true -or -not $result.cases.Count -or $result.registrySha256 -ne $Manifest.registry.sha256) { return }
    $expected = @{ 'registry.json' = $Manifest.registry.sha256; 'economy-profile.exe' = $result.engineSha256 }
    foreach ($case in $result.cases) {
        $known = @($Manifest.cases | Where-Object id -eq $case.id)
        if ($known.Count -ne 1 -or -not $case.matched) { return }
        $expected["$($case.id).json"] = $known[0].sha256
    }
    $items = @(Read-TreeSnapshot $Workspace $scratch)
    if (@($items | Where-Object modified -gt $Cutoff).Count) { return }
    foreach ($item in $items) {
        if ($item.path -eq $scratch) { continue }
        if ($item.directory -or $item.sha256 -ne $expected[[IO.Path]::GetFileName($item.path)]) { return }
    }
    return [ordered]@{ reason = 'finished fixed-rule replay scratch'; receipt = (Get-FileHash -LiteralPath $resultPath).Hash; profile = $null; lock = $null; items = $items }
}

function Get-StaleGroups([string]$Workspace, [object[]]$Processes, [DateTime]$Now = [DateTime]::UtcNow, [switch]$TmpOnly) {
    $cutoff = $Now.AddHours(-24).Ticks
    $taskCutoff = $Now.AddHours(-6).Ticks
    $groups = [Collections.Generic.List[object]]::new()
    $managed = Join-Path $Workspace 'tmp/clean-workspace'
    if ((Get-PlainItem $Workspace $managed).PSIsContainer) {
        foreach ($directory in [IO.Directory]::EnumerateDirectories($managed)) {
            if ([IO.Path]::GetFileName($directory) -notmatch '^[a-f0-9]{32}$') { continue }
            try {
                $group = Read-ManagedScratch $Workspace $directory $Processes $cutoff
                if ($group) { $groups.Add($group) }
            } catch { Write-Verbose $_ }
        }
    }
    $tmp = Get-PlainItem $Workspace (Join-Path $Workspace 'tmp')
    if ($tmp.PSIsContainer) {
        foreach ($task in $tmp.EnumerateDirectories()) {
            if ($task.LinkType -or $task.Name -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9_.-]*$') { continue }
            $dir = Join-Path $task.FullName '_scratch'
            if (![IO.File]::Exists((Join-Path $dir '.completed.json'))) { continue }
            try {
                $group = Read-ManagedScratch $Workspace $dir $Processes $taskCutoff
                if ($group) { $groups.Add($group) }
            } catch { Write-Verbose $_ }
        }
    }
    $fixed = Join-Path $Workspace 'tools/sim-parity/out/fixed-rules'
    $manifestPath = Join-Path $Workspace 'tools/sim-parity/fixtures/fixed-rules/manifest.json'
    if (!$TmpOnly -and (Get-PlainItem $Workspace $fixed).PSIsContainer -and (Get-PlainItem $Workspace $manifestPath)) {
        $manifest = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($manifestPath))
        foreach ($directory in [IO.Directory]::EnumerateDirectories($fixed)) {
            try {
                $group = Read-FixedRulesScratch $Workspace $directory $Processes $cutoff $manifest
                if ($group) { $groups.Add($group) }
            } catch { Write-Verbose $_ }
        }
    }
    return @{ groups = @($groups | Sort-Object { $_.items[0].path }); proof = 'positive scratch receipts with complete inventory'; busy = $false }
}

# Only finished, matching receipts. Revalidate before applying, including process liveness.
function Invoke-FinishedScratch([string]$Workspace, [switch]$Preview, [switch]$TmpOnly) {
    $result = [ordered]@{ groups=0; files=0; bytes=0L }
    $groups = (Get-StaleGroups $Workspace @(Get-RunningProcesses) -TmpOnly:$TmpOnly).groups
    if (!$groups.Count) { return $result }
    if (!$Preview) {
        $fresh = (Get-StaleGroups $Workspace @(Get-RunningProcesses) -TmpOnly:$TmpOnly).groups
        if ((Get-CompactJson $groups) -cne (Get-CompactJson $fresh)) { throw 'Scratch was modified during cleanup.' }
    }
    foreach ($group in $groups) {
        if ($group.finalProof) {
            Write-Host ("{0} | keep {1}" -f $group.items[0].path,$group.finalProof.path)
        }
        if (!$Preview) {
            $handle = $null
            try {
                if ($group.finalProof) {
                    $file = Get-PlainItem $Workspace $group.finalProof.path
                    $handle = [IO.File]::Open($file.FullName,'Open','Read','Read')
                    if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($handle)) -cne $group.finalProof.sha256) { continue }
                }
                Remove-ApprovedSnapshot $Workspace $group.items
            } finally { if ($handle) { $handle.Dispose() } }
        }
        $result.groups++
        foreach ($entry in $group.items) {
            if (!$entry.directory) { $result.files++; $result.bytes += $entry.bytes }
        }
    }
    return $result
}
