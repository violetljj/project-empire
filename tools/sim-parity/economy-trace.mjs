import { readFileSync, writeFileSync } from 'node:fs';
import { parse, join } from 'node:path';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../packages/data/dist/index.js';
import { StateHasher } from '../../packages/math/dist/index.js';
import { SimEngine } from '../../packages/sim/dist/index.js';
import { computeStateHash } from '../../packages/sim/dist/engine/snapshot-builder.js';

class TraceHasher {
  value = 0x811c9dc5;

  writeByte(byte) {
    this.value = Math.imul(this.value ^ (byte & 255), 0x01000193);
  }

  writeInt(n) {
    for (let shift = 0; shift < 32; shift += 8) this.writeByte(n >>> shift);
  }

  writeString(value) {
    this.writeInt(value.length);
    for (let i = 0; i < value.length; i++) {
      const unit = value.charCodeAt(i);
      this.writeByte(unit);
      this.writeByte(unit >>> 8);
    }
  }

  writeResourceId(id) { this.writeString(id); }

  append({ multiplier, lows }) {
    this.value = (Math.imul(this.value & ~255, multiplier) + lows[this.value & 255]) | 0;
  }

  digest() { return this.value >>> 0; }
}

function entityHashes(sim) {
  const hash = new TraceHasher();
  const rows = [];
  let current;
  const endEntity = () => {
    if (current !== undefined) rows.push([current, hash.digest()]);
  };
  const base = sim.entities.roster;
  // Observe the point where the hasher leaves the roster for projectiles.
  // The fixture view forwards every other operation to the original engine.
  const roster = Object.create(base, {
    liveEntities: { value: { *[Symbol.iterator]() { yield* base.liveEntities; endEntity(); } } },
  });
  const entities = Object.create(sim.entities, { roster: { value: roster } });
  const source = Object.create(sim, { entities: { value: entities } });
  computeStateHash(source, sim.state, entity => {
    endEntity();
    current = entity.id;
    hash.value = 0x811c9dc5;
  }, hash);
  return rows;
}

const [path, boundaryText, watched = ''] = process.argv.slice(2);
const boundary = Number(boundaryText);
if (!path || !Number.isSafeInteger(boundary) || boundary < 1) {
  throw new Error('Usage: economy-trace <recording.json> <first divergent boundary> [entityIds,comma-separated]');
}
const probeIds = watched ? watched.split(',').map(Number) : [];
if (probeIds.some(id => !Number.isSafeInteger(id) || id <= 0)) throw new Error('Invalid movement probe entity ID');
const { config, hashes, commandLog } = JSON.parse(readFileSync(path, 'utf8'));
if (boundary >= hashes.length) throw new Error('The recording ends before that boundary');

const sim = new SimEngine(new ContentRegistry([BASE_CONTENT_PACK]), config);
sim.aiControllers.clear();
// The tape already contains deputy orders. Keep the handoff state change without installing another controller.
sim.setAIController = () => {};
const orders = new Map(commandLog.map(({ tick, commands }) => [tick, commands]));
const diagnostics = {};
const authoritativeEntities = {};
const playerResources = {};
if (probeIds.length) {
  const move = sim.state.motion.step.bind(sim.state.motion);
  const movement = phase => probeIds.map(id => {
    const e = sim.entities.get(id);
    if (!e) return { phase, id };
    return { phase, id, x: e.x, y: e.y, action: e.action, frozen: e.frozenLocked ?? false,
      waypoints: e.waypoints, previousVelocity: sim.state.motion.previousVelocity(e.id),
      stopped: sim.state.march.orders.get(id)?.afterPassage !== undefined };
  });
  sim.state.motion.step = context => {
    if (sim.tick !== boundary - 1) return move(context);
    console.log(JSON.stringify(movement('beforeMove')));
    move(context);
    console.log(JSON.stringify(movement('afterMove')));
  };
}
while (sim.tick <= boundary) {
  if (sim.tick >= boundary - 1) {
    const actual = sim.computeStateHash();
    if (actual !== hashes[sim.tick]) {
      throw new Error(`TS command playback disagrees with its recording at ${sim.tick}: ${actual} != ${hashes[sim.tick]}`);
    }
    diagnostics[sim.tick] = sim.entities.roster.liveEntities.filter(e => e.action !== 'dead').map(e => {
      const h = new StateHasher();
      sim.state.motion.hashEntity(h, e, sim.state.march.orders.get(e.id));
      return [e.id, e.defId, e.x, e.y, e.hp, e.action, e.targetEntityId ?? null, e.gatherTargetId ?? null,
        e.constructionWorkDone, e.waypoints.map(({ x, y }) => [x, y]), h.digest()];
    });
    authoritativeEntities[sim.tick] = entityHashes(sim);
    playerResources[sim.tick] = [...sim.players.values()].map(p => [p.playerId, { ...p.resources }]);
  }
  if (sim.tick === boundary) break;
  sim.step(orders.get(sim.tick) ?? []);
}

const { dir, name } = parse(path);
const output = join(dir, `${name}-boundary-${boundary}.json`);
writeFileSync(output, JSON.stringify({ config, hashes: hashes.slice(0, boundary + 1),
  commandLog: commandLog.filter(order => order.tick < boundary), diagnostics,
  authoritativeEntities, playerResources, probeIds }) + '\n');
console.log(`${output} contains ${Object.values(diagnostics).map(rows => rows.length).join(' and ')} TS entities`);
