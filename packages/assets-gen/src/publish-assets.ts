import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { setTimeout as delay } from 'node:timers/promises';
import type { AssetManifest, ModelAssetEntry } from '@empire/contracts';

interface ExistingManifest extends Record<string, unknown> {
  models: Array<Record<string, unknown> & { id: string }>;
  textures?: Record<string, string>;
  icons?: Record<string, string>;
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function readExisting(file: string): ExistingManifest {
  if (!fs.existsSync(file)) throw new Error('Incremental builds need an existing manifest. Run assets:build once first.');
  const raw: unknown = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (!isObject(raw) || raw.formatVersion !== 1 || !Array.isArray(raw.models) ||
      !(raw.icons === undefined || isObject(raw.icons)) || !(raw.textures === undefined || isObject(raw.textures))) {
    throw new Error('Cannot merge an invalid asset manifest: ' + file);
  }
  const ids = new Set<string>();
  for (const item of raw.models) {
    if (!isObject(item) || typeof item.id !== 'string' || ids.has(item.id)) {
      throw new Error('Cannot merge missing or duplicate model IDs in ' + file);
    }
    ids.add(item.id);
  }
  // Keep the input object, including extension fields outside the current schema.
  return raw as ExistingManifest;
}

export function mergeManifest(existing: ExistingManifest, updates: AssetManifest) {
  const incoming = new Map<string, ModelAssetEntry>(updates.models.map(model => [model.id, model]));
  const models = existing.models.map(item => {
    const update = incoming.get(item.id);
    if (!update) return item;
    incoming.delete(item.id);
    return { ...item, ...update };
  });
  return {
    ...existing, generatedAt: updates.generatedAt,
    models: [...models, ...incoming.values()],
    icons: { ...existing.icons, ...updates.icons },
    textures: { ...existing.textures, ...updates.textures },
  };
}

// A per-output OS socket serializes builders, including generation of shared
// plates. Windows named pipes and Linux abstract sockets disappear on exit.
export async function withAssetLock(root: string, build: () => void): Promise<void> {
  const physical = fs.realpathSync(root);
  const hash = createHash('sha256').update(process.platform === 'win32' ? physical.toLowerCase() : physical)
    .digest('hex').slice(0, 24);
  const name = 'project-empire-assets-' + hash;
  const address = process.platform === 'win32' ? '\\\\.\\pipe\\' + name :
    process.platform === 'linux' ? '\0' + name : path.join(os.tmpdir(), name + '.sock');
  const server = net.createServer(socket => socket.destroy());
  let waiting = false;
  for (;;) {
    try {
      await new Promise<void>((resolve, reject) => {
        const onError = (err: Error) => { server.off('listening', onReady); reject(err); };
        const onReady = () => { server.off('error', onError); resolve(); };
        server.once('error', onError).once('listening', onReady).listen(address);
      });
      break;
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'EADDRINUSE') throw error;
      if (!waiting) console.log('[assets:build] Waiting for the active build in ' + root);
      waiting = true;
      await delay(200);
    }
  }
  try { build(); } finally { await new Promise<void>(resolve => server.close(() => resolve())); }
}

export interface OutputFile {
  staged: string;
  target: string;
}

export class RollbackError extends AggregateError {}

function replaceFile(source: string, target: string): void {
  try {
    fs.renameSync(source, target);
  } catch (error) {
    // A Vite watcher can keep the old model open on Windows. ReplaceFileW
    // can swap that file atomically while existing readers keep their handle.
    if (process.platform !== 'win32' || (error as NodeJS.ErrnoException).code !== 'EPERM' ||
        !fs.existsSync(target)) throw error;
    execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command',
      "$ErrorActionPreference='Stop'; [IO.File]::Replace($env:EMPIRE_ASSET_SOURCE, $env:EMPIRE_ASSET_TARGET, [System.Management.Automation.Language.NullString]::Value)"],
    { windowsHide: true, env: { ...process.env, EMPIRE_ASSET_SOURCE: source, EMPIRE_ASSET_TARGET: target } });
  }
}

// Both the staged artifact and its backup live on the destination volume.
// Replace complete files, publish the manifest last and undo earlier renames if
// a later target is locked (e.g. a Windows viewer holding an old PNG open).
export function publish(files: OutputFile[]): void {
  const replaced: Array<{target: string; backup?: string}> = [];
  try {
    for (const {staged, target} of files) {
      fs.mkdirSync(path.dirname(target), { recursive: true });
      const backup = fs.existsSync(target) ? staged + '.previous' : undefined;
      if (backup) fs.copyFileSync(target, backup);
      replaceFile(staged, target);
      replaced.push({ target, backup });
    }
  } catch (error) {
    const failures: unknown[] = [];
    for (const {target, backup} of replaced.reverse()) {
      try {
        if (backup) replaceFile(backup, target);
        else fs.unlinkSync(target);
      } catch (restoreError) {
        failures.push(restoreError);
      }
    }
    if (failures.length) {
      throw new RollbackError([error, ...failures], 'Could not restore all outputs: ' + failures.join('; '));
    }
    throw error;
  }
}
