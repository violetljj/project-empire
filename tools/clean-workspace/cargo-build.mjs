// Entry for the desktop machine's cargo.cmd. Compiler wrappers stay inside Cargo.
import { spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { existsSync, realpathSync } from 'node:fs';
import { mkdir, rename, rm, writeFile } from 'node:fs/promises';
import { basename, dirname, join, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { checkBuildCheckout } from './checkout-policy.mjs';

const maintenance = fileURLToPath(new URL('./maintenance.ps1', import.meta.url));
const buildAliases = new Set(['build', 'b', 'desktop-dev-build']);
const compileCommands = new Set([...buildAliases, 'test', 't', 'check', 'c', 'clippy']);
const cargoRecords = new Set(['compiler-artifact', 'build-script-executed', 'build-finished']);
const samePath = (a, b) => resolve(a).toLowerCase() === resolve(b).toLowerCase();

async function buildEnvironment(primary, checkout) {
  // pnpm can arrive with a checkout-local forwarder already installed. Its source
  // hash varies with Git line endings, so both launchers use the primary helper.
  const { cargoEnvironment } = await import(pathToFileURL(join(primary, 'tools/build-cache/env.mjs')).href);
  const env = { ...process.env };
  const { RUSTC_WRAPPER: forward, RUSTC_WORKSPACE_WRAPPER: workspace, EMPIRE_WORKTREE_RUSTC_IDENTITY: identity } = env;
  const wrapperDir = join(primary, 'target/.build-tools/worktree-rustc');
  if (identity && workspace && forward && samePath(identity, workspace)
      && /^forward-[a-f0-9]{16}\.exe$/i.test(basename(forward))
      && /^-[a-f0-9]{16}\.exe$/i.test(basename(workspace).slice(basename(forward).length))
      && basename(workspace).toLowerCase().startsWith(basename(forward).toLowerCase())
      && existsSync(forward) && existsSync(workspace) && existsSync(wrapperDir)) {
    const owned = realpathSync.native(wrapperDir);
    if (samePath(dirname(realpathSync.native(forward)), owned) && samePath(dirname(realpathSync.native(workspace)), owned)) {
      if (env.EMPIRE_WORKTREE_RUSTC_CACHE) env.RUSTC_WRAPPER = env.EMPIRE_WORKTREE_RUSTC_CACHE;
      else delete env.RUSTC_WRAPPER;
      delete env.RUSTC_WORKSPACE_WRAPPER;
      delete env.EMPIRE_WORKTREE_RUSTC_CACHE;
      delete env.EMPIRE_WORKTREE_RUSTC_IDENTITY;
    }
  }
  return cargoEnvironment(checkout, env);
}

function projectManifest(project, directory) {
  for (let path = resolve(directory); ; path = dirname(path)) {
    if (existsSync(join(path, 'Cargo.toml'))) {
      return samePath(path, project.checkout) || samePath(dirname(path), join(project.checkout, 'crates'));
    }
    if (path === dirname(path)) return false;
  }
}

function subcommand(args) {
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (['--config', '--color', '-Z'].includes(arg)) i++;
    else if (!arg.startsWith('-') && !arg.startsWith('+')) return arg;
  }
}

function argument(args, name) {
  for (let i = 0; i < args.length; i++) {
    if (args[i] === name) return args[i + 1];
    if (args[i].startsWith(name + '=')) return args[i].slice(name.length + 1);
  }
}

function configuredTarget(args) {
  let target;
  for (let i = 0; i < args.length; i++) {
    const value = args[i] === '--config' ? args[++i] : args[i].startsWith('--config=') ? args[i].slice(9) : '';
    const assignment = /^\s*build\.target-dir\s*=\s*(?:'([^']*)'|(".*"))\s*$/.exec(value);
    if (!assignment) continue;
    if (assignment[1] !== undefined) target = assignment[1];
    else { try { target = JSON.parse(assignment[2]); } catch { /* Cargo reports invalid configuration. */ } }
  }
  return target;
}

