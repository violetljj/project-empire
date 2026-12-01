# Run with pwsh -NoProfile -File tools/clean-workspace/cache-policy.tests.ps1
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'target.ps1')
. (Join-Path $PSScriptRoot 'cache-policy.ps1')
function Get-RunningProcesses { @() } # Each fixture supplies real profile/session lock files.
$base = Get-AbsolutePath ([IO.Path]::GetTempPath())
$workspace = Join-Path $base ('empire-cache-test-' + [guid]::NewGuid().ToString('N'))
$profile = Join-Path $workspace 'target/debug'
$held = $null
$link = $null
function Write-Fixture([string]$Path, [string]$Data) {
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
    [IO.File]::WriteAllText($Path, $Data)
}
function Assert-Cache([bool]$Check,[string]$Message) { if (-not $Check) { throw $Message } }
function Unit([string]$Package, [string]$Id, [string]$Role, [string]$Out, [int]$Age) {
    $dir = Join-Path $profile "build/$Package/$Id"
    [void][IO.Directory]::CreateDirectory((Join-Path $dir out))
    $fingerprint = Join-Path $dir "fingerprint/$Role"
    Write-Fixture "$fingerprint.json" '{"rustc":0,"deps":[]}'
    Write-Fixture $fingerprint '0123456789abcdef'
    if ($Out) { Write-Fixture (Join-Path $dir $Out) 'out' }
    [IO.File]::SetLastWriteTimeUtc($fingerprint, [DateTime]::UtcNow.AddMinutes(-$Age))
    return $dir
}
function Session([string]$Bucket, [string]$Id, [int]$Age) {
    $path = Join-Path $profile "incremental/$Bucket/s-$Id-aaaa-finished"
    Write-Fixture (Join-Path $path 'dep-graph.bin') 'session'
    Write-Fixture (Join-Path (Split-Path $path) "s-$Id-aaaa.lock") ''
    [IO.Directory]::SetLastWriteTimeUtc($path, [DateTime]::UtcNow.AddMinutes(-$Age))
    return $path
}
try {
    $baseline = Join-Path $profile '.cargo-lock'
    Write-Fixture $baseline ''
    $old = Unit bevy 1111111111111111 lib-bevy out/libbevy.rlib 10
    $winner = Unit bevy 2222222222222222 lib-bevy out/libbevy.rmeta 4
    $failed = Unit bevy 3333333333333333 lib-bevy out/bevy.d 1
    $partial = Unit bevy 7777777777777777 lib-bevy out/libbevy.rlib 0
    Write-Fixture (Join-Path $partial 'fingerprint/lib-bevy.json') '{'
    $compile = Unit macros 4444444444444444 build-script-build-script-build out/build_script_build.exe 8
    $run = Unit macros 5555555555555555 run-build-script-build-script-build run/stdout 1
    $unsafe = Unit macros 6666666666666666 lib-macros out/libmacros.rlib 20
    $outside = Join-Path $workspace 'outside'
    Write-Fixture (Join-Path $outside 'keep.txt') 'keep'
    $link = Join-Path $unsafe 'untracked-directory'
    $null = New-Item -Path $link -ItemType Junction -Target $outside
    $foreign = Join-Path $workspace 'target/wasm32-unknown-unknown/debug/build/macros/4444444444444444/out/foo'
    $release = Join-Path $workspace 'target/release/build/bevy/1111111111111111/out/foo'
    Write-Fixture $foreign 'unrelated'
    Write-Fixture $release 'unrelated'
    $s1 = Session 'map_tools-one' abc 15
    $s2 = Session 'map_tools-one' def 12
    $s3 = Session 'map_tools-two' ghi 2
    $s4 = Session 'map_tools-two' jkl 1
    $working = Join-Path $profile 'incremental/map_tools-two/s-mno-aaaa-working'
    Write-Fixture (Join-Path $working 'partial.bin') 'incomplete'
    Write-Fixture (Join-Path (Split-Path $working) 's-mno-aaaa.lock') ''
    $heldPath = Join-Path (Split-Path $s1) 's-abc-aaaa.lock'
    $held = Open-ArtifactLock $workspace $baseline
    $busy = Invoke-CachePolicy -Workspace $workspace
    Assert-Cache ($busy.busyProfiles -eq 1 -and (Test-Path -LiteralPath $old)) 'A held Cargo profile lock must skip that profile.'
    $held.Dispose(); $held = Open-ArtifactLock $workspace $heldPath
    $preview = Invoke-CachePolicy -Workspace $workspace -Preview
    Assert-Cache ($preview.groups -eq 6 -and (Test-Path -LiteralPath $s2)) 'Preview must classify four hash dirs and two unlocked sessions without a mutation.'
    $result = Invoke-CachePolicy -Workspace $workspace
    Assert-Cache ($result.groups -eq 6 -and $result.skipped -eq 2) 'Reparse point and held rustc session must be protected.'
    foreach ($path in $old,$failed,$partial,$compile,$s2,$working) { Assert-Cache (-not (Test-Path -LiteralPath $path)) "Unexpected retained candidate: $path" }
    foreach ($path in $winner,$run,$unsafe,$foreign,$release,$outside,$s1,$s3,$s4) { Assert-Cache (Test-Path -LiteralPath $path) "Unexpected removal: $path" }
    $held.Dispose(); $held = $null
    $done = Invoke-CachePolicy -Workspace $workspace
    Assert-Cache ($done.groups -eq 1 -and -not (Test-Path -LiteralPath (Split-Path $s1))) 'Remove the retired session, its lock and the resulting empty bucket.'
    Assert-Cache ((Invoke-CachePolicy -Workspace $workspace).groups -eq 0) 'Repeated cleanup must not remove further units.'
    Write-Host 'PASS newest successful native unit, failed and script units, two finalized sessions across hashes, held locks, scope and reparse safety.'
} finally {
    if ($held) { $held.Dispose() }
    if ($link -and (Test-Path -LiteralPath $link)) { Remove-Item -LiteralPath $link }
    if (Test-Path -LiteralPath $workspace) {
        $resolved = (Resolve-Path -LiteralPath $workspace).ProviderPath
        if (-not (Test-Within $base $resolved) -or -not (Get-CacheTreeInfo (Get-PlainItem $base $resolved))) { throw 'Unsafe fixture teardown.' }
        Remove-Item -LiteralPath $resolved -Recurse -ErrorAction Stop
        if (Test-Path -LiteralPath $resolved) { throw 'Fixture directory still exists.' }
    }
}
