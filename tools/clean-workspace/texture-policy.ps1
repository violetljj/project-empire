# Only the content-addressed encoder cache belongs here. Never walk authoring,
# VAT, material sidecars, QA output or arbitrary EMPIRE_DESKTOP_ASSET_ROOT paths.
function Read-TextureUsage([string]$Root, $Manifest) {
    if ($Manifest.schemaVersion -ne 1 -or !$Manifest.models.Count) { throw 'Empty or unsupported texture map' }
    $live = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $embedded = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $sidecars = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $models = Get-PlainItem $Root (Join-Path $Root 'models/v2')
    $remaining = [Collections.Generic.HashSet[string]]::new([string[]]$Manifest.models.Keys)
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        foreach ($file in $models.EnumerateFiles('*.glb')) {
            if ($file.Attributes.HasFlag([IO.FileAttributes]::ReparsePoint)) { throw "Linked GLB: $file" }
            $key = "models/v2/$($file.Name)"
            $data = [IO.File]::ReadAllBytes($file.FullName)
            $length = [BitConverter]::ToUInt32($data, 12)
            if ([BitConverter]::ToUInt32($data, 0) -ne 0x46546c67 -or [BitConverter]::ToUInt32($data, 4) -ne 2 -or
                [BitConverter]::ToUInt32($data, 8) -ne $data.Length -or [BitConverter]::ToUInt32($data, 16) -ne 0x4e4f534a) {
                throw "Invalid desktop GLB: $key"
            }
            $doc = [Text.Encoding]::UTF8.GetString($data, 20, $length) | ConvertFrom-Json -AsHashtable -Depth 100
            foreach ($ref in @($doc.images) + @($doc.buffers)) {
                if ($ref.uri -and $ref.uri -notlike 'data:*') { throw "External URI in $key; review texture references first." }
            }
            if (!$remaining.Remove($key)) { continue }
            $model = $Manifest.models[$key]
            if ($model.images -isnot [array] -or $model.auxiliary -isnot [array]) { throw "Bad texture map for $key" }
            foreach ($aux in $model.auxiliary) { [void]$sidecars.Add($aux.png) }
            foreach ($pair in $model.images + $model.auxiliary) {
                if (!$pair.png -or !$pair.ktx2) { throw "Incomplete texture entry for $key" }
                [void]$live.Add($pair.png)
                [void]$live.Add($pair.ktx2)
                # The readable canopy redirects to RGBA8, but still caches the ordinary BC7 pair.
                [void]$live.Add([IO.Path]::ChangeExtension($pair.png, 'ktx2'))
            }
            foreach ($image in $model.images) {
                if ($image.png -cnotmatch '^textures/v2/([a-f0-9]{64})-' -or $embedded.Contains($image.png)) { continue }
                $hash = $Matches[1]
                $index = $image.imageIndex
                if ($null -eq $index -or $index -lt 0 -or $index -ge $doc.images.Count) { continue }
                $source = $doc.images[$index]
                if ($source.mimeType -ne 'image/png' -or $null -eq $source.bufferView) { continue }
                $view = $doc.bufferViews[$source.bufferView]
                $start = 28 + $length + $view.byteOffset
                if ($view.buffer -ne 0 -or !$view.byteLength -or $start + $view.byteLength -gt $data.Length) { continue }
                if ([Convert]::ToHexString($sha.ComputeHash($data, $start, $view.byteLength)) -eq $hash) {
                    [void]$embedded.Add($image.png)
                }
            }
        }
    } finally { $sha.Dispose() }
    if ($remaining.Count) { throw "Texture map refers to $($remaining.Count) missing models; no cleanup." }
    $embedded.ExceptWith($sidecars)
    return @{ live=$live; embedded=$embedded }
}

