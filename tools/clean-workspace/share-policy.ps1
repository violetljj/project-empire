# Only disposable desktop exports written by stage + rename. No Git inputs or source art.
function Get-ShareableExports([string]$Workspace) {
    $prefix = 'crates/empire-client/assets/'
    $list = & git -C $Workspace ls-files --others --ignored --exclude-standard -- (
        $prefix+'models/v2') ($prefix+'vat') ($prefix+'textures/v2')
    if ($LASTEXITCODE) { throw "Cannot identify ignored exports in $Workspace" }
    $paths = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
    foreach ($path in $list) {
        if (!$path.StartsWith($prefix)) {continue}
        $rel = $path.Substring($prefix.Length)
        if ($rel -cmatch '^(models/v2/v2_[a-z0-9_]+\.glb|vat/v2_[a-z0-9_]+/(positions|normals)\.png|textures/v2/[0-9a-f]{64}-(linear|srgb)(-mask-[0-9_]+)?\.(ktx2|png))$') {
            [void]$paths.Add($rel)
        }
    }
    return ,$paths
}

function Join-IdenticalExport([string]$Primary, [string]$Art, [string]$Relative, [switch]$Apply) {
    $source = Get-PlainItem $Primary (Join-Path $Primary $Relative)
    $dest = Get-PlainItem $Art (Join-Path $Art $Relative)
    if (!$dest -or !$source -or $source.PSIsContainer -or $dest.PSIsContainer -or
        $source.Length -ne $dest.Length -or $source.Length -lt 65536) { return 0L }
    # Even an otherwise unrelated second link may belong to a playable demo.
    # Never replace an already shared target; donor links are not modified.
    if ($dest.LinkType -or ($source.Attributes -bor $dest.Attributes) -band
        [IO.FileAttributes]'Hidden,System,ReadOnly,Encrypted,Offline,SparseFile') { return 0L }
    $left = $null
    $right = $null
    $stage = $null
    try {
        $left = [IO.File]::Open($source.FullName,'Open','Read','Read')
        $right = [IO.File]::Open($dest.FullName,'Open','Read','Delete')
        $hash = [Security.Cryptography.SHA256]
        if ([Convert]::ToHexString($hash::HashData($left)) -cne [Convert]::ToHexString($hash::HashData($right))) { return 0L }
        foreach ($file in $source,$dest) {
            if (@(Get-Item -LiteralPath $file.FullName -Stream * | Where-Object Stream -ne ':$DATA').Count) { return 0L }
        }
        if ($Apply) {
            $name = $dest.FullName + '.' + [guid]::NewGuid().ToString('N') + '.share'
            $stage = New-Item -ItemType HardLink -Path $name -Target $source.FullName -ErrorAction Stop
            $now = Get-PlainItem $Art $dest.FullName
            if (!$now -or $now.LinkType -or $now.LastWriteTimeUtc -ne $dest.LastWriteTimeUtc -or
                $now.CreationTimeUtc -ne $dest.CreationTimeUtc -or $now.Length -ne $right.Length) {
                throw "Export changed during sharing: $Relative"
            }
            # MoveFileEx on Windows needs both handles closed, including the donor's
            # (the staging link is the very same file). The sweep owns job-lock.
            $left.Dispose(); $right.Dispose()
            [IO.File]::Move($stage.FullName,$dest.FullName,$true)
            $stage = $null
        }
        return $source.Length
    } finally {
        if ($right) { $right.Dispose() }
        if ($left) { $left.Dispose() }
        if ($stage) {
            Remove-Item -LiteralPath $stage.FullName -ErrorAction Stop
            if (Test-Path -LiteralPath $stage.FullName) { throw 'Sharing stage still present.' }
        }
    }
}

function Invoke-ExportSharing([string]$Primary, [string]$Art, [switch]$Apply) {
    $paths = Get-ShareableExports $Primary
    $paths.IntersectWith((Get-ShareableExports $Art))
    $source = Join-Path $Primary 'crates/empire-client/assets'
    $dest = Join-Path $Art 'crates/empire-client/assets'
    $stats = [ordered]@{ candidates=$paths.Count; files=0; logicalBytes=0L; busy=0 }
    foreach ($path in $paths) {
        try {
            $size = Join-IdenticalExport $source $dest $path -Apply:$Apply
            if ($size -gt 0) { $stats.files++; $stats.logicalBytes += $size }
        } catch [IO.IOException] {
            if (($_.Exception.HResult -band 0xffff) -notin 32,33) { throw }
            $stats.busy++
        }
    }
    return $stats
}
