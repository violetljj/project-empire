import { spawnSync } from 'node:child_process';
import { parseArgs } from 'node:util';
import { queueJob } from '../../job-lock/run.mjs';
import { selectAssets } from '../../../packages/assets-gen/src/asset-catalogue.js';
import { assetsDir } from '../../../packages/assets-gen/src/blender-runtime.js';
import { buildBrowserAssets } from '../../../packages/assets-gen/src/build-assets.js';
import { blackwoodInteriors, desktopAdditionalModels } from '../../../packages/assets-gen/src/desktop-models.js';
import { readDesktopVerticalModels } from '../../../packages/assets-gen/src/model-manifests.js';
import { browserAssets, repo } from './paths.js';
import { wardModels } from './ward.js';
import { desktopModelSource } from './legacy-inputs.js';

const argv = process.argv.slice(2);
const { values } = parseArgs({
  args: argv[0] === '--' ? argv.slice(1) : argv,
  options: { only: { type: 'string', multiple: true }, 'skip-previews': { type: 'boolean' },
    list: { type: 'boolean' }, jobs: { type: 'string' } },
});
const terms = [...new Set((values.only ?? []).flatMap(list => list.split(',').map(term => term.trim())))];
if (terms.includes('')) throw new Error('--only expects a nonempty comma-separated list of asset IDs');
const vertical = terms.filter(term => term.startsWith('v2_'));
const wardIds = new Set(wardModels.map(model => model.id));
const legacy = terms.filter(term => !term.startsWith('v2_') && !wardIds.has(term));
const buildAll = terms.length === 0;
const nativeModels = new Set(desktopAdditionalModels.map(model => model.id));
const legacyArgs = [
  ...(values.list ? ['--list'] : []),
  ...(values['skip-previews'] ? ['--skip-previews'] : []),
  ...(values.jobs ? ['--jobs', values.jobs] : []),
  ...(legacy.length ? ['--only', legacy.join(',')] : []),
];

function runScript(path: string, args: string[]) {
  const run = spawnSync(process.execPath, ['--import', 'tsx', path, ...args],
    { cwd: repo, stdio: 'inherit', windowsHide: true });
  if (run.error) throw run.error;
  if (run.status !== 0) throw new Error(`${path} exited with ${run.status ?? run.signal ?? 'unknown status'}`);
}

async function generateSources() {
  if (buildAll || legacy.length) await buildBrowserAssets(legacyArgs);
  if (buildAll || vertical.length) {
    const { buildVerticalSlice } = await import('./build-v2.js');
    await buildVerticalSlice(vertical);
  }
}

async function build() {
  if (values.list) {
    for (const { id } of wardModels) if (buildAll || terms.includes(id)) console.log(`${id} · Hearthford`);
    if (buildAll || legacy.length) await buildBrowserAssets(legacyArgs);
    if (buildAll || vertical.length) {
      const { v2BuildingSpecs } = await import('./build-v2.js');
      const known = new Set([
        ...[...v2BuildingSpecs(), ...readDesktopVerticalModels(assetsDir)].map(entry => entry.id),
        ...desktopAdditionalModels.map(entry => entry.id), ...blackwoodInteriors.map(entry => entry.id),
      ]);
      for (const id of [...known].sort()) if (buildAll || vertical.includes(id)) console.log(`${id} · Blackwood v2`);
    }
    return;
  }
  // Loading the desktop converters can run while Blender writes its private model stage.
  // Let Blender drain and clean up even if a desktop dependency fails to load.
  const [generation, pipeline] = await Promise.allSettled([generateSources(), import('./pipeline.js')]);
  if (generation.status === 'rejected' && pipeline.status === 'rejected') {
    throw new AggregateError([generation.reason, pipeline.reason], 'Asset generation and desktop pipeline loading failed');
  }
  if (generation.status === 'rejected') throw generation.reason;
  if (pipeline.status === 'rejected') throw pipeline.reason;
  // Wildlife and early towers can retain a browser manifest ID after a
  // desktop GLB supersedes it. Use the converter's actual source lookup
  // so a targeted bake does not republish a different root manifest.
  const standaloneOnly = !buildAll && !legacy.length &&
    vertical.every(id => nativeModels.has(id) || desktopModelSource(`models/v2/${id}.glb`));
  const verticalModels = standaloneOnly && values['skip-previews'] ? [] : readDesktopVerticalModels(assetsDir)
    .filter(entry => buildAll || vertical.includes(entry.id));
  const files = [
    ...(buildAll || legacy.length ? selectAssets(legacy).recipes.map(recipe => recipe.model.url) : []),
    ...verticalModels.map(entry => entry.url),
  ].map(url => url.slice('/assets/'.length));
  // Interior meshes are generated alongside the browser trees but must not
  // appear as extra species/variants in the browser manifest.
  files.push(...[...desktopAdditionalModels, ...blackwoodInteriors]
    .filter(entry => buildAll || vertical.includes(entry.id)).map(entry => entry.file));
  if (standaloneOnly && values['skip-previews']) {
    files.push(...vertical.filter(id => !nativeModels.has(id)).map(id => `models/v2/${id}.glb`));
  }
  // These packed assets already carry all of their materials.
  files.push(...wardModels.filter(entry => buildAll || terms.includes(entry.id)).map(entry => entry.file));
  // Blender is the explicit editable-source workflow. Do not replace this run's
  // freshly generated files with the desktop converter's pinned inputs.
  // A mixed isolated bake (e.g. ordinary and rich mines) writes to two
  // different roots. Do not look for a native GLB in the browser stage, or
  // replace the newly generated common models with the frozen Git inputs.
  const split = !standaloneOnly && assetsDir !== browserAssets && process.env.EMPIRE_AUTHORING_ROOT;
  const authored = new Set(split ? files.filter(file => desktopModelSource(file)) : []);
  if (authored.size) {
    const native = await pipeline.value.syncDesktopAssets({ files: [...authored], materials: false });
    if (native.failures.length) process.exitCode = 1;
  }
  const result = await pipeline.value.syncDesktopAssets({
    source: standaloneOnly ? undefined : assetsDir, files: files.filter(file => !authored.has(file)),
    materials: standaloneOnly ? false : undefined,
  });
  if (result.failures.length) process.exitCode = 1;
  if (!values['skip-previews'] && verticalModels.length) {
    runScript('packages/assets-gen/src/inspect-asset.ts', [
      '--threads', '2', '--id', verticalModels.map(entry => entry.id).join(','),
    ]);
  }
}

if (!values.list && (buildAll || terms.length > 3) && !process.env.EMPIRE_JOB_LOCK_LEASE) {
  process.exitCode = await queueJob('批量资产烘焙', [process.execPath, '--import', 'tsx', ...process.argv.slice(1)], { cwd: repo });
} else {
  await build();
}
