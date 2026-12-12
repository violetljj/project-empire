$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'texture-policy.ps1')
$base = Get-AbsolutePath (Join-Path $PSScriptRoot '../../tmp')
$root = Join-Path $base ('test-textures-' + [guid]::NewGuid().ToString('N'))
function Write-ExamplePair([string]$Sample) {
    $png = [Text.Encoding]::UTF8.GetBytes($Sample)
    $hash = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($png)).ToLowerInvariant()
    $key = "textures/v2/$hash-srgb"
    $pair = @{ png="$key.png"; ktx2="$key.ktx2" }
    foreach ($file in $pair.Values) { [IO.File]::WriteAllBytes((Join-Path $root $file), $png) }
    $receipt = @{ version=1; pngHash=$hash; ktxHash=$hash; pair=$pair }
    [IO.File]::WriteAllText((Join-Path $root ".desktop-cache/textures/$key.png.json"), (Get-CompactJson $receipt))
    return $pair
}
try {
    foreach ($dir in 'textures/v2','.desktop-cache/textures/textures/v2','models/v2') {
        [void][IO.Directory]::CreateDirectory((Join-Path $root $dir))
    }
    $live = Write-ExamplePair 'abcd'
    $aux = Write-ExamplePair 'auxiliary'
    $old = Write-ExamplePair 'stale'
    $edited = Write-ExamplePair 'local'
    [IO.File]::AppendAllText((Join-Path $root $edited.png),'keep')
    $doc = '{"images":[{"mimeType":"image/png","bufferView":0}],"buffers":[{"byteLength":4}],"bufferViews":[{"buffer":0,"byteLength":4}]}'
    $doc = $doc.PadRight([Math]::Ceiling($doc.Length / 4) * 4)
    $writer = [IO.BinaryWriter]::new([IO.File]::Create((Join-Path $root 'models/v2/test.glb')))
    try {
        foreach ($i in 0x46546c67,2,($doc.Length+32),$doc.Length,0x4e4f534a) { $writer.Write([int]$i) }
        $writer.Write([Text.Encoding]::UTF8.GetBytes($doc)); $writer.Write(4); $writer.Write(0x004e4942)
        $writer.Write([Text.Encoding]::UTF8.GetBytes('abcd'))
    } finally { $writer.Dispose() }
    $canopy = $live.ktx2.Replace('.ktx2','-canopy-rgba8.ktx2')
    $mapping = @{ schemaVersion=1; models=@{'models/v2/test.glb'=@{
        images=@(@{ png=$live.png; ktx2=$canopy; imageIndex=0 }); auxiliary=@($aux)
    }}}
    $manifest = Join-Path $root 'texture-formats.json'
    [IO.File]::WriteAllText($manifest,(Get-CompactJson $mapping))
    $result = Invoke-TextureCleanup $root
    if ($result.embedded -ne 1 -or $result.obsolete -ne 3 -or $result.skipped -ne 1 -or
        !(Test-Path -LiteralPath (Join-Path $root $old.png))) { throw (Get-CompactJson $result) }
    $mapping.models['models/v2/test.glb'].auxiliary = @($aux, $live)
    [IO.File]::WriteAllText($manifest,(Get-CompactJson $mapping))
    if ((Invoke-TextureCleanup $root).embedded) { throw 'Sidecar also referenced as an embedded PNG' }
    $mapping.models['models/v2/test.glb'].auxiliary = @($aux)
    [IO.File]::WriteAllText($manifest,(Get-CompactJson $mapping))
    $result = Invoke-TextureCleanup $root -Apply
    foreach ($key in $aux.png,$aux.ktx2,$live.ktx2,$edited.png) {
        if (!(Test-Path -LiteralPath (Join-Path $root $key))) { throw "Lost $key" }
    }
    if ($result.files -ne 4 -or (Invoke-TextureCleanup $root).files) { throw 'Incorrect cleanup or repeat pass.' }
    [IO.File]::WriteAllText($manifest,'{"schemaVersion":1,"models":{}}')
    $blocked=$false
    try { Invoke-TextureCleanup $root -Apply } catch { $blocked=$_.Exception.Message -match 'Empty or unsupported' }
    if (!$blocked) { throw 'An empty map must not authorize cleanup' }
    Write-Host 'PASS duplicate PNG, stale cache, changed file, live BC7/canopy and sidecar, empty map, repeat pass'
} finally {
    if (Test-Path -LiteralPath $root) {
        $resolved = (Resolve-Path -LiteralPath $root).ProviderPath
        if ($resolved -ne $root -or !(Get-PlainItem $base $resolved).PSIsContainer -or
            @(Get-ChildItem -LiteralPath $resolved -Recurse -Force -Attributes ReparsePoint).Count) { throw "Unsafe fixture: $resolved" }
        Remove-Item -LiteralPath $resolved -Recurse -ErrorAction Stop
        if (Test-Path -LiteralPath $resolved) { throw "Fixture still present: $resolved" }
    }
}
