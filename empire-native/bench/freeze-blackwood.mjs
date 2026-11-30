import { readFile } from 'node:fs/promises';
import { join } from 'node:path';
import { blob, digest, history, pinnedReplay, persist, replayFile, revision } from './blackwood-source.mjs';

const bytes = await readFile(replayFile);
const recording = JSON.parse(bytes);
const { openReplay } = await pinnedReplay();
const runtime = await openReplay(recording, true);
const engine = runtime.engine, viewer = 0;
const initial = engine.getRenderSnapshot(viewer);
if (initial.tick !== 7180 || initial.stateHash !== 3581061998) throw new Error('Historical replay checkpoint mismatch');
await persist(join(history, 'map.json'), JSON.stringify(engine.map));
const manifest = JSON.parse(blob('packages/client/public/assets/manifest.json'));
const ages = ['dark', 'feudal', 'castle', 'imperial'];
const origin = { x: 119, z: 24 };
const path = { x: -13, z: 7, seconds: 8, height: 16.5 };
const models = new Map();
for (const model of manifest.models) {
  const group = models.get(model.logicalKey) ?? [];
  group.push(model);
  models.set(model.logicalKey, group);
}
function modelFor(e) {
  const rows = models.get(e.defId) ?? models.get(e.defId.replace(/^rich_/, ''));
  if (!rows?.length) return;
  const current = ages.indexOf(e.age);
  const rank = m => {
    const age = m.age ? ages.indexOf(m.age) : current;
    return (m.archStyle === e.archStyle ? 0 : m.archStyle === 'generic' ? 100 : 200) +
      (age <= current ? current - age : 10 + age - current);
  };
  const best = Math.min(...rows.map(rank));
  const variants = rows.filter(m => rank(m) === best);
  return variants[e.id % variants.length];
}
const position = e => [e.x / 1000, e.y / 1000, e.facingMilliDeg * Math.PI / 180000];
const used = new Map(), missing = new Map();
const colors = new Map(initial.players.map(p => [p.playerId, p.colorIndex]));
const entities = [];
const appearance = {};
for (const e of initial.entities) {
  const [x, z, yaw] = position(e);
  if (e.action === 'dead' || Math.abs(x - origin.x - path.x / 2) > 40 || Math.abs(z - origin.z - path.z / 2) > 36) continue;
  const model = modelFor(e);
  if (!model) { missing.set(e.defId, (missing.get(e.defId) ?? 0) + 1); continue; }
  used.set(model.id, model);
  const def = engine.registry.getEntity(e.defId);
  if (e.kind === 'building' || e.kind === 'unit' || def.tags.some(tag => tag === 'sacred_site' || tag === 'trade_waystation')) {
    const owner = e.sacredOwnerId ?? e.waystationOwnerId ?? e.ownerId;
    appearance[e.id] = { entity: e, factionColorIndex: colors.get(owner) ?? -1,
      def: { tags: def.tags, footprint: def.footprint, buildingAura: def.buildingAura,
        production: def.production && { trainableIds: def.production.trainableIds, researchableIds: def.production.researchableIds } } };
  }
  entities.push({ id: e.id, kind: e.kind, model: model.id, action: e.action, color: colors.get(e.ownerId) ?? -1,
    x, z, yaw, track: e.kind === 'unit' ? [x, z, yaw] : undefined });
}
const actors = entities.filter(e => e.track);
// The original session controller selects the local town center on a fresh
// non-scenario launch. The old-client camera probe enters through this path.
const initialSelection=initial.entities.find(e=>e.ownerId===viewer && e.defId==='town_center');
await persist(join(history, 'appearance.json'), JSON.stringify({ entities: appearance,
  selectedEntityIds: initialSelection ? [initialSelection.id] : [] }));
const step = 4, poseInterval = step / 20;
const fog = [Buffer.from(initial.fogGrid)];
for (let frame = 1; frame <= Math.round(path.seconds / poseInterval); frame++) {
  for (let i = 0; i < step; i++) engine.step();
  const snapshot = engine.getRenderSnapshot(viewer);
  fog.push(Buffer.from(snapshot.fogGrid));
  const visible = new Map(snapshot.entities.map(e => [e.id, e]));
  for (const actor of actors) {
    const state = visible.get(actor.id);
    actor.track.push(...(state && state.action !== 'dead' ? position(state) : actor.track.slice(-3)));
  }
}
const fixture = { scene: recording.mapTemplateId, seed: recording.seed, tick: initial.tick, stateHash: initial.stateHash,
  players: recording.players.length, totalEntities: initial.entities.length, origin, path, poseInterval,
  width: engine.map.width, height: engine.map.height, terrain: engine.map.terrain, elevation: engine.map.elevation,
  models: [...used.values()].map(({ id, url, scale }) => ({ id, url, scale })), entities, missing: Object.fromEntries(missing) };
const serialized = JSON.stringify(fixture), assetSha256 = {};
await persist(join(history, 'fog.bin'), Buffer.concat(fog));
for (const url of [...new Set([...fixture.models.map(m => m.url), ...['draco_decoder.js','draco_decoder.wasm','draco_wasm_wrapper.js'].map(n => '/assets/draco/' + n)])]) {
  if (!/^\/assets\/(models|draco)\/[\w/.-]+$/.test(url) || url.includes('..')) throw new Error('Unexpected asset ' + url);
  const data = blob('packages/client/public' + url);
  await persist(join(history, url.slice(1)), data);
  assetSha256[url] = digest(data);
}
const protocol = { revision, replaySha256: digest(bytes), checksums: recording.checksums.length, viewer, sampleTicks: [7180, engine.tick],
  startHash: initial.stateHash, endHash: engine.computeStateHash(), fixtureSha256: digest(serialized), assetSha256,
  viewport: [1913, 1005], camera: { origin, path, offset: [34,37,34], targetHeight: 'bilinear elevation * 0.75',
    progress: '(1-cos(2*pi*t/8))/2' }, cohort: 'Starting visible model instances in pan region; initial units interpolate forty recorded four-tick strides. Newly spawned units excluded and last visible pose held.' };
await persist(join(history, 'fixture.json'), serialized);
await persist(join(history, 'protocol.json'), JSON.stringify(protocol, null, 2));
console.log(JSON.stringify({ fixtureSha256: protocol.fixtureSha256, tick: fixture.tick, stateHash: fixture.stateHash,
  restoredChecks: protocol.checksums, tracks: actors.length, entities: entities.length, models: used.size, missing: fixture.missing }));
