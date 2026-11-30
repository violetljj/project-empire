import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join, dirname } from 'node:path';
import { blob, digest, pinnedReplay, replayFile } from '../bench/blackwood-source.mjs';

// Real, player-visible templates which disappear before the resumed checkpoint.
// Reproduce the 0..7340 inventory using verify-live-models.mjs and the bundled host.
const earlierModels = {
  c65f757b6f25cf87c06ee3668bbcfbd4f5957f8fdca6b583d65f0d0e110b3eff: ['sheep'],
};

// Discover models from the opening, fog-filtered state at the replay checkpoint.
// Only visual templates are exported. The packaged scene has no entity positions.
export async function liveCatalog(site, frozen, output) {
  const catalog = JSON.parse(blob('packages/client/public/assets/manifest.json')).models;
  const byKey = new Map();
  for (const model of catalog) {
    if (!byKey.has(model.logicalKey)) byKey.set(model.logicalKey, []);
    byKey.get(model.logicalKey).push(model);
  }
  const {openReplay} = await pinnedReplay();
  const bytes = await readFile(replayFile);
  const replay = JSON.parse(bytes);
  const {engine} = await openReplay(replay, true);
  const snapshot = engine.getRenderSnapshot(0);
  if (snapshot.tick !== frozen.tick || snapshot.stateHash !== frozen.stateHash) {
    throw Error('Live replay checkpoint differs from the supplied terrain fixture');
  }
  const models = new Map(frozen.models.map(m => [m.id, catalog.find(c => c.id === m.id)]));
  const ages = ['dark', 'feudal', 'castle', 'imperial'];
  for (const e of snapshot.entities) {
    const rows = byKey.get(e.defId) ?? byKey.get(e.defId.replace(/^rich_/, ''));
    if (!rows?.length) continue;
    const current = ages.indexOf(e.age);
    const score = m => {
      const age = m.age ? ages.indexOf(m.age) : current;
      return (m.archStyle === e.archStyle ? 0 : m.archStyle === 'generic' ? 100 : 200) +
        (age <= current ? current - age : 10 + age - current);
    };
    const best = Math.min(...rows.map(score));
    const variants = rows.filter(m => score(m) === best);
    const model = variants[e.id % variants.length];
    models.set(model.id, model);
  }
  for (const id of earlierModels[digest(bytes)] ?? []) {
    const model = catalog.find(entry => entry.id === id);
    if (!model) throw Error('Historical catalog is missing ' + id);
    models.set(id, model);
  }
  const frozenIds = new Set(frozen.models.map(m => m.id));
  for (const model of models.values()) {
    if (frozenIds.has(model.id)) {
      model.file = join(site, model.url);
    } else {
      model.file = join(output, 'source-glb', model.url);
      await mkdir(dirname(model.file), {recursive:true});
      await writeFile(model.file, blob('packages/client/public' + model.url));
    }
  }
  return [...models.values()];
}
