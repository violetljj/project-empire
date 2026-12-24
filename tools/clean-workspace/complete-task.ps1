# Publish a receipt, never delete during delivery. Only _scratch is disposable.
[CmdletBinding()]
param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_.-]*$')][string]$Task,
      [Parameter(Mandatory)][string]$Final)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'filesystem.ps1')
. (Join-Path $PSScriptRoot 'stale.ps1')
$workspace = Get-AbsolutePath (Join-Path $PSScriptRoot '../..')
$folder = Join-Path $workspace "tmp/$Task"
$scratch = Join-Path $folder '_scratch'
$proof = Get-DeliveryProof $workspace $folder $Final
if (!$proof -or !(Get-PlainItem $workspace $scratch).PSIsContainer) { throw 'Expected a non-empty final file next to _scratch.' }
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
    final=$Final; finalSha256=$proof.sha256; files=$files
})
$marker = Join-Path $scratch '.completed.json'
$stream = [IO.File]::Open($marker,'CreateNew','Write','None')
try { $stream.Write([Text.Encoding]::UTF8.GetBytes($data)) } finally { $stream.Dispose() }
Write-Host "Sealed $($files.Count) intermediate files. Retaining $Final. Earliest cleanup in 24 hours."
