import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { win32 as path } from 'node:path';

const key = (env, name) => Object.keys(env).find(k => k.toUpperCase() === name);

function requested(env) {
  const backend = key(env, 'WGPU_BACKEND');
  return process.platform === 'win32' && process.arch === 'x64'
    && backend && env[backend]?.trim().toLowerCase() === 'dx12'
    && !key(env, 'WGPU_DX12_COMPILER');
}

// wgpu 30's dynamic DXC requires a recent compiler and does not fall back to
// FXC when loading it fails. Only opt in for a signed, complete Windows SDK pair.
const findSdk = String.raw`
$ErrorActionPreference = 'Stop'
$env:PSModulePath = Join-Path $PSHOME Modules
$bin = Join-Path ([Environment]::GetFolderPath('ProgramFilesX86')) 'Windows Kits/10/bin'
$versions = Get-ChildItem -LiteralPath $bin -Directory |
  Where-Object Name -Match '^10\.0\.\d+\.\d+$' | Sort-Object { [version]$_.Name } -Descending
foreach ($version in $versions) {
  $dir = Join-Path $version.FullName x64
  $valid = foreach ($name in 'dxcompiler.dll','dxil.dll') {
    $file = Join-Path $dir $name
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { continue }
    $info = [Diagnostics.FileVersionInfo]::GetVersionInfo($file)
    if ($info.FileVersionRaw -lt [version]'1.8.2502') { continue }
    $sig = Get-AuthenticodeSignature -LiteralPath $file
    if ($sig.Status -eq 'Valid' -and $sig.SignerCertificate.GetNameInfo('SimpleName',$false) -eq 'Microsoft Corporation') { $name }
  }
  if ($valid.Count -eq 2) { $dir; break }
}`;

function signedSdk() {
  const programs = process.env.ProgramFiles;
  const x86 = process.env['ProgramFiles(x86)'];
  if (!programs || !x86 || !existsSync(path.join(x86, 'Windows Kits', '10', 'bin'))) return;
  const dirs = [path.join(programs, 'PowerShell', '7'), ...(process.env.PATH ?? '').split(';')];
  const shell = dirs.map(dir => path.join(dir, 'pwsh.exe')).find(file =>
    file.toLowerCase().startsWith(programs.toLowerCase() + '\\') && existsSync(file));
  if (!shell) return;
  const result = spawnSync(shell, ['-NoProfile', '-NonInteractive', '-Command', findSdk], {
    cwd: path.dirname(shell), windowsHide: true, timeout: 5000, encoding: 'utf8',
  });
  if (result.status === 0) return result.stdout.trim();
}

export function configureCompiler(env, exeDir, cwd, { lookup = signedSdk, exists = existsSync } = {}) {
  if (!requested(env)) return;
  // wgpu resolves DLLs by name. Never force DXC if local or system files
  // could shadow the SDK before Windows reaches the child's PATH.
  const windows = process.env.SystemRoot;
  if (!windows) return;
  const dirs = [exeDir, cwd, windows, path.join(windows, 'System32'), path.join(windows, 'System')];
  if (dirs.some(dir => ['dxcompiler.dll', 'dxil.dll'].some(name => exists(path.join(dir, name))))) return;
  const sdk = lookup();
  if (!sdk || !/^[a-z]:\\/i.test(sdk) || /[;\r\n]/.test(sdk)) return;
  const name = key(env, 'PATH') ?? 'PATH';
  env[name] = [sdk, env[name]].filter(Boolean).join(';');
  // wgpu 30 Auto tries DXC but can still use FXC if the DLL fails to load.
  env.WGPU_DX12_COMPILER = 'auto';
}
