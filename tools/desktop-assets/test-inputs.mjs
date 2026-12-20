import assert from 'node:assert/strict';
import fs from 'node:fs';
import fsp from 'node:fs/promises';
import { syncBuiltinESMExports } from 'node:module';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const scratch = process.argv[2];
const repo = fileURLToPath(new URL('../../', import.meta.url));
assert.match(relative(repo, scratch).replaceAll('\\', '/'), /^tmp\/desktop-input-test-[0-9a-f]{32}$/);
const target = join(scratch, 'native');
process.env.EMPIRE_DESKTOP_ASSET_ROOT = target;
delete process.env.EMPIRE_DESKTOP_SOURCE_ROOT;

// Simulate a sparse checkout even when the developer has both front ends.
const forbidden = join(repo, 'packages/client/public').toLowerCase();
for (const [api, methods] of [[fs, ['readFileSync', 'existsSync', 'readdirSync']], [fsp, ['readFile', 'readdir']]]) {
  for (const method of methods) {
    const fn = api[method];
    api[method] = (file, ...rest) => {
      const path = file instanceof URL ? fileURLToPath(file) : String(file);
      assert(!resolve(path).toLowerCase().startsWith(forbidden), 'browser input: ' + path);
      return fn.call(api, file, ...rest);
    };
  }
}
syncBuiltinESMExports();
const { desktopModelSource, legacyReader } = await import('./src/legacy-inputs.ts');
const { isMineModel } = await import('./src/mine-surfaces.ts');
for (const ore of ['gold', 'stone']) {
  const common = `models/v2/v2_${ore}_mine.glb`;
  const rich = `models/v2/v2_rich_${ore}_mine.glb`;
  assert(isMineModel(common) && isMineModel(rich), 'both grades must bake UV0 without moving the AO map');
  assert.equal(desktopModelSource(common), undefined, 'ordinary deposits must still read the pinned inputs');
  const model = desktopModelSource(rich);
  assert.equal(model?.id, `v2_rich_${ore}_mine`);
  assert(fs.existsSync(model.source));
}
assert(!isMineModel('models/v2/v2_mining_camp_east_asia.glb'));
const { checkInputIndex } = await import('./src/input-kit.ts');
checkInputIndex();
checkInputIndex('HEAD');
const priorIndex = process.env.GIT_INDEX_FILE;
try {
  process.env.GIT_INDEX_FILE = join(scratch, 'empty-index');
  assert.throws(() => checkInputIndex(), /shallow checkout would fail/);
} finally {
  if (priorIndex === undefined) delete process.env.GIT_INDEX_FILE;
  else process.env.GIT_INDEX_FILE = priorIndex;
}
const { syncDesktopAssets } = await import('./src/pipeline.ts');
const basic = 'models/buildings/palisade_gate.glb';
const prop = 'models/v2/v2_barrel.glb';
const aux = 'models/v2/v2_barrel_ao_curve.png';
const manifest = 'manifest.json';
const v2 = 'models/v2/manifest.json';
const sample = [basic, prop, aux, manifest, v2];
const read = legacyReader(sample);
const opts = { only: new Set(['palisade_gate', 'v2_barrel', 'v2_sacred_site']), materials: false };
const cold = await syncDesktopAssets(opts);
assert.deepEqual(cold.failures, []);
assert.equal(cold.converted, 3);
for (const file of [aux, manifest, v2]) assert.deepEqual(await fsp.readFile(join(target, file)), await read(file));
assert.equal((await syncDesktopAssets(opts)).cached, 3);
assert.equal((await syncDesktopAssets({ ...opts, validate: true, force: true })).checked, 3);
await assert.rejects(read('../other'), /Unregistered/);

// Explicit source kits must work without Git and must not read the previous target.
const kit = join(scratch, 'source');
for (const file of sample) {
  await fsp.mkdir(dirname(join(kit, file)), { recursive: true });
  await fsp.writeFile(join(kit, file), await read(file));
}
process.env.EMPIRE_DESKTOP_SOURCE_ROOT = kit;
process.env.GIT_DIR = join(scratch, 'no-git');
const other = join(scratch, 'offline');
const offline = await syncDesktopAssets({ ...opts, target: other });
assert.deepEqual(offline.failures, []);
assert.equal(offline.converted, 3);
for (const file of [...sample, 'models/v2/v2_sacred_site.glb', 'texture-formats.json']) {
  assert.deepEqual(await fsp.readFile(join(other, file)), await fsp.readFile(join(target, file)), file);
}
await fsp.writeFile(join(kit, basic), 'modified source');
await assert.rejects(legacyReader()(basic), /Corrupt desktop input/);
console.log('PASS desktop models: empty target, missing browser, standalone kit, sidecars, warm reuse & forced validation.');
