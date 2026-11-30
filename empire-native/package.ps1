[CmdletBinding()]
param(
    [string] $SceneDirectory,
    [string] $Destination,
    [switch] $Live,
    [string] $RuntimeDirectory = (Join-Path $PSScriptRoot 'local/live-runtime'),
    [switch] $SkipBuild,
    [switch] $RebuildScene,
    [switch] $Zip
)

$ErrorActionPreference = 'Stop'
if (-not $SceneDirectory) {
    $sceneName = if ($Live) { 'local/live-scene-complete' } else { 'local/history-terrain-scene' }
    $SceneDirectory = Join-Path $PSScriptRoot $sceneName
}
if (-not $Destination) {
    $bundleName = if ($Live) { 'dist/Blackwood-Live-Windows-x64' } else { 'dist/Blackwood-Windows-x64' }
    $Destination = Join-Path $PSScriptRoot $bundleName
}
if ($RebuildScene -or (-not (Test-Path -LiteralPath (Join-Path $SceneDirectory 'scene.json')) -and -not $PSBoundParameters.ContainsKey('SceneDirectory'))) {
    $frozen = Join-Path $PSScriptRoot 'local/history'
    node (Join-Path $PSScriptRoot 'bench/freeze-blackwood.mjs')
    if ($LASTEXITCODE -ne 0) { throw 'historical replay or asset verification failed' }
    node (Join-Path $PSScriptRoot 'import/terrain-native/export.mjs')
    if ($LASTEXITCODE -ne 0) { throw 'historical terrain bake failed' }
    if (-not $Live) {
        node (Join-Path $PSScriptRoot 'import/terrain-native/fog.mjs')
        if ($LASTEXITCODE -ne 0) { throw 'historical player visibility export failed' }
    }
    $packArguments = @($frozen, $SceneDirectory, '--terrain-dir', (Join-Path $frozen 'terrain'))
    if ($Live) { $packArguments += '--live' }
    node (Join-Path $PSScriptRoot 'import/pack.mjs') @packArguments
    if ($LASTEXITCODE -ne 0) { throw 'native scene import failed' }
}
$source = (Resolve-Path -LiteralPath $SceneDirectory).Path
$sceneInfo = Get-Content -LiteralPath (Join-Path $source 'scene.json') -Raw | ConvertFrom-Json
if (-not $sceneInfo.fixtureSha256 -or $sceneInfo.tick -ne 7180 -or $sceneInfo.stateHash -ne 3581061998) {
    throw 'The distribution expects the verified tick 7180 Blackwood Pass replay.'
}
if ([bool]$Live -ne [bool]$sceneInfo.live) { throw 'The selected package mode does not match the scene.' }
$runtimeParts = @()
if ($Live) {
    if (-not $PSBoundParameters.ContainsKey('RuntimeDirectory') -and (
        -not $SkipBuild -or -not (Test-Path -LiteralPath (Join-Path $RuntimeDirectory 'manifest.json'))
    )) {
        node (Join-Path $PSScriptRoot 'live/build-host.mjs') $RuntimeDirectory
        if ($LASTEXITCODE -ne 0) { throw 'simulation runtime build failed' }
    }
    $RuntimeDirectory = (Resolve-Path -LiteralPath $RuntimeDirectory).Path
    $runtimeInfo = Get-Content -LiteralPath (Join-Path $RuntimeDirectory 'manifest.json') -Raw | ConvertFrom-Json -AsHashtable
    if ($runtimeInfo.revision -ne $sceneInfo.sourceRevision) { throw 'The simulation and assets use different rules revisions.' }
    $replayHash = (Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'bench/fixtures/forest-t7180.replay.json')).Hash
    if ($runtimeInfo.files['replay.json'] -ne $replayHash) { throw 'The runtime contains a different replay.' }
    foreach ($required in 'node.exe', 'host.mjs', 'replay.json', 'LICENSE-node.txt', 'LICENSE-zod.txt') {
        if (-not $runtimeInfo.files.Contains($required)) { throw "Runtime manifest is missing $required" }
    }
    foreach ($file in $runtimeInfo.files.Keys) {
        if ($file -notmatch '^[\w.-]+$' -or $file -in '.', '..', 'manifest.json') { throw "Invalid runtime file: $file" }
        if ((Get-FileHash -LiteralPath (Join-Path $RuntimeDirectory $file)).Hash -ne $runtimeInfo.files[$file]) {
            throw "Runtime checksum mismatch: $file"
        }
    }
    $runtimeParts = @('manifest.json') + @($runtimeInfo.files.Keys)
}
if (-not $SkipBuild) {
    cargo build --locked --release --manifest-path (Join-Path $PSScriptRoot 'Cargo.toml')
    if ($LASTEXITCODE -ne 0) { throw 'cargo build failed' }
}
$manifest = cargo metadata --no-deps --format-version 1 --manifest-path (Join-Path $PSScriptRoot 'Cargo.toml') | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'cargo metadata failed' }
$binary = Get-Item -LiteralPath (Join-Path $manifest.target_directory 'release/empire-native.exe')
$bundle = [IO.Path]::GetFullPath($Destination)
$sceneOutput = Join-Path $bundle 'scene'
New-Item -ItemType Directory -Path $bundle,$sceneOutput -Force | Out-Null
Copy-Item -LiteralPath $binary.FullName -Destination (Join-Path $bundle 'empire-native.exe')
$parts = @('scene.json', 'scene.bin')
if (-not $Live -and $sceneInfo.terrain_variant -eq 'authored') { $parts += @('fog.json', 'fog.rgba') }
$parts += @($sceneInfo.textures | Select-Object -Unique)
New-Item -ItemType Directory -Path (Join-Path $sceneOutput 'textures') -Force | Out-Null
foreach ($part in $parts) {
    Copy-Item -LiteralPath (Join-Path $source $part) -Destination (Join-Path $sceneOutput $part) -Force
}
if ($Live) {
    $runtimeOutput = Join-Path $bundle 'runtime'
    New-Item -ItemType Directory -Path $runtimeOutput -Force | Out-Null
    foreach ($part in $runtimeParts) {
        Copy-Item -LiteralPath (Join-Path $RuntimeDirectory $part) -Destination (Join-Path $runtimeOutput $part) -Force
    }
    $instructions = @'
代号：帝国 · 黑林隘道 3v3 实时模拟

双击 empire-native.exe，保留同目录的 scene 和 runtime。开发机以外也可离线使用。
程序从历史记录恢复到第 7180 tick，六席继续对局。Rust 窗口使用 wgpu 渲染，配套 Node/V8 宿主运行原版 20 TPS 模拟和 AI。
空格暂停或继续，按住鼠标左键或中键平移，滚轮缩放，R 回到原机位，Esc 退出。

从开局运行
  empire-native.exe --start-tick 0

用原版对照镜头采集帧间隔和截图
  empire-native.exe --backend dx12 --benchmark benchmarks/live-dx12-01
  empire-native.exe --backend vulkan --benchmark benchmarks/live-vulkan-01

基准窗口为 1913×1005。每次测量使用新的输出目录，原始逐帧数据见 run.json。
运行时和依赖的许可证随 runtime 目录提供。其他参数见 empire-native.exe --help。
'@
} else {
    $instructions = @'
代号：帝国 · 黑林隘道

双击 empire-native.exe。scene 文件夹与 EXE 放在一起。
六国 3v3，第 7180 tick 起的 8 秒动态战场，循环播放。
空格暂停，按住鼠标左键或中键平移，滚轮缩放，R 回到原机位，Esc 退出。

指定后端
  empire-native.exe --backend dx12
  empire-native.exe --backend vulkan

复测同一条镜头轨迹（结果写到新目录）
  empire-native.exe --backend dx12 --benchmark benchmarks/dx12-01

计时与截图使用实际 1913×1005 像素，8 秒预热后采样 8 秒。
run.json 记录应用帧间隔、CPU 提交时间和显卡信息，near.png、far.png 为两个固定机位。
运行正常时无需安装 Rust 或 Node。更多选项见 empire-native.exe --help。
'@
}
$instructions | Set-Content -LiteralPath (Join-Path $bundle '使用说明.txt') -Encoding utf8BOM
Write-Output $bundle
if ($Zip) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $archivePath = "$bundle.zip"
    $temporary = "$archivePath.$([guid]::NewGuid().ToString('N')).tmp"
    try {
        $zipFile = [IO.Compression.ZipFile]::Open($temporary, [IO.Compression.ZipArchiveMode]::Create)
        try {
            $entries = @('empire-native.exe', '使用说明.txt') + @($parts | ForEach-Object { "scene/$_" })
            $entries += @($runtimeParts | ForEach-Object { "runtime/$_" })
            foreach ($entry in $entries) {
                [void][IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
                    $zipFile, (Join-Path $bundle $entry), $entry, [IO.Compression.CompressionLevel]::Optimal)
            }
        } finally { $zipFile.Dispose() }
        Move-Item -LiteralPath $temporary -Destination $archivePath -Force
        Write-Output $archivePath
    } finally {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary }
    }
}
