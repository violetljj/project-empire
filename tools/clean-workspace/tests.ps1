$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'target.ps1')
. (Join-Path $PSScriptRoot 'stale.ps1')

function Assert-True([bool]$Condition, [string]$Description) {
    if (-not $Condition) { throw "Assertion failed: $Description" }
}

function Expect-Error([scriptblock]$Action, [string]$Pattern) {
    try { & $Action | Out-Null }
    catch {
        if ($Pattern -and $_.Exception.Message -notmatch $Pattern) { throw }
        return
    }
    throw "Expected rejection: $Pattern"
}

$tempBase = Get-AbsolutePath ([IO.Path]::GetTempPath())
$testRoot = Join-Path $tempBase ('empire-clean-test-' + [Guid]::NewGuid().ToString('N'))
[void][IO.Directory]::CreateDirectory($testRoot)
$workspace = Join-Path $testRoot 'workspace'
$target = Join-Path $workspace 'target'
$junction = $null

function New-Path([string]$Relative, [string]$Text = 'fixture') {
    $path = Get-AbsolutePath (Join-Path $workspace $Relative)
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
    [IO.File]::WriteAllText($path, $Text)
    return $path
}

function Artifact([string]$Name, [string[]]$Paths, [string]$Kind = 'lib', [bool]$Test = $false, [string]$Executable = '') {
    $crate = $Name -replace '_', '-'
    return @{ reason = 'compiler-artifact'; package_id = "fixture#$Name@0.1.0"; manifest_path = (Join-Path $workspace "crates/$crate/Cargo.toml");
        target = @{ name = $Name; kind = @($Kind) }; profile = @{ test = $Test }; fresh = $true; filenames = $Paths; executable = $Executable;
        features = if ($Name -eq 'empire-client') { @('default', 'desktop-dev', 'webview2-hud') } else { @() } }
}

function New-Log([string]$Name, [object[]]$Rows, [bool]$Success = $true) {
    $jsonLines = @($Rows + @{ reason = 'build-finished'; success = $Success } | ForEach-Object { Get-CompactJson $_ })
    return New-Path "recordings/$Name.jsonl" ($jsonLines -join "`n")
}

