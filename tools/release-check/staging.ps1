# Never change an installation supplied by the caller. Staging is specific to
# one invocation, outside the checkout, and cannot contain link destinations.
param([switch]$UserTemp)

function Get-EmpireTempParent {
    $base = [Environment]::GetFolderPath('LocalApplicationData')
    if (!$base) { throw 'Missing Windows local application data folder' }
    $temp = Get-Item -LiteralPath (Join-Path $base 'Temp') -ErrorAction Stop
    $repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath
    if (!$temp.PSIsContainer -or $temp.Attributes -band [IO.FileAttributes]::ReparsePoint -or
        $temp.FullName -eq $repo -or $temp.FullName.StartsWith($repo + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Expected a local Temp folder outside the checkout'
    }
    return $temp.FullName
}

if ($UserTemp) {
    $ErrorActionPreference = 'Stop'
    Get-EmpireTempParent
    return
}

function Resolve-EmpireStaging {
    param(
        [Parameter(Mandatory)][string]$Directory,
        [Parameter(Mandatory)][string]$Owner,
        [switch]$Cleanup
    )
    $root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath
    $parent = [IO.Directory]::GetParent($root).FullName
    $path = (Resolve-Path -LiteralPath $Directory).ProviderPath
    $folder = [IO.DirectoryInfo]::new($path)
    if ($path -ne [IO.Path]::GetFullPath($Directory) -or
        ($folder.Parent.FullName -ne $parent -and $folder.Parent.FullName -ne (Get-EmpireTempParent)) -or
        $folder.Name -cnotmatch '^\.empire-release-[A-Za-z0-9]{6}$' -or
        $folder.Attributes -band [IO.FileAttributes]::ReparsePoint -or
        [IO.File]::GetAttributes((Join-Path $path '.owner')) -band [IO.FileAttributes]::ReparsePoint -or
        [IO.File]::ReadAllText((Join-Path $path '.owner')) -cne $Owner) {
        throw "Not this run's external staging directory: $path"
    }
    $pending = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    # WinINet can create a hidden compatibility junction in a fresh profile.
    # Only accept that one name → its physical IE sibling; never follow it.
    $aliases = [Collections.Generic.List[IO.FileSystemInfo]]::new()
    $privateEntries = [Collections.Generic.List[IO.FileSystemInfo]]::new()
    $flags = [IO.FileAttributes]'Hidden,System,ReadOnly'
    $pending.Push($folder)
    while ($pending.Count) {
        foreach ($entry in $pending.Pop().EnumerateFileSystemInfos()) {
            $relative = [IO.Path]::GetRelativePath($path, $entry.FullName)
            if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                if ($relative -match '^(profile|previous)\\AppData\\Local\\Microsoft\\Windows\\INetCache\\Content\.IE5$' -and
                    $entry.LinkType -eq 'Junction') {
                    $ie = [IO.DirectoryInfo]::new((Join-Path $entry.Parent.FullName 'IE'))
                    if ($entry.LinkTarget -eq $ie.FullName -and $ie.Exists -and
                        -not ($ie.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
                        $aliases.Add($entry)
                        continue
                    }
                }
                throw "Refusing a reparse point in external staging: $($entry.FullName)"
            }
            if ($Cleanup -and $entry.Attributes -band $flags -and $relative -match '^(profile|previous)\\') {
                $privateEntries.Add($entry)
            }
            if ($entry.Attributes -band [IO.FileAttributes]::Directory) { $pending.Push($entry) }
        }
    }
    if ($Cleanup) {
        # Only after the entire tree passes. Remove the alias alone, never its target.
        foreach ($alias in $aliases) {
            $alias.Attributes = $alias.Attributes -band (-bnot $flags)
            Remove-Item -LiteralPath $alias.FullName -ErrorAction Stop
            if (Test-Path -LiteralPath $alias.FullName) { throw 'Cache junction still present' }
        }
        foreach ($item in $privateEntries) {
            $item.Attributes = $item.Attributes -band (-bnot $flags)
        }
    }
    return $path
}
