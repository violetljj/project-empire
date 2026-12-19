# Exercise the converter in an empty target, never in the active desktop cache.
# node tools/job-lock/cli.mjs run --name desktop-inputs --exclusive -- pwsh -NoProfile -File tools/desktop-assets/test-inputs.ps1
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../clean-workspace/filesystem.ps1')
$root = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$test = Join-Path $root ('tmp/desktop-input-test-' + [guid]::NewGuid().ToString('N'))
if (Get-PlainItem $root $test) { throw "Unexpected path $test" }
$null = New-Item -ItemType Directory -Path $test
try {
    & node --import tsx (Join-Path $PSScriptRoot 'test-inputs.mjs') $test
    if ($LASTEXITCODE) { throw 'Desktop input smoke failed' }
} finally {
    Remove-ApprovedSnapshot $root @(Read-TreeSnapshot $root $test)
}
