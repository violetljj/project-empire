# node tools/job-lock/cli.mjs run --name task-retention --resource light -- pwsh -NoProfile -File tools/clean-workspace/special-tasks.tests.ps1
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'stale.ps1')
. (Join-Path $PSScriptRoot 'special-tasks.ps1')
$repo=Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$base=Join-Path $repo 'tmp'
$workspace=Join-Path $base ('test-retention-'+[guid]::NewGuid().ToString('N'))
$roll=Join-Path $workspace 'tmp/roll'
$named=Join-Path $workspace 'tmp/mixed'
$clock=[datetime]::UtcNow.AddHours(8)
$busy=$false
function Get-RunningProcesses {
    if ($busy) { [pscustomobject]@{ProcessId=998001; ParentProcessId=0; CommandLine="inspect $roll"} }
}
function Write-TaskCase([string]$Path,[string]$Content='data') {
    $null=[IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($Path))
    [IO.File]::WriteAllText($Path,$Content)
}
function Assert-Task([bool]$Ok,[string]$Why) { if (!$Ok) { throw $Why } }
function Assert-Rejected([scriptblock]$Action) {
    try { $null=& $Action } catch { return }
    throw "Not rejected: $Action"
}
$held=$null
$link=$null
try {
    $null=Get-PlainItem $repo $base
    $one="$roll\_scratch\r1"
    $page="$roll\view\index.html"
    $old="$roll\_scratch\prior"
    Write-TaskCase "$old\frame.png"
    [IO.Directory]::SetCreationTimeUtc($old,[datetime]::UtcNow.AddDays(-1))
    $watch=New-SpecialRegistration $roll @('view/index.html','key.png') -Watch
    Write-TaskCase "$one\frames\a.png"
    Write-TaskCase "$one\b.log"
    Write-TaskCase "$roll\_scratch\bad\failure.png"
    Write-TaskCase "$roll\_scratch\keep\.keep"
    Write-TaskCase "$roll\_scratch\protected\old.empiresave"
    Write-TaskCase "$roll\_scratch\source\master.blend"
    Write-TaskCase "$roll\_scratch\unknown\unknown.xyz"
    Write-TaskCase "$roll\_scratch\flat.png"
    Write-TaskCase "$roll\_scratch\linked\other.png"
    $link="$roll\_scratch\linked\outside"
    $null=New-Item -ItemType Junction -Path $link -Target $old
    Write-TaskCase $page
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).groups -eq 0) 'Missing proof ignored'
    Write-TaskCase "$roll\key.png"
    Write-TaskCase $page '..%2F_scratch%2Fr1%2Fb.log'
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).groups -eq 0) 'Referenced scratch'
    Write-TaskCase $page 'published'
    [IO.File]::SetLastWriteTimeUtc($page,[datetime]::UtcNow.AddSeconds(1))
    Write-TaskCase "$roll\_scratch\pending\frame.png"
    [IO.File]::SetLastWriteTimeUtc("$roll\_scratch\pending\frame.png",[datetime]::UtcNow.AddMinutes(5))
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock.AddHours(-4)).groups -eq 0) 'Cooldown bypassed'
    $busy=$true
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).groups -eq 0) 'Busy task was removed'
    $busy=$false
    $held=[IO.File]::Open("$one\b.log",'Open','Read','Read')
    try { Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).groups -eq 0) 'Live file ignored' }
    finally { $held.Dispose();$held=$null }
    $preview=Invoke-SpecialTasks $workspace -Now $clock -Preview
    Assert-Task ($preview.files -eq 2 -and (Test-Path -LiteralPath "$one\frames\a.png")) 'Bad preview'
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).files -eq 2 -and !(Test-Path -LiteralPath $one)) 'Batch not retired'
    foreach ($p in $watch,$page,$old,"$roll\key.png","$roll\_scratch\flat.png","$roll\_scratch\protected\old.empiresave") {
        Assert-Task (Test-Path -LiteralPath $p) "Lost protected file: $p"
    }
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).files -eq 0) 'Not idempotent'
    [IO.File]::SetLastWriteTimeUtc($page,[datetime]::UtcNow.AddMinutes(6))
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).files -eq 1) 'New publish did not unlock next batch'

    $target="$named\old\frame.png"
    Write-TaskCase $target
    Write-TaskCase "$named\old\extra.png"
    Write-TaskCase "$named\main.html" 'src=old%2Fframe.png'
    Assert-Rejected { New-SpecialRegistration $named 'main.html' 'old/frame.png' }
    Write-TaskCase "$named\main.html" 'published'
    foreach ($bad in '../roll/key.png','old/*.png','old\frame.png','old/frame.png:stream','/old/frame.png') {
        Assert-Rejected { New-SpecialRegistration $named 'main.html' $bad }
    }
    foreach ($bad in 'saves/pic.png','final/page.png','masters/mix.wav','old/review.empirereview','failure.png','proof.save') {
        Write-TaskCase (Join-Path $named $bad)
        Assert-Rejected { New-SpecialRegistration $named 'main.html' $bad }
    }
    $fail="$named\failure.png"
    Remove-Item -LiteralPath $fail
    Assert-Task (!(Test-Path -LiteralPath $fail)) 'Test marker not removed'
    $marker=New-SpecialRegistration $named 'main.html' 'old/frame.png'
    Assert-Rejected { New-SpecialRegistration $named 'old/frame.png' 'old/extra.png' }
    $time=[IO.File]::GetLastWriteTimeUtc($target)
    Write-TaskCase $target 'xxxx'
    [IO.File]::SetLastWriteTimeUtc($target,$time)
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).files -eq 0) 'Same-length edit ignored'
    Write-TaskCase $target
    [IO.File]::SetLastWriteTimeUtc($target,$time)
    $stamp=[IO.File]::GetLastWriteTimeUtc("$named\main.html")
    Write-TaskCase "$named\main.html" 'different'
    [IO.File]::SetLastWriteTimeUtc("$named\main.html",$stamp)
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).files -eq 0) 'Changed final ignored'
    Write-TaskCase "$named\main.html" 'published'
    [IO.File]::SetLastWriteTimeUtc("$named\main.html",$stamp)
    Assert-Task ((Invoke-SpecialTasks $workspace -Now $clock).files -eq 1) 'Exact list not retired'
    Assert-Task (!(Test-Path -LiteralPath $target) -and !(Test-Path -LiteralPath $marker) -and
        (Test-Path -LiteralPath "$named\old\extra.png")) 'Wrong list boundary'
    $entry=Join-Path $PSScriptRoot 'complete-task.ps1'
    $task=[IO.Path]::GetFileName($workspace)
    Write-TaskCase "$workspace\page.html" 'a final page'
    Write-TaskCase "$workspace\_scratch\frame.png"
    & $entry -Task $task -Final 'page.html'
    $legacy=Get-Content -LiteralPath "$workspace\_scratch\.completed.json" -Raw | ConvertFrom-Json
    Assert-Task ($legacy.final -is [string] -and $legacy.final -ceq 'page.html') 'Legacy seal changed'
    Write-TaskCase "$workspace\loose.png"
    & $entry -Task $task -Final 'page.html' -Retire 'loose.png'
    & $entry -Task $task -Final 'page.html','tmp/roll/key.png' -Watch
    Assert-Task ((Test-Path -LiteralPath "$workspace\.watch-scratch.json") -and
        [IO.Directory]::GetFiles($workspace,'.retire-*.json').Count -eq 1) 'CLI registration missing'
    Write-Host 'PASS repeated publication, receipts, references, protected content, live files, changes and links'
} finally {
    if ($held) { $held.Dispose() }
    if ($link -and (Test-Path -LiteralPath $link)) {
        Remove-Item -LiteralPath $link
        if (Test-Path -LiteralPath $link) { throw 'Fixture junction remained' }
    }
    if (Get-PlainItem $base $workspace) {
        $path=(Resolve-Path -LiteralPath $workspace).ProviderPath
        if ($path -cne $workspace -or !(Test-Within $base $path) -or
            (Get-ChildItem -LiteralPath $path -Recurse -Force -Attributes ReparsePoint)) { throw 'Unsafe teardown' }
        Remove-Item -LiteralPath $path -Recurse
        if (Test-Path -LiteralPath $path) { throw 'Fixture remained' }
    }
}
