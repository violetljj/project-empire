[CmdletBinding()]
param(
    [string] $SceneDirectory = (Join-Path $PSScriptRoot 'local/history-scene'),
    [string] $Executable = (Join-Path $PSScriptRoot 'target/release/empire-native.exe'),
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string] $Label = 'native',
    [ValidateRange(1, 20)][int] $Rounds = 3,
    [ValidateSet('dx12','vulkan')][string[]] $Backends = @('dx12','vulkan')
)
$ErrorActionPreference = 'Stop'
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
for ($round = 1; $round -le $Rounds; $round++) {
    for ($slot = 0; $slot -lt $Backends.Length; $slot++) {
        $backend = $Backends[($slot + $round - 1) % $Backends.Length]
        $dir = Join-Path $root "$Label-$backend/round-$round"
        if (Test-Path -LiteralPath (Join-Path $dir 'run.json')) { throw "Existing measurement: $dir" }
        $background = (Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'").PercentProcessorTime
        $launched = [datetime]::UtcNow
        & $binary --backend $backend --scene $scene --benchmark $dir --width 1913 --height 1005 --warmup 8 --seconds 8
        if ($LASTEXITCODE -ne 0) { throw "$backend round $round failed with $LASTEXITCODE" }
        [ordered]@{
            executableSha256 = $sha
            sceneSha256 = $sceneHashes
            startedUtc = $launched.ToString('o')
            finishedUtc = [datetime]::UtcNow.ToString('o')
            backgroundCpuPctBeforeLaunch = $background
            order = $slot + 1
            round = $round
        } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $dir 'host.json') -Encoding utf8
    }
}
