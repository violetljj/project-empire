[CmdletBinding()]
param(
    [string] $SceneDirectory = (Join-Path $PSScriptRoot 'local/history-scene'),
    [string] $Executable = (Join-Path $PSScriptRoot 'target/release/empire-native.exe'),
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string] $Label = 'native',
    [ValidateRange(1, 20)][int] $Rounds = 3,
    [ValidateSet('dx12','vulkan')][string[]] $Backends = @('dx12','vulkan'),
    [switch] $Live,
    [string] $RuntimeDirectory = (Join-Path $PSScriptRoot 'local/live-runtime'),
    [ValidateRange(0,7180)][int] $StartTick = 7180,
    [ValidateRange(1,3600)][int] $Seconds = 8,
    [string] $OutputDirectory,
    [ValidateRange(1,20)][int] $FirstRound = 1
)
$ErrorActionPreference = 'Stop'
if ($Live -and -not $PSBoundParameters.ContainsKey('SceneDirectory')) {
    $SceneDirectory = Join-Path $PSScriptRoot 'local/live-scene-complete'
}
if ($OutputDirectory -and $Backends.Length -ne 1) { throw 'Use a single backend with an explicit output directory.' }
$modeArgs = @()
if ($Live) {
    $runtime = (Resolve-Path -LiteralPath $RuntimeDirectory).Path
    $modeArgs = @('--live','--runtime',$runtime,'--start-tick',"$StartTick")
}
$scene = (Resolve-Path -LiteralPath $SceneDirectory).Path
$sceneHashes = [ordered]@{}
foreach ($file in @('scene.json', 'scene.bin', 'fog.rgba')) {
    $sceneFile = Join-Path $scene $file
    if (Test-Path -LiteralPath $sceneFile) {
        $sceneHashes[$file] = (Get-FileHash -LiteralPath $sceneFile -Algorithm SHA256).Hash.ToLowerInvariant()
    }
}
$sha = (Get-FileHash -LiteralPath $Executable -Algorithm SHA256).Hash.ToLowerInvariant()
$binDir = Join-Path $PSScriptRoot 'local/bin'
New-Item -ItemType Directory -Path $binDir -Force | Out-Null
$binary = Join-Path $binDir "$sha.exe"
if (-not (Test-Path -LiteralPath $binary)) { Copy-Item -LiteralPath $Executable -Destination $binary }
$root = Join-Path $PSScriptRoot 'local/comparison'
if ($Live) { $root = Join-Path $PSScriptRoot 'local/live-comparison' }
for ($round = $FirstRound; $round -lt ($FirstRound + $Rounds); $round++) {
    for ($slot = 0; $slot -lt $Backends.Length; $slot++) {
        $backend = $Backends[($slot + $round - 1) % $Backends.Length]
        $dir = Join-Path $root "$Label-$backend/round-$round"
        if ($OutputDirectory) { $dir = Join-Path $OutputDirectory "round-$round" }
        if (Test-Path -LiteralPath (Join-Path $dir 'run.json')) { throw "Existing measurement: $dir" }
        $background = (Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'").PercentProcessorTime
        $launched = [datetime]::UtcNow
        $benchArgs = @('--backend',$backend,'--scene',$scene,'--benchmark',$dir,'--width','1913','--height','1005','--warmup','8','--seconds',"$Seconds")
        if ($Live) {
            python (Join-Path $PSScriptRoot 'qa/run_monitored.py') $dir $binary @modeArgs @benchArgs
        } else {
            & $binary @modeArgs @benchArgs
        }
        if ($LASTEXITCODE -ne 0) { throw "$backend round $round failed with $LASTEXITCODE" }
        [ordered]@{
            executableSha256 = $sha
            sceneSha256 = $sceneHashes
            startedUtc = $launched.ToString('o')
            finishedUtc = [datetime]::UtcNow.ToString('o')
            backgroundCpuPctBeforeLaunch = $background
            backgroundCpuPctAfterExit = (Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'").PercentProcessorTime
            order = $slot + 1
            round = $round
        } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $dir 'host.json') -Encoding utf8
    }
}
