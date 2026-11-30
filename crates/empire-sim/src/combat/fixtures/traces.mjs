import { mkdirSync, writeFileSync } from 'node:fs';
import { performance } from 'node:perf_hooks';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/dist/index.js';
import { StateHasher } from '../../../../../packages/math/dist/index.js';
import { SimEngine, createSandboxScenario } from '../../../../../packages/sim/dist/index.js';
import { stepCombatSystem } from '../../../../../packages/sim/dist/systems/combat.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const output = resolve(process.argv[3] ?? fileURLToPath(new URL('../../../../../tools/sim-parity/out', import.meta.url)));
const mode = process.argv[2] ?? 'duel';
const seed = 232001;

function battleConfig(unitCount) {
  const width = 54;
  const columns = 40;
  const height = Math.max(24, 2 * Math.ceil(unitCount / columns) + 8);
  const players = ['aegis_kingdom', 'steppe_khanate'].map((civId, playerId) => ({
    playerId, name: `Seat ${playerId}`, civId, team: playerId, colorIndex: playerId, isAI: false,
  }));
  const kinds = ['archer', 'knight', 'spearman', 'militia'];
  const placements = Array.from({ length: 2 * unitCount }, (_, i) => {
    const ownerId = i % 2;
    const index = i >> 1;
    return { defId: kinds[(index + ownerId) % kinds.length], ownerId,
      tileX: 4 + index % columns, tileY: 4 + 2 * Math.floor(index / columns) + ownerId,
      facingMilliDeg: ownerId ? -90000 : 90000 };
  });
  return { seed, players, retainHistory: false, map: { formatVersion: 1, id: `combat_${unitCount}`, name: 'Combat reference',
    templateId: 'combat_reference', seed, width, height, terrain: Array(width * height).fill('grass'),
    elevation: Array(width * height).fill(1), placements, playerStarts: [], triggers: [] } };
}

function arrange(config, rows) {
  config.map.placements = rows.map(([defId, ownerId, tileX, tileY]) => ({
    defId, ownerId, tileX, tileY, facingMilliDeg: 0,
  }));
  return config;
}

function wildlifeConfig() {
  return arrange(battleConfig(8), [
    ['deer', -1, 9, 6], ['deer', -1, 10, 7], ['deer', -1, 11, 8],
    ['gray_wolf', -1, 20, 8], ['gray_wolf', -1, 18, 10], ['wild_boar', -1, 8, 15],
    ['sheep', -1, 25, 6], ['sheep', -1, 26, 6], ['sheep', -1, 26, 7],
    ['sheep', -1, 40, 16], ['sheep', -1, 41, 16],
    ['villager', 0, 27, 6], ['villager', 1, 19, 8], ['militia', 0, 7, 7],
  ]);
}

function monasteryConfig() {
  return arrange(battleConfig(8), [
    ['monk', 0, 8, 6], ['monk', 0, 8, 15], ['monastery', 0, 9, 5],
    ['relic', -1, 8, 6], ['spearman', 1, 13, 15],
  ]);
}

function ordersConfig() {
  return arrange(battleConfig(8), [
    ['scout_cavalry', 0, 8, 6], ['mangonel', 0, 12, 12],
    ['villager', 1, 14, 6], ['spearman', 1, 17, 12],
  ]);
}

function digest(engine) {
  const hash = new StateHasher();
  for (const entity of engine.entities.values()) {
    for (const value of [entity.id, entity.ownerId, entity.x, entity.y, entity.z, entity.hp, entity.maxHp,
      entity.facingMilliDeg, entity.attackCooldownTicks, entity.targetEntityId,
      entity.killCount, entity.veteranRank, entity.chargeDistMilli, entity.chargeReady ? 1 : 0,
      entity.bracing ? 1 : 0, entity.resourceFelled ? 1 : 0, entity.gatherTargetId, entity.carryingRelicId,
      entity.relicCount, entity.garrisonedInId, entity.wildlifeEnraged ? 1 : 0]) hash.writeInt(value ?? 0);
    hash.writeString(entity.action);
    hash.writeString(entity.siegeDeployment ?? '');
    hash.writeInt(entity.waypoints.length);
    for (const point of entity.waypoints) { hash.writeInt(point.x); hash.writeInt(point.y); }
  }
  for (const projectile of engine.projectiles) {
    for (const value of [projectile.id, projectile.sourceEntityId, projectile.targetEntityId,
      projectile.x, projectile.y, projectile.z, projectile.targetX, projectile.targetY, projectile.targetZ,
      projectile.elapsedTicks, projectile.totalTicks, projectile.chargeBonus]) hash.writeInt(value ?? 0);
    hash.writeString(projectile.kind);
  }
  for (const player of engine.players.values()) {
    for (const value of [player.resources.food, player.resources.wood, player.resources.gold,
      player.resources.stone, player.prestige, player.warWeariness, player.population]) hash.writeInt(value ?? 0);
  }
  return hash.digest();
}

