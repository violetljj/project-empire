# Build exactly the requested civic skins. Runtime deployment remains the integration step.
param(
  [Parameter(Mandatory)][string]$Atelier,
  [Parameter(Mandatory)][string]$Stage,
  [Parameter(Mandatory)][string[]]$Cultures,
  [string]$Blender = $env:BLENDER_BIN,
  [switch]$Publish,
  [switch]$Render,
  [switch]$SkipMaster,
  [switch]$SkipCage,
  [switch]$CageOnly
)
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
if (!$Blender) {
    $installed='F:/SteamLibrary/steamapps/common/Blender/blender.exe'
    $Blender=if(Test-Path -LiteralPath $installed){$installed}else{'blender'}
}
$original=@($env:PYTHONDONTWRITEBYTECODE,$env:OPENBLAS_NUM_THREADS,$env:OMP_NUM_THREADS)
try {
    $env:PYTHONDONTWRITEBYTECODE='1'
    $env:OPENBLAS_NUM_THREADS='1'
    $env:OMP_NUM_THREADS='2'
    $src=$PSScriptRoot
    $author=(Resolve-Path "$src/../..").Path
    $flags=@('-b','--factory-startup','-t','3','--python-exit-code','1','-P')
    $tools=@('run','--python','3.12','--with','embreex==4.4.0.post1','--with','xatlas==0.0.11',
        '--with','numpy==2.3.5','--with','scipy==1.18.1','--with','pillow==12.2.0',
        '--with','meshoptimizer==0.2.30a0','--with','fast-simplification==0.2.0','python','-B')
    $staging=[IO.Path]::GetFullPath($Stage,$PWD.Path)
    $root=(Resolve-Path $Atelier).Path
    [void][IO.Directory]::CreateDirectory("$root/Civic")
    $extra=if($Render){'render'}else{'extract'}
    foreach($realm in $Cultures){
        if($realm -notmatch '^[a-z]+_[a-z]+$' -or !(Test-Path "$src/../../../../../concepts/form-civic/$realm.svg")){
            throw "Missing fitted design: $realm"
        }
        $id='v2_villager_'+$realm
        $work=Join-Path $staging $realm
        $out=Join-Path $work 'issued'
        Write-Output "$id :: $work"
        if(!$SkipMaster){ & $Blender @flags "$src/civic_master.py" -- $extra $root $work $realm }
        if(!$SkipCage){ & uv @tools "$src/civic_cage.py" $work }
        if($CageOnly){continue}
        & $Blender @flags "$src/civic_motion.py" -- $work $realm
        & node "$src/../../../../../qa/vat-bounds.mjs" --model "$out/desktop/$id.glb" --vat "$out/desktop/vat/$id"
        & uv @tools "$src/civic_check.py" $work
        if($Publish){
            foreach($file in "desktop/$id.glb","desktop/vat/$id/vat.json","desktop/vat/$id/normals.png",
                "desktop/vat/$id/positions.png","sources/form-guard/reference/$id.json") {
                $dest=Join-Path $author $file
                Copy-Item -LiteralPath (Join-Path $out $file) -Destination $dest
                if((Get-FileHash -LiteralPath $dest).Hash -ne (Get-FileHash -LiteralPath (Join-Path $out $file)).Hash){
                    throw "Publish mismatch: $file"
                }
            }
        }
    }
} finally {
    $env:PYTHONDONTWRITEBYTECODE,$env:OPENBLAS_NUM_THREADS,$env:OMP_NUM_THREADS=$original
}
