# Remove only the scratch installation created by this release run, never its input or report.
param(
    [Parameter(Mandatory)][string]$Directory,
    [Parameter(Mandatory)][string]$Owner
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'staging.ps1')
$path = Resolve-EmpireStaging $Directory $Owner -Cleanup
Remove-Item -LiteralPath $path -Recurse
if (Test-Path -LiteralPath $path) { throw "External staging still present: $path" }
