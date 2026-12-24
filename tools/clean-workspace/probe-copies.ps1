# Retire only transport copies. The canonical QA image stays in its immutable
# report directory; JSON strings never become arbitrary deletion paths.
function Invoke-ProbeCopies([string]$Workspace, [switch]$Preview) {
    $root = Join-Path $Workspace 'tmp/desktop-runs'
    $out = Join-Path $Workspace 'tools/qa-desktop/out'
    $stats = [ordered]@{ files=0; bytes=0L; skipped=0 }
    if (!(Get-PlainItem $Workspace $root).PSIsContainer -or !(Get-PlainItem $Workspace $out).PSIsContainer) { return $stats }
    $cutoff = [datetime]::UtcNow.AddHours(-12)
    $processes = @(Get-RunningProcesses)
    foreach ($folder in [IO.Directory]::EnumerateDirectories($out)) {
        $id = [IO.Path]::GetFileName($folder)
        if ($id -cnotmatch '^[a-f0-9]{32}$') { continue }
        try {
            $file = Get-PlainItem $Workspace (Join-Path $folder 'report.json')
            if (!$file -or $file.LastWriteTimeUtc -gt $cutoff -or $file.Length -gt 8MB -or $file.LinkType) { continue }
            $report = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($file.FullName))
            if ($report.schemaVersion -ne 2 -or $report.passed -isnot [bool] -or !$report.passed -or
                $report.artifactsDirectory -cne $id -or !$report.finishedAt) { continue }
            foreach ($session in $report.sessions) {
                $scene = $session.scene
                if ($scene -isnot [string] -or $scene -cnotin 'opening','economy','battle','town','fog') { continue }
                $launch = $session.probe[0]
                if ($launch.command -cne 'launch' -or !$launch.ok -or $launch.run -isnot [string] -or
                    $launch.run -cnotmatch '^[0-9a-f]{32}$') { continue }
                $run = Join-Path $root $launch.run
                if (![IO.File]::Exists((Join-Path $run "$scene-1280.png")) -and
                    ![IO.File]::Exists((Join-Path $run "$scene-1920.png"))) { continue }
                if (!(Test-ClosedDesktopRun $root $run $cutoff $processes) -or
                    (Select-String -LiteralPath (Join-Path $run 'game.log') -Pattern '\bERROR\b|panicked at' -CaseSensitive -Quiet)) { continue }
                foreach ($check in $session.checks) {
                    $size = $check.size -join 'x'
                    if ($size -cnotin '1280x720','1920x1080' -or $check.passed -isnot [bool] -or !$check.passed -or
                        $check.screenshot -cne "$scene-$size.png") { continue }
                    $source = Join-Path $run "$scene-$($size.Split('x')[0]).png"
                    $final = Join-Path $folder "$scene-$size.png"
                    $shot = @($session.probe | Where-Object {
                        $_.command -ceq 'shot' -and $_.ok -and $_.run -ceq $launch.run -and $_.path -eq $source
                    })
                    $original = Get-PlainItem $root $source
                    if ($shot.Count -ne 1 -or !$original -or $original.LinkType -or $original.PSIsContainer) { continue }
                    $copy = Read-Snapshot $root $source -Content
                    $image = Get-PlainItem $out $final
                    if (!$image -or $image.PSIsContainer -or $image.LinkType -or $image.Length -ne $copy.bytes -or
                        !$copy.bytes -or $copy.modified -gt $cutoff.Ticks -or $image.LastWriteTimeUtc -gt $cutoff) { continue }
                    # Keep the verified final open against replacement during removal.
                    $handle = [IO.File]::Open($image.FullName,'Open','Read','Read')
                    try {
                        if ([Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($handle)) -ne $copy.sha256) { continue }
                        if (!$Preview) { Remove-ApprovedSnapshot $root @($copy) }
                        Write-Host ("{0} duplicate {1} -> {2}" -f $(if ($Preview) {'Candidate'} else {'Removed'}),$source,$final)
                        $stats.files++
                        $stats.bytes += $copy.bytes
                    } finally { $handle.Dispose() }
                }
            }
        } catch {
            $stats.skipped++
            Write-Warning "Keeping remaining probe copies for $id : $($_.Exception.Message)"
        }
    }
    return $stats
}

# A close worker may have lost a race with image unload. Retry only private
# copies with the same creation and modification ticks as the launch receipt.
function Invoke-OrphanStages([string]$Workspace, [switch]$Preview) {
    $stats = [ordered]@{ files=0; bytes=0L; skipped=0 }
    $root = Join-Path $Workspace 'tmp/desktop-runs'
    $runs = Get-PlainItem $Workspace $root
    if (!$runs.PSIsContainer) { return $stats }
    $cutoff = [datetime]::UtcNow.AddHours(-12)
    $procs = $null
    foreach ($dir in $runs.EnumerateDirectories()) {
        if ($dir.Name -cnotmatch '^[a-f0-9]{32}$' -or ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            $dir.LastWriteTimeUtc -ge $cutoff) { continue }
        $run = $dir.FullName
        try {
            $files = @($dir.EnumerateFiles() | Where-Object Name -CMatch '^(?:empire-client\.exe|bevy_dylib\.dll|std-[0-9a-f]{16}\.dll)$')
            if (!$files.Count) { continue }
            if ($null -eq $procs) { $procs = @(Get-RunningProcesses) }
            if (!(Test-ClosedDesktopRun $root $run $cutoff $procs -WithStage) -or
                (Select-String -LiteralPath (Join-Path $run 'game.log') -Pattern '\bERROR\b|panicked at' -CaseSensitive -Quiet)) { continue }
            $record = Get-PlainItem $root (Join-Path $run 'run.json')
            if ($record.LinkType) { continue }
            $data = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($record.FullName))
            if ($data.run -cne $dir.Name -or $data.staged -isnot [Collections.IDictionary]) { continue }
            foreach ($file in $files) {
                $file = Get-PlainItem $root $file.FullName
                $proof = $data.staged[$file.Name]
                if (!$proof -or $proof.created -ne $file.CreationTimeUtc.Ticks -or $proof.modified -ne $file.LastWriteTimeUtc.Ticks -or
                    $proof.bytes -ne $file.Length -or $file.LinkType -or $file.CreationTimeUtc -ge $cutoff -or
                    $file.LastWriteTimeUtc -ge $cutoff -or @(Get-Item -LiteralPath $file.FullName -Stream * | Where-Object Stream -ne ':$DATA').Count) { continue }
                $size = $file.Length
                Remove-OldTmpDirectory $root $file.FullName @($file) -Preview:$Preview
                Write-Host ("{0} stage {1}" -f $(if ($Preview) {'Candidate'} else {'Removed'}),$file.FullName)
                $stats.files++
                $stats.bytes += $size
            }
        } catch {
            $stats.skipped++
            Write-Warning "Keeping remaining staged files for $run : $($_.Exception.Message)"
        }
    }
    return $stats
}
