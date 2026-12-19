# Called once per private run, never as a sweep. Do not take paths from the caller.
param([Parameter(Mandatory)][ValidatePattern('^(qa-input-)?[0-9a-f]{32}\z')][string]$RunId,
      [switch]$Closed)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../clean-workspace/filesystem.ps1')
. (Join-Path $PSScriptRoot '../clean-workspace/tmp-policy.ps1')
$root = Get-AbsolutePath (Join-Path $PSScriptRoot '../../tmp/desktop-runs')
$run = Join-Path $root $RunId
if (!(Get-PlainItem $root $run).PSIsContainer) { throw 'Not a desktop-probe directory' }

# A launch failure or the QA input snapshot has no readiness receipt. Both
# release only their own staged copies; neither qualifies for cache cleanup.
$receipt = Get-PlainItem $root (Join-Path $run 'run.json')
$temp = if (!$receipt -and !$Closed) { Get-PlainItem $root (Join-Path $run 'stage.json') }
if ($temp) { $receipt = $temp }
if (!$receipt -or $receipt.Length -gt 16384 -or $receipt.LinkType -or $receipt.PSIsContainer) {
    throw 'Invalid probe receipt'
}
$data = ConvertFrom-Json -AsHashtable -InputObject ([IO.File]::ReadAllText($receipt.FullName))
if ($data.run -cne $RunId -or $data.staged -isnot [Collections.IDictionary]) { return }
if (!$temp -and ($data.log -ne (Join-Path $run 'game.log') -or $data.pid -isnot [long] -or
    $data.pid -le 0 -or (Get-Process -Id $data.pid -ErrorAction SilentlyContinue))) { return }

# Read only the top-level binaries, never descendants or arbitrary receipt paths.
foreach ($path in [IO.Directory]::EnumerateFiles($run)) {
    $name = [IO.Path]::GetFileName($path)
    if ($name -notmatch '^(empire-client\.exe|[^\\/]+\.dll)$' -or !$data.staged.Contains($name)) { continue }
    $proof = $data.staged[$name]
    $item = Get-PlainItem $root $path
    if (!$item -or $item.LinkType -or $proof.bytes -ne $item.Length -or
        $proof.created -ne $item.CreationTimeUtc.Ticks -or $proof.modified -ne $item.LastWriteTimeUtc.Ticks -or
        @(Get-Item -LiteralPath $path -Stream * | Where-Object Stream -ne ':$DATA').Count) { continue }
    # Exclusive open plus identity check, with bounded retries for delayed image unload.
    for ($tries=0; ; $tries++) {
        try { Remove-OldTmpDirectory $root $path @($item); break }
        catch [IO.IOException] { if ($tries -ge 10) { throw }; Start-Sleep -Milliseconds 100 }
    }
}
if ($temp) {
    $null = Read-Snapshot $root $temp.FullName
    Remove-OldTmpDirectory $root $temp.FullName @($temp)
    return
}
if (!$Closed -or (Get-PlainItem $root (Join-Path $run 'run.failed'))) { return }
if ((Get-PlainItem $root (Join-Path $run 'game.log')) -and
    (Select-String -LiteralPath (Join-Path $run 'game.log') -Pattern '\bERROR\b|panicked at' -CaseSensitive -Quiet)) {
    $file = [IO.File]::Open((Join-Path $run 'run.failed'), 'CreateNew', 'Write', 'None')
    $file.Dispose()
    return
}
# WebView's child processes can outlive a normal WM_CLOSE by several seconds.
# Wait off the probe's critical path. A busy profile stays for scheduled cleanup.
foreach ($delay in 0,500,1200,2300) {
    if ($delay) { Start-Sleep -Milliseconds $delay }
    if (Test-ClosedDesktopRun $root $run ([datetime]::UtcNow) @(Get-RunningProcesses)) {
        $null = Invoke-DesktopRunCaches -Run $run -Cutoff ([datetime]::UtcNow)
        break
    }
}
