# node tools/job-lock/cli.mjs run --name test-tmp -- pwsh -NoProfile -File tools/clean-workspace/tmp-policy.tests.ps1
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'tmp-policy.ps1')
. (Join-Path $PSScriptRoot 'probe-copies.ps1')
. (Join-Path $PSScriptRoot 'stale.ps1')

$repo = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$base = Join-Path $repo 'tmp'
$workspace = Join-Path $base ('test-tmp-policy-' + [guid]::NewGuid().ToString('N'))
$cache = 'webview/EBWebView/Default/GPUCache'
$link = $null
$held = $null
function Write-TmpFixture([string]$Path, [string]$Text = 'fixture') {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
    [IO.File]::WriteAllText($Path, $Text)
}
function New-ProbeFixture([int]$Number) {
    $id = $Number.ToString('x32')
    $run = Join-Path $workspace "tmp/desktop-runs/$id"
    $log = Join-Path $run 'game.log'
    Write-TmpFixture $log
    Write-TmpFixture (Join-Path $run 'run.json') (Get-CompactJson @{run=$id; pid=$Number; hwnd=42; log=$log})
    Write-TmpFixture (Join-Path $run "$cache/data_1")
    return $run
}
function Assert-Tmp([bool]$Check, [string]$Message) { if (-not $Check) { throw $Message } }
function Get-RunningProcesses {
    [pscustomobject]@{ ProcessId=2; ParentProcessId=0; CommandLine='empire-client' }
    [pscustomobject]@{ ProcessId=99; ParentProcessId=0; CommandLine="webview --user-data-dir=$referenced\webview" }
}
try {
    $null = Get-PlainItem $repo $base
    $closed = New-ProbeFixture 1
    $alive = New-ProbeFixture 2
    $referenced = New-ProbeFixture 3
    $recent = New-ProbeFixture 4
    $locked = New-ProbeFixture 5
    $foreign = New-ProbeFixture 6
    $unknown = New-ProbeFixture 7
    $linked = New-ProbeFixture 8
    $streamed = New-ProbeFixture 9
    $shared = New-ProbeFixture 10
    $failed = New-ProbeFixture 11
    $stage = New-ProbeFixture 12
    $client = Join-Path $stage 'empire-client.exe'
    $dll = Join-Path $stage 'bevy_dylib.dll'
    Write-TmpFixture $client
    Write-TmpFixture $dll
    $metrics = 'webview/EBWebView/BrowserMetrics/BrowserMetrics-ACDF-0073.pma'
    Write-TmpFixture (Join-Path $closed $metrics)
    Write-TmpFixture (Join-Path $failed $metrics)
    Write-TmpFixture (Join-Path $failed 'run.failed')
    $download = 'webview/EBWebView/SmartScreen/RemoteData'
    Write-TmpFixture (Join-Path $closed "$download/topTraffic_123")
    Write-TmpFixture (Join-Path $closed 'webview/EBWebView/component_crx_cache/metadata.json')
    Write-TmpFixture (Join-Path $closed 'webview/EBWebView/Subresource Filter/Indexed Rules/38/2026.12.11.3/Ruleset Data')
    Write-TmpFixture (Join-Path $unknown "$download/topTraffic_123")
    Set-Content -LiteralPath (Join-Path $streamed "$cache/data_1") -Stream note -Value 'not a cache'
    $null = New-Item -ItemType HardLink -Path (Join-Path $shared "$cache/data_2") -Target (Join-Path $shared "$cache/data_1")
    $proof = @(
        (Join-Path $unknown "$download/notes.txt"),
        (Join-Path $workspace 'tmp/worktree-salvage/changes.patch'),
        (Join-Path $workspace 'tmp/unknown/asset.blend'),
        (Join-Path $closed 'capture.png'),
        (Join-Path $closed 'webview/EBWebView/Default/Local Storage/data_1'),
        (Join-Path $unknown "$cache/notes.txt")
    )
    foreach ($path in $proof) { Write-TmpFixture $path }
    Write-TmpFixture (Join-Path $foreign 'run.json') '{"run":"another-run"}'
    Write-TmpFixture (Join-Path $closed 'webview/EBWebView/Default/Code Cache/js/index-dir/the-real-index')
    Write-TmpFixture (Join-Path $locked "$cache/index")
    $link = Join-Path $linked "$cache/js"
    $null = New-Item -Path $link -ItemType Junction -Target (Join-Path $workspace 'tmp/unknown')
    # The junction is an ancestor here, not just the final directory entry.
    $rejected = $false
    try { $null = Get-PlainItem $workspace (Join-Path $link 'asset.blend') }
    catch { if ($_.Exception.Message -notlike 'Reparse point:*') { throw }; $rejected = $true }
    Assert-Tmp $rejected 'A nested junction escaped the ancestor walk.'
    Assert-Tmp ($null -eq (Get-PlainItem $workspace (Join-Path $workspace 'absent/parent/file'))) 'Missing parent not recognized.'
    $old = [datetime]::UtcNow.AddHours(-72)
    $qa = Join-Path $workspace ('tools/qa-desktop/out/' + ('f' * 32))
    $duplicate = Join-Path $closed 'town-1280.png'
    $changed = Join-Path $closed 'town-1920.png'
    $final = Join-Path $qa 'town-1280x720.png'
    Write-TmpFixture $duplicate
    Write-TmpFixture $final
    Write-TmpFixture $changed
    Write-TmpFixture (Join-Path $qa 'town-1920x1080.png') 'changed'
    $runId = [IO.Path]::GetFileName($closed)
    $session = @{scene='town'; probe=@(
        @{command='launch';ok=$true;run=$runId},
        @{command='shot';ok=$true;run=$runId;path=$duplicate},
        @{command='shot';ok=$true;run=$runId;path=$changed}
    );checks=@(
        @{size=@(1280,720);screenshot='town-1280x720.png';passed=$true},
        @{size=@(1920,1080);screenshot='town-1920x1080.png';passed=$true}
    )}
    $report = @{schemaVersion=2;artifactsDirectory=('f'*32);passed=$true;finishedAt='done';sessions=@($session)}
    Write-TmpFixture (Join-Path $qa 'report.json') (Get-CompactJson $report)
    foreach ($item in Get-ChildItem -LiteralPath $workspace -Recurse -Force) {
        if (-not $item.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { $item.LastWriteTimeUtc = $old }
    }
    [IO.File]::SetLastWriteTimeUtc((Join-Path $recent "$cache/data_1"), [datetime]::UtcNow)
    foreach ($p in $client,$dll) { [IO.File]::SetCreationTimeUtc($p,$old) }
    $receipt = Join-Path $stage 'run.json'
    $rec = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($receipt))
    $rec.staged = @{}
    foreach ($p in $client,$dll) {
        $entry = Get-Item -LiteralPath $p
        $rec.staged[$entry.Name] = @{created=$entry.CreationTimeUtc.Ticks;modified=$entry.LastWriteTimeUtc.Ticks;bytes=$entry.Length}
    }
    $rec.staged['bevy_dylib.dll'].bytes++
    Write-TmpFixture $receipt (Get-CompactJson $rec)
    [IO.File]::SetLastWriteTimeUtc($receipt,$old)
    $held = [IO.File]::Open((Join-Path $locked "$cache/index"), 'Open', 'Read', 'None')
    $plan = Invoke-TmpPolicy $workspace -Preview
    Assert-Tmp ($plan.groups -eq 6 -and $plan.files -eq 6 -and (Test-Path -LiteralPath (Join-Path $closed $cache))) 'Preview selected unexpected caches.'
    $done = Invoke-TmpPolicy $workspace
    Assert-Tmp ($done.groups -eq $plan.groups -and $done.bytes -eq $plan.bytes) 'Apply differs from preview.'
    Assert-Tmp (-not (Test-Path -LiteralPath (Join-Path $closed $cache))) 'Cache still exists.'
    Assert-Tmp (!(Test-Path -LiteralPath (Join-Path $closed $metrics))) 'BrowserMetrics left behind'
    Assert-Tmp (Test-Path -LiteralPath (Join-Path $failed $metrics)) 'Failed run lost BrowserMetrics'
    foreach ($run in $alive,$referenced,$recent,$locked,$foreign,$unknown,$linked,$streamed,$shared,$failed) {
        Assert-Tmp (Test-Path -LiteralPath (Join-Path $run "$cache/data_1")) "Unproven cache was changed: $run"
    }
    foreach ($path in $proof + @((Join-Path $closed 'run.json'), (Join-Path $closed 'game.log'))) {
        Assert-Tmp (Test-Path -LiteralPath $path) "Evidence disappeared: $path"
    }
    $held.Dispose(); $held = $null
    Assert-Tmp ((Invoke-TmpPolicy $workspace).groups -eq 1) 'Released cache did not become eligible.'
    Assert-Tmp ((Invoke-TmpPolicy $workspace).groups -eq 0) 'Repeat cleanup did not settle.'
    Assert-Tmp ((Invoke-ProbeCopies $workspace -Preview).files -eq 1 -and (Test-Path -LiteralPath $duplicate)) 'Incorrect copy preview.'
    Assert-Tmp ((Invoke-ProbeCopies $workspace).files -eq 1 -and !(Test-Path -LiteralPath $duplicate)) 'Failed to remove verified copy.'
    Assert-Tmp ((Test-Path -LiteralPath $changed) -and (Test-Path -LiteralPath $final) -and
        (Invoke-ProbeCopies $workspace).files -eq 0) 'Changed screenshot or final affected.'
    Assert-Tmp ((Invoke-OrphanStages $workspace -Preview).files -eq 1 -and (Test-Path -LiteralPath $client)) 'Stage preview incorrect.'
    Assert-Tmp ((Invoke-OrphanStages $workspace).files -eq 1 -and !(Test-Path -LiteralPath $client) -and
        (Test-Path -LiteralPath $dll)) 'Stage receipt ignored.'
    $task = Join-Path $workspace 'tmp/delivery'
    $image = Join-Path $task 'final.html'
    $raw = Join-Path $task '_scratch/frame.png'
    Write-TmpFixture $image
    Write-TmpFixture $raw
    $seal = @{id='_scratch'; kind='empire-disposable-scratch'; version=1; ownerPid=8888888
        final='final.html'; finalSha256=(Get-FileHash -LiteralPath $image).Hash
        files=@{'frame.png'=(Get-FileHash -LiteralPath $raw).Hash}}
    Write-TmpFixture (Join-Path $task '_scratch/.completed.json') (Get-CompactJson $seal)
    Assert-Tmp ((Invoke-FinishedScratch $workspace -Preview -TmpOnly).groups -eq 0) 'Recent task selected.'
    foreach ($entry in Get-ChildItem -LiteralPath $task -Recurse -Force) { $entry.LastWriteTimeUtc = $old }
    Write-TmpFixture $image 'changed'
    [IO.File]::SetLastWriteTimeUtc($image,$old)
    Assert-Tmp ((Invoke-FinishedScratch $workspace -TmpOnly).groups -eq 0) 'Changed final ignored.'
    Write-TmpFixture $image
    [IO.File]::SetLastWriteTimeUtc($image,$old)
    Assert-Tmp ((Invoke-FinishedScratch $workspace -Preview -TmpOnly).groups -eq 1 -and (Test-Path -LiteralPath $raw)) 'Scratch preview incorrect.'
    Assert-Tmp ((Invoke-FinishedScratch $workspace -TmpOnly).groups -eq 1 -and !(Test-Path -LiteralPath $raw) -and
        (Test-Path -LiteralPath $image)) 'Wrong delivery removed.'
    Write-Host 'PASS closed probe caches, age, live processes, locks, links, evidence retention and idempotence.'
} finally {
    if ($held) { $held.Dispose() }
    if ($link -and (Test-Path -LiteralPath $link)) { Remove-Item -LiteralPath $link }
    if (Get-PlainItem $base $workspace) {
        $path = (Resolve-Path -LiteralPath $workspace).ProviderPath
        if ($path -ne $workspace -or -not (Test-Within $base $path) -or
            (Get-ChildItem -LiteralPath $path -Recurse -Force -Attributes ReparsePoint)) { throw 'Unsafe fixture teardown.' }
        Remove-Item -LiteralPath $path -Recurse
        if (Test-Path -LiteralPath $path) { throw 'Fixture still exists.' }
    }
}
