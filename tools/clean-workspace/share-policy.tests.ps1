# node tools/job-lock/cli.mjs run --name share-test -- pwsh -NoProfile -File tools/clean-workspace/share-policy.tests.ps1
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference = $true
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'share-policy.ps1')
$repo = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$base = Join-Path $repo 'tmp'
$fixture = Join-Path $base ('test-export-sharing-'+[guid]::NewGuid().ToString('N'))
$primary = Join-Path $fixture 'primary'
$art = $primary + '-art'
$relative = 'crates/empire-client/assets'
$junction = $null
function Assert-Share([bool]$Ok, [string]$Message) { if (!$Ok) { throw $Message } }
try {
    $null = Get-PlainItem $repo $base
    git init -q $primary
    git -C $primary worktree add -q --orphan -b codex/test-exports $art
    [IO.File]::WriteAllText("$primary/.git/info/exclude", "/crates/empire-client/assets/*")
    $src = Join-Path $primary $relative
    $dst = Join-Path $art $relative
    $bytes = [byte[]]::new(80000)
    foreach ($folder in $src,$dst) {
        foreach ($dir in 'models/v2','vat/v2_unit','textures/v2','audio') {
            [void][IO.Directory]::CreateDirectory("$folder/$dir")
        }
        foreach ($file in 'models/v2/v2_demo.glb','models/v2/v2_altered.glb','models/v2/v2_busy.glb',
            'vat/v2_unit/positions.png','vat/v2_unit/normals.png','vat/v2_unit/vat.json','audio/test.ogg',
            ('textures/v2/'+('a'*64)+'-linear.ktx2')) { [IO.File]::WriteAllBytes("$folder/$file",$bytes) }
    }
    git -C $primary add -f -- "$relative/vat/v2_unit/normals.png"
    $bytes[3]=5
    [IO.File]::WriteAllBytes("$dst/models/v2/v2_altered.glb",$bytes)
    $held = [IO.File]::Open("$dst/models/v2/v2_busy.glb",'Open','Read','None')
    try {
        $plan=Invoke-ExportSharing $primary $art
        Assert-Share ($plan.files -eq 3 -and $plan.busy -eq 1) (Get-CompactJson $plan)
        Assert-Share (!(Get-Item -LiteralPath "$dst/models/v2/v2_demo.glb").LinkType) 'Preview mutated an export'
        $done=Invoke-ExportSharing $primary $art -Apply
        Assert-Share ($done.files -eq $plan.files) 'Apply missed eligible files'
        Assert-Share ((Invoke-ExportSharing $primary $art -Apply).files -eq 0) 'Repeat share did not settle'
    } finally { $held.Dispose() }
    foreach ($rel in 'models/v2/v2_altered.glb','vat/v2_unit/normals.png','vat/v2_unit/vat.json','audio/test.ogg') {
        Assert-Share (!(Get-Item -LiteralPath "$dst/$rel").LinkType) "Unexpected link: $rel"
    }
    Assert-Share ((Get-Item -LiteralPath "$dst/models/v2/v2_demo.glb").LinkType -eq 'HardLink') 'Missing hardlink'
    $junction=Join-Path $dst 'foreign'
    $null=New-Item -ItemType Junction -Path $junction -Target $src
    $blocked=$false
    try { Join-IdenticalExport $src $dst 'foreign/models/v2/v2_demo.glb' -Apply }
    catch { if ($_.Exception.Message -like 'Reparse point:*') { $blocked=$true } else {throw} }
    Assert-Share $blocked 'Junction not rejected'
    node --import tsx tools/desktop-assets/share.test.mjs $primary $art
    Write-Host 'PASS generated exports: content, isolation, tracked files, locks, junctions and idempotence.'
} finally {
    if ($junction -and (Test-Path -LiteralPath $junction)) { Remove-Item -LiteralPath $junction }
    if (Get-PlainItem $base $fixture) {
        $path = (Resolve-Path -LiteralPath $fixture).ProviderPath
        if ($path -ne $fixture -or !(Test-Within $base $path) -or
            (Get-ChildItem -LiteralPath $path -Recurse -Force -Attributes ReparsePoint)) { throw 'Unsafe fixture teardown.' }
        foreach ($entry in Get-ChildItem -LiteralPath $path -File -Recurse -Force -Attributes ReadOnly) { $entry.IsReadOnly=$false }
        # Git marks its own fixture directory hidden on Windows.
        foreach ($entry in Get-ChildItem -LiteralPath $path -Recurse -Force -Attributes Hidden) {
            $entry.Attributes=$entry.Attributes -band (-bnot [IO.FileAttributes]::Hidden)
        }
        Remove-Item -LiteralPath $path -Recurse
        if (Test-Path -LiteralPath $path) { throw 'Fixture not removed' }
    }
}