function Get-TextureCandidates([string]$Root, $Usage) {
    $textures = Get-PlainItem $Root (Join-Path $Root 'textures/v2')
    $receipts = Get-PlainItem $Root (Join-Path $Root '.desktop-cache/textures/textures/v2')
    if (!$textures.PSIsContainer -or !$receipts.PSIsContainer) { throw 'Missing texture cache or encoder receipts' }
    $protected = [IO.FileAttributes]::ReparsePoint -bor [IO.FileAttributes]::ReadOnly -bor [IO.FileAttributes]::Hidden -bor [IO.FileAttributes]::System
    foreach ($file in $textures.EnumerateFiles()) {
        if ($file.Name -cnotmatch '^(([a-f0-9]{64})-(?:linear|srgb)(?:-mask-[0-9_]+)?)\.(png|ktx2)$') { continue }
        $stem, $digest, $ext = $Matches[1], $Matches[2], $Matches[3]
        $key = 'textures/v2/' + $file.Name
        $duplicate = $ext -eq 'png' -and $Usage.embedded.Contains($key)
        if ($Usage.live.Contains($key) -and !$duplicate) { continue }
        $receipt = [IO.FileInfo]::new((Join-Path $receipts.FullName "$stem.png.json"))
        if (!$receipt.Exists -or $receipt.Attributes -band $protected -or $file.Attributes -band $protected -or $file.LinkType) {
            $Usage.skipped++; continue
        }
        $record = [IO.File]::ReadAllText($receipt.FullName) | ConvertFrom-Json -AsHashtable
        if ($record.version -ne 1 -or $record.pngHash -cne $digest -or $record.pair.png -cne "textures/v2/$stem.png" -or
            $record.pair.ktx2 -cne "textures/v2/$stem.ktx2") { $Usage.skipped++; continue }
        $hash = if ($ext -eq 'png') { $digest } else { $record.ktxHash }
        if ($hash -cnotmatch '^[a-f0-9]{64}$') { $Usage.skipped++; continue }
        [pscustomobject]@{ path=$file.FullName; hash=$hash; kind=if ($duplicate) { 'embedded' } else { 'obsolete' } }
    }
}

function Invoke-TextureCleanup([string]$Root, [switch]$Apply) {
    $manifest = Get-PlainItem $Root (Join-Path $Root 'texture-formats.json')
    if (!$manifest) { throw 'No texture map; populate this desktop checkout before cleanup.' }
    # Keep the same live set until the last unlink. publish() atomically renames
    # this manifest; denying delete/write also excludes out-of-band publishers.
    $lease = [IO.File]::Open($manifest.FullName, 'Open', 'Read', 'Read')
    try {
        $mapping = [IO.File]::ReadAllText($manifest.FullName) | ConvertFrom-Json -AsHashtable
        $usage = Read-TextureUsage $Root $mapping
        $usage.skipped = 0
        $candidates = @(Get-TextureCandidates $Root $usage)
        $count = 0; $bytes = 0L; $duplicates = 0; $skipped = $usage.skipped
        foreach ($candidate in $candidates) {
            $path = $candidate.path
            $item = Get-PlainItem $Root $path
            if (!$item -or $item.LinkType -or $item.PSIsContainer -or
                @(Get-Item -LiteralPath $path -Stream * | Where-Object Stream -ne ':$DATA').Count) {
                $skipped++; continue
            }
            $stream = [IO.File]::Open($path, 'Open', 'Read', 'Delete')
            try {
                $actual = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($stream))
                if ($actual -ne $candidate.hash) { $skipped++; continue }
                if ($Apply) { Remove-Item -LiteralPath $path -ErrorAction Stop }
                $bytes += $stream.Length
                $count++
                if ($candidate.kind -eq 'embedded') { $duplicates++ }
            } finally { $stream.Dispose() }
            if ($Apply -and (Test-Path -LiteralPath $path)) { throw "File still present: $path" }
        }
        return [pscustomobject]@{ files=$count; bytes=$bytes; embedded=$duplicates; obsolete=$count-$duplicates; skipped=$skipped }
    } finally { $lease.Dispose() }
}
