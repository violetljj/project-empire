# Remove only the scratch installation created by this release run, never its input or report.
param(
    [Parameter(Mandatory)][string]$Directory,
    [Parameter(Mandatory)][string]$Owner
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'staging.ps1')
$path = Resolve-EmpireStaging $Directory $Owner -Cleanup
# WebView2 can keep a profile database open briefly after the game exits.
# Keep .owner intact and revalidate the tree before every retry.
foreach ($name in @('profile', 'previous')) {
    $profilePath = Join-Path $path $name
    for ($attempt = 0; Test-Path -LiteralPath $profilePath; $attempt++) {
        try {
            Remove-Item -LiteralPath $profilePath -Recurse -ErrorAction Stop
            break
        } catch [IO.IOException], [UnauthorizedAccessException] {
            if ($attempt -ge 8) { throw }
            Start-Sleep -Milliseconds 750
            $path = Resolve-EmpireStaging $Directory $Owner -Cleanup
        }
    }
}
$path = Resolve-EmpireStaging $Directory $Owner -Cleanup
Remove-Item -LiteralPath $path -Recurse
if (Test-Path -LiteralPath $path) { throw "External staging still present: $path" }
