# Generated binaries are atomically published and may be pinned by hard link.
# Atomic replacement in the production pipeline therefore cannot change old demos.
# Everything else, including the exact old GLBs and sidecars, is stored once by SHA.
. "$PSScriptRoot/../../clean-workspace/filesystem.ps1"
$Editions = @('game','casting','harbour')

# These editions share most files with each other and the current desktop.
# Hash the *open handle* once per NTFS identity, not once per path (about 4x
# the reads). No persistent trust cache: another phase gets a fresh reader.
function New-EditionReader {
    if ('HearthfordReads' -as [type]) { return [HearthfordReads]::new() }
    Add-Type -TypeDefinition @'
using System;
using System.IO;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using Microsoft.Win32.SafeHandles;
public sealed class HearthfordReads {
    [StructLayout(LayoutKind.Sequential)]
    struct Info {
        public uint Flags;
        public System.Runtime.InteropServices.ComTypes.FILETIME Created, Accessed, Modified;
        public uint Volume, SizeHigh, SizeLow, Links, IdHigh, IdLow;
    }
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool GetFileInformationByHandle(SafeFileHandle file, out Info result);
    readonly Dictionary<(uint,uint,uint,long,long), string> hashes = new();
    public string Read(string path) {
        using var file = File.OpenRead(path);
        if (!GetFileInformationByHandle(file.SafeFileHandle, out var item))
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        if ((item.Flags & (uint)FileAttributes.ReparsePoint) != 0)
            throw new IOException("Linked source: " + path);
        long modified = ((long)item.Modified.dwHighDateTime << 32) | (uint)item.Modified.dwLowDateTime;
        var id = (item.Volume, item.IdHigh, item.IdLow, file.Length, modified);
        bool reusable = item.Links > 1 && (item.IdHigh != 0 || item.IdLow != 0);
        if (reusable && hashes.TryGetValue(id, out var known)) return known;
        string digest = Convert.ToHexString(SHA256.HashData(file));
        if (reusable) hashes[id] = digest;
        return digest;
    }
}
'@
    return [HearthfordReads]::new()
}

function Get-EditionHash([string]$Path) {
    $file = [IO.File]::OpenRead($Path)
    try { return [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($file)) }
    finally { $file.Dispose() }
}

