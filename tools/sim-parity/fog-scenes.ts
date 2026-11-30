import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { ReplayDocumentSchema } from '@empire/contracts';
import { StateHasher, milliToTile } from '@empire/math';
import type { SimEngine } from '@empire/sim';
import { SNAPSHOT_CADENCE } from '../sim-profile/src/benchmark.js';
import { createWorkload } from '../sim-profile/src/scenarios.js';
import { isMutualAlly } from '../../packages/sim/src/systems/diplomacy.js';
import type { SimEntity } from '../../packages/sim/src/types.js';

type Source = [id: number, owner: number, x: number, y: number, radius: number];
type SightSeat = [id: number, team: number, defeated: boolean, mutualAllies: number[]];
type Frame = { tick: number; seats: SightSeat[]; sources: Source[] };

const root = fileURLToPath(new URL('../../', import.meta.url));
const out = resolve(root, 'tools/sim-parity/out');
const tape = ReplayDocumentSchema.parse(JSON.parse(readFileSync(resolve(root, 'empire-native/bench/fixtures/forest-t7180.replay.json'), 'utf8')));
const quick = process.argv.includes('--quick');
const sceneIds = ['blackwood', 'six-kingdoms'] as const;

function frame(engine: SimEngine, entities: Iterable<SimEntity>, tick: number): Frame {
  const players = [...engine.players.values()].sort((a, b) => a.playerId - b.playerId);
  const seats: SightSeat[] = players.map(player => [player.playerId, player.team, player.defeated,
    players.filter(other => other !== player && isMutualAlly(player, other)).map(other => other.playerId)]);
  const sources: Source[] = [];
  for (const entity of entities) {
    if (entity.action === 'dead' || (entity.garrisonedInId !== undefined && entity.mountedOnWallId === undefined)) continue;
    const owner = entity.waystationOwnerId ?? entity.ownerId;
    const player = engine.players.get(owner);
    if (!player || player.defeated) continue;
    const definition = player.resolvedDefs.get(entity.defId) ?? engine.registry.entities.get(entity.defId);
    if (!definition || definition.visionRadiusTiles <= 0) continue;
    const x = milliToTile(entity.x), y = milliToTile(entity.y);
    const ground = engine.map.elevation[y * engine.map.width + x];
    const height = ground === undefined ? Math.trunc(entity.z / 750) : ground + Number(entity.mountedOnWallId !== undefined);
    const radius = definition.visionRadiusTiles + Number(height >= 2) + Number(height >= 3);
    sources.push([entity.id, owner, x, y, radius]);
  }
  return { tick, seats, sources };
}

mkdirSync(out, { recursive: true });
for (const scene of sceneIds) {
  if (sceneIds.some(id => process.argv.includes(id)) && !process.argv.includes(scene)) continue;
  const { engine, viewer, commands, start, end } = createWorkload(scene, tape);
  const first = quick ? 0 : start;
  const last = quick ? 64 : end;
  const mode = engine.exportReplay().revealMode ?? 'normal';
  const frames = [frame(engine, engine.entities.roster.sightSources, -1)];
  const update = engine.fog.update.bind(engine.fog);
  engine.fog.update = (entities, players, registry) => {
    const sources = Array.from(entities);
    frames.push(frame(engine, sources, engine.tick));
    update(sources, players, registry);
  };
  while (engine.tick < first) {
    engine.step(commands.get(engine.tick));
    if (engine.tick % 160 === 0) engine.drainRenderEvents(-1);
  }
  engine.getIncrementalRenderSnapshot(viewer, false, true, true);
  let minUnits = Infinity, maxUnits = 0;
  while (engine.tick < last) {
    const population = engine.entities.roster.units.length;
    minUnits = Math.min(minUnits, population);
    maxUnits = Math.max(maxUnits, population);
    engine.step(commands.get(engine.tick));
    if (engine.tick % SNAPSHOT_CADENCE === 0) engine.getIncrementalRenderSnapshot(viewer, false, false, true);
  }
  const finalHashes = [...engine.players.keys()].map(id => {
    const hash = new StateHasher();
    for (const cell of engine.fog.getPlayerGrid(id)) hash.writeInt(cell);
    return [id, hash.digest()];
  });
  const stateHash = engine.computeStateHash();
  const { width, height, seed } = engine.map;
  const path = resolve(out, `fog-${scene}${quick ? '-quick' : ''}.json`);
  writeFileSync(path, JSON.stringify({ scene, seed, width, height, mode, first, last, minUnits, maxUnits, stateHash, frames, finalHashes }));
  console.log(`${scene}: ${frames.length} visibility updates, ${last - first} sampled ticks, stateHash=${stateHash}`);
}