function inspect(entity) {
  return [entity.id, entity.ownerId, entity.hp, entity.action, entity.x, entity.y, entity.facingMilliDeg,
    entity.targetEntityId ?? null, entity.attackCooldownTicks, entity.waypoints.map(p => [p.x, p.y])];
}

function statistics(samples) {
  samples.sort((a, b) => a - b);
  const average = samples.reduce((a, b) => a + b, 0) / samples.length;
  return { ticks: samples.length, tps: 1000 / average, mean: average,
    p99: samples[Math.ceil(0.99 * samples.length) - 1], max: samples.at(-1), overBudget: samples.filter(t => t > 12.5).length };
}

const sandbox = mode === 'siege' ? createSandboxScenario('siege_battle', registry, seed) : undefined;
const config = sandbox ? { seed, players: sandbox.players, map: sandbox.map, retainHistory: false }
  : mode === 'wildlife' ? wildlifeConfig() : mode === 'monks' ? monasteryConfig()
    : mode === 'orders' ? ordersConfig() : battleConfig(mode === 'battle' ? 1000 : 8);
const engine = new SimEngine(registry, config);
const ticks = mode === 'wildlife' ? 200 : mode === 'duel' ? 100 : 120;
const commands = [];
const samples = [];
const hashes = [digest(engine)];
const preview = [];

if (!sandbox && mode !== 'orders') {
  const pipeline = engine.pipeline;
  engine.pipeline.step = () => {
    pipeline.combat.tick = engine.tick;
    pipeline.combat.treatyRemainingTicks = engine.state.treatyRemainingTicks;
    pipeline.combat.candidates = engine.entities.roster.liveActors;
    const before = performance.now();
    if (mode === 'wildlife') pipeline.wildlife.stepWildlifeSystem(engine, seed);
    else if (mode === 'monks') pipeline.stepRelics(engine.tick);
    else stepCombatSystem(pipeline.combat);
    samples.push(performance.now() - before);
  };
}
const advance = engine.step.bind(engine);
engine.step = (input = []) => {
  commands.push(input);
  advance(input);
  hashes.push(digest(engine));
  if (mode !== 'battle') preview.push([...engine.entities.values()].map(inspect));
};
if (sandbox) sandbox.setup(engine);
while (engine.tick < ticks) {
  if (mode === 'monks' && engine.tick === 0) engine.step([
    { type: 'gather', playerId: 0, entityIds: [1], resourceEntityId: 4 },
    { type: 'attack_target', playerId: 0, entityIds: [2], targetEntityId: 5 },
  ]);
  else if (mode === 'monks' && engine.tick === 82) engine.step([
    { type: 'debug_kill_entities', playerId: 0, entityIds: [3] },
  ]);
  else if (mode === 'orders' && engine.tick === 0) engine.step([
    { type: 'attack_target', playerId: 0, entityIds: [1], targetEntityId: 3 },
    { type: 'attack_ground', playerId: 0, entityIds: [1, 2], target: { x: 17500, y: 12500 } },
  ]);
  else engine.step();
}
mkdirSync(output, { recursive: true });
writeFileSync(resolve(output, `combat-${mode}.json`), `${JSON.stringify({ config, commands, hashes, preview })}\n`);
if (samples.length) console.log(JSON.stringify({ mode, startPopulation: config.map.placements.length,
  endPopulation: [...engine.entities.values()].filter(e => e.action !== 'dead').length, hash: hashes.at(-1), ...statistics(samples) }));
else console.log(JSON.stringify({ mode, ticks, hash: hashes.at(-1) }));