function Get-EditionTree([string]$Base, [switch]$ForRemoval) {
    # Enumerate explicitly: even following a single junction would invalidate the receipt.
    $baseItem = Get-PlainItem $Base $Base
    if (!$baseItem.PSIsContainer) { throw "Not a directory: $Base" }
    $stack = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $stack.Push($baseItem)
    $files = @{}
    $dirs = [Collections.Generic.List[string]]::new()
    while ($stack.Count) {
        $dir = $stack.Pop()
        $dirs.Add($dir.FullName)
        foreach ($item in $dir.EnumerateFileSystemInfos()) {
            if ($item.Attributes -band [IO.FileAttributes]'ReparsePoint,ReadOnly,Hidden,System,Encrypted,Offline') {
                throw "Protected or linked path: $($item.FullName)"
            }
            if ($ForRemoval -and @(Get-Item -LiteralPath $item.FullName -Stream * | Where-Object Stream -ne ':$DATA').Count) {
                throw "Unarchived stream: $item"
            }
            if ($item -is [IO.DirectoryInfo]) { $stack.Push($item); continue }
            $key = [IO.Path]::GetRelativePath($Base,$item.FullName).Replace('\','/')
            $files.Add($key,$item)
        }
    }
    return @{ files=$files; dirs=$dirs }
}

function Remove-EditionTree([string]$Base, $Tree, $Receipt, $Reader) {
    foreach ($item in $Tree.files.Values) {
        $current = Get-PlainItem $Base $item.FullName
        if (!$current -or $current.PSIsContainer -or $current.Length -ne $item.Length -or
            $current.CreationTimeUtc -ne $item.CreationTimeUtc -or $current.LastWriteTimeUtc -ne $item.LastWriteTimeUtc) {
            throw "Changed file retained: $($item.FullName)"
        }
        $lock = $null
        try {
            if ($Receipt) {
                # Deny concurrent writes while checking the exact original and
                # unlinking only this directory entry, not the archive pin.
                $lock = [IO.File]::Open($current.FullName,'Open','Read','Read,Delete')
                $path = [IO.Path]::GetRelativePath($Base,$current.FullName).Replace('\','/')
                if (!$path.StartsWith('assets/') -or $Reader.Read($current.FullName) -cne $Receipt[$path.Substring(7)]) {
                    throw "Original changed: $path"
                }
            }
            Remove-Item -LiteralPath $current.FullName -ErrorAction Stop
        } finally { if ($lock) { $lock.Dispose() } }
        if (Test-Path -LiteralPath $current.FullName) { throw "Not removed: $current" }
    }
    foreach ($dir in ($Tree.dirs | Sort-Object Length -Descending)) {
        if (!(Get-PlainItem $Base $dir).PSIsContainer -or [IO.Directory]::EnumerateFileSystemEntries($dir).GetEnumerator().MoveNext()) {
            throw "Directory changed: $dir"
        }
        Remove-Item -LiteralPath $dir -ErrorAction Stop
        if (Test-Path -LiteralPath $dir) { throw "Not removed: $dir" }
    }
}

function New-EditionStage([string]$Root) {
    $dir = [IO.Path]::Combine($Root,'scratch-' + [guid]::NewGuid().ToString('N'))
    if (!(Get-PlainItem $Root $Root).PSIsContainer -or (Test-Path -LiteralPath $dir)) { throw "Unsafe stage: $dir" }
    return [IO.Directory]::CreateDirectory($dir).FullName
}

function Clear-EditionStage([string]$Root, [string]$Path) {
    if ([IO.Path]::GetDirectoryName($Path) -ne $Root -or [IO.Path]::GetFileName($Path) -notmatch '^scratch-[0-9a-f]{32}$') {
        throw "Unexpected stage: $Path"
    }
    if (Test-Path -LiteralPath $Path) {
        Remove-EditionTree $Path (Get-EditionTree $Path)
    }
}

# Audio tools and editors can overwrite an existing inode, unlike the atomic
# model publisher. Keep one private copy per digest, not one per edition.
function Test-EditableInput([string]$Name) {
    return $Name -match '^audio/|\.(json|meta)$'
}

function Add-EditionLink([string]$Path,[string]$Source) {
    $Path = Get-AbsolutePath $Path
    $Source = Get-AbsolutePath $Source
    if ([IO.File].GetMethod('CreateHardLink')) {
        $null = [IO.File]::CreateHardLink($Path,$Source)
    } else {
        $null = New-Item -ItemType HardLink -Path $Path -Target $Source -ErrorAction Stop
    }
}

function Read-EditionIndex([string]$Pack) {
    $doc = Get-PlainItem $Pack "$Pack/index.json"
    $seal = Get-PlainItem $Pack "$Pack/index.sha256"
    if (!$doc -or !$seal -or [IO.File]::ReadAllText($seal.FullName) -cne (Get-EditionHash $doc.FullName)) {
        throw 'Missing or damaged Hearthford recipe'
    }
    $index = [IO.File]::ReadAllText($doc.FullName) | ConvertFrom-Json -AsHashtable
    if ($index.format -ne 1 -or $index.views.Count -ne 3 -or $index.pins -isnot [Collections.IDictionary]) {
        throw 'Unknown recipe'
    }
    foreach ($name in $Editions) {
        $view = $index.views[$name]
        if (!$view['manifest.json'] -or !$view['texture-formats.json']) { throw "Incomplete recipe: $name" }
        $paths = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
        foreach ($path in $view.Keys) {
            if ($path -match '[\\:*?"<>|]|(^|/)(/|$)|[. ](/|$)' -or !$paths.Add($path) -or
                $view[$path] -cnotmatch '^[0-9A-F]{64}$') { throw "Invalid recipe: $path" }
        }
    }
    return $index
}

function Test-EditionPayload([string]$Pack, $Index, [string[]]$Selected = $Editions, [string]$Destination = '', [switch]$Writable) {
    # Read all referenced bytes. For a launch, verify while staging just one edition.
    $archive = Get-PlainItem $Pack "$Pack/changes.zip"
    $zip = [IO.Compression.ZipFile]::OpenRead($archive.FullName)
    $seen = @{}
    try {
        foreach ($name in $Selected) {
            foreach ($entry in $Index.views[$name].GetEnumerator()) {
                $key = $entry.Value
                $pin = $Index.pins.Contains($key)
                $target = if ($Destination) {
                    $file = [IO.Path]::GetFullPath([IO.Path]::Combine($Destination,$entry.Key))
                    if (!(Test-Within $Destination $file)) { throw "Escaped recipe: $file" }
                    $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($file))
                    $file
                }
                if ($pin) {
                    $path = [IO.Path]::Combine($Pack,'base',$key)
                    if (!$seen[$key]) {
                        if (!(Get-PlainItem $Pack $path) -or (Get-EditionHash $path) -cne $key) {
                            throw "Pinned resource changed: $($entry.Key)"
                        }
                        $seen[$key] = $true
                    }
                    if ($target) {
                        if ($Writable -or (Test-EditableInput $entry.Key)) { [IO.File]::Copy($path,$target) }
                        else { Add-EditionLink $target $path }
                    }
                } elseif ($target -or !$seen[$key]) {
                    $member = $zip.GetEntry($key)
                    if (!$member) { throw "Missing resource: $($entry.Key)" }
                    $stream = $member.Open()
                    try {
                        if ($target) {
                            $out = [IO.File]::Open($target,'CreateNew','Write','None')
                            try { $stream.CopyTo($out) } finally { $out.Dispose() }
                            $digest = Get-EditionHash $target
                        } else {
                            $digest = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($stream))
                        }
                    } finally { $stream.Dispose() }
                    if ($digest -cne $key) { throw "Invalid resource: $($entry.Key)" }
                    $seen[$key] = $true
                }
            }
        }
    } finally { $zip.Dispose() }
}

