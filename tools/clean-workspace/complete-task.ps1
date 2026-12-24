# Publish a receipt, never delete during delivery. No wildcard expansion.
[CmdletBinding()]
param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_.-]*$')][string]$Task,
      [Parameter(Mandatory)][string[]]$Final,
      [switch]$Watch, [string[]]$Retire)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'stale.ps1')
. (Join-Path $PSScriptRoot 'special-tasks.ps1')
$workspace = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$folder = Join-Path $workspace "tmp/$Task"
if ($Watch -or $PSBoundParameters.ContainsKey('Retire')) {
    $marker = New-SpecialRegistration $folder $Final $Retire -Watch:$Watch
    Write-Host "Registered $marker. Earliest cleanup after 6 idle hours."
    return
}
if ($Final.Count -ne 1) { throw 'Use -Watch or -Retire for multiple finals.' }
$scratch = Join-Path $folder '_scratch'
$proof = Get-DeliveryProof $workspace $folder $Final[0]
if (!$proof -or !(Get-PlainItem $workspace $scratch).PSIsContainer) { throw 'Expected a non-empty final file next to _scratch.' }
Assert-SeparateFinals $folder $Final @() ''
$files = [ordered]@{}
foreach ($item in Read-TreeSnapshot $workspace $scratch) {
    $relative = [IO.Path]::GetRelativePath($scratch,$item.path).Replace('\','/')
    if (Test-ProtectedScratch $relative) { throw "Protected item: $relative" }
    if (!$item.directory) {
        $files[$relative] = $item.sha256
    }
}
if (!$files.Count) { throw 'No intermediate files.' }
$data = Get-CompactJson ([ordered]@{
    version=1; kind='empire-disposable-scratch'; id='_scratch'; ownerPid=$PID
    final=$Final[0]; finalSha256=$proof.sha256; files=$files
})
$marker = Join-Path $scratch '.completed.json'
$stream = [IO.File]::Open($marker,'CreateNew','Write','None')
try { $stream.Write([Text.Encoding]::UTF8.GetBytes($data)) } finally { $stream.Dispose() }
Write-Host "Sealed $($files.Count) intermediate files. Retaining $Final. Earliest cleanup in 6 hours."
