# Remove only the scratch installation created by this release run, never its input or report.
param(
    [Parameter(Mandatory)][string]$Directory,
    [Parameter(Mandatory)][string]$Owner
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).ProviderPath
$parent = [IO.Directory]::GetParent($root).FullName
$path = (Resolve-Path -LiteralPath $Directory).ProviderPath
$folder = [IO.DirectoryInfo]::new($path)
if ($path -ne [IO.Path]::GetFullPath($Directory) -or $folder.Parent.FullName -ne $parent -or
    $folder.Name -cnotmatch '^\.empire-release-[A-Za-z0-9]{6}$' -or
    $folder.Attributes -band [IO.FileAttributes]::ReparsePoint -or
    [IO.File]::ReadAllText((Join-Path $path '.owner')) -cne $Owner) {
    throw "Not this run's external staging directory: $path"
}
$pending = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
$pending.Push($folder)
while ($pending.Count) {
    foreach ($entry in $pending.Pop().EnumerateFileSystemInfos()) {
        if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Refusing a reparse point in external staging: $($entry.FullName)"
        }
        if ($entry.Attributes -band [IO.FileAttributes]::Directory) { $pending.Push($entry) }
    }
}
Remove-Item -LiteralPath $path -Recurse
if (Test-Path -LiteralPath $path) { throw "External staging still present: $path" }
