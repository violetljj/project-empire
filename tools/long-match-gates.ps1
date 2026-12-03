param(
    [ValidateSet('Raid', 'P1', 'FullRaid', 'Autonomous', 'Profile', 'FixedRules')]
    [string[]]$Suites = @('Raid', 'P1'),
    [string]$OutputDirectory = 'tmp/task-260'
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Join-Path $PSScriptRoot '..')
node tools/clean-workspace/verify-lease.mjs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$output = [IO.Path]::GetFullPath($OutputDirectory, (Get-Location).Path)
New-Item -Path $output -ItemType Directory -Force | Out-Null
$total = [Diagnostics.Stopwatch]::StartNew()
$compile = [Diagnostics.Stopwatch]::StartNew()
$jobs = 8
# Cargo build produces the runnable example alongside the test harnesses for a combined run.
$targets = if ($Suites -contains 'FixedRules') {
    @('build', '--tests', '--example', 'economy-profile')
} else {
    @('test', '--lib', '--test', 'desktop_ai_economy', '--no-run')
}
$messages = @(cargo @targets --release --jobs $jobs -p empire-host -p empire-sim --message-format=json |
    Tee-Object -FilePath (Join-Path $output 'cargo.jsonl'))
$code = $LASTEXITCODE
$compile.Stop()
if ($code -ne 0) {
    foreach ($line in $messages) {
        $message = $line | ConvertFrom-Json
        if ($message.reason -eq 'compiler-message') { Write-Output $message.message.rendered }
    }
    exit $code
}
Write-Output ('release compile (--jobs {0}) {1:F3} s' -f $jobs, $compile.Elapsed.TotalSeconds)

$binaries = @{}
foreach ($line in $messages) {
    if ($line.StartsWith('{')) {
        $message = $line | ConvertFrom-Json
        if ($message.reason -eq 'compiler-artifact' -and $message.executable -and
            ($message.profile.test -or $message.target.name -eq 'economy-profile')) {
            $binaries[$message.target.name] = $message.executable
        }
    }
}

$economy = 'desktop_economy_blackwood_five_seeds'
$acceptance = 'scenarios::slice_match::tests::acceptance'
$scripts = @{
    Raid = "${acceptance}::ten_unattended_matches"
    P1 = $economy
    FullRaid = "${acceptance}::ten_unattended_matches"
    Autonomous = "${acceptance}::ten_autonomous_terms_matches"
    Profile = "${acceptance}::profile::profile_slice_match_seed_1000"
}
$env:EMPIRE_P1_SEED = $null
$env:EMPIRE_P1_TICKS = $null
$env:EMPIRE_P5_SEED = $null
foreach ($suite in $Suites) {
    $gate = [Diagnostics.Stopwatch]::StartNew()
    $evidence = Join-Path $output $suite
    if ($suite -eq 'FixedRules') {
        $replayer = $binaries['economy-profile']
        if (-not $replayer -or -not (Test-Path -LiteralPath $replayer -PathType Leaf)) {
            throw 'Cargo did not report the economy-profile executable.'
        }
        node tools/sim-parity/fixed-rules.mjs --engine $replayer *>&1 |
            Tee-Object -FilePath (Join-Path $output "$suite.log")
        $code = $LASTEXITCODE
        Write-Output ('{0} tests {1:F3} s (exit {2})' -f $suite, $gate.Elapsed.TotalSeconds, $code)
        if ($code -ne 0) { exit $code }
        continue
    }
    $env:EMPIRE_P1_OUT = $evidence
    $env:EMPIRE_P5_OUT = $evidence
    $env:EMPIRE_P5_TICKS = if ($suite -eq 'FullRaid') { '54000' } else { $null }
    $binary = if ($suite -eq 'P1') { $binaries['desktop_ai_economy'] } else { $binaries['empire_host'] }
    if (-not $binary -or -not (Test-Path -LiteralPath $binary)) {
        throw "Cargo did not report the test executable for $suite."
    }
    & $binary $scripts[$suite] --exact --ignored --nocapture --test-threads=1 *>&1 |
        Tee-Object -FilePath (Join-Path $output "$suite.log")
    $code = $LASTEXITCODE
    Write-Output ('{0} tests {1:F3} s (exit {2})' -f $suite, $gate.Elapsed.TotalSeconds, $code)
    if ($code -ne 0) { exit $code }
    if (-not (Select-String -LiteralPath (Join-Path $output "$suite.log") -Pattern '^running 1 test$' -Quiet)) {
        throw "Expected one ignored test for $suite. Check the exact filter $($scripts[$suite])."
    }
}
Write-Output ('long-match gates {0:F3} s' -f $total.Elapsed.TotalSeconds)
