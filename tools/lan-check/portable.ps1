# Own this one staging directory from creation to cleanup. Never run a relay
# supplied by a caller or take a dependency on a previously prepared package.
param(
    [Parameter(Mandatory)][string] $TestBinary,
    [Parameter(Mandatory)][ValidateSet('1','20')][string] $Minutes
)
$ErrorActionPreference = 'Stop'
if (!$env:EMPIRE_JOB_LOCK_LEASE) { throw 'Use pnpm lan:check --portable' }
$source = Get-Item -LiteralPath $TestBinary
if ($source.PSIsContainer -or $source.Extension -ne '.exe') { throw 'Expected a host test executable' }
$parent = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../tmp/lan-check'))
[IO.Directory]::CreateDirectory($parent) | Out-Null
if ((Get-Item -LiteralPath $parent).Attributes -band [IO.FileAttributes]::ReparsePoint) {
    throw 'Expected a local LAN test output directory'
}
$stage = Join-Path $parent ('portable-work-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $stage | Out-Null
try {
    $copy = Join-Path $stage 'host-test.exe'
    [IO.File]::Copy($source.FullName, $copy, $false)
    node (Join-Path $PSScriptRoot 'portable.mjs') $stage $Minutes
    $code = $LASTEXITCODE
} finally {
    $item = Get-Item -LiteralPath $stage
    if ($item.FullName -ne $stage -or $item.Parent.FullName -ne $parent -or
        ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        (Get-ChildItem -LiteralPath $stage -Recurse -Attributes ReparsePoint)) {
        throw 'Refusing to remove an unexpected staging tree'
    }
    Remove-Item -LiteralPath $stage -Recurse
    if (Test-Path -LiteralPath $stage) { throw 'Temporary relay still present' }
}
exit $code
