import { readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { AssetManifestSchema, MILLI_TILE, SIM_TPS, SimCommandSchema, type EntityRenderState,
  type ModelAssetEntry, type SimCommand } from '@empire/contracts';
import { currentSimulation, replayRules } from '../../../packages/client/src/worker/replay-setup.js';
import type { ClientToWorkerMsg } from '../../../packages/client/src/worker/sim.worker.js';
import { checkpoint, opening, replayCommands } from '../scenario.mjs';

const { BASE_CONTENT_PACK, ContentRegistry, SimEngine, assignPlayerStarts, generateStarterMap } = currentSimulation;
const origin = { x: 16, z: 49 };
const path = { x: 14, z: 6, seconds: 8, height: 24 };
const stride = 4;
const ages = ['dark', 'feudal', 'castle', 'imperial'];

function modelFor(entity: EntityRenderState, models: Map<string, ModelAssetEntry[]>): ModelAssetEntry | undefined {
  const entries = models.get(entity.defId) ?? models.get(entity.defId.replace(/^rich_/, ''));
  if (!entries?.length) return;
  const age = ages.indexOf(entity.age);
  const rank = (entry: ModelAssetEntry) => {
    const style = entry.archStyle === entity.archStyle ? 0 : entry.archStyle === 'generic' ? 100 : 200;
    const modelAge = entry.age ? ages.indexOf(entry.age) : age;
    return style + (modelAge <= age ? age - modelAge : 10 + modelAge - age);
  };
  const best = Math.min(...entries.map(rank));
  const variants = entries.filter(entry => rank(entry) === best);
  return variants[entity.id % variants.length];
}

function position(entity: { x: number; y: number; facingMilliDeg: number }): [number, number, number] {
  return [entity.x / MILLI_TILE, entity.y / MILLI_TILE, entity.facingMilliDeg * Math.PI / 180_000];
}

async function main(output: string) {
  const manifest = AssetManifestSchema.parse(JSON.parse(await readFile(
    new URL('../../../packages/client/public/assets/manifest.json', import.meta.url), 'utf8')));
  const models = new Map<string, ModelAssetEntry[]>();
  for (const item of manifest.models) {
    const list = models.get(item.logicalKey) ?? [];
    list.push(item);
    models.set(item.logicalKey, list);
  }

  const config = opening as Extract<ClientToWorkerMsg, { type: 'init' }>;
  if (!config.players?.length || !config.mapSize) throw new Error('Blackwood benchmark requires its fixed roster and map size');
  const { seed, templateId, mapSize, players, spawnLayout } = config;
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  const map = assignPlayerStarts(generateStarterMap({ templateId, seed, width: mapSize, height: mapSize,
    playerCount: players.length }), players, spawnLayout);
  const sim = new SimEngine(registry, { ...replayRules(config), seed, map, players });
  const commands = new Map<number, SimCommand[]>();
  for (const { tick, command } of replayCommands) {
    if (!commands.has(tick)) commands.set(tick, []);
    commands.get(tick)!.push(SimCommandSchema.parse(command));
  }
  while (sim.tick < checkpoint) sim.step(commands.get(sim.tick));

  const snapshot = sim.getRenderSnapshot(-1);
  const playerColors = new Map(snapshot.players.map(player => [player.playerId, player.colorIndex]));
  const chosen = new Map<string, ModelAssetEntry>();
  const missing = new Map<string, number>();
  const entities = snapshot.entities.flatMap(entity => {
    const [x, z, yaw] = position(entity);
    // Keep the region around the entire pan and a margin for offscreen shadow casters.
    if (entity.action === 'dead' || Math.abs(x - origin.x - path.x / 2) > 40 ||
        Math.abs(z - origin.z - path.z / 2) > 36) return [];
    const asset = modelFor(entity, models);
    if (!asset) {
      missing.set(entity.defId, (missing.get(entity.defId) ?? 0) + 1);
      return [];
    }
    chosen.set(asset.id, asset);
    return [{ id: entity.id, kind: entity.kind, model: asset.id, action: entity.action,
      color: playerColors.get(entity.ownerId) ?? -1, x, z, yaw,
      track: entity.kind === 'unit' ? [x, z, yaw] : undefined }];
  });
  const actors = entities.filter(entity => entity.track !== undefined);
  const sampleCount = Math.floor(path.seconds * SIM_TPS / stride);
  for (let sample = 0; sample < sampleCount; sample++) {
    for (let tick = 0; tick < stride; tick++) sim.step(commands.get(sim.tick));
    for (const actor of actors) {
      const state = sim.entities.get(actor.id);
      const track = actor.track!;
      const previous = track.length - 3;
      track.push(...(state && state.action !== 'dead' ? position(state) : track.slice(previous)));
    }
  }

  await writeFile(output, JSON.stringify({ scene: templateId, seed, tick: snapshot.tick, stateHash: snapshot.stateHash,
    players: players.length, totalEntities: snapshot.entities.length, origin, path,
    poseInterval: stride / SIM_TPS, width: map.width, height: map.height, terrain: map.terrain, elevation: map.elevation,
    models: [...chosen.values()].map(({ id, url, scale }) => ({ id, url, scale })), entities,
    missing: Object.fromEntries(missing) }));
  console.log(`Captured ${entities.length} entities, ${actors.length} trajectories and ${chosen.size} GLBs at tick ${snapshot.tick} (hash ${snapshot.stateHash}).`);
}

const output = process.argv[2];
if (!output) throw new Error('Pass the fixture output JSON path');
await main(resolve(output));
