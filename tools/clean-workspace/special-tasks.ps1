# Opt-in per task. A watch covers only NEW subdirectories in _scratch.
# A mixed output directory instead needs an immutable, exact file list.
function Get-SpecialPath([string]$Folder, [string]$Relative) {
    if (!$Relative -or $Relative -match '[\\:*?"<>|]|(^|/)(\.|/|$)|[ .](/|$)|[\x00-\x1f]') {
        throw "Invalid task-relative path: $Relative"
    }
    $path = Join-Path $Folder $Relative
    if (!(Test-Within $Folder $path)) { throw "Outside task: $Relative" }
    return $path
}

function Test-TaskBlock([string]$Folder,[string]$From) {
    for ($dir=$From; $dir; $dir=[IO.Path]::GetDirectoryName($dir)) {
        foreach ($mark in '.keep','.git','run.failed','failure.png','failed.png','error.png') {
            if (Get-PlainItem $Folder (Join-Path $dir $mark)) { return $true }
        }
        if ($dir -eq $Folder) { return $false }
    }
    return $true
}

function Test-TaskIntermediate([string]$Name) {
    if (Test-ProtectedScratch $Name) { return $false }
    if ($Name -match '(^|/)(\.|masters?(/|$)|source(s)?(/|$)|player(/|$)|evidence(/|$)|final(/|$)|(?:failed|failure|error|witness|cover|poster|final|report)([-._]|$))') { return $false }
    return $Name -match '\.(png|webp|jpg|jpeg|exr|bmp|mp4|webm|wav|ogg|log|csv|tmp|bin|dat|raw|jsonl|tsv)$'
}

# An exact batch may not consume an output promised by another registration.
function Assert-SeparateFinals([string]$Folder,[string[]]$Final,[string[]]$Retire,[string]$Self) {
    $paths=@([IO.Directory]::EnumerateFiles($Folder,'.retire-*.json'))
    $paths+=@("$Folder\.watch-scratch.json","$Folder\_scratch\.completed.json")
    foreach ($path in $paths) {
        if ($path -eq $Self) { continue }
        $item=Get-PlainItem $Folder $path
        if (!$item) { continue }
        if ($item.LinkType -or $item.Length -gt 2MB) { throw "Unexpected registration: $path" }
        $other=ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($path))
        foreach ($leaf in $other.final) {
            if ($leaf -in $Retire) { throw "Another batch needs $leaf" }
        }
        foreach ($leaf in $other.retire) {
            if ($leaf -in $Final -or $leaf -in $Retire) { throw "Another batch is retiring $leaf" }
        }
    }
}