function Save-EditionStore([string]$Folder, [string]$Live, [switch]$Apply) {
    $pack = Join-Path $Folder '.editions'
    if (Test-Path -LiteralPath $pack) { throw 'Archive already exists. Use Verify, Probe or Retire.' }
    $index = @{ format=1; views=@{}; pins=@{} }
    $changes = @{}
    $source = @{}
    $reader = New-EditionReader
    foreach ($name in $Editions) {
        $base = Join-Path $Folder "$name/assets"
        $tree = Get-EditionTree $base
        $view = @{}
        foreach ($entry in $tree.files.GetEnumerator()) {
            $path = $entry.Key
            $file = $entry.Value
            $hash = $reader.Read($file.FullName)
            $view[$path] = $hash
            if ($index.pins.Contains($hash)) { continue }
            if (!$source.Contains($path)) {
                $main = Get-PlainItem $Live (Join-Path $Live $path)
                $source[$path] = if ($main) { $reader.Read($main.FullName) } else { '' }
            }
            if ($source[$path] -ceq $hash) {
                $index.pins[$hash] = $path
                $changes.Remove($hash)
            } elseif (!$changes.Contains($hash)) {
                $changes[$hash] = $file.FullName
            }
        }
        if (!$view['manifest.json'] -or !$view['texture-formats.json']) { throw "Incomplete source: $base" }
        $index.views[$name] = $view
        Write-Host "$name : $($view.Count) files"
    }
    Write-Host "Unique content: $($index.pins.Count) shared, $($changes.Count) archived differences"
    if (!$Apply) { return }
    $stage = New-EditionStage $Folder
    try {
        $pins = [IO.Directory]::CreateDirectory("$stage/base")
        foreach ($entry in $index.pins.GetEnumerator()) {
            $main = Get-PlainItem $Live (Join-Path $Live $entry.Value)
            $path = [IO.Path]::Combine($pins.FullName,$entry.Key)
            if (Test-EditableInput $entry.Value) { [IO.File]::Copy($main.FullName,$path) }
            else { Add-EditionLink $path $main.FullName }
        }
        $zip = [IO.Compression.ZipFile]::Open("$stage/changes.zip",'Create')
        try {
            foreach ($item in $changes.GetEnumerator()) {
                $null = [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip,$item.Value,$item.Key,'Optimal')
            }
        } finally { $zip.Dispose() }
        [IO.File]::WriteAllText("$stage/index.json",($index | ConvertTo-Json -Depth 6 -Compress))
        [IO.File]::WriteAllText("$stage/index.sha256",(Get-EditionHash "$stage/index.json"))
        Test-EditionPayload $stage (Read-EditionIndex $stage)
        [IO.Directory]::Move($stage,$pack)
        Write-Host 'Verified and published dist/hearthford/.editions; resident editions unchanged.'
    } finally { Clear-EditionStage $Folder $stage }
}
