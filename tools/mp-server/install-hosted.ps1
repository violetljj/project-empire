# Run on the dedicated Windows machine, from a local account with permission to create a task.
# Installs no proxy or firewall rules. Does not restart or replace a running game.
param([Parameter(Mandatory)][ValidatePattern('^[A-Fa-f0-9]{64}$')][string]$ExpectedHash)
$ErrorActionPreference = 'Stop'
$name = 'ProjectEmpireRelay'
$folder = Join-Path $env:LOCALAPPDATA $name
$bundle = Join-Path $folder 'relay.cjs'
if ((Get-FileHash -LiteralPath $bundle -Algorithm SHA256).Hash -ne $ExpectedHash) { throw 'Bundle hash mismatch.' }
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) { throw 'Task already installed.' }
if (Get-NetTCPConnection -LocalPort 8787 -State Listen -ErrorAction SilentlyContinue) { throw 'Port occupied.' }
$node = (Get-Command node.exe).Source
if ([int](& $node -p 'process.versions.node.split(".")[0]') -lt 22) { throw 'Node.js 22+ required.' }
& $node -e "const db = new (require('node:sqlite').DatabaseSync)(':memory:'); if (!db.isOpen) process.exit(1); db.close()"
if ($LASTEXITCODE -ne 0) { throw 'Hosted friends require Node with built-in SQLite and DatabaseSync.isOpen (tested on Node 24).' }
$action = New-ScheduledTaskAction -Execute $node -WorkingDirectory $folder -Argument '--max-old-space-size=384 relay.cjs'
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1)
$owner = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $owner -LogonType S4U -RunLevel Limited
$trigger = New-ScheduledTaskTrigger -AtStartup
Register-ScheduledTask -TaskName $name -Principal $principal -Action $action -Settings $settings -Trigger $trigger -Description 'Project Empire room relay. Loopback only. No static file server.' | Out-Null
Start-ScheduledTask -TaskName $name
for ($i=0; $i -lt 20; $i++) {
    Start-Sleep -Milliseconds 500
    $listener = Get-NetTCPConnection -LocalPort 8787 -State Listen -ErrorAction SilentlyContinue
    if ($listener) { break }
}
if (!$listener -or $listener.LocalAddress -ne '127.0.0.1' -or (Get-Process -Id $listener.OwningProcess).Path -ne $node) {
    throw "Relay startup failed: $((Get-ScheduledTaskInfo -TaskName $name).LastTaskResult)"
}
Get-ScheduledTask -TaskName $name | Select-Object TaskName,State