function Read-SpecialProofs([string]$Folder, [string[]]$Final, [string[]]$Retire) {
    if (!$Final.Count -or $Final.Count -gt 128) { throw 'Expected 1–128 final files' }
    foreach ($leaf in $Final) {
        $path = Get-SpecialPath $Folder $leaf
        if ($leaf -match '(^|/)_scratch(/|$)' -or $leaf -in $Retire) { throw "Not a separate final: $leaf" }
        $entry = Read-Snapshot $Folder $path -Content
        if (!$entry.bytes -or $entry.directory -or $entry.path -cne $path) { throw "Invalid final: $leaf" }
        if ($leaf -match '\.(html?|md|json|svg|css|m?js|txt|xml|csv|cmd|ps1)$') {
            $text = [Net.WebUtility]::UrlDecode([IO.File]::ReadAllText($path)).Replace('\','/')
            if ($text -match '_scratch') { throw "Final references scratch: $leaf" }
            foreach ($file in $Retire) {
                if ($text.Contains([IO.Path]::GetFileName($file),[StringComparison]::OrdinalIgnoreCase)) {
                    throw "Final references $file"
                }
            }
        }
        $entry
    }
}

function Read-NamedIntermediates([string]$Folder,[string[]]$Retire) {
    if (!$Retire.Count -or $Retire.Count -gt 4096) { throw 'Expected 1–4096 intermediate names' }
    $seen = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($leaf in $Retire) {
        $path = Get-SpecialPath $Folder $leaf
        if (!$seen.Add($path) -or !(Test-TaskIntermediate $leaf) -or $leaf -match '^_scratch/' -or
            (Test-TaskBlock $Folder ([IO.Path]::GetDirectoryName($path)))) { throw "Protected intermediate: $leaf" }
        $entry = Read-Snapshot $Folder $path -Content
        if ($entry.directory -or $entry.path -cne $path) { throw "Not an exact file: $leaf" }
        $entry
    }
}

function New-SpecialRegistration([string]$Folder,[string[]]$Final,[string[]]$Retire,[switch]$Watch) {
    if (!(Get-PlainItem $Folder $Folder).PSIsContainer -or (Test-TaskBlock $Folder $Folder)) { throw 'Missing or protected task' }
    Assert-SeparateFinals $Folder $Final $Retire ''
    $data = [ordered]@{version=1; task=[IO.Path]::GetFileName($Folder); final=$Final}
    if ($Watch) {
        if ($Retire.Count) { throw 'Choose watch or an explicit list, not both' }
        if (!$Final.Count -or $Final.Count -gt 128) { throw 'Missing final paths' }
        foreach ($leaf in $Final) {
            $null = Get-SpecialPath $Folder $leaf
            if ($leaf -match '(^|/)_scratch(/|$)') { throw "Final inside scratch: $leaf" }
        }
        $data.kind='watch-new-batches'
        $marker=Join-Path $Folder '.watch-scratch.json'
    } else {
        $data.kind='exact-intermediates'
        $data.retire=$Retire
        $proofs=@(Read-SpecialProofs $Folder $Final $Retire)
        $items=@(Read-NamedIntermediates $Folder $Retire)
        $data.digest=Get-Digest (Get-CompactJson @($proofs,$items))
        $marker=Join-Path $Folder ('.retire-'+[guid]::NewGuid().ToString('N')+'.json')
    }
    $stream=[IO.File]::Open($marker,'CreateNew','Write','None')
    try { $stream.Write([Text.Encoding]::UTF8.GetBytes((Get-CompactJson $data))) }
    finally { $stream.Dispose() }
    return $marker
}

function Read-SpecialGroup([string]$Folder,[string]$Marker,[string]$Batch,[datetime]$Cutoff) {
    if (Test-TaskBlock $Folder $Folder) { return }
    $receipt=Read-Snapshot $Folder $Marker -Content
    if ($receipt.directory -or $receipt.bytes -gt 2MB -or $receipt.modified -gt $Cutoff.Ticks -or $receipt.created -gt $Cutoff.Ticks) { return }
    $data=ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($Marker))
    if ($data.version -ne 1 -or $data.task -cne [IO.Path]::GetFileName($Folder) -or $data.final -isnot [array]) { return }
    $proofs=@(Read-SpecialProofs $Folder $data.final $data.retire)
    if (@($proofs | Where-Object { $_.modified -gt $Cutoff.Ticks -or $_.created -gt $Cutoff.Ticks }).Count) { return }
    if ($Batch) {
        if ($data.kind -cne 'watch-new-batches' -or $data.retire -or $Batch -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9_-]*$') { return }
        $scratch=Join-Path $Folder '_scratch'
        $path=Join-Path $scratch $Batch
        $dir=Get-PlainItem $Folder $path
        if (!$dir.PSIsContainer -or $dir.CreationTimeUtc.Ticks -lt $receipt.created -or
            (Get-PlainItem $Folder "$scratch\.completed.json") -or (Test-TaskBlock $Folder $path)) { return }
        # Require a real publication after this batch, never just an old final.
        $published=$proofs[0].modified
        $items=@(Read-TreeSnapshot $Folder $path)
        $count=0
        foreach ($entry in $items) {
            if ($entry.modified -gt $published -or $entry.created -gt $published) { return }
            $name=[IO.Path]::GetRelativePath($scratch,$entry.path).Replace('\','/')
            if ($entry.directory) {
                if (!(Test-TaskIntermediate "$name/check.tmp")) { return }
            } else {
                if (!(Test-TaskIntermediate $name)) { return }
                $count++
            }
        }
        if (!$count) { return }
    } else {
        if ($data.kind -cne 'exact-intermediates' -or $data.retire -isnot [array]) { return }
        Assert-SeparateFinals $Folder $data.final $data.retire $Marker
        $items=@(Read-NamedIntermediates $Folder $data.retire)
        if ($data.digest -cne (Get-Digest (Get-CompactJson @($proofs,$items)))) { return }
        if (@($items | Where-Object { $_.modified -gt $Cutoff.Ticks -or $_.created -gt $Cutoff.Ticks }).Count) { return }
    }
    return [ordered]@{proofs=$proofs; items=$items; receipt=$receipt}
}

function Invoke-SpecialTasks([string]$Workspace,[switch]$Preview,[datetime]$Now=[datetime]::UtcNow) {
    $stats=[ordered]@{groups=0; files=0; bytes=0L; skipped=0; watches=0; retired=@()}
    $tmp=Get-PlainItem $Workspace (Join-Path $Workspace 'tmp')
    if (!$tmp.PSIsContainer) { return $stats }
    $cutoff=$Now.AddHours(-6)
    foreach ($task in $tmp.EnumerateDirectories()) {
        if ($task.Name -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9_.-]*$' -or $task.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
        $folder=$task.FullName
        $jobs=[Collections.Generic.List[object]]::new()
        try {
            foreach ($file in $task.EnumerateFiles('.retire-*.json')) {
                if ($file.Name -cmatch '^\.retire-[a-f0-9]{32}\.json$') { $jobs.Add(@{marker=$file.FullName;batch=''}) }
            }
            $watch=Join-Path $folder '.watch-scratch.json'
            if ([IO.File]::Exists($watch) -and (Get-PlainItem $Workspace $watch)) {
                $stats.watches++
                $scratch=Get-PlainItem $folder (Join-Path $folder '_scratch')
                if ($scratch.PSIsContainer) {
                    foreach ($dir in $scratch.EnumerateDirectories()) {
                        if (!($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) { $jobs.Add(@{marker=$watch;batch=$dir.Name}) }
                    }
                }
            }
        } catch { $stats.skipped++; Write-Verbose $_; continue }
        foreach ($job in $jobs) {
            $handles=[Collections.Generic.List[IO.FileStream]]::new()
            try {
                $group=Read-SpecialGroup $folder $job.marker $job.batch $cutoff
                if (!$group -or (Test-ProcessReferences @(Get-RunningProcesses) $folder)) { $stats.skipped++; continue }
                foreach ($proof in $group.proofs) {
                    $handle=[IO.File]::Open($proof.path,'Open','Read','Read')
                    $handles.Add($handle)
                    if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($handle)) -cne $proof.sha256) { throw 'Final changed' }
                }
                $fresh=Read-SpecialGroup $folder $job.marker $job.batch $cutoff
                if ((Get-CompactJson $group) -cne (Get-CompactJson $fresh)) { throw 'Task changed' }
                # Check all open handles before touching the first file.
                $locks=[Collections.Generic.List[IO.FileStream]]::new()
                try {
                    foreach ($item in $group.items) {
                        if (!$item.directory) { $locks.Add([IO.File]::Open($item.path,'Open','Read','None')) }
                    }
                } finally { foreach ($lock in $locks) { $lock.Dispose() } }
                if (!$Preview) {
                    Remove-ApprovedSnapshot $folder $group.items
                    if (!$job.batch) { Remove-ApprovedSnapshot $folder @($group.receipt) }
                }
                $stats.groups++
                $label=if ($job.batch) { '_scratch/'+$job.batch } else { [IO.Path]::GetFileName($job.marker) }
                $stats.retired+=($task.Name+'/'+$label)
                foreach ($item in $group.items) {
                    if (!$item.directory) { $stats.files++; $stats.bytes+=$item.bytes }
                }
                Write-Host ("{0} {1} ({2} items)" -f $(if ($Preview) {'Candidate'} else {'Removed'}),$stats.retired[-1],$group.items.Count)
            } catch { $stats.skipped++; Write-Warning "Keeping remaining task files in $folder : $_" }
            finally { foreach ($handle in $handles) { $handle.Dispose() } }
        }
    }
    return $stats
}
