// Syntax only: importing an entry point may build, start a server, or alter the workspace.
import { spawnSync } from 'node:child_process';

const files = process.argv.slice(2);
function check(command, args) {
  const result = spawnSync(command, args, { stdio: 'inherit', windowsHide: true });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exitCode = 1;
}
const python = files.filter(p => p.endsWith('.py'));
if (python.length) check('python', ['-B', '-c',
  'import pathlib,sys\nfor p in sys.argv[1:]: compile(pathlib.Path(p).read_bytes(), p, "exec")', ...python]);
const powershell = files.filter(p => p.endsWith('.ps1'));
if (powershell.length) {
  // Read paths as data, not interpolated shell fragments.
  const script = `
    foreach ($path in (ConvertFrom-Json -InputObject $env:EMPIRE_VERIFY_PS_FILES)) {
      $errors = $null
      [void][System.Management.Automation.Language.Parser]::ParseFile(
        (Resolve-Path -LiteralPath $path -ErrorAction Stop).Path, [ref]$null, [ref]$errors)
      if ($errors) { Write-Error "$path : $errors"; exit 1 }
    }`;
  process.env.EMPIRE_VERIFY_PS_FILES = JSON.stringify(powershell);
  check('pwsh', ['-NoProfile', '-NonInteractive', '-Command', script]);
}
for (const file of files.filter(p => /\.[mc]?js$/.test(p))) check(process.execPath, ['--check', file]);