// Cargo still renders diagnostics itself. Explicit JSON callers receive the original byte stream.
function messages(args) {
  const formats = args.flatMap((arg, i) => arg === '--message-format' ? [args[i + 1]]
    : arg.startsWith('--message-format=') ? [arg.slice('--message-format='.length)] : []);
  if (formats.length && !(formats.length === 1 && ['human', 'short'].includes(formats[0]))) {
    return { args, passthrough: true };
  }
  const format = formats[0] === 'short' ? 'json-render-diagnostics,json-diagnostic-short' : 'json-render-diagnostics';
  if (!formats.length) {
    // Cargo test and clippy forward everything following -- to a different executable.
    return { args: [...args, '--message-format=' + format], passthrough: false };
  }
  const replacement = args.map((arg, i) => args[i - 1] === '--message-format' ? format
    : arg.startsWith('--message-format=') ? '--message-format=' + format : arg);
  return { args: replacement, passthrough: false };
}

function completed(child) {
  return new Promise((ok, fail) => {
    child.once('error', fail);
    child.once('close', (code, signal) => ok(code ?? (signal === 'SIGINT' ? 130 : 1)));
  });
}

async function atomicFile(path, contents) {
  const temporary = path + '.' + randomUUID() + '.tmp';
  try {
    await writeFile(temporary, contents, { flag: 'wx' });
    // A concurrent cleaner may briefly have the old trace open on Windows.
    for (let attempt = 0; ; attempt++) {
      try { await rename(temporary, path); return; }
      catch (error) {
        if (attempt >= 20 || !['EBUSY', 'EPERM', 'EACCES'].includes(error.code)) throw error;
        await sleep(50);
      }
    }
  } finally {
    await rm(temporary, { force: true });
  }
}

async function afterBuild(checkout, target, trace, nativeDebug, env, action, code) {
  const directory = join(target, '.desktop-cache');
  const pending = join(directory, 'pending');
  const request = join(pending, randomUUID() + '.json');
  const canonical = join(directory, 'client-debug.jsonl');
  const receipt = join(directory, 'last-clean.json');
  const result = { checkout, action, cargoExit: code, buildSucceeded: code === 0, trace: canonical,
    traceReplaced: nativeDebug, startedAt: new Date().toISOString(), request };
  try {
    await mkdir(pending, { recursive: true });
    if (nativeDebug) await atomicFile(canonical, trace.join('\n') + '\n');
    await writeFile(request, JSON.stringify({ ...result, status: 'pending' }) + '\n', { flag: 'wx' });
    const args = ['-NoProfile', '-NonInteractive', '-File', maintenance, '-Mode', 'cache', '-AfterBuild'];
    if (nativeDebug) args.push('-BuildTrace', canonical);
    const cleaner = spawn('pwsh', args, { cwd: checkout, env, windowsHide: true, stdio: ['ignore', 'pipe', process.stderr] });
    const exit = completed(cleaner);
    for await (const line of createInterface({ input: cleaner.stdout, crlfDelay: Infinity })) {
      console.error(line);
      const deferred = /Deferred: (\d+) busy Cargo profiles, (\d+) in-use units/.exec(line);
      if (deferred) { result.busyProfiles = Number(deferred[1]); result.lockedUnits = Number(deferred[2]); }
    }
    result.cleanExit = await exit;
    result.status = result.cleanExit === 0 ? 'completed' : result.cleanExit === 75 ? 'deferred' : 'failed';
    if (result.status === 'deferred') result.retry = 'next managed build or clean:cache';
  } catch (error) {
    result.status = 'failed';
    result.error = error.message;
  }
  result.finishedAt = new Date().toISOString();
  if (result.status !== 'completed') {
    // A concurrent successful sweep may already have consumed this exact request.
    try { await writeFile(request, JSON.stringify(result) + '\n', { flag: 'r+' }); }
    catch (error) {
      if (error.code !== 'ENOENT') throw error;
      if (result.status === 'deferred') {
        console.error(`[desktop-cache] deferred request already consumed by another cache sweep: ${request}`);
        return;
      }
    }
  }
  await atomicFile(receipt, JSON.stringify(result, null, 2) + '\n');
  console.error(`[desktop-cache] cleanup ${result.status}; ${result.retry ? 'retry on ' + result.retry + '; ' : ''}receipt ${receipt}${result.error ? ' (' + result.error + ')' : ''}`);
}

