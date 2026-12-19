# node tools/job-lock/cli.mjs run --name probe-retire -- pwsh -NoProfile -File tools/desktop-probe/retire.tests.ps1
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../clean-workspace/filesystem.ps1')
$root = Get-AbsolutePath (Join-Path $PSScriptRoot '../../tmp/desktop-runs')
$created = [Collections.Generic.List[string]]::new()
function New-RetireFixture([string]$Prefix='') {
    $id = $Prefix + [guid]::NewGuid().ToString('N')
    $path = Join-Path $root $id
    if (Get-PlainItem $root $path) { throw $path }
    $null = New-Item -ItemType Directory -Path $path
    $created.Add($path)
    return $id
}
try {
    $success = New-RetireFixture
    $failure = New-RetireFixture
    $snapshot = New-RetireFixture 'qa-input-'
    $launchError = New-RetireFixture
    @'
import ctypes, json, sys, time
sys.path.insert(0, sys.argv[1])
from retire import RUNS, mark_failed, release_binaries, remember_copy, stage_receipt

def fixture(run, ready=True):
    for name in ('empire-client.exe', 'engine.dll'):
        file = run / name
        file.write_bytes(b'binary')
        remember_copy(file)
    if not ready:
        release_binaries(run)
        assert not (run / 'engine.dll').exists() and not (run / 'empire-client.exe').exists()
        return
    log = run / 'game.log'
    log.write_text('EMPIRE_READY\n')
    receipt = dict(run=run.name, pid=2147483646, hwnd=23, log=str(log), staged=stage_receipt(run))
    (run / 'run.json').write_text(json.dumps(receipt))
    (run / 'engine.dll').write_bytes(b'modified')
    (run / 'local.dll').write_bytes(b'foreign')
    (run / 'shot.png').write_bytes(b'preserved')
    cache = run / 'webview/EBWebView/BrowserMetrics'
    cache.mkdir(parents=True)
    (cache / 'BrowserMetrics-1234-ABCD.pma').write_bytes(b'metrics')

success, failure, snapshot, aborted = [RUNS / arg for arg in sys.argv[2:]]
fixture(success)
fixture(failure)
mark_failed(failure)
fixture(snapshot, False)
fixture(aborted, False)
assert not list(snapshot.iterdir()) and (aborted / 'run.failed').exists()
try:
    release_binaries(success / '..', closed=True)
    raise AssertionError('out of scope path accepted')
except ValueError:
    pass
start = time.perf_counter()
worker = release_binaries(success, closed=True)
print(f'background handoff: {(time.perf_counter()-start)*1000:.1f}ms')
k = ctypes.WinDLL('kernel32')
k.OpenProcess.restype = ctypes.c_void_p
handle = k.OpenProcess(0x100000, False, worker)
if handle:
    try:
        assert k.WaitForSingleObject(ctypes.c_void_p(handle), 15000) == 0
    finally:
        k.CloseHandle(ctypes.c_void_p(handle))
'@ | python -B - $PSScriptRoot $success $failure $snapshot $launchError
    if ($LASTEXITCODE) { throw 'probe retirement fixture failed' }
    & (Join-Path $PSScriptRoot 'retire.ps1') -RunId $failure -Closed
    foreach ($id in $success,$failure) {
        $run = Join-Path $root $id
        if (Test-Path -LiteralPath (Join-Path $run 'empire-client.exe')) { throw 'unreleased client' }
        foreach ($name in 'engine.dll','local.dll','game.log','run.json','shot.png') {
            if (!(Test-Path -LiteralPath (Join-Path $run $name))) { throw "missing $name" }
        }
        $kept = Test-Path -LiteralPath (Join-Path $run 'webview/EBWebView/BrowserMetrics/BrowserMetrics-1234-ABCD.pma')
        if ($kept -ne ($id -eq $failure)) { throw 'cache policy mismatch' }
    }
    Write-Host 'PASS isolated close, snapshot, failed launch, failed session, modified and unrelated files.'
} finally {
    foreach ($path in $created) {
        $dir = Get-PlainItem $root $path
        if (!$dir.PSIsContainer -or (Resolve-Path -LiteralPath $path).ProviderPath -cne $path -or
            !(Test-Within $root $path) -or (Get-ChildItem -LiteralPath $path -Recurse -Force -Attributes ReparsePoint)) {
            throw 'Unexpected fixture layout'
        }
        Remove-Item -LiteralPath $path -Recurse
        if (Test-Path -LiteralPath $path) { throw 'fixture left behind' }
    }
}