try {
    $null = New-Path 'Cargo.toml' '[workspace]'
    $members = @('empire-client', 'empire_sim', 'empire_net', 'empire_contracts', 'empire_host')
    foreach ($name in $members) { $null = New-Path "crates/$($name -replace '_', '-')/Cargo.toml" '[package]' }
    & git -C $workspace init --quiet
    Assert-True ($LASTEXITCODE -eq 0) 'isolated Git worktree exists'
    $null = New-Path 'target/debug/.cargo-lock' ''
    $null = New-Path 'target/release/.cargo-lock' ''
    $null = New-Path 'target/debug/.cargo-build-lock' ''
    $keep = New-Path 'target/debug/deps/libbevy-1111111111111111.rlib'
    $keepSibling = New-Path 'target/debug/deps/libbevy-1111111111111111.rmeta'
    $unknown = New-Path 'target/debug/deps/libunknown-aaaaaaaaaaaaaaaa.rlib'
    $retired = New-Path 'target/debug/deps/libbevy-2222222222222222.rlib'
    $retiredUnit = New-Path 'target/release/build/bevy/3333333333333333/out/libbevy.rlib'
    $keepRelease = New-Path 'target/release/build/bevy/4444444444444444/out/libbevy.rlib'
    $keepGenerated = New-Path 'target/debug/build/generated/9999999999999999/out/libgenerated.rlib'
    $retiredBin = New-Path 'target/debug/notes/empire-client.exe'
    $buildBin = New-Path 'target/debug/empire-client.exe'
    $releaseBin = New-Path 'target/release/empire-client.exe'
    $buildLog = New-Log 'build' @((Artifact 'bevy' @($keep)), (Artifact 'empire-client' @($buildBin) 'bin' $false $buildBin),
        @{ reason = 'build-script-executed'; out_dir = [IO.Path]::GetDirectoryName($keepGenerated); linked_paths = @() })
    $releaseLog = New-Log 'release' @((Artifact 'bevy' @($keepRelease)), (Artifact 'empire-client' @($releaseBin) 'bin' $false $releaseBin))
    $checkRows = foreach ($name in $members) {
        $meta = New-Path "target/debug/build/$name/5555555555555555/out/lib$name.rmeta"
        Artifact $name @($meta)
    }
    $checkLog = New-Log 'check' @($checkRows)
    $testRows = foreach ($name in $members) {
        $binary = New-Path "target/debug/deps/$name.exe"
        Artifact $name @($binary) 'bin' $true $binary
    }
    $testLog = New-Log 'test' @($testRows)
    $oldLog = New-Log 'retired' @((Artifact 'bevy' @($retired, $keepSibling, $retiredUnit, $keepGenerated)), (Artifact 'empire-client' @($retiredBin) 'bin'))
    $stamp = (Get-WorktreeStamps $workspace)[$workspace]
    $receipt = [ordered]@{ version = 1; worktrees = @(@{ path = $workspace; stamp = $stamp; traces = @{ build = $buildLog;
        release = $releaseLog; check = $checkLog; test = $testLog } }); retired = @($oldLog) }
    $evidence = New-Path 'recordings/evidence.json' (Get-CompactJson $receipt)
    $proof = Get-TargetReferenceSet $workspace $evidence
    Assert-True ($proof.paths.Count -eq 2 -and $proof.paths -contains $retired -and $proof.paths -contains $retiredUnit) 'only recorded unreferenced Cargo intermediates qualify'
    $psLock = Open-ArtifactLock $target (Join-Path $target 'debug/.cargo-lock')
    try {
        $blocked = Get-TargetGroups $workspace $evidence @()
        Assert-True (-not @($blocked.groups | Where-Object { $_.items[0].path -eq $retired }).Count) 'native Cargo lock excludes the debug candidates'
    } finally { $psLock.Dispose() }
    $receipt.worktrees[0].traces.Remove('check')
    $incomplete = New-Path 'recordings/incomplete.json' (Get-CompactJson $receipt)
    Expect-Error { Get-TargetReferenceSet $workspace $incomplete } 'Missing Cargo check'
    $failedLog = New-Log 'failed' @((Artifact 'bevy' @($retired))) $false
    Expect-Error { Read-CargoArtifactLog $failedLog $target } 'Unsuccessful'
    $missingMemberLog = New-Log 'partial-check' @($checkRows[0])
    $partial = Read-CargoArtifactLog $missingMemberLog $target $workspace @(Get-CargoRootManifestPaths $workspace)
    Assert-True (-not $partial.roles.Contains('check')) 'partial workspace check cannot authorize retirement'
    $null = New-Path 'Cargo.toml' "[workspace]`nresolver = '3'"
    Expect-Error { Get-TargetReferenceSet $workspace $evidence } 'Cargo inputs differ'
    Assert-True (Test-Path -LiteralPath $unknown) 'unknown intermediates remain intact'

    $working = New-Path 'target/debug/incremental/bevy-aaaa/s-example-abcd-working/dep-graph.bin'
    $lock = New-Path 'target/debug/incremental/bevy-aaaa/s-example-abcd.lock' ''
    $finalized = New-Path 'target/debug/incremental/bevy-aaaa/s-example-abcd-finalized/dep-graph.bin'
    $inUse = Open-ArtifactLock $target $lock
    try {
        Assert-True ((Get-TargetGroups $workspace '' @()).groups.Count -eq 0) 'a held rustc session lock excludes its working tree'
    } finally { $inUse.Dispose() }
    $groups = (Get-TargetGroups $workspace '' @()).groups
    Assert-True ($groups.Count -eq 1 -and $working -in $groups[0].items.path -and $finalized -notin $groups[0].items.path) 'only abandoned working sessions are selected'
    Assert-True ((Get-TargetGroups $workspace '' @(@{ Name = 'cargo.exe'; ProcessId = 64222 })).busy) 'a running Cargo process blocks target deletion'

    $badData = New-Path 'tmp/user-data/old.txt' 'keep this'
    $run = '0123456789abcdeffedcba9876543210'
    $scratch = New-Path "tmp/clean-workspace/$run/cache.bin" 'disposable'
    $marker = New-Path "tmp/clean-workspace/$run/.completed.json" (Get-CompactJson @{
        version = 1; kind = 'empire-disposable-scratch'; id = $run; ownerPid = 2000000001;
        files = @{ 'cache.bin' = (Get-FileHash -LiteralPath $scratch).Hash }
    })
    Assert-True ((Get-StaleGroups $workspace @()).groups.Count -eq 0) 'fresh scratch is retained'
    $time = [DateTime]::UtcNow.AddHours(-25)
    [IO.File]::SetLastWriteTimeUtc($scratch, $time)
    [IO.File]::SetLastWriteTimeUtc($marker, $time)
    [IO.Directory]::SetLastWriteTimeUtc([IO.Path]::GetDirectoryName($marker), $time)
    [IO.File]::SetLastWriteTimeUtc($badData, $time)
    Assert-True ((Get-StaleGroups $workspace @(@{ ProcessId = 2000000001 })).groups.Count -eq 0) 'an active owner blocks stale cleanup'
    $stale = (Get-StaleGroups $workspace @()).groups
    Assert-True ($stale.Count -eq 1 -and $scratch -in $stale[0].items.path -and $badData -notin $stale[0].items.path) 'only promoted scratch data is eligible'

    $outside = Join-Path $testRoot 'outside'
    [void][IO.Directory]::CreateDirectory($outside)
    [IO.File]::WriteAllText((Join-Path $outside 'precious.txt'), 'outside the workspace')
    $junction = Join-Path $target 'debug/forwarded'
    $null = New-Item -ItemType Junction -Path $junction -Target $outside
    Expect-Error { Get-PlainItem $target (Join-Path $junction 'precious.txt') } 'Reparse point'
    Expect-Error { Get-PlainItem $target (Join-Path $outside 'precious.txt') } 'escapes scope'
    Assert-True ((Measure-Target $workspace).skipped -eq 1) 'size scan does not follow a junction'

    $snapshot = @(Read-TreeSnapshot $target $retired)
    [IO.File]::WriteAllText($retired, 'replace')
    [IO.File]::SetLastWriteTimeUtc($retired, [DateTime]::new($snapshot[0].modified, [DateTimeKind]::Utc))
    Expect-Error { Remove-ApprovedSnapshot $target $snapshot } 'content changed'
    Assert-True (Test-Path -LiteralPath $retired) 'same-length changed file was preserved'
    $lockedSource = @(Read-TreeSnapshot $target $retired)
    $reader = [IO.File]::Open($retired, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    try { Expect-Error { Remove-ApprovedSnapshot $target $lockedSource } 'because it is being used|sharing violation' }
    finally { $reader.Dispose() }
    Set-Content -LiteralPath $retired -Stream 'test-side-data' -Value 'keep'
    Expect-Error { Read-TreeSnapshot $target $retired } 'Alternate data stream'
    Remove-Item -LiteralPath $retired -Stream 'test-side-data'
    $preview = Invoke-FinishedScratch $workspace -Preview
    Assert-True ($preview.groups -eq 1 -and (Test-Path -LiteralPath $scratch)) 'preview should retain finished scratch'
    Assert-True ((Invoke-FinishedScratch $workspace).groups -eq 1) 'daily sweep must retire finished scratch'
    Assert-True ((Invoke-FinishedScratch $workspace).groups -eq 0) 'second sweep must be empty'
    Assert-True (-not (Test-Path -LiteralPath $scratch) -and (Test-Path -LiteralPath $badData)) 'only the exact disposable fixture was removed'
    Write-Host 'PASS Cargo graph closure, held locks, incremental finalization, stale receipts, reparse safety, content and open-file revalidation.'
} finally {
    if ($junction -and (Test-Path -LiteralPath $junction)) { Remove-Item -LiteralPath $junction }
    $verified = (Resolve-Path -LiteralPath $testRoot).ProviderPath
    if (-not (Test-Within $tempBase $verified) -or -not (Get-PlainItem $tempBase $verified).PSIsContainer) { throw 'Test teardown escaped the provider temp directory' }
    $fixtureGit = Get-PlainItem $verified (Join-Path $workspace '.git')
    if ($fixtureGit) { $fixtureGit.Attributes = $fixtureGit.Attributes -band (-bnot [IO.FileAttributes]::Hidden) }
    $null = Read-TreeSnapshot $tempBase $verified
    Remove-Item -LiteralPath $verified -Recurse -ErrorAction Stop
    if (Test-Path -LiteralPath $verified) { throw 'Test temp directory was not removed' }
}
