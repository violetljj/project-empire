// Entry for the desktop machine's cargo.cmd. Compiler wrappers stay inside Cargo.
import { execFile, spawn } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { existsSync, realpathSync } from 'node:fs';
import { mkdir, readFile, rename, rm, stat, statfs, writeFile } from 'node:fs/promises';
import { basename, dirname, join, resolve } from 'node:path';
import { createInterface } from 'node:readline';
import { setTimeout as sleep } from 'node:timers/promises';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { promisify } from 'node:util';
import { cargoEnvironmentForCheckout } from '../build-cache/env.mjs';
import { worktreeClippyCommand } from '../build-cache/worktree.mjs';
import { JobQueue } from '../job-lock/queue.mjs';
import { checkBuildCheckout } from './checkout-policy.mjs';
import { beginCheckTrace } from './check-trace.mjs';

const maintenance = fileURLToPath(new URL('./maintenance.ps1', import.meta.url));
const buildAliases = new Set(['build', 'b', 'desktop-dev-build']);
const compileCommands = new Set([...buildAliases, 'test', 't', 'check', 'c', 'clippy']);
const cargoRecords = new Set(['compiler-artifact', 'build-script-executed', 'build-finished']);
const minuteMs = 60_000;
const sweepIntervalMs = 30 * minuteMs;
const sizeIntervalMs = 10 * minuteMs;
const maxTargetBytes = 35_000_000_000n;
const minFreeBytes = 20_000_000_000n;
const exec = promisify(execFile);
const samePath = (a, b) => resolve(a).toLowerCase() === resolve(b).toLowerCase();

async function buildEnvironment(project) {
  const { primary } = project;
  // pnpm can arrive with a checkout-local forwarder already installed. Its source
  // hash varies with Git line endings, so both launchers use the primary helper.
  const { isolateWorkspaceArtifacts } = await import(pathToFileURL(join(primary, 'tools/build-cache/worktree.mjs')).href);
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
  return cargoEnvironmentForCheckout(project, env, isolateWorkspaceArtifacts);
}

function projectManifest(project, directory) {
  for (let path = resolve(directory); ; path = dirname(path)) {
    if (existsSync(join(path, 'Cargo.toml'))) {
      return samePath(path, project.checkout) || samePath(dirname(path), join(project.checkout, 'crates'));
    }
    if (path === dirname(path)) return false;
  }
}

