[CmdletBinding()]
param(
    [ValidateSet('Crossing', 'Wharf', 'Oaths', 'Convoy')]
    [string]$Mode = 'Crossing'
)
# Use only the project's game and assets. Nothing is installed into the system.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$ward = Join-Path $root 'dist/hearthford/LivingWard'
$client = Join-Path $root 'crates/empire-client'
$exe = Join-Path $root 'target/debug/empire-client.exe'
$match = Join-Path $ward 'wharf.json'
$registry = Join-Path $client 'src/host/registry.generated.json'
$focus = '44,45'
$height = '23'
$ai = 'off'
if ($Mode -eq 'Oaths') {
    $match = Join-Path $ward 'oaths.json'
    $focus = '43,40'
    $height = '21'
}
if ($Mode -eq 'Crossing') {
    $match = Join-Path $ward 'crossing.json'
    $registry = Join-Path $ward 'crossing.registry.json'
    $focus = '46,54'
    $height = '24'
    $ai = 'on'
}
if ($Mode -eq 'Convoy') {
    $match = Join-Path $ward 'convoy.json'
    $registry = Join-Path $ward 'convoy.registry.json'
    $focus = '38,44'
    $height = '26'
    $ai = 'on'
}
foreach ($item in @($exe, $match, $registry, (Join-Path $client 'assets'))) {
    if (-not (Test-Path -LiteralPath $item)) { throw "未找到 $item。请从本项目的 dist/hearthford/LivingWard 目录启动。" }
}
$launch = [System.Diagnostics.ProcessStartInfo]::new()
$launch.UseShellExecute = $false
$launch.FileName = $exe
$launch.WorkingDirectory = $root
$vars = $launch.Environment
foreach ($key in @('EMPIRE_MAP_SKELETON','EMPIRE_MAP_SEED','EMPIRE_MAP_SEATS','EMPIRE_MAP_CIVS','EMPIRE_AI_DIFFICULTY','EMPIRE_FAKE_UNITS','EMPIRE_SCENARIO','EMPIRE_SCENE','EMPIRE_OBSERVE','EMPIRE_FREEZE_AT','EMPIRE_REPLAY')) {
    [void]$vars.Remove($key)
}
$lib = Join-Path (rustc --print sysroot) 'lib/rustlib/x86_64-pc-windows-msvc/lib'
$vars['PATH'] = (Split-Path $exe) + ';' + $lib + ';' + $vars['PATH']
$vars['BEVY_ASSET_ROOT'] = $client
$vars['EMPIRE_MATCH_CONFIG'] = $match
$vars['EMPIRE_CONTENT_REGISTRY'] = $registry
$vars['EMPIRE_LAB_FOCUS'] = $focus
$vars['EMPIRE_LAB_ZOOM'] = $height
$vars['EMPIRE_AI'] = $ai
$vars['EMPIRE_SPEED'] = '1'
$vars['EMPIRE_WEBVIEW2_HUD'] = '1'
$vars['EMPIRE_ASSET_WATCH'] = '0'
$game = [System.Diagnostics.Process]::Start($launch)
try {
    $game.WaitForExit()
    exit $game.ExitCode
} finally {
    $game.Dispose()
}
