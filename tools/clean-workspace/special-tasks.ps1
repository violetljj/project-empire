# Opt-in per task. A watch covers only NEW subdirectories in _scratch.
# Mixed files outside the watched batches need an immutable, exact list.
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

function Test-TaskIntermediate([string]$Name,[switch]$Discard) {
    if (Test-ProtectedScratch $Name) { return $false }
    if ($Name -match '(^|/)(\.|masters?(/|$)|source(s)?(/|$)|player(/|$)|evidence(/|$)|final(/|$)|(?:failed|failure|error|witness|cover|poster|final|report)([-._]|$))') { return $false }
    return ($Discard -and $Name -match '^discard/.*\.np[yz]$') -or
        $Name -match '\.(png|webp|jpg|jpeg|exr|bmp|mp4|webm|wav|ogg|log|csv|tmp|bin|dat|raw|jsonl|tsv)$'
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

# The VAT exporter embeds the three baked PNGs unchanged (form-guard/field.py).
# Compare the actual image views, not filenames or a byte sequence anywhere in a GLB.
function Get-BakedImageHashes([string]$Path) {
    $bytes=[IO.File]::ReadAllBytes($Path)
    if ($bytes.Length -lt 28 -or [BitConverter]::ToUInt32($bytes,0) -ne 0x46546c67 -or
        [BitConverter]::ToUInt32($bytes,4) -ne 2 -or [BitConverter]::ToUInt32($bytes,8) -ne $bytes.Length -or
        [BitConverter]::ToUInt32($bytes,16) -ne 0x4e4f534a) { return }
    $length=[BitConverter]::ToUInt32($bytes,12)
    $bin=28L+$length
    if ($bin -gt $bytes.Length -or [BitConverter]::ToUInt32($bytes,$bin-4) -ne 0x004e4942 -or
        [BitConverter]::ToUInt32($bytes,$bin-8) -ne $bytes.Length-$bin) { return }
    $doc=ConvertFrom-Json -AsHashtable -InputObject ([Text.Encoding]::UTF8.GetString($bytes,20,$length))
    if ($doc.buffers.Count -ne 1 -or $doc.buffers[0].uri) { return }
    $sha=[Security.Cryptography.SHA256]::Create()
    try {
        foreach ($image in $doc.images) {
            if ($image.uri -or $image.mimeType -cne 'image/png' -or $image.bufferView -isnot [long] -or
                $image.bufferView -lt 0 -or $image.bufferView -ge $doc.bufferViews.Count) { continue }
            $view=$doc.bufferViews[$image.bufferView]
            $offset=[long]$view.byteOffset
            $size=[long]$view.byteLength
            if ($view.buffer -ne 0 -or $offset -lt 0 -or $size -le 0 -or
                $offset+$size -gt $doc.buffers[0].byteLength -or $bin+$offset+$size -gt $bytes.Length) { continue }
            [Convert]::ToHexString($sha.ComputeHash($bytes,$bin+$offset,$size))
        }
    } finally { $sha.Dispose() }
}

function Select-MixedScratch([string]$Folder,[string]$Path,[object[]]$Tree) {
    $workspace=[IO.Directory]::GetParent($Folder).Parent.FullName
    $published=Join-Path $workspace 'packages/assets-gen/blender/v2/authoring/desktop'
    $selected=[Collections.Generic.List[object]]::new()
    $proofs=@()
    $textures=@()
    $images=[Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($item in $Tree) {
        $rel=[IO.Path]::GetRelativePath($Path,$item.path).Replace('\','/')
        # Do not weaken the batch veto for a nested keep, save or failure.
        if ($rel -match '(^|/)(\.keep|\.git|\.completed\.json|run\.failed|saves)(/|$)|(^|/)(failed|failure|error)([-._]|$)|\.(save|empiresave|empirereview|replay|key)$') { return }
        if ($item.directory) { continue }
        if ($rel -cmatch '^issued/desktop/(v2_[a-z0-9_]+\.glb|vat/v2_[a-z0-9_]+/(positions|normals)\.png)$') {
            $copy=Join-Path $published $Matches[1]
            # Earlier iterations can differ from today's authoring copy. Their
            # baked images are still recoverable from the GLB we keep in place.
            if ($rel.EndsWith('.glb')) {
                foreach ($hash in (Get-BakedImageHashes $item.path)) { $null=$images.Add($hash) }
            }
            if (!(Get-PlainItem $workspace $copy)) { continue }
            $peer=Read-Snapshot $workspace $copy -Content
            if (!$peer.bytes -or $peer.sha256 -cne $item.sha256) { continue }
            # Only generated exports with a byte-identical authoring copy.
            $proofs+=$peer
            $selected.Add($item)
        } elseif ($rel -cmatch '^[A-Za-z0-9_]+-(color|normal|surface)\.png$') {
            $textures+=$item
        } elseif (($rel -match '^discard/' -and (Test-TaskIntermediate $rel -Discard)) -or
            $rel -match '^(frames/)?frame[-_]?[0-9]+\.(png|jpg|webp|exr)$') {
            $selected.Add($item)
        }
    }
    foreach ($texture in $textures) {
        if ($images.Contains($texture.sha256)) { $selected.Add($texture) }
    }
    if (!$selected.Count) { return }
    # Keep the rest of the tree in the second snapshot and lock check, never in the delete list.
    return @{items=$selected.ToArray(); proofs=$proofs}
}

function Read-SpecialGroup([string]$Folder,[string]$Marker,[string]$Batch,[datetime]$Cutoff) {
    if (Test-TaskBlock $Folder $Folder) { return }
    $receipt=Read-Snapshot $Folder $Marker -Content
    if ($receipt.directory -or $receipt.bytes -gt 2MB -or $receipt.modified -gt $Cutoff.Ticks -or $receipt.created -gt $Cutoff.Ticks) { return }
    $data=ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($Marker))
    if ($data.version -ne 1 -or $data.task -cne [IO.Path]::GetFileName($Folder) -or $data.final -isnot [array]) { return }
    $proofs=@(Read-SpecialProofs $Folder $data.final $data.retire)
    if (@($proofs | Where-Object { $_.modified -gt $Cutoff.Ticks -or $_.created -gt $Cutoff.Ticks }).Count) { return }
    $mixed=$false
    $tree=@()
    if ($Batch) {
        if ($data.kind -cne 'watch-new-batches' -or $data.retire -or $Batch -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9_-]*$') { return }
        $scratch=Join-Path $Folder '_scratch'
        $path=Join-Path $scratch $Batch
        if (!(Test-TaskIntermediate "$Batch/check.tmp")) { return }
        $dir=Get-PlainItem $Folder $path
        if (!$dir.PSIsContainer -or $dir.CreationTimeUtc.Ticks -lt $receipt.created -or
            (Get-PlainItem $Folder "$scratch\.completed.json") -or (Test-TaskBlock $Folder $path)) { return }
        # Require a real publication after this batch, never just an old final.
        $published=$proofs[0].modified
        $tree=@(Read-TreeSnapshot $Folder $path)
        $count=0
        foreach ($entry in $tree) {
            if ($entry.modified -gt $published -or $entry.created -gt $published) { return }
            $name=[IO.Path]::GetRelativePath($scratch,$entry.path).Replace('\','/')
            if ($entry.directory) {
                # Even a PNG-only VAT stage must prove identity with published data.
                if ($name -eq "$Batch/issued" -or !(Test-TaskIntermediate "$name/check.tmp")) { $mixed=$true }
            } else {
                if (!(Test-TaskIntermediate $name)) { $mixed=$true }
                $count++
            }
        }
        if (!$count) { return }
        if ($mixed) {
            $selection=Select-MixedScratch $Folder $path $tree
            if (!$selection) { return }
            $items=$selection.items
            $proofs+=$selection.proofs
        } else { $items=$tree }
    } else {
        if ($data.kind -cne 'exact-intermediates' -or $data.retire -isnot [array]) { return }
        Assert-SeparateFinals $Folder $data.final $data.retire $Marker
        $items=@(Read-NamedIntermediates $Folder $data.retire)
        if ($data.digest -cne (Get-Digest (Get-CompactJson @($proofs,$items)))) { return }
        if (@($items | Where-Object { $_.modified -gt $Cutoff.Ticks -or $_.created -gt $Cutoff.Ticks }).Count) { return }
    }
    $result=[ordered]@{proofs=$proofs; items=$items; receipt=$receipt; mixed=$mixed}
    if ($mixed) { $result.tree=$tree }
    return $result
}

function Invoke-SpecialTasks([string]$Workspace,[switch]$Preview,[datetime]$Now=[datetime]::UtcNow) {
    $stats=[ordered]@{groups=0; files=0; bytes=0L; skipped=0; watches=0; retired=@(); partial=[Collections.Generic.List[string]]::new()}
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
                    $check=if ($group.mixed) { $group.tree } else { $group.items }
                    foreach ($item in $check) {
                        if (!$item.directory) { $locks.Add([IO.File]::Open($item.path,'Open','Read','None')) }
                    }
                } finally { foreach ($lock in $locks) { $lock.Dispose() } }
                if ($group.mixed) {
                    # If an older export is the only copy backing a loose PNG,
                    # keep it immutable through removal just like a published peer.
                    foreach ($entry in $group.tree) {
                        if ($entry.path -notmatch '\\issued\\desktop\\v2_[a-z0-9_]+\.glb$' -or
                            $entry.path -in $group.items.path) { continue }
                        $handle=[IO.File]::Open($entry.path,'Open','Read','Read')
                        $handles.Add($handle)
                        if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($handle)) -cne $entry.sha256) {
                            throw 'Retained model changed'
                        }
                    }
                }
                if (!$Preview) {
                    Remove-ApprovedSnapshot $folder $group.items
                    if (!$job.batch) { Remove-ApprovedSnapshot $folder @($group.receipt) }
                }
                $stats.groups++
                $label=if ($job.batch) { '_scratch/'+$job.batch } else { [IO.Path]::GetFileName($job.marker) }
                $id=$task.Name+'/'+$label
                if ($group.mixed) {
                    foreach ($item in $group.items) {
                        $stats.partial.Add($task.Name+'/'+[IO.Path]::GetRelativePath($folder,$item.path).Replace('\','/'))
                    }
                } else { $stats.retired+=$id }
                foreach ($item in $group.items) {
                    if (!$item.directory) { $stats.files++; $stats.bytes+=$item.bytes }
                }
                Write-Host ("{0} {1} ({2} items, mixed={3})" -f $(if ($Preview) {'Candidate'} else {'Removed'}),$id,$group.items.Count,$group.mixed)
            } catch { $stats.skipped++; Write-Warning "Keeping remaining task files in $folder : $_" }
            finally { foreach ($handle in $handles) { $handle.Dispose() } }
        }
    }
    return $stats
}
