// Reapply the local Project Empire dispatch after a Codex Tools update.
import { execFileSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { readFileSync, renameSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

if (process.platform !== 'win32') throw new Error('The Cargo batch launcher runs on Windows.');
const here = fileURLToPath(new URL('../../', import.meta.url));
const primary = dirname(resolve(execFileSync('git', ['-C', here, 'rev-parse', '--path-format=absolute', '--git-common-dir'], {
  encoding: 'utf8', windowsHide: true,
}).trim()));
const launcher = process.argv[2] || 'E:\\codex-tools\\bin\\cargo.cmd';
const original = readFileSync(launcher, 'utf8');
const invocation = String.raw`"%~dp0..\tools\rust\cargo\bin\cargo.exe" %*`;
const marker = 'rem Repo-scoped desktop build hook.';
const endMarker = 'rem End Project Empire build hook.';
const begin = original.indexOf(marker);
const end = original.indexOf(endMarker, begin);
const trailing = end < 0 ? '' : original.slice(end + endMarker.length).replace(/^\r?\n/u, '');
let base = original.slice(0, begin < 0 ? original.length : begin).trimEnd();
if (begin < 0) {
  if (!base.endsWith('\n' + invocation)) throw new Error('Cargo launcher changed; inspect its actual Rustup invocation before installing.');
  base = base.slice(0, -invocation.length).trimEnd();
} else if (end < 0 && !original.replaceAll('\r', '').trimEnd().endsWith(':empire_cargo_plain\n' + invocation + '\nexit /b %errorlevel%')) {
  throw new Error('Unexpected Cargo launcher tail after the old hook; inspect it before replacing.');
}
if (!base.includes('set "CODEX_TOOLS_HOME=') || /["%\r\n]/u.test(primary)) throw new Error('Unexpected launcher or repository location.');
const commands = ['build', 'b', 'desktop-dev-build', 'check', 'c', 'test', 't', 'clippy'];
const dispatch = [
  marker + ' Non-project commands keep the Rustup proxy, arguments and exit code.',
  'setlocal EnableExtensions DisableDelayedExpansion',
  'set "EMPIRE_CARGO_ACTION=%~1"',
  ...commands.map(name => `if /i "%EMPIRE_CARGO_ACTION%"=="${name}" goto empire_cargo_find`),
  'if /i "%EMPIRE_CARGO_ACTION%"=="--version" goto empire_cargo_plain',
  'if /i "%EMPIRE_CARGO_ACTION%"=="-V" goto empire_cargo_plain',
  'if "%EMPIRE_CARGO_ACTION:~0,1%"=="+" goto empire_cargo_find',
  'if "%EMPIRE_CARGO_ACTION:~0,1%"=="-" goto empire_cargo_find',
  'goto empire_cargo_plain',
  ':empire_cargo_find',
  'set "EMPIRE_CHECK_DIR=%CD%"',
  ':empire_cargo_parent',
  String.raw`if exist "%EMPIRE_CHECK_DIR%\Cargo.toml" if exist "%EMPIRE_CHECK_DIR%\pnpm-workspace.yaml" if exist "%EMPIRE_CHECK_DIR%\crates\empire-client\Cargo.toml" goto empire_cargo_project`,
  String.raw`for %%D in ("%EMPIRE_CHECK_DIR%\..") do set "EMPIRE_CHECK_PARENT=%%~fD"`,
  'if /i "%EMPIRE_CHECK_DIR%"=="%EMPIRE_CHECK_PARENT%" goto empire_cargo_manifest',
  'set "EMPIRE_CHECK_DIR=%EMPIRE_CHECK_PARENT%"',
  'goto empire_cargo_parent',
  ':empire_cargo_manifest',
  // SHIFT changes %1 but leaves %* intact when forwarding the original command.
  'set "EMPIRE_ARG=%~1"',
  'if not defined EMPIRE_ARG goto empire_cargo_plain',
  'setlocal EnableDelayedExpansion',
  'if /i "!EMPIRE_ARG:~0,15!"=="--manifest-path" goto empire_cargo_match',
  'endlocal',
  'shift /1',
  'goto empire_cargo_manifest',
  ':empire_cargo_match',
  'endlocal',
  ':empire_cargo_project',
  `set "EMPIRE_BUILD_ENTRY=${join(primary, 'tools/clean-workspace/cargo-build.mjs')}"`,
  `if not exist "%EMPIRE_BUILD_ENTRY%" set "EMPIRE_BUILD_ENTRY=${join(primary + '-art', 'tools/clean-workspace/cargo-build.mjs')}"`,
  'if not exist "%EMPIRE_BUILD_ENTRY%" goto empire_cargo_plain',
  String.raw`"%CODEX_TOOLS_HOME%\tools\nodejs\node.exe" "%EMPIRE_BUILD_ENTRY%" "%~dp0..\tools\rust\cargo\bin\cargo.exe" %*`,
  'exit /b %errorlevel%',
  ':empire_cargo_plain',
  invocation,
  'exit /b %errorlevel%',
  endMarker,
];
const eol = original.includes('\r\n') ? '\r\n' : '\n';
const updated = base + eol + dispatch.join(eol) + eol + trailing;
if (updated === original) {
  console.log('Cargo launcher already has the current Project Empire hook.');
} else {
  const pending = launcher + '.' + randomUUID() + '.pending';
  writeFileSync(pending, updated, { flag: 'wx' });
  renameSync(pending, launcher);
  console.log('Updated Project Empire dispatch in', launcher);
}
