$ErrorActionPreference='Stop'
. "$PSScriptRoot/pgo-artifacts.ps1"
$task=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../tmp/native-jobs'))
$fixture=Join-Path $task ('pgo-test-'+[guid]::NewGuid().ToString('N'))
$profile=Join-Path $fixture 'x86_64-pc-windows-msvc/release'
$build=Join-Path $profile 'build'
$flag="-Cprofile-generate=$fixture\mine"
function New-FixtureUnit([string]$Id,[string[]]$Options) {
    $base=Join-Path $build "test/$Id"
    [void][IO.Directory]::CreateDirectory("$base/fingerprint")
    [void][IO.Directory]::CreateDirectory("$base/out")
    [IO.File]::WriteAllText("$base/fingerprint/lib-example.json",(@{rustflags=$Options}|ConvertTo-Json))
    [IO.File]::WriteAllText("$base/out/libexample-$Id.rlib",'fixture')
    return $base
}

try {
    $mine=New-FixtureUnit '0123456789abcdef' @('-Ctarget-cpu=native',$flag)
    $peer=New-FixtureUnit '1123456789abcdef' @('-Ctarget-cpu=native',($flag+'2'))
    $other=New-FixtureUnit '2123456789abcdef' @('-Ctarget-cpu=native',$flag,'-Cdebuginfo=1')
    $unknown=New-FixtureUnit '3123456789abcdef' @()
    [IO.File]::WriteAllText("$profile/.cargo-lock",'')
    $before=@(Clear-ArenaPgoUnits $fixture @($flag) -Preview)
    if ($before.Count -ne 1 -or $before[0].Path -ne $mine -or !(Test-Path -LiteralPath $mine)) { throw 'Bad preview' }
    $mixed=New-FixtureUnit '4123456789abcdef' @('-Ctarget-cpu=native',$flag)
    [IO.File]::WriteAllText("$mixed/out/report.json",'keep')
    $refused=$false
    try { Clear-ArenaPgoUnits $fixture @($flag) }
    catch { if ($_.Exception.Message -notlike 'Unknown Cargo artifact*') { throw }; $refused=$true }
    if (!$refused -or !(Test-Path -LiteralPath "$mixed/out/report.json") -or
        !(Test-Path -LiteralPath "$mine/fingerprint/lib-example.json")) { throw 'Consumed mixed output' }
    Remove-Item -LiteralPath "$mixed/out/report.json"
    $retired=@(Clear-ArenaPgoUnits $fixture @($flag))
    if ($retired.Count -ne 2 -or (Test-Path -LiteralPath $mine) -or (Test-Path -LiteralPath $mixed)) { throw 'Mine not retired' }
    foreach ($keep in @($peer,$other,$unknown)) {
        if (!(Test-Path -LiteralPath "$keep/fingerprint/lib-example.json")) { throw 'Peer changed' }
    }
    if (@(Clear-ArenaPgoUnits $fixture @($flag)).Count) { throw 'Repeated retirement' }
} finally {
    if (Test-Path -LiteralPath $fixture) { Remove-ApprovedSnapshot $task (Read-TreeSnapshot $task $fixture) }
}
