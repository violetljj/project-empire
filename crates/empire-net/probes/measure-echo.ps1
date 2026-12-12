# Sample only the Rust echo client, up to its first post-replay report. Windows
# process CPU time is quantized; do not interpret sub-quantum differences.
param([string]$Probe, [string]$Endpoint)
$ErrorActionPreference = 'Stop'
$info = [System.Diagnostics.ProcessStartInfo]::new($Probe)
$info.UseShellExecute = $false
$info.CreateNoWindow = $true
$info.RedirectStandardOutput = $true
$info.ArgumentList.Add('interop')
$info.ArgumentList.Add($Endpoint)
$process = [System.Diagnostics.Process]::Start($info)
try {
    $room = $process.StandardOutput.ReadLineAsync().WaitAsync([TimeSpan]::FromSeconds(10)).GetAwaiter().GetResult()
    $hash = $process.StandardOutput.ReadLineAsync().WaitAsync([TimeSpan]::FromSeconds(10)).GetAwaiter().GetResult()
    $process.Refresh()
    $cpu = $process.TotalProcessorTime.TotalMilliseconds
    $peak = $process.PeakWorkingSet64
    if (!$process.WaitForExit(3500) -or $process.ExitCode -ne 0 -or $room -notmatch '^ROOM ' -or $hash -notmatch '^INTEROP ') {
        throw 'Incomplete echo replay'
    }
    [PSCustomObject]@{ cpuMs = $cpu; peakWorkingSetBytes = $peak } | ConvertTo-Json -Compress
} finally {
    if (!$process.HasExited) { $process.Kill() }
    $process.Dispose()
}
