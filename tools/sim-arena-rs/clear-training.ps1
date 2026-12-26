param([Parameter(Mandatory)][string]$Path,
      [ValidateSet('generate','use','training')][string]$Stage='training')
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../tmp/native-jobs'))
$homeDir=(Resolve-Path -LiteralPath $Path).Path
if ($Path -cne $homeDir -or [IO.Path]::GetDirectoryName($homeDir) -ne $root -or
    [IO.Path]::GetFileName($homeDir) -cnotmatch '^pgo-[a-zA-Z0-9]{6}$') { throw 'Unexpected training path' }
foreach ($dir in @((Split-Path -Parent $root), $root, $homeDir)) {
    if ((Get-Item -LiteralPath $dir -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw $dir }
}
if ($Stage -ne 'training') {
    # Still inside this build's compile lease. Keep the external pin and the
    # one top-level executable; retire only this invocation's hidden Cargo graph.
    $lease=$env:EMPIRE_JOB_LOCK_LEASE | ConvertFrom-Json
    if ($lease.resource -ne 'compile') { throw 'Expected compile lease' }
    $common=git -C $PSScriptRoot rev-parse --path-format=absolute --git-common-dir
    if ($LASTEXITCODE -ne 0 -or [IO.Path]::GetFileName($common) -ne '.git') { throw 'Unrecognized workspace' }
    $target=Join-Path ([IO.Path]::GetDirectoryName($common)) 'target'
    if ($env:CARGO_TARGET_DIR -ne $target) { throw 'Unexpected Cargo target' }
    . "$PSScriptRoot/pgo-artifacts.ps1"
    $inputPath=if ($Stage -eq 'generate') { Join-Path $homeDir 'raw' } else { Join-Path $homeDir 'arena.profdata' }
    $retired=@(Clear-ArenaPgoUnits $target @("-Cprofile-$Stage=$inputPath"))
    Write-Host "[arena] $Stage retired $($retired.Count) private PGO units"
    if (!$retired.Count) { Write-Warning 'No matching PGO units. Check the Cargo layout before repeated builds.' }
    return
}
$items=@(Get-ChildItem -LiteralPath $homeDir -Force -Recurse)
foreach($f in $items) {
    if (($f.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        !$f.FullName.StartsWith($homeDir+'\',[StringComparison]::OrdinalIgnoreCase)) { throw $f }
    $rel=[IO.Path]::GetRelativePath($homeDir,$f.FullName).Replace('\','/')
    if ($f.PSIsContainer) {
        if ($rel -cnotin @('instrumented','raw','blackwood_pass','twin_river_crossings')) { throw "Unexpected training folder $rel" }
    } elseif ($rel -cnotmatch '^(?:metrics\.json|arena\.profdata|instrumented/(?:build\.json|empire-sim-arena\.exe)|raw/[^/]+\.profraw|(?:blackwood_pass|twin_river_crossings)/(?:checkpoint\.jsonl|games\.json|summary\.json|timing\.json))$') { throw "Unexpected training file $rel" }
}
foreach($f in ($items | Sort-Object { $_.FullName.Length } -Descending)) {
    if ($f.PSIsContainer -and @(Get-ChildItem -LiteralPath $f.FullName -Force).Count) { throw 'Training output changed' }
    Remove-Item -LiteralPath $f.FullName
}
if (@(Get-ChildItem -LiteralPath $homeDir -Force).Count) { throw 'Training output changed' }
Remove-Item -LiteralPath $homeDir
if(Test-Path -LiteralPath $homeDir){throw 'Training cleanup did not complete'}
