// Tick the economy phases of the original TypeScript pipeline with stationary actors.
import { writeFileSync } from 'node:fs';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/dist/index.js';
import { SimEngine } from '../../../../../packages/sim/dist/index.js';
import { stepProduction } from '../../../../../packages/sim/dist/engine/production-phase.js';
import { stepBuildingAuras } from '../../../../../packages/sim/dist/systems/building-auras.js';
import { stepEconomySystem } from '../../../../../packages/sim/dist/systems/economy.js';
import { currentInfluenceBonuses } from '../../../../../packages/sim/dist/systems/influence.js';
import { stepTradeAndGatesSystem } from '../../../../../packages/sim/dist/systems/trade-civic.js';

const aura = {
  radiusTiles: 7, farmBonusPct: 22, farmGoldPerDeposit: 1,
  buildSpeedPct: 15, passiveGoldPer40Ticks: 3, networkScalePerCopyPct: 10,
};
const pack = { ...BASE_CONTENT_PACK, entities: BASE_CONTENT_PACK.entities.map(def => def.id === 'market'
  ? { ...def, buildingAura: aura } : def) };
const registry = new ContentRegistry([pack]);
const size = 24;
const makePlacement = (defId, tileX, tileY, ownerId = 0) => ({ defId, ownerId, tileX, tileY });
const placements = [
  makePlacement('town_center', 2, 2), makePlacement('market', 8, 5),
  makePlacement('mill', 10, 9), makePlacement('farm', 10, 11),
  makePlacement('villager', 11, 11), makePlacement('villager', 6, 5),
  makePlacement('villager', 6, 6), makePlacement('stone_mine', 17, 13, -1),
];
const config = {
  seed: 231,
  players: [{ playerId: 0, civId: 'aegis_kingdom', name: 'Economy Fixture', team: 0, colorIndex: 0, isAI: false }],
  map: {
    formatVersion: 1, id: 'economy_fixture', name: 'Economy fixture', templateId: 'open_plains', seed: 231,
    width: size, height: size, terrain: Array(size ** 2).fill('grass'), elevation: Array(size ** 2).fill(1),
    playerStarts: [], placements, triggers: [],
  },
};
const foundation = makePlacement('house', 6, 4);
const extraDefs = [...new Set([...placements, foundation].map(placement => placement.defId))];
const rustRegistry = {
  packIds: registry.packIds,
  entities: extraDefs.map(id => registry.getEntity(id)),
  mapTemplates: [],
  civilizations: [registry.getCivilization('aegis_kingdom')],
  economicPolicies: [...registry.economicPolicies.values()],
  prosperityTiers: registry.prosperityTiers,
};
const sim = new SimEngine(registry, config);
const site = sim.spawnEntityAtTile(foundation.defId, foundation.ownerId, foundation.tileX, foundation.tileY, false);
const villager = sim.entities.get(5);
const farm = sim.entities.get(4);
farm.resourceRemaining = 2;
for (const id of [6, 7]) {
  const builder = sim.entities.get(id);
  builder.action = 'building';
  builder.targetEntityId = site.id;
}
const owner = sim.players.get(0);
owner.resources.gold = 500;
sim.state.flags = { ...sim.state.flags, instantBuild: true };
const commandLog = [
  { tick: 0, commands: [{ type: 'gather', playerId: 0, resourceEntityId: farm.id, entityIds: [villager.id] }] },
  { tick: 23, commands: [{ type: 'market_trade', playerId: 0, action: 'buy', resource: 'wood', amount: 200 }] },
  { tick: 31, commands: [{ type: 'train', playerId: 0, buildingId: 1, unitDefId: 'villager', count: 2 }] },
  { tick: 58, commands: [{ type: 'market_trade', playerId: 0, action: 'sell', resource: 'wood', amount: 100 }] },
];
const projection = () => ({
  resources: { ...owner.resources },
  population: owner.population,
  populationCap: owner.populationCap,
  score: owner.score,
  prices: { ...sim.state.marketPrices },
  entities: sim.entities.roster.liveEntities.map(e => [
    e.id, e.defId, e.x, e.y, e.hp, e.constructionWorkDone, e.isComplete, e.resourceRemaining ?? null,
    e.gatherAccumMilli, e.carryAmount, e.carryType ?? null, e.gatherTargetId ?? null,
    e.dropOffTargetId ?? null, e.villagerRole ?? null,
    e.action,
    e.productionQueue.map(q => [q.id, q.progressTicks, q.totalTicks]),
  ]),
});
const snapshots = [];
const steps = 160;
while (sim.tick < steps) {
  sim.dispatchTick(commandLog.find(row => row.tick === sim.tick)?.commands ?? []);
  const pipeline = sim.pipeline;
  pipeline.aura = stepBuildingAuras(sim, sim.state.maxPopCap);
  pipeline.bonuses = currentInfluenceBonuses(sim, pipeline.aura);
  pipeline.economy.tick = sim.tick;
  pipeline.economy.candidates = sim.entities.roster.liveBuildersAndGatherers;
  stepEconomySystem(pipeline.economy);
  stepTradeAndGatesSystem(sim, sim.state, pipeline.bonuses);
  stepProduction(sim, sim.state, pipeline.bonuses);
  // Movement is outside this fixture. Hold each newly assigned rally order at its spawn point.
  for (const entity of sim.entities.roster.liveEntities) {
    if (entity.action === 'moving') { entity.action = 'idle'; entity.waypoints = []; }
  }
  if (sim.tick < 5 || sim.tick % 5 === 0 || commandLog.some(row => row.tick === sim.tick)) {
    snapshots.push({ boundary: sim.tick + 1, expected: projection() });
  }
  sim.tick++;
}
writeFileSync(new URL('./settlement.json', import.meta.url), JSON.stringify({
  registry: rustRegistry, config, foundation, commandLog, snapshots, steps,
}) + '\n');
