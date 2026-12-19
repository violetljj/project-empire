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
    & {
        $tree = Join-Path $workspace 'session-policy'
        $profile = Join-Path $tree 'target/debug'
        Write-Fixture (Join-Path $profile '.cargo-lock') ''
        $hint = Join-Path $tree 'target/.desktop-cache/target-size.json'
        $free = 20000000000L
        function Get-CacheVolumeFreeBytes { return $free }
        $target = Join-Path $tree 'target'
        Assert-Cache (-not (Test-CacheSessionHeadroom $target)) 'Unknown size must not grant extra retention.'
        $stamp = Join-Path $tree 'target/.desktop-cache/last-successful-sweep'
        Write-Fixture $stamp ''
        Write-Fixture (Join-Path $tree 'target/.desktop-cache/target-size-generation') 'current'
        $mtime = ([datetimeoffset][IO.File]::GetLastWriteTimeUtc($stamp)).ToUnixTimeMilliseconds()
        function Write-SizeHint([long]$Bytes = 35000000000L, [int]$Age = 0, [string]$Generation = 'current', [int]$Offset = 0) {
            $data = @{ bytes = "$Bytes"; at = [datetimeoffset]::UtcNow.ToUnixTimeMilliseconds() - $Age
                generation = $Generation; sweep = $mtime + 0.3 + $Offset }
            Write-Fixture $hint (ConvertTo-Json -InputObject $data -Compress)
        }
        Write-SizeHint -Age 600000
        Assert-Cache (-not (Test-CacheSessionHeadroom $target)) 'Expired sizes must not grant extra retention.'
        Write-SizeHint -Age -600000
        Assert-Cache (-not (Test-CacheSessionHeadroom $target)) 'Future sizes must not grant extra retention.'
        Write-SizeHint -Generation 'stale'
        Assert-Cache (-not (Test-CacheSessionHeadroom $target)) 'New builds must invalidate a previous size.'
        Write-SizeHint -Offset -1
        Assert-Cache (-not (Test-CacheSessionHeadroom $target)) 'A new sweep must invalidate a previous size.'
        Write-SizeHint
        $hot = @(
            Session 'empire_sim-main' lib 1
            Session 'empire_sim-main' prev 2
            Session 'empire_sim-test' test 3
            Session 'empire_sim-art' lib 4
            Session 'empire_sim-arttest' test 5
            Session 'empire_sim-check' check 6
        )
        & {
            function Get-CacheTreeInfo { throw 'Retained sessions should not be walked.' }
            Assert-Cache ((Invoke-CachePolicy -Workspace $tree).groups -eq 0) 'The original two and four recent hashes should survive.'
        }
        $duplicate = Session 'empire_sim-main' previous 3
        $overflow = Session 'empire_sim-extra' other 8
        $trim = Invoke-CachePolicy -Workspace $tree
        Assert-Cache ($trim.groups -eq 2 -and $trim.files -eq 2 -and $trim.bytes -eq 14) 'Remove only duplicate and excess sessions.'
        foreach ($path in $hot) { Assert-Cache (Test-Path -LiteralPath $path) "Removed active session: $path" }
        foreach ($path in $duplicate,$overflow) { Assert-Cache (-not (Test-Path -LiteralPath $path)) "Unexpected retention: $path" }
        $free = 19999999999L
        Assert-Cache ((Invoke-CachePolicy -Workspace $tree -Preview).groups -eq 4) 'Low free space must disable extra retention.'
        $free = 20000000000L
        Write-SizeHint -Bytes 35000000001L
        Assert-Cache ((Invoke-CachePolicy -Workspace $tree -Preview).groups -eq 4) 'A large target must disable extra retention.'
        Write-SizeHint -Bytes 1000
        foreach ($i in 0..5) { [IO.Directory]::SetLastWriteTimeUtc($hot[$i], [datetime]::UtcNow.AddHours(-7).AddMinutes(-$i)) }
        Assert-Cache ((Invoke-CachePolicy -Workspace $tree).groups -eq 4) 'Expired hashes must return to the original two-session rule.'
        foreach ($path in $hot[0..1]) { Assert-Cache (Test-Path -LiteralPath $path) 'Both newest sessions survive even in the same bucket.' }
        $bad = Session 'empire_sim-main' unsafe 1
        $file = Join-Path $bad 'dep-graph.bin'
        try {
            [IO.File]::SetAttributes($file, [IO.FileAttributes]::ReadOnly)
            $protected = Invoke-CachePolicy -Workspace $tree
            Assert-Cache ($protected.groups -eq 0 -and $protected.skipped -eq 1) 'Unsafe nested files must not displace a safe session.'
        } finally { [IO.File]::SetAttributes($file, [IO.FileAttributes]::Normal) }
    }
    $pair = Join-Path $workspace 'check-policy/twin'
    $checkFixture = @'
