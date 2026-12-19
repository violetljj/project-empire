# Run: node tools/job-lock/cli.mjs run --name ford-tests --exclusive -- pwsh -NoProfile -File tools/desktop-assets/hearthford/editions.tests.ps1
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/edition-store.ps1"

function Assert-Edition($ok,[string]$reason) { if (!$ok) { throw $reason } }
function Expect-Rejection([scriptblock]$Call, [string]$Message) {
    try { & $Call } catch { if ($_.Exception.Message -like $Message) { return }; throw }
    throw "Expected rejection: $Message"
}

$root = Get-AbsolutePath (Join-Path $PSScriptRoot '../../..')
$temporary = Get-AbsolutePath (Join-Path $root 'tmp')
if (!(Get-PlainItem $root $temporary)) { $null = [IO.Directory]::CreateDirectory($temporary) }
$test = New-EditionStage $temporary
try {
    # Miniature ignored installation, with the same script-relative layout as the desktop.
    $demo = [IO.Directory]::CreateDirectory("$test/dist/hearthford").FullName
    $live = [IO.Directory]::CreateDirectory("$test/crates/empire-client/assets").FullName
    $scripts = [IO.Directory]::CreateDirectory("$test/tools/desktop-assets/hearthford").FullName
    $null = [IO.Directory]::CreateDirectory("$test/tools/clean-workspace")
    Copy-Item -LiteralPath "$PSScriptRoot/editions.ps1","$PSScriptRoot/edition-store.ps1" -Destination $scripts
    Copy-Item -LiteralPath "$root/tools/clean-workspace/filesystem.ps1" -Destination "$test/tools/clean-workspace"
    $run = "$scripts/editions.ps1"
    [IO.File]::WriteAllText("$live/shared",'same')
    [IO.File]::WriteAllText("$live/identity",'production')
    foreach ($name in $Editions) {
        $view = [IO.Directory]::CreateDirectory("$demo/$name/assets").FullName
        [IO.File]::WriteAllText("$view/manifest.json",'{}')
        [IO.File]::WriteAllText("$view/texture-formats.json",'{ "models":[] }')
        [IO.File]::WriteAllText("$view/identity",$name)
        Add-EditionLink "$view/shared" "$live/shared"
        $null = [IO.Directory]::CreateDirectory("$view/audio")
        [IO.File]::WriteAllText("$view/audio/sfx.ogg",'old mix')
    }
    $ward = [IO.Directory]::CreateDirectory("$demo/LivingWard").FullName
    [IO.File]::WriteAllText("$ward/index.html",'unaffected')
    $null = [IO.Directory]::CreateDirectory("$live/audio")
    [IO.File]::WriteAllText("$live/audio/sfx.ogg",'old mix')
    & $run -Action Plan
    Assert-Edition (!(Test-Path -LiteralPath "$demo/.editions")) 'Planning wrote an archive'
    & $run -Action Archive
    [IO.File]::WriteAllText("$live/audio/sfx.ogg",'new mix')
    & $run -Action Verify
    & $run -Action Retire
    Expect-Rejection { & $run -Action Play } '*Missing demo prerequisite*'
    [IO.File]::WriteAllText("$demo/harbour/assets/identity",'changed')
    Expect-Rejection { & $run -Action Retire -Apply } '*Different or unarchived*'
    [IO.File]::WriteAllText("$demo/harbour/assets/identity",'harbour')
    foreach ($name in $Editions) { Assert-Edition ([IO.File]::Exists("$demo/$name/assets/shared")) 'Partial retirement' }
    [IO.File]::WriteAllText("$live/replacement",'new production')
    [IO.File]::Move("$live/replacement","$live/shared",$true)
    & $run -Action Retire -Apply
    foreach ($name in $Editions) {
        Assert-Edition (![IO.Directory]::Exists("$demo/$name")) "Not retired: $name"
        & $run -Action Probe -Edition $name
        & $run -Action Restore -Edition $name
        $view = "$demo/$name/assets"
        Assert-Edition ([IO.File]::ReadAllText("$view/audio/sfx.ogg") -ceq 'old mix') 'In-place audio edit leaked into an old edition'
        Assert-Edition ([IO.File]::ReadAllText("$view/shared") -ceq 'same') 'Silent substitution from updated game'
        Assert-Edition ([IO.File]::ReadAllText("$view/identity") -ceq $name) "Missing override: $name"
    }
    Expect-Rejection { & $run -Action Restore } '*No overwrite*'
    $pin = Get-ChildItem -LiteralPath "$demo/.editions/base" -File | Select-Object -First 1
    [IO.File]::WriteAllText($pin.FullName,'corruption')
    Expect-Rejection { & $run -Action Probe } '*Pinned resource changed*'
    Assert-Edition ([IO.File]::ReadAllText("$live/shared") -ceq 'new production') 'Live source changed'
    Assert-Edition ([IO.File]::ReadAllText("$ward/index.html") -ceq 'unaffected') 'Damaged review'
    Assert-Edition (!(Get-ChildItem -LiteralPath $demo -Filter 'scratch-*')) 'Scratch residue'
    Write-Host 'PASS: verified 3 historical recipes, isolated restores, mutation guards and cleanup'
} finally { Clear-EditionStage $temporary $test }
