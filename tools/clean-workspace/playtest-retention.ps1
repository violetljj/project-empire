# Only unlisted automatic screenshots, never an arbitrary path from JSON.
$playtestShots = @(
    'market(-first)?|foundation|mixed|diagnostics|glossary|opening|inactive|renewed-gesture|before-loss'
    'accepted-(jump|return)|exchange-(open|signed)|convoy(-break|-protected|-result)?|layers-(filter|proposal)'
    'archive-(defeat|original|practice|second-chance|rewound)|settings-(camera|keys|mix)'
    'trade-(chooser|frontier-[01]|loaded|paid|site|station)|(lesson|trade-opening)-(crown|next|selected|start|timber)'
    'field-(aim|march|selected|no_attack|staggered|stand_ground)'
)
$playtestShotPattern = [regex]::new('\A(?:'+($playtestShots -join '|')+')\.png\z')

function Get-PlaytestPins([string]$Workspace) {
    # Check delivery pages, manifests and QA links, not just the producer's JSON.
    # Stream large self-contained HTML files with overlap across chunk boundaries.
    $pins = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $pending = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $play = Join-Path $Workspace 'tmp/desktop-playtest'
    $inventory = Join-Path $Workspace 'tmp/empire-all-1221/scope38.json'
    $links = [regex]::new('(?i)(?:desktop-playtest(?:[/\\]|%2f|%5c|&#47;)+([0-9a-f]{32})|(?<![a-f0-9])([0-9a-f]{32})(?=[/\\]+[\w.-]+\.png))')
    $buffer = [char[]]::new(131072)
    foreach ($path in 'tmp','docs','dist','tools/qa-desktop/out') {
        $root = Get-PlainItem $Workspace (Join-Path $Workspace $path)
        if ($root.PSIsContainer) { $pending.Push($root) }
    }
    while ($pending.Count) {
        foreach ($entry in $pending.Pop().EnumerateFileSystemInfos()) {
            if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
            if ($entry -is [IO.DirectoryInfo]) {
                if ($entry.Name -notin '.git','node_modules','EBWebView') { $pending.Push($entry) }
                continue
            }
            if ($entry.Extension -notin '.html','.htm','.md','.js','.mjs','.css','.cmd','.json','.txt','.ps1') { continue }
            $local = $entry.FullName.StartsWith("$play\",[StringComparison]::OrdinalIgnoreCase)
            # The old WizTree dump lists every filename, not dependencies.
            # A replacement or edited manifest at the same path is not exempt.
            if ($entry.FullName -eq $inventory -and (Get-FileHash -LiteralPath $inventory).Hash -ceq
                '1BE5FD7D14B028A9A151952685488E292F04A85D86CBDC2333AA416F8F376E7F') { continue }
            if ($local -and $entry.Name -notin 'report.json','player-settings.json','graphics.txt') {
                $null = $pins.Add($entry.FullName.Substring($play.Length+1).Split('\')[0])
            }
            $reader = [IO.StreamReader]::new($entry.FullName,[Text.Encoding]::UTF8,$true,[math]::Clamp([long]$entry.Length,4096L,131072L))
            try {
                $tail = ''
                while (($length = $reader.ReadBlock($buffer,0,$buffer.Length)) -gt 0) {
                    $text = $tail + [string]::new($buffer,0,$length)
                    $hasImage = $text.Contains('.png',[StringComparison]::OrdinalIgnoreCase)
                    if ($local -or $hasImage -or $text.Contains('desktop-playtest',[StringComparison]::OrdinalIgnoreCase)) {
                        foreach ($match in $links.Matches($text)) {
                            $id = $match.Groups[1].Value + $match.Groups[2].Value
                            if ($entry.FullName -ne "$play\$id\report.json") { $null = $pins.Add($id) }
                        }
                        # Field notes sometimes list the batch and caption separately.
                        if ($hasImage -and $entry.Extension -in '.md','.txt') {
                            foreach ($line in $text.Split([char]10)) {
                                if (!$line.Contains('.png',[StringComparison]::OrdinalIgnoreCase)) { continue }
                                foreach ($match in [regex]::Matches($line,'(?i)(?<![a-f0-9])[a-f0-9]{32}(?![a-f0-9])')) {
                                    $null = $pins.Add($match.Value)
                                }
                            }
                        }
                    }
                    $tail = $text.Substring([math]::Max(0,$text.Length-4096))
                }
            } finally { $reader.Dispose() }
        }
    }
    return ,$pins
}

function Read-PassedPlaytest([string]$Root, [string]$Path) {
    $id = [IO.Path]::GetFileName($Path)
    if ($id -cnotmatch '^[a-f0-9]{32}$') { return }
    $file = Get-PlainItem $Root (Join-Path $Path 'report.json')
    if (!$file -or $file.LinkType -or $file.Length -gt 8MB -or $file.PSIsContainer) { return }
    $text = [IO.File]::ReadAllText($file.FullName)
    $r = ConvertFrom-Json -AsHashtable -InputObject $text -DateKind Utc
    if ($r.schema -ne 1 -or $r.id -cne $id -or $r.passed -isnot [bool] -or !$r.passed -or
        $r.binarySha256 -notmatch '^[a-f0-9]{64}$' -or $r.scope -cnotin 'full','focused' -or
        $r.startedAt -isnot [datetime] -or $r.finishedAt -isnot [datetime] -or $r.startedAt -ge $r.finishedAt -or
        [math]::Abs(($file.LastWriteTimeUtc-$r.finishedAt).TotalSeconds) -gt 60 -or
        $r.expected -isnot [array] -or !$r.expected.Count -or $r.steps.Count -ne $r.expected.Count) { return }
    for ($i=0; $i -lt $r.expected.Count; $i++) {
        if ($r.expected[$i] -cnotmatch '^[a-z0-9-]+$' -or $r.steps[$i].id -cne $r.expected[$i] -or
            $r.steps[$i].status -cne 'PASS') { return }
    }
    foreach ($marker in '.git','run.failed') {
        if (Get-PlainItem $Root (Join-Path $Path $marker)) { return }
    }
    return [pscustomobject]@{path=$Path; id=$id; key=$r.scope+':'+($r.expected -join ',')
        start=$r.startedAt; finish=$r.finishedAt; file=$file; text=$text}
}

function Test-PlaytestShot($Batch, [IO.FileInfo]$File) {
    if (!$File -or !$File.Exists -or $File.LinkType -or $File.Length -lt 24 -or
        $File.CreationTimeUtc -lt $Batch.start -or $File.LastWriteTimeUtc -lt $Batch.start -or
        $File.CreationTimeUtc -gt $Batch.file.LastWriteTimeUtc -or $File.LastWriteTimeUtc -gt $Batch.file.LastWriteTimeUtc) { return $false }
    $stream = $File.OpenRead()
    try {
        $header = [byte[]]::new(16)
        $stream.ReadExactly($header,0,16)
        return [Convert]::ToHexString($header) -ceq '89504E470D0A1A0A0000000D49484452'
    } finally { $stream.Dispose() }
}

function Invoke-PlaytestRetention([string]$Workspace, [switch]$Preview, [string[]]$Protected = @()) {
    $root = Join-Path $Workspace 'tmp/desktop-playtest'
    # Prior pins can only add protection. Never infer that a file is unreferenced
    # from a previous scan, even if the batch and report did not change.
    $stats = [ordered]@{batches=0; files=0; bytes=0L; skipped=0; pinned=@()}
    if (!(Get-PlainItem $Workspace $root).PSIsContainer -or (Get-PlainItem $Workspace "$root\.keep")) { return $stats }
    $cutoff = [datetime]::UtcNow.AddHours(-24)
    $batches = foreach ($folder in [IO.Directory]::EnumerateDirectories($root)) {
        try { Read-PassedPlaytest $root $folder } catch { $stats.skipped++; Write-Verbose $_ }
    }
    $pins = $null
    $procs = $null
    foreach ($group in ($batches | Group-Object key)) {
        if ($group.Count -lt 2) { continue }
        $ordered = @($group.Group | Sort-Object finish -Descending)
        $last = $ordered[0]
        foreach ($batch in $ordered[1..($ordered.Count-1)]) {
            if ($batch.finish -ge $cutoff -or $batch.finish -ge $last.start -or $batch.file.LastWriteTimeUtc -ge $cutoff) { continue }
            $held = [Collections.Generic.List[IO.FileStream]]::new()
            try {
                $dir = Get-PlainItem $root $batch.path
                if (!$dir -or $dir.LastWriteTimeUtc -ge $cutoff -or (Get-PlainItem $root "$dir\.keep")) { continue }
                $shots = @($dir.EnumerateFiles('*.png') | Where-Object {
                    $playtestShotPattern.IsMatch($_.Name) -and !$batch.text.Contains($_.Name,[StringComparison]::OrdinalIgnoreCase)
                })
                if (!$shots.Count) { continue }
                if ($batch.id -in $Protected) { $stats.pinned += $batch.id; continue }
                if (!($shots | Where-Object { [IO.File]::Exists((Join-Path $last.path $_.Name)) } | Select-Object -First 1)) { continue }
                if ($null -eq $pins) {
                    try { $pins = Get-PlaytestPins $Workspace }
                    catch { Write-Warning "Playtest link check incomplete: $_"; $stats.skipped++; return $stats }
                }
                if ($pins.Contains($batch.id)) { $stats.pinned += $batch.id; continue }
                if ($null -eq $procs -or [datetime]::UtcNow -gt $refresh) {
                    $procs = @(Get-RunningProcesses)
                    $refresh = [datetime]::UtcNow.AddSeconds(20)
                }
                if (Test-ProcessReferences $procs $dir.FullName) { continue }
                foreach ($proof in $last,$batch) {
                    $report = (Get-PlainItem $root $proof.file.FullName).FullName
                    $held.Add([IO.File]::Open($report,'Open','Read','Read'))
                    if ([IO.File]::ReadAllText($report) -cne $proof.text) { throw 'Playtest report changed' }
                }
                $retired = 0
                foreach ($shot in $shots) {
                    $final = Get-PlainItem $root (Join-Path $last.path $shot.Name)
                    if (!$final -or $final.PSIsContainer -or !(Test-PlaytestShot $last $final) -or
                        !(Test-PlaytestShot $batch $shot)) { continue }
                    $held.Add([IO.File]::Open($final.FullName,'Open','Read','Read'))
                    $snapshot = Read-Snapshot $root $shot.FullName -Content
                    if ($snapshot.created -ne $shot.CreationTimeUtc.Ticks -or $snapshot.modified -ne $shot.LastWriteTimeUtc.Ticks -or
                        (Get-PlainItem $root "$dir\.keep") -or (Get-PlainItem $root "$dir\run.failed")) { break }
                    if (!$Preview) { Remove-ApprovedSnapshot $root @($snapshot) }
                    Write-Host ("{0} superseded {1} ({2}) -> {3}" -f $(if ($Preview) {'Candidate'} else {'Removed'}),$snapshot.path,$snapshot.sha256,$last.id)
                    $stats.files++
                    $stats.bytes += $snapshot.bytes
                    $retired++
                }
                if ($retired) { $stats.batches++ }
            } catch {
                $stats.skipped++
                Write-Warning "Keeping remaining playtest images for $($batch.id): $_"
            } finally { foreach ($stream in $held) { $stream.Dispose() } }
        }
    }
    return $stats
}
