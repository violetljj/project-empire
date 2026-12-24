param([switch]$Preview,[switch]$Automatic,[switch]$TmpOnly)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'tmp-policy.ps1')
. (Join-Path $PSScriptRoot 'probe-copies.ps1')
. (Join-Path $PSScriptRoot 'playtest-retention.ps1')
. (Join-Path $PSScriptRoot 'stale.ps1')
. (Join-Path $PSScriptRoot 'special-tasks.ps1')
& node (Join-Path $PSScriptRoot 'verify-lease.mjs')
if ($LASTEXITCODE) { throw 'Exclusive job-lock required' }
$workspace = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$directory = Join-Path $workspace 'tmp/clean-workspace'
$stamp = Join-Path $directory 'last-tests.json'
$last = Get-PlainItem $workspace $stamp
if ($Automatic -and $last -and $last.LastWriteTimeUtc -gt [datetime]::UtcNow.AddHours(-6)) { return }

$stats = Invoke-TmpPolicy $workspace -RetireProfiles -Preview:$Preview
$copies = Invoke-ProbeCopies $workspace -Preview:$Preview
$stages = Invoke-OrphanStages $workspace -Preview:$Preview
$scratch = Invoke-FinishedScratch $workspace -Preview:$Preview -TmpOnly:$TmpOnly
$special = Invoke-SpecialTasks $workspace -Preview:$Preview
$protected = @()
if ($last -and !$last.LinkType -and $last.Length -le 1MB) {
    try { $protected = @(([IO.File]::ReadAllText($stamp) | ConvertFrom-Json).playtestImages.pinned) }
    catch { Write-Verbose 'No prior playtest pins; recheck links.' }
}
$images = Invoke-PlaytestRetention $workspace -Preview:$Preview -Protected $protected
$report = Get-CompactJson ([ordered]@{
    checkedUtc=[datetime]::UtcNow.ToString('o'); preview=[bool]$Preview
    probeCaches=$stats; probeCopies=$copies; orphanStages=$stages; finishedScratch=$scratch
    playtestImages=$images; specialTasks=$special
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
