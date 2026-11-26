import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {
  ASSET_TRI_BUDGETS, AssetManifestSchema, TEAM_COLORS, TEAM_COLOR_MATERIAL_NAME,
} from '@empire/contracts';
import { assetsDir, blenderBinary, packageDir, previewsDir } from './blender-runtime.js';

function modelPath(url: string): string {
  const prefix = '/assets/models/';
  if (!url.startsWith(prefix) || path.extname(url).toLowerCase() !== '.glb') {
    throw new Error(`Expected a local model URL under ${prefix}, received ${url}`);
  }
  const root = fs.realpathSync(path.join(assetsDir, 'models'));
  const filename = fs.realpathSync(path.resolve(root, decodeURIComponent(url.slice(prefix.length))));
  const relative = path.relative(root, filename);
  if (relative === '..' || relative.startsWith('..' + path.sep) || path.isAbsolute(relative)) {
    throw new Error(`Model URL points outside the asset model directory: ${url}`);
  }
  return filename;
}

function inspect(args: string[]) {
  if (args[0] === '--') args = args.slice(1);
  const [flag, id] = args;
  if (flag !== '--id' || !id || args.length !== 2) {
    throw new Error('Usage: pnpm --filter @empire/assets-gen inspect -- --id <modelId>');
  }
  if (/[<>:"/\\|?*\x00-\x1f]/u.test(id) || id === '.' || id === '..') {
    throw new Error(`Invalid model ID: ${JSON.stringify(id)}`);
  }
  const manifest = AssetManifestSchema.parse(JSON.parse(fs.readFileSync(path.join(assetsDir, 'manifest.json'), 'utf8')));
  const [entry, duplicate] = manifest.models.filter(model => model.id === id);
  if (!entry) throw new Error(`Unknown model ID: ${id}. Use build -- --list to see all IDs.`);
  if (duplicate) throw new Error(`Duplicate model ID in manifest: ${id}`);
  const glb = modelPath(entry.url);
  const metadata = {
    ...entry, ...ASSET_TRI_BUDGETS[entry.category],
    teamColors: TEAM_COLORS.slice(0, 2), teamMaterial: TEAM_COLOR_MATERIAL_NAME,
  };
  const bin = blenderBinary();
  fs.mkdirSync(previewsDir, { recursive: true });
  const temporary = fs.mkdtempSync(path.join(previewsDir, '.inspect-'));
  const card = path.join(previewsDir, `inspect_${id}.png`);
  const staged = path.join(temporary, path.basename(card));
  try {
    const render = spawnSync(bin, [
      '--background', '--factory-startup', '--python-exit-code', '1',
      '--python-expr', 'import sys; sys.dont_write_bytecode = True',
      '--python', path.join(packageDir, 'blender', 'inspect_asset.py'),
      '--', glb, staged, JSON.stringify(metadata),
    ], { encoding: 'utf8', windowsHide: true, maxBuffer: 16 * 1024 * 1024 });
    if (render.error) throw render.error;
    const prefix = '[asset-inspect] ';
    const line = render.stdout.split(/\r?\n/).findLast(value => value.startsWith(prefix));
    if (render.status !== 0 || !line) {
      const diagnostics = (render.stdout + '\n' + render.stderr).trim();
      throw new Error(`Blender inspection failed (${render.status ?? render.signal}).\n${diagnostics}`);
    }
    const report = JSON.parse(line.slice(prefix.length)) as Record<string, unknown>;
    if (report.id !== id || typeof report.ok !== 'boolean') {
      throw new Error(`Unexpected Blender inspection summary: ${line}`);
    }
    // A renderer or disk failure must leave the previous card intact.
    const bytes = fs.readFileSync(staged);
    if (bytes.toString('hex', 0, 8) !== '89504e470d0a1a0a' ||
        bytes.subarray(-12).toString('hex') !== '0000000049454e44ae426082') {
      throw new Error(`Blender produced an incomplete PNG for ${id}`);
    }
    fs.renameSync(staged, card);
    console.log(JSON.stringify({ ...report, card }, null, 2));
    return report.ok ? 0 : 1;
  } finally {
    fs.rmSync(temporary, { recursive: true });
  }
}

try {
  process.exitCode = inspect(process.argv.slice(2));
} catch (error) {
  console.error('[asset-inspect]', error instanceof Error ? error.message : String(error));
  process.exitCode = 1;
}
