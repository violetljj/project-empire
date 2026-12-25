# Build the three field takes from the final assembled Blender files.
param(
  [Parameter(Mandatory)][string]$Masters,
  [Parameter(Mandatory)][string]$Stage,
  [string]$Blender = 'blender',
  [switch]$Publish
)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$author=(Resolve-Path "$PSScriptRoot/../..").Path
$work=[IO.Path]::GetFullPath($Stage,$PWD.Path)
$roles=@('Warden','Levy','Knight')
$tools=@('run','--python','3.12','--with','embreex==4.4.0.post1','--with','xatlas==0.0.11',
    '--with','numpy==2.3.5','--with','scipy==1.18.1','--with','pillow==12.2.0',
    '--with','meshoptimizer==0.2.30a0','--with','fast-simplification==0.2.0','python','-B')
$flags=@('-b','-t','5','--factory-startup','--python-exit-code','1','-P')
& $Blender @flags "$PSScriptRoot/muster.py" -- (Resolve-Path $Masters).Path $work
& uv @tools "$PSScriptRoot/cage.py" $work @roles
& uv @tools "$PSScriptRoot/livery.py" $work @roles
& $Blender @flags "$PSScriptRoot/issue.py" -- $work @roles
& uv @tools "$PSScriptRoot/contacts.py" $work "$work/issued/desktop/vat"
$before=$env:EMPIRE_AUTHORING_ROOT
try {
  $env:EMPIRE_AUTHORING_ROOT="$work/issued"
  $ids=@('v2_shield_swordsman_west_europe','v2_militia_west_europe','v2_knight_west_europe')
  & uv @tools "$PSScriptRoot/livery.py" $work --shield $ids[0]
  & uv @tools "$PSScriptRoot/../form-guard/outline.py" "$work/issued" $ids[1] $ids[2]
  $files=foreach ($id in $ids) {
    & node packages/assets-gen/qa/vat-bounds.mjs --model "$work/issued/desktop/$id.glb" --vat "$work/issued/desktop/vat/$id" | Out-Host
    "desktop/$id.glb","desktop/vat/$id/vat.json","desktop/vat/$id/normals.png",
    "desktop/vat/$id/positions.png","sources/form-guard/reference/$id.json"
  }
  if ($Publish) {
    foreach ($file in $files) {
      Copy-Item -LiteralPath "$work/issued/$file" -Destination "$author/$file"
    }
  }
} finally {
  $env:EMPIRE_AUTHORING_ROOT=$before
}
Write-Output "Candidate: $work/issued. Published to authoring: $Publish"