import assert from 'node:assert/strict';
import { mkdir, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
const module = pathToFileURL(process.argv[2]);
const { beginCheckTrace, retainedCheckFamilies } = await import(module);
const { JobQueue } = await import(new URL('../job-lock/queue.mjs', module));
const tree = process.argv[3], target = join(tree, 'target'), art = tree+'-art';
const queue = await JobQueue.open(join(tree, 'fixture-queue'));
await queue.update(jobs => jobs.push({id:'fixture',name:'check',ownerPid:process.pid,slots:2}));
process.env.EMPIRE_JOB_LOCK_LEASE = JSON.stringify({id:'fixture',directory:queue.directory});
const roots = ['empire-client','focus-a','focus-b'];
for (const checkout of [tree, art]) {
  await mkdir(join(checkout, 'crates'), { recursive: true });
  await writeFile(join(checkout, 'Cargo.lock'), 'original');
}
async function unit(checkout, pkg, ids, success = true, tests = false) {
  const publish = await beginCheckTrace('check',['check','--jobs','8','-p',pkg,...(tests?['--tests']:[])],target,checkout);
  assert.equal((await retainedCheckFamilies(tree)).publishing, true);
  const trace = [];
  for (const id of [ids].flat()) {
    const folder = join(target, 'debug/build',pkg,id,'out');
    await mkdir(folder, { recursive: true });
    const file = join(folder, pkg+'.rmeta');
    await writeFile(file, 'metadata');
    trace.push(JSON.stringify({reason:'compiler-artifact',profile:{test:tests},target:{name:pkg,kind:[pkg===roots[0]?'bin':'lib']},
      executable:null,manifest_path:join(checkout,'crates',pkg,'Cargo.toml'),filenames:[file]}));
  }
  await publish(trace,success,writeFile);
}
const mainIds = [['1'.repeat(16)], ['2'.repeat(16),'3'.repeat(16)], ['4'.repeat(16)]];
const artIds = [['a'.repeat(16)], ['b'.repeat(16),'c'.repeat(16)], ['d'.repeat(16)]];
async function currentUnits(checkout, ids) {
  await Promise.all([unit(checkout,roots[0],ids[0]),unit(checkout,roots[1],ids[1])]);
  await unit(checkout,roots[2],ids[2]);
  return ids.flatMap((group,i)=>group.map(id=>roots[i]+'/'+id)).sort();
}
await unit(tree,roots[1],'6'.repeat(16));
await unit(art,roots[1],'7'.repeat(16));
const mainExpected = await currentUnits(tree,mainIds);
const artExpected = await currentUnits(art,artIds);
await unit(tree,roots[0],'5555555555555555',false);
await unit(art,roots[1],'8'.repeat(16),true,true);
artExpected.push(roots[1]+'/'+'8'.repeat(16));
artExpected.sort();
for(const args of [['check','--release'],['check','--target','wasm32-unknown-unknown'],['check','--test','suite'],['check','--no-default-features']]) {
  assert.equal(await beginCheckTrace('check',args,target,tree),undefined);
}
const chosen = async () => (await retainedCheckFamilies(tree)).families.sort();
const expected = [...mainExpected,...artExpected].sort();
assert.deepEqual(await chosen(),expected);
await writeFile(join(tree,'Cargo.lock'),'new-package-version');
assert.deepEqual(await chosen(),artExpected);
await writeFile(join(tree,'Cargo.lock'),'original');
await writeFile(join(target,'.desktop-cache','check-twin.json'),'{truncated');
assert.deepEqual(await chosen(),artExpected);
await currentUnits(tree,mainIds);
assert.deepEqual(await chosen(),expected);
await writeFile(join(target,'debug','.cargo-lock'),'');
'@
    $checkFixture | & node --input-type=module - (Join-Path $PSScriptRoot 'check-trace.mjs') $pair
    if ($LASTEXITCODE) { throw 'Check receipt fixture failed.' }
    $checkClean = Invoke-CachePolicy -Workspace $pair
    Assert-Cache ($checkClean.groups -eq 3) 'Retain both trees and all fresh families for A after checking unrelated B.'
    Assert-Cache (Test-Path -LiteralPath (Join-Path $pair 'target/debug/build/focus-a/8888888888888888')) 'A --tests metadata check survives beside ordinary check outputs.'
    foreach ($oldFamily in 'empire-client/5555555555555555','focus-a/6666666666666666','focus-a/7777777777777777') {
        Assert-Cache (-not (Test-Path -LiteralPath (Join-Path $pair "target/debug/build/$oldFamily"))) 'The failed target and replaced versions of A must expire.'
    }
    Write-Host 'PASS native unit retention, bounded hot workspace sessions, pressure and expiry, held locks, scope and reparse safety.'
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
