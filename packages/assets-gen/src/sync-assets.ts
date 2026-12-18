/**
 * Fast manifest sync + missing/requested portrait render + GLB contract check.
 * Avoids re-running Blender geometry generators when Codex already exported .glb files directly.
 * Usage: pnpm assets:sync [--portraits id1,id2] [--all-portraits]
 */
import fs from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { AssetManifestSchema } from '@empire/contracts';
import { catalogue, terrainIds } from './asset-catalogue.js';
import { assetsDir, detectBlender, previewsDir, renderHudIcons } from './blender-runtime.js';
import { iconPath, portraitId } from './map-landmark-props.js';
import { checkModelOutput, checkPng } from './check-output.js';

const { values } = parseArgs({
  args: process.argv.slice(2),
  options: {
    portraits: { type: 'string', multiple: true },
    'all-portraits': { type: 'boolean' },
    'skip-validate': { type: 'boolean' },
  },
});

const models = catalogue.map((r) => r.model);
const iconKeyFor = (id: string) => portraitId(id.replace(/_v\d+$/, ''));
const primaryIconIds = [...new Set(models.map((m) => iconKeyFor(m.id)))];
const requested = new Set(
  (values.portraits ?? []).flatMap((v) => v.split(',').map((s) => s.trim()).filter(Boolean).map(portraitId)),
);
const missingIcons = primaryIconIds.filter(
  (id) => !fs.existsSync(path.join(assetsDir, iconPath(id))),
);
const toRender = values['all-portraits']
  ? primaryIconIds
  : [...new Set([...missingIcons, ...requested])];

const runtime = toRender.length > 0 ? detectBlender() : undefined;
if (runtime) {
  const { bin, version } = runtime;
  console.log(`[assets:sync] Rendering ${toRender.length} portrait(s) via ${version}...`);
  renderHudIcons(bin, assetsDir, previewsDir, toRender, { skipPreviews: true });
}

const manifestPath = path.join(assetsDir, 'manifest.json');
const existing = fs.existsSync(manifestPath) ? JSON.parse(fs.readFileSync(manifestPath, 'utf8')) : {};
const manifest = AssetManifestSchema.parse({
  ...existing,
  formatVersion: 1,
  generatedAt: new Date().toISOString(),
  blenderVersion: runtime?.version ?? existing.blenderVersion,
  models,
  textures: Object.fromEntries(terrainIds.map((id) => [id, `/assets/textures/${id}.png`])),
  icons: Object.fromEntries(models.map((m) => [m.id, '/assets/' + iconPath(iconKeyFor(m.id))])),
});
fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2) + '\n', 'utf8');

if (!values['skip-validate']) {
  for (const model of models) {
    checkModelOutput(path.join(assetsDir, model.url.slice('/assets/'.length)), model);
    checkPng(path.join(assetsDir, iconPath(iconKeyFor(model.id))), 128);
  }
  for (const id of terrainIds) {
    checkPng(path.join(assetsDir, 'textures', `${id}.png`), 512);
  }
}
console.log(`[assets:sync] Synced & verified ${models.length} models, ${primaryIconIds.length} icons, ${terrainIds.length} textures.`);
