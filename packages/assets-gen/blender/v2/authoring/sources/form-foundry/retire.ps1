# Explicitly retire the selected approved staging folders; never touch the artist library.
[CmdletBinding(SupportsShouldProcess)]
param([Parameter(Mandatory)][string[]]$Tags, [ValidateSet("Foundry","Fjord")][string]$Collection="Foundry")
$ErrorActionPreference="Stop"
$library=if($env:EMPIRE_ATELIER){[IO.Path]::GetFullPath($env:EMPIRE_ATELIER)}else{'F:\Atelier'}
$atlas=Join-Path $library $Collection
$repo=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..\..\..\..\..\..").ProviderPath
$task=Join-Path $repo ("tmp\form-"+$Collection.ToLowerInvariant())
$scratch=Join-Path $task '_scratch'
$roster=Get-Content -LiteralPath "$atlas\Roster.json" -Raw | ConvertFrom-Json -AsHashtable
$author=(Resolve-Path -LiteralPath "$PSScriptRoot\..\..").ProviderPath
function Assert-PlainPath([string]$Target){
    if((Resolve-Path -LiteralPath $Target).ProviderPath -cne $Target){ throw "unexpected root $Target" }
    if((Get-Item -LiteralPath $Target).Attributes -band [IO.FileAttributes]::ReparsePoint){throw "linked $Target"}
}
foreach($p in @($library, $atlas, $repo, "$repo\tmp", $task, $scratch)){Assert-PlainPath $p}
foreach($tag in $Tags){
    if($tag -cnotmatch '^[A-Z][a-z]+$'){throw "unexpected name $tag"}
    $r=@($roster | Where-Object {$_.tag -ceq $tag})
    if ($r.Length -ne 1){throw $tag}
    foreach($suffix in 'Front.png','.blend','Strip.jpg','Audit.json','LOD.json'){
        Assert-PlainPath "$atlas\$tag$suffix"
    }
    $report=Get-Content -LiteralPath "$atlas\$($tag)Audit.json" -Raw | ConvertFrom-Json -AsHashtable
    $key=$report.id
    if ($key -cnotmatch '^v2_[a-z0-9_]+$' -or $r[0].key -cne $key -or -not $report.passVat){throw "not issued $tag"}
    $work=Join-Path $scratch $tag
    if([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($work)) -cne $scratch){throw "out of scope"}
    if((Test-Path -LiteralPath "$task\.keep") -or (Test-Path -LiteralPath "$work\.keep")){throw "protected $tag"}
    Assert-PlainPath $work
    if(Get-ChildItem -LiteralPath $work -Recurse -Attributes ReparsePoint){throw "linked folder"}
    $paths=@("desktop/$key.glb","sources/form-guard/reference/$key.json","desktop/vat/$key/positions.png","desktop/vat/$key/normals.png","desktop/vat/$key/vat.json")
    foreach($path in $paths){
        foreach($p in "$work\issued\$path","$author\$path"){
            if((Get-FileHash -LiteralPath $p).Hash -ne $report.digests.$path){throw "checksum mismatch on $p"}
        }
    }
    if(-not $PSCmdlet.ShouldProcess($work, "Retire verified stage")){continue}
    Remove-Item -LiteralPath $work -Recurse
    if(Test-Path -LiteralPath $work){throw "retained $work"}
    Write-Output "Retired $tag"
}