function subcommandIndex(args) {
  for (let i = 0; i < args.length; i++) {
    const arg = args[i];
    if (['--config', '--color', '-Z'].includes(arg)) i++;
    else if (!arg.startsWith('-') && !arg.startsWith('+')) return i;
  }
  return -1;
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

async function lastSweepTime(directory) {
  try {
    return (await stat(join(directory, 'last-successful-sweep'))).mtimeMs;
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }

  // Builds from before the sweep marker still have a receipt for their latest attempt.
  try {
    const receipt = JSON.parse(await readFile(join(directory, 'last-clean.json'), 'utf8'));
    if (receipt.status === 'completed' && receipt.cleanExit === 0) return Date.parse(receipt.finishedAt);
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
}

async function volumeFreeBytes(target) {
  const volume = await statfs(dirname(target), { bigint: true });
  return volume.bavail * volume.bsize;
}

export async function targetSizeBytes(target) {
  // In list-only mode Robocopy reads each size from the directory listing. The
  // destination is under this script file, so there is no writable copy target.
  const destination = join(fileURLToPath(import.meta.url), 'cache-size-probe');
  const { stdout } = await exec('robocopy.exe', [target, destination,
    '/L', '/E', '/BYTES', '/NFL', '/NDL', '/NJH', '/XJ', '/SL', '/R:0', '/W:0', '/NP', '/MT:8'], {
    windowsHide: true,
  }).catch(error => {
    if (Number.isInteger(error.code) && error.code > 0 && error.code < 8) return error;
    throw error;
  });
  // The Dirs, Files and Bytes rows each contain six integer columns. Match
  // their layout as the row labels are localized on Windows.
  const totals = [...stdout.matchAll(/^[ \t]+[^:\r\n]+:[ \t]+(\d+)(?:[ \t]+\d+){5}[ \t]*\r?$/gm)];
  if (totals.length !== 3) throw new Error('Robocopy did not report the shared target size');
  return BigInt(totals[2][1]);
}

async function readOptional(path) {
  try { return await readFile(path, 'utf8'); }
  catch (error) { if (error.code !== 'ENOENT') throw error; }
}

function savedSize(raw, generation, sweep, now) {
  if (raw === undefined) return;
  try {
    const record = JSON.parse(raw);
    if (!Number.isSafeInteger(record.at) || !Number.isFinite(record.sweep) ||
        typeof record.generation !== 'string' || typeof record.bytes !== 'string' || !/^\d+$/.test(record.bytes)) {
      throw new Error('invalid target-size record');
    }
    if (record.generation === generation && record.sweep === sweep &&
        now >= record.at && now - record.at < sizeIntervalMs) return BigInt(record.bytes);
  } catch (error) {
    console.error('[desktop-cache] could not read cached target size; measuring again:', error.message);
  }
}

async function sweepWindow(target, nativeDebug, limitsOnly, {
  now = Date.now(), freeBytes = volumeFreeBytes, targetBytes = targetSizeBytes, outputsChanged = false, sizeDuringTests = false,
} = {}) {
  const free = await freeBytes(target);
  const directory = join(target, '.desktop-cache');
  const generationFile = join(directory, 'target-size-generation');
  let generation;
  if (outputsChanged || nativeDebug) {
    // An older concurrent scan may still publish. Its generation can no longer be reused.
    generation = randomUUID();
    await mkdir(directory, { recursive: true });
    await atomicFile(generationFile, generation);
  }
  if (nativeDebug) return null;
  if (free < minFreeBytes) return limitsOnly ? 'low-volume' : null;
  const lastSuccess = await lastSweepTime(directory);
  const age = now - lastSuccess;
  const due = !(age >= 0 && age < sweepIntervalMs);
  // Tests already overlap this probe with the binaries. Refresh the hint on
  // scheduled cleanups too so an idle second worktree need not go cold.
  // Never turn a due cleanup into a skip, or block ordinary builds on a scan.
  if (!limitsOnly && due && !sizeDuringTests) return null;
  // A blocked client may have no successful sweep yet, but it may never
  // suppress the free-space or target-size limit.
  const sweep = lastSuccess ?? 0;
  const record = join(directory, 'target-size.json');
  let size;
  if (!outputsChanged) {
    generation = await readOptional(generationFile) ?? '';
    size = savedSize(await readOptional(record), generation, sweep, now);
  }
  if (size === undefined) {
    size = await targetBytes(target);
    if ((await readOptional(generationFile) ?? '') === generation) {
      await atomicFile(record, JSON.stringify({ at: now, generation, sweep, bytes: String(size) }) + '\n');
    } else {
      // Another Cargo finished writing during this scan. Take a live reading
      // after its change and leave that writer's cache record in place.
      size = await targetBytes(target);
    }
  }
  if (size > maxTargetBytes) return limitsOnly ? 'large-target' : null;
  return limitsOnly ? 'normal' : due ? null : Math.floor(age / minuteMs);
}

export function recentSweepMinutes(target, nativeDebug, options) {
  return sweepWindow(target, nativeDebug, false, options);
}

async function clientIdentity(path) {
  try {
    const exe = await stat(path, { bigint: true });
    return `${exe.ino}:${exe.size}:${exe.mtimeNs}:${exe.ctimeNs}`;
  } catch (error) {
    if (error.code === 'ENOENT') return null;
    console.error(`[desktop-cache] could not identify ${path}:`, error.message);
  }
}

async function cleanReceipt(path) {
  const raw = await readOptional(path);
  return raw && JSON.parse(raw);
}

export async function afterBuild(checkout, target, trace, nativeDebug, env, action, code, { age = null, limits } = {}) {
  const directory = join(target, '.desktop-cache');
  const receipt = join(directory, 'last-clean.json');
  const requestedAt = Date.now();
  const blocked = last => last?.status === 'missing-client' && last.cleanExit === 76;
  const recent = minutes => console.error(`[desktop-cache] skipped (last sweep ${minutes} min ago)`);
  // The healthy hot path reads one small receipt and does not take a mutex.
  if (age !== null && !nativeDebug) {
    try { if (!blocked(await cleanReceipt(receipt))) return recent(age); }
    catch (error) { console.error('[desktop-cache] could not read the last cleanup receipt; running cleanup:', error.message); }
  }
  // A second automatic cleanup must observe the first one's receipt. Use the
  // existing OS-released queue mutex, scoped to this cache (not the job lease).
  const serial = await JobQueue.open(directory);
  return serial.update(async () => {
    let inputs, pressure;
    if (!nativeDebug) {
      try {
        const last = await cleanReceipt(receipt);
        if (age !== null && !blocked(last)) return recent(age);
        if (last?.status === 'completed' && Date.parse(last.finishedAt) >= requestedAt) {
          const updated = await recentSweepMinutes(target, false, limits);
          if (updated !== null) return recent(updated);
        }
        const [client, traceFile, sweep] = await Promise.all([join(target, 'debug/empire-client.exe'),
          join(directory, 'client-debug.jsonl'), join(directory, 'last-successful-sweep')].map(clientIdentity));
        if (![client, traceFile, sweep].includes(undefined)) inputs = { client, traceFile, sweep };
        if (blocked(last) && inputs) {
          if (age !== null && sweep && sweep !== last.inputs.sweep) {
            // An explicit clean settled the outstanding graph; keep its original failure for diagnosis.
            await atomicFile(receipt, JSON.stringify({ ...last, status: 'resolved', resolvedBy: 'successful cache sweep' }, null, 2) + '\n');
            return recent(age);
          }
          if (client === last.inputs.client && traceFile === last.inputs.traceFile && sweep === last.inputs.sweep) {
            pressure = age === null ? await sweepWindow(target, false, true, limits) : 'normal';
            if (pressure === 'normal' || pressure === last.pressure) {
              if (pressure !== last.pressure) await atomicFile(receipt, JSON.stringify({ ...last, pressure }, null, 2) + '\n');
              console.error(`[desktop-cache] skipped: desktop fingerprint still missing; receipt ${receipt}`);
              return;
            }
          }
        }
      } catch (error) {
        console.error('[desktop-cache] could not verify the previous missing-client proof; running cleanup:', error.message);
      }
    }
    return runCleanup(checkout, target, trace, nativeDebug, env, action, code, inputs, pressure, limits);
  });
}

async function runCleanup(checkout, target, trace, nativeDebug, env, action, code, inputs, pressure, limits) {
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
    // A scheduled non-test sweep outlives the 10 min size hint. Refresh only
    // once cleanup is certain, so it can keep hot sessions when space permits.
    // A failed probe must never cancel a required sweep.
    try { pressure ??= await sweepWindow(target, false, true, limits); }
    catch (error) { console.error('[desktop-cache] no headroom proof, using conservative retention:', error.message); }
    const args = ['-NoProfile', '-NonInteractive', '-File', maintenance, '-Mode', 'cache', '-AfterBuild'];
    if (nativeDebug) args.push('-BuildTrace', canonical);
    const cleaner = spawn('pwsh', args, { cwd: checkout, env, windowsHide: true, stdio: ['ignore', 'pipe', process.stderr] });
    const exit = completed(cleaner);
    let missing;
    for await (const line of createInterface({ input: cleaner.stdout, crlfDelay: Infinity })) {
      console.error(line);
      if (line.startsWith('[desktop-cache-missing] ')) missing = line.slice('[desktop-cache-missing] '.length);
      const deferred = /Deferred: (\d+) busy Cargo profiles, (\d+) in-use units/.exec(line);
      if (deferred) { result.busyProfiles = Number(deferred[1]); result.lockedUnits = Number(deferred[2]); }
    }
    result.cleanExit = await exit;
    result.status = result.cleanExit === 0 ? 'completed' : result.cleanExit === 75 ? 'deferred' : 'failed';
    if (result.cleanExit === 76 && missing && inputs && !nativeDebug && pressure) {
      Object.assign(result, { status: 'missing-client', missing, inputs, pressure, retry: 'desktop rebuild, changed trace or clean:cache' });
    }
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
  return result.status;
}

async function run() {
  const [cargo, ...args] = process.argv.slice(2);
  if (!cargo) throw new Error('Expected the native Cargo executable.');
  const separator = args.indexOf('--');
  const cargoArgs = separator < 0 ? args : args.slice(0, separator);
  const forwarded = separator < 0 ? [] : args.slice(separator);
  const actionIndex = subcommandIndex(cargoArgs);
  const action = cargoArgs[actionIndex];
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
  const client = join(target, 'debug', 'empire-client.exe');
  const previousClient = buildAliases.has(action) ? await clientIdentity(client) : undefined;
  const env = await buildEnvironment(project);
  const output = messages(cargoArgs);
  if (action === 'clippy') {
    output.args = output.args.with(actionIndex, worktreeClippyCommand(env, target, checkout));
  }
  const checkTrace = await beginCheckTrace(action, cargoArgs, target, checkout)
    .catch(error => console.error('[desktop-cache] could not register native check:', error.message));
  const child = spawn(cargo, [...output.args, ...forwarded], { env, windowsHide: true, stdio: ['inherit', 'pipe', 'inherit'] });
  const exit = completed(child);
  const trace = [];
  let finished, sharedProduct = false, outputsChanged = false, clientArtifact, testSizeCheck;
  if (output.passthrough) child.stdout.pipe(process.stdout, { end: false });
  for await (const line of createInterface({ input: child.stdout, crlfDelay: Infinity })) {
    let message;
    try { message = JSON.parse(line); } catch { /* e.g. Cargo help or external tool output */ }
    if (message?.reason === 'compiler-artifact'
      && message.filenames.some(path => resolve(path).toLowerCase().startsWith(target.toLowerCase() + '\\'))) {
      // A cold build may fail in a dependency before the first workspace package is compiled.
      sharedProduct = true;
      if (message.fresh !== true) outputsChanged = true;
    }
    if (buildAliases.has(action) && message?.reason === 'compiler-artifact' && message.target?.kind.includes('bin')
      && message.target.name === 'empire-client' && !message.profile.test && message.executable
      && samePath(message.manifest_path, join(checkout, 'crates/empire-client/Cargo.toml'))
      && samePath(message.executable, client) && message.features.includes('desktop-dev')
      && message.features.includes('webview2-hud')) {
      clientArtifact = message;
    }
    if (message?.reason === 'build-finished') {
      finished = message.success === true;
      if (finished && sharedProduct && (action === 'test' || action === 't')) {
        // On a miss, overlap the scan with the test binaries and rustdoc. Check
        // the volume and the latest shared-size record again at command exit.
        testSizeCheck = recentSweepMinutes(target, false, { outputsChanged, sizeDuringTests: true }).catch(error => error);
      }
    }
    if (cargoRecords.has(message?.reason)) trace.push(line);
    else if (!output.passthrough && message?.reason !== 'compiler-message') console.log(line);
  }
  const code = await exit;
  if (checkTrace) await checkTrace(trace, finished === true && code === 0, atomicFile)
    .catch(error => console.error('[desktop-cache] could not record native check:', error.message));
  if (sharedProduct || finished === false) {
    try {
      const nativeDebug = !!clientArtifact && finished === true && code === 0 && (
        clientArtifact.fresh === false || previousClient === undefined || await clientIdentity(client) !== previousClient
      );
      let age = null;
      try {
        const check = await testSizeCheck;
        if (check instanceof Error) throw check;
        age = await recentSweepMinutes(target, nativeDebug, {
          outputsChanged: (!testSizeCheck && outputsChanged) || finished !== true || code !== 0,
        });
      }
      catch (error) { console.error('[desktop-cache] could not check sweep thresholds; running cleanup:', error.message); }
      await afterBuild(checkout, target, trace, nativeDebug, env, action, code, { age });
    }
    catch (error) { console.error('[desktop-cache] could not record cleanup:', error.message); }
  }
  return code;
}

if (process.argv[1] && samePath(process.argv[1], fileURLToPath(import.meta.url))) {
  try { process.exitCode = await run(); }
  catch (error) { console.error(error.message); process.exitCode = 1; }
}
