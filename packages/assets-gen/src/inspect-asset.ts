import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { TEAM_COLORS, TEAM_COLOR_MATERIAL_NAME } from '@empire/contracts';
import { assetsDir, blenderBinary, packageDir, previewsDir } from './blender-runtime.js';
import { modelBudget } from './check-output.js';
import { authoredDesktopModel, desktopBuildingAtlases } from './desktop-models.js';
import { readModelEntriesForInspection } from './model-manifests.js';

function modelPath(url: string, base = assetsDir): string {
  const prefix = '/assets/models/';
  if (!url.startsWith(prefix) || path.extname(url).toLowerCase() !== '.glb') {
    throw new Error(`Expected a local model URL under ${prefix}, received ${url}`);
  }
  const desktop = base === assetsDir && !process.env.EMPIRE_ASSET_ROOT
    ? authoredDesktopModel(url.slice('/assets/'.length)) : undefined;
  if (desktop) return desktop.source;
  // Use the same atlas source as the desktop converter. Some v2 plate IDs
  // also exist in the legacy browser set but describe a different model.
  if (!process.env.EMPIRE_ASSET_ROOT && /^\/assets\/models\/v2\/v2_[a-z0-9_]+\.glb$/.test(url)) {
    const source = path.join(desktopBuildingAtlases, path.basename(url));
    if (fs.existsSync(source)) return source;
  }
  const root = fs.realpathSync(path.join(base, 'models'));
  const filename = fs.realpathSync(path.resolve(root, decodeURIComponent(url.slice(prefix.length))));
  const relative = path.relative(root, filename);
  if (relative === '..' || relative.startsWith('..' + path.sep) || path.isAbsolute(relative)) {
    throw new Error(`Model URL points outside the asset model directory: ${url}`);
  }
  return filename;
}

function requestedIds(args: string[]) {
  const { values } = parseArgs({
    args: args[0] === '--' ? args.slice(1) : args,
    options: { id: { type: 'string', multiple: true }, threads: { type: 'string' } },
  });
  if (!values.id) throw new Error('Usage: pnpm assets:inspect --id modelId[,modelId...]');
  const ids = values.id.flatMap(list => list.split(',').map(id => id.trim()));
  for (const id of ids) {
    if (!id || /[<>:"/\\|?*\x00-\x1f]/u.test(id) || id === '.' || id === '..') {
      throw new Error(`Invalid model ID: ${JSON.stringify(id)}`);
    }
  }
  const threads = values.threads === undefined ? undefined : Number(values.threads);
  if (threads !== undefined && (!Number.isInteger(threads) || threads < 1)) {
    throw new Error('--threads must be a positive integer');
  }
  return { ids: [...new Set(ids)], threads };
}

async function inspect(args: string[]) {
  const { ids, threads } = requestedIds(args);
  // The desktop ward is a separate authoring tree with its own relative textures.
  // An explicit root is a standalone inspection, not an overlay on the project.
  const ward = process.env.EMPIRE_ASSET_ROOT ? undefined : await import('./ward-models.js');
  const models = readModelEntriesForInspection(assetsDir);
  if (ward) models.push(...ward.wardEntries);
  const jobs = ids.map(id => {
    const [entry, duplicate] = models.filter(model => model.id === id);
    if (!entry) throw new Error(`Unknown model ID: ${id}. Use pnpm assets:build --list to see all IDs.`);
    if (duplicate) throw new Error(`Duplicate model ID in manifest: ${id}`);
    return {
      source: modelPath(entry.url, ward?.wardEntries.includes(entry) ? path.join(ward.wardRoot, 'assets') : assetsDir),
      entry: { ...entry, ...modelBudget(entry),
        advisoryBudget: entry.url.startsWith('/assets/models/v2/') || ward?.wardEntries.includes(entry),
        teamColors: TEAM_COLORS.slice(0, 2), teamMaterial: TEAM_COLOR_MATERIAL_NAME },
    };
  });
  const bin = blenderBinary();
  fs.mkdirSync(previewsDir, { recursive: true });
  const temporary = fs.mkdtempSync(path.join(previewsDir, '.inspect-'));
  try {
    // Pass paths and metadata on disk: the full catalogue can exceed the Windows argv limit.
    const batch = path.join(temporary, 'jobs.json');
    fs.writeFileSync(batch, JSON.stringify(jobs));
    const log = fs.openSync(path.join(temporary, 'blender.log'), 'w+');
    try {
      const render = spawnSync(bin, [
        '--background', '--factory-startup', ...(threads === undefined ? [] : ['-t', String(threads)]),
        '--python-exit-code', '1',
        '--python-expr', 'import sys; sys.dont_write_bytecode = True',
        '--python', path.join(packageDir, 'blender', 'inspect_asset.py'), '--', '--batch', batch,
      ], { windowsHide: true, stdio: ['ignore', log, log] });
      if (render.error) throw render.error;
      if (render.status !== 0) {
        const size = fs.fstatSync(log).size;
        const tail = Buffer.alloc(Math.min(32 * 1024, size));
        fs.readSync(log, tail, 0, tail.length, size - tail.length);
        throw new Error(`Blender inspection failed (${render.status ?? render.signal}).\n${tail.toString('utf8').trim()}`);
      }
    } finally {
      fs.closeSync(log);
    }
    const results: unknown = JSON.parse(fs.readFileSync(path.join(temporary, 'reports.json'), 'utf8'));
    if (!Array.isArray(results) || results.length !== ids.length) throw new Error('Incomplete batch inspection report');
    // Verify the whole batch before replacing any previous card. A failing model check still gets its FAIL card.
    const reports = ids.map((id, index) => {
      const report = results[index] as Record<string, unknown> | null;
      if (report?.id !== id || typeof report.ok !== 'boolean') throw new Error(`Missing inspection report for ${id}`);
      const name = `inspect_${id}.png`;
      const bytes = fs.readFileSync(path.join(temporary, name));
      if (bytes.toString('hex', 0, 8) !== '89504e470d0a1a0a' ||
          bytes.subarray(-12).toString('hex') !== '0000000049454e44ae426082') {
        throw new Error(`Blender produced an incomplete PNG for ${id}`);
      }
      return { ...report, ok: report.ok, card: path.join(previewsDir, name) };
    });
    for (const { card } of reports) fs.renameSync(path.join(temporary, path.basename(card)), card);
    console.log(JSON.stringify(reports.length === 1 ? reports[0] : reports, null, 2));
    return reports.every(report => report.ok) ? 0 : 1;
  } finally {
    fs.rmSync(temporary, { recursive: true });
  }
}

try {
  process.exitCode = await inspect(process.argv.slice(2));
} catch (error) {
  console.error('[asset-inspect]', error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}
