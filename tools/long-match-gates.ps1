param(
    [ValidateSet('Raid', 'P1', 'FullRaid', 'Autonomous', 'Profile', 'FixedRules')]
    [string[]]$Suites = @('Raid', 'P1'),
    [string]$OutputDirectory = 'tmp/task-260',
    [string]$PrepareDirectory,
    [string]$RunPrepared,
    [Parameter(DontShow)][string]$QueuedSuites
)

$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Join-Path $PSScriptRoot '..')
if ($QueuedSuites) { $Suites = $QueuedSuites.Split(',') }
if ($PrepareDirectory -and $RunPrepared) { throw 'Choose preparation or execution, not both.' }
$output = [IO.Path]::GetFullPath($OutputDirectory, (Get-Location).Path)
New-Item -Path $output -ItemType Directory -Force | Out-Null
function Invoke-LongMatchGates {
    $total = [Diagnostics.Stopwatch]::StartNew()

    if (-not ($PrepareDirectory -or $RunPrepared)) {
        $lease = if ($env:EMPIRE_JOB_LOCK_LEASE) { $env:EMPIRE_JOB_LOCK_LEASE | ConvertFrom-Json }
        if ($lease -and -not $lease.exclusive) {
            throw 'A shared slot cannot be promoted for compilation. Invoke this script directly (it queues both phases), or use -RunPrepared <directory>.'
        }
        $binaries = Join-Path $output ('.long-match-bin-' + [guid]::NewGuid())
        New-Item -Path $binaries -ItemType Directory | Out-Null
        try {
            # -File cannot marshal PowerShell arrays across the native job-lock launcher.
            $argsForGate = @('-NoProfile', '-NonInteractive', '-File', $PSCommandPath,
                '-QueuedSuites', ($Suites -join ','), '-OutputDirectory', $output)
            $pwsh = (Get-Process -Id $PID).Path
            if ($lease) {
                # A caller can explicitly isolate a benchmark. Never weaken its lease.
                & $pwsh @argsForGate -PrepareDirectory $binaries
            } else {
                node tools/job-lock/cli.mjs run --resource compile --name long-match-build -- $pwsh @argsForGate -PrepareDirectory $binaries
            }
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            if ($lease) {
                & $pwsh @argsForGate -RunPrepared $binaries
            } else {
                node tools/job-lock/cli.mjs run --resource sim --threads 8 --name long-match-run -- $pwsh @argsForGate -RunPrepared $binaries
            }
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } finally {
            foreach ($exe in @('empire_host.exe', 'desktop_ai_economy.exe', 'economy-profile.exe')) {
                $file = Join-Path $binaries $exe
                if (Test-Path -LiteralPath $file) { Remove-Item -LiteralPath $file }
            }
            [IO.Directory]::Delete($binaries)
        }
        Write-Output ('long-match gates {0:F3} s' -f $total.Elapsed.TotalSeconds)
        return
    }

    if ($PrepareDirectory) {
        node tools/job-lock/cli.mjs require compile
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        New-Item -Path $PrepareDirectory -ItemType Directory -Force | Out-Null
        $compile = [Diagnostics.Stopwatch]::StartNew()
        $jobs = 8
        # Cargo build produces the runnable example alongside the test harnesses for a combined run.
        $targets = if ($Suites -contains 'FixedRules') {
            @('build', '--tests', '--example', 'economy-profile')
        } else {
            @('test', '--lib', '--test', 'desktop_ai_economy', '--no-run')
        }
        $messages = @(node tools/build-cache/cargo.mjs @targets --release --jobs $jobs -p empire-host -p empire-sim --message-format=json |
            Tee-Object -FilePath (Join-Path $output 'cargo.jsonl'))
        $code = $LASTEXITCODE
        $compile.Stop()
        if ($code -ne 0) {
            foreach ($line in $messages) {
                if (-not $line.StartsWith('{')) { continue }
                $message = $line | ConvertFrom-Json
                if ($message.reason -eq 'compiler-message') { Write-Output $message.message.rendered }
            }
            exit $code
        }
        Write-Output ('release compile (--jobs {0}) {1:F3} s' -f $jobs, $compile.Elapsed.TotalSeconds)

        # Pin this checkout's binaries before releasing the build lease. In particular
        # release/examples/economy-profile.exe is shared by both worktrees.
        foreach ($line in $messages) {
            if (-not $line.StartsWith('{')) { continue }
            $message = $line | ConvertFrom-Json
            if ($message.reason -eq 'compiler-artifact' -and $message.executable -and
                $message.target.name -in @('empire_host', 'desktop_ai_economy', 'economy-profile') -and
                ($message.profile.test -or $message.target.name -eq 'economy-profile')) {
                Copy-Item -LiteralPath $message.executable -Destination (Join-Path $PrepareDirectory ($message.target.name + '.exe'))
            }
        }
        return
    }

    node tools/job-lock/cli.mjs require sim
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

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
            $replayer = (Join-Path $RunPrepared 'economy-profile.exe')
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
        $binary = if ($suite -eq 'P1') { (Join-Path $RunPrepared 'desktop_ai_economy.exe') } else { (Join-Path $RunPrepared 'empire_host.exe') }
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
}

# Multiple checks may now run concurrently. Two callers must not interleave
# cargo.jsonl, suite logs and replay tapes in the same output directory.
$outputLock = $null
try {
    if (-not $QueuedSuites) {
        $lockPath = Join-Path $output '.long-match-active'
        $outputLock = [IO.FileStream]::new($lockPath, [IO.FileMode]::OpenOrCreate,
            [IO.FileAccess]::ReadWrite, [IO.FileShare]::None, 1, [IO.FileOptions]::DeleteOnClose)
    }
    Invoke-LongMatchGates
} finally {
    if ($outputLock) { $outputLock.Dispose() }
}
