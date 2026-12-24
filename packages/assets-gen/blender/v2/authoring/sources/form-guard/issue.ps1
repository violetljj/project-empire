# Rebuild the fitted field pair privately; -Publish copies only these two packages.
param(
  [Parameter(Mandatory)][string]$Masters,
  [Parameter(Mandatory)][string]$Stage,
  [string]$Blender = 'blender',
  [switch]$Publish
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$src = $PSScriptRoot
$author = (Resolve-Path "$src/../..").Path
$work = [IO.Path]::GetFullPath($Stage, $PWD.Path)
$issued = Join-Path $work 'issued'
$tools = @('run','--python','3.12','--with','embreex==4.4.0.post1','--with','xatlas==0.0.11',
    '--with','numpy==2.3.5','--with','scipy==1.18.1','--with','pillow==12.2.0',
    '--with','meshoptimizer==0.2.30a0','--with','fast-simplification==0.2.0','python','-B')
$flags = @('-b','-t','5','--factory-startup','--python-exit-code','1','-P')
& $Blender @flags "$src/extract.py" -- (Resolve-Path $Masters).Path $work
& uv @tools "$src/retopo.py" $work
& uv @tools "$src/ranks.py" $work
& uv @tools "$src/transfer.py" $work
& $Blender @flags "$src/field.py" -- $work $issued
& uv @tools "$src/outline.py" $issued v2_spearman_west_europe v2_archer_west_europe
$changes = 0
foreach ($id in 'v2_spearman_west_europe','v2_archer_west_europe') {
  foreach ($file in "desktop/$id.glb","desktop/vat/$id/vat.json","desktop/vat/$id/normals.png",
           "desktop/vat/$id/positions.png","sources/form-guard/reference/$id.json") {
    $a = Join-Path $issued $file
    $b = Join-Path $author $file
    $same = if ($file.EndsWith('.json')) {
      [IO.File]::ReadAllText($a).TrimEnd() -ceq [IO.File]::ReadAllText($b).TrimEnd()
    } else {
      (Get-FileHash -LiteralPath $a).Hash -eq (Get-FileHash -LiteralPath $b).Hash
    }
    if (!$same) {
      $changes++
      Write-Output "Changed: $file"
      if ($Publish) { Copy-Item -LiteralPath $a -Destination $b }
    }
  }
}
Write-Output "Source differences: $changes. Published: $Publish. Candidate: $issued"
