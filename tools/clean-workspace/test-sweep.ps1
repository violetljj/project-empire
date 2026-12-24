param([switch]$Preview,[switch]$Automatic)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'tmp-policy.ps1')
. (Join-Path $PSScriptRoot 'probe-copies.ps1')
. (Join-Path $PSScriptRoot 'stale.ps1')
& node (Join-Path $PSScriptRoot 'verify-lease.mjs')
if ($LASTEXITCODE) { throw 'Exclusive job-lock required' }
$workspace = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$directory = Join-Path $workspace 'tmp/clean-workspace'
$stamp = Join-Path $directory 'last-tests.json'
$last = Get-PlainItem $workspace $stamp
if ($Automatic -and $last -and $last.LastWriteTimeUtc -gt [datetime]::UtcNow.AddDays(-1)) { return }

$stats = Invoke-TmpPolicy $workspace -Preview:$Preview
$copies = Invoke-ProbeCopies $workspace -Preview:$Preview
$stages = Invoke-OrphanStages $workspace -Preview:$Preview
$scratch = Invoke-FinishedScratch $workspace -Preview:$Preview
$report = Get-CompactJson ([ordered]@{
    checkedUtc=[datetime]::UtcNow.ToString('o'); preview=[bool]$Preview
    probeCaches=$stats; probeCopies=$copies; orphanStages=$stages; finishedScratch=$scratch
})
Write-Host $report
if (!$Preview) {
    if (!(Get-PlainItem $workspace $directory)) { $null=[IO.Directory]::CreateDirectory($directory) }
    $null=Get-PlainItem $workspace $directory
    $stage=Join-Path $directory ([guid]::NewGuid().ToString('N')+'.tmp')
    try {
        [IO.File]::WriteAllText($stage,$report)
        [IO.File]::Move($stage,$stamp,$true)
    } finally {
        if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage }
    }
}