async function run() {
  const [cargo, ...args] = process.argv.slice(2);
  if (!cargo) throw new Error('Expected the native Cargo executable.');
  const separator = args.indexOf('--');
  const cargoArgs = separator < 0 ? args : args.slice(0, separator);
  const forwarded = separator < 0 ? [] : args.slice(separator);
  const action = subcommand(cargoArgs);
  const manifest = argument(cargoArgs, '--manifest-path');
  const candidate = manifest && existsSync(manifest) ? dirname(resolve(manifest)) : process.cwd();
  const project = compileCommands.has(action) ? checkBuildCheckout(candidate) : null;
  if (!project || !projectManifest(project, candidate) || cargoArgs.includes('--help') || cargoArgs.includes('-h')) {
    return completed(spawn(cargo, args, { stdio: 'inherit', windowsHide: true }));
  }

  const { checkout, primary } = project;
  const target = join(primary, 'target');
  const targetArg = argument(cargoArgs, '--target-dir') ?? configuredTarget(cargoArgs)
    ?? process.env.CARGO_TARGET_DIR ?? process.env.CARGO_BUILD_TARGET_DIR;
  if (targetArg && !samePath(target, targetArg)) {
    return completed(spawn(cargo, args, { stdio: 'inherit', windowsHide: true }));
  }
  const env = await buildEnvironment(primary, checkout);
  const output = messages(cargoArgs);
  const child = spawn(cargo, [...output.args, ...forwarded], { env, windowsHide: true, stdio: ['inherit', 'pipe', 'inherit'] });
  const exit = completed(child);
  const trace = [];
  let finished, sharedProduct = false, nativeDebug = false;
  if (output.passthrough) child.stdout.pipe(process.stdout, { end: false });
  for await (const line of createInterface({ input: child.stdout, crlfDelay: Infinity })) {
    let message;
    try { message = JSON.parse(line); } catch { /* e.g. Cargo help or external tool output */ }
    if (message?.reason === 'compiler-artifact'
      && message.filenames.some(path => resolve(path).toLowerCase().startsWith(target.toLowerCase() + '\\'))) {
      // A cold build may fail in a dependency before the first workspace package is compiled.
      sharedProduct = true;
    }
    if (buildAliases.has(action) && message?.reason === 'compiler-artifact' && message.target?.kind.includes('bin')
      && message.target.name === 'empire-client' && !message.profile.test && message.executable
      && samePath(message.manifest_path, join(checkout, 'crates/empire-client/Cargo.toml'))) {
      nativeDebug ||= samePath(message.executable, join(target, 'debug', 'empire-client.exe'))
        && message.features.includes('desktop-dev') && message.features.includes('webview2-hud');
    }
    if (message?.reason === 'build-finished') finished = message.success === true;
    if (cargoRecords.has(message?.reason)) trace.push(line);
    else if (!output.passthrough && message?.reason !== 'compiler-message') console.log(line);
  }
  const code = await exit;
  if (sharedProduct || finished === false) {
    try { await afterBuild(checkout, target, trace, nativeDebug && finished === true && code === 0, env, action, code); }
    catch (error) { console.error('[desktop-cache] could not record cleanup:', error.message); }
  }
  return code;
}

try { process.exitCode = await run(); }
catch (error) { console.error(error.message); process.exitCode = 1; }
