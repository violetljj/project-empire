// Run at the repository root after building @empire/sim and its references.
import { writeFileSync } from 'node:fs';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/dist/index.js';
import { StateHasher } from '../../../../../packages/math/dist/index.js';
import { SimEngine } from '../../../../../packages/sim/dist/index.js';
import { EntityAreaIndex } from '../../../../../packages/sim/dist/systems/area-index.js';
import { BuildingTiles } from '../../../../../packages/sim/dist/systems/building-tiles.js';
import { GatherAssignments } from '../../../../../packages/sim/dist/systems/gather-assignments.js';
import {
  canDeliverResource, canGatherResource, computeInteractReach, isWithinInteractReach, stepEconomySystem,
} from '../../../../../packages/sim/dist/systems/economy.js';
import {
  cancelProduction, enqueueProduction, hashProductionPayment, stepProductionSystem,
} from '../../../../../packages/sim/dist/systems/production.js';
import { SeasonSystem } from '../../../../../packages/sim/dist/systems/seasons.js';
import {
  effectiveMarketPrices, executeTradeCivicCommand,
} from '../../../../../packages/sim/dist/systems/trade-civic.js';
import { canReplaceExistingBuilding, syncWallAndGateOrientations, wallReplacementCost } from '../../../../../packages/sim/dist/systems/wall-topology.js';
import { assignBattlements } from '../../../../../packages/sim/dist/systems/wall-battlements.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const resources = (amount = 0) => ({ food: amount, wood: amount, gold: amount, stone: amount });
const yard = () => {
  const size = 32;
  return new SimEngine(registry, {
    seed: 196,
    players: [
      { playerId: 0, civId: 'aegis_kingdom', name: 'A', team: 0, colorIndex: 0, isAI: false },
      { playerId: 1, civId: 'aegis_kingdom', name: 'B', team: 1, colorIndex: 1, isAI: false },
    ],
    map: {
      formatVersion: 1, id: 'workyard', name: 'Workyard', templateId: 'open_plains', seed: 196,
      width: size, height: size, terrain: Array(size ** 2).fill('grass'), elevation: Array(size ** 2).fill(1),
      playerStarts: [], placements: [], triggers: [],
    },
  });
};

const worker = registry.getEntity('villager');
const tree = registry.getEntity('oak_tree');
const farm = registry.getEntity('farm');
const dock = registry.getEntity('dock');
const gate = registry.getEntity('stone_gate');
const mill = registry.getEntity('mill');
const archer = registry.getEntity('archer');
const circle = { ...tree, footprint: { ...tree.footprint, shape: 'circle', radiusMilli: 300 } };

const stock = resources(100);
const lot = { kind: 'unit', id: 'villager', progressTicks: 0, totalTicks: 2 };
const productionPlayer = { playerId: 1, resources: { ...stock }, resolvedDefs: new Map([[worker.id, worker]]), population: 15, populationCap: 15 };
const payee = { playerId: 2, resources: resources() };
const payers = new Map([[1, productionPlayer], [2, payee]]);
const producer = { id: 1, ownerId: 1, isComplete: true, action: 'idle', productionQueue: [] };
enqueueProduction(producer, productionPlayer, lot, worker.cost);
const afterPayment = { ...productionPlayer.resources };
const sameOwnerHash = new StateHasher();
hashProductionPayment({ players: payers }, producer, lot, sameOwnerHash);
producer.ownerId = 2;
const changedOwnerHash = new StateHasher();
hashProductionPayment({ players: payers }, producer, lot, changedOwnerHash);
cancelProduction({ players: payers }, producer, 0);
const afterRefund = { ...productionPlayer.resources };
producer.ownerId = 1;
enqueueProduction(producer, productionPlayer, lot, worker.cost);
const spawned = [];
const productionStep = () => stepProductionSystem({
  producing: [producer], players: payers, registry,
  spawnTrainedUnit: (_, id) => spawned.push(id), events: [],
});
productionStep();
productionStep();
const atCap = lot.progressTicks;
productionPlayer.populationCap++;
productionStep();

const area = new EntityAreaIndex();
area.sync([{ id: 9, x: -1, y: 10 }, { id: 4, x: 20, y: 20 }, { id: 2, x: 8100, y: 8000 }]);
const areaFirst = area.around({ x: 0, y: 20 }, 100).map(e => e.id);
area.sync([{ id: 4, x: 20, y: 20 }]);
area.append({ id: 7, x: -3, y: 3 });
const areaSecond = area.around({ x: 0, y: 20 }, 100).map(e => e.id);

const tiles = new BuildingTiles();
const house = { id: 9, tileX: -1, tileY: 2 };
const wall = { id: 2, tileX: 0, tileY: 2 };
tiles.track(house, 2, 1);
tiles.track(wall, 1, 2);
const tileOverlap = tiles.at(0, 2).map(e => e.id);
const tileWithin = tiles.within(-1, 1, 3, 3).map(e => e.id);
house.tileY = 3;
const tileRelocated = tiles.at(0, 3).map(e => e.id);
tiles.untrack(wall);
const tileRemoved = tiles.at(0, 3).map(e => e.id);

const assignments = new GatherAssignments();
const returner = { id: 12, action: 'returning', gatherTargetId: 9 };
const full = { id: 3, action: 'gathering', gatherTargetId: 9, garrisonedInId: 5 };
const gatherer = { id: 5, action: 'gathering', gatherTargetId: 9 };
assignments.track(returner);
assignments.track(full);
assignments.track(gatherer);
const ordered = assignments.workersAt(9).map(worker => worker.id);
const selected = assignments.countAt(9, 12);
full.gatherTargetId = 8;
assignments.untrack(returner);
const released = assignments.workersAt(9).map(worker => worker.id);

const market = yard();
const merchant = market.players.get(0);
market.spawnEntityAtTile('market', 0, 4, 4, true);
merchant.resources = resources(450);
market.players.get(1).doctrineId = 'fixture_trade_doctrine';
registry.doctrines.set('fixture_trade_doctrine', { marketNoPricePenalty: true });
market.state.marketPrices.food = 60;
market.state.marketPrices.wood = 148;
const marketSteps = [
  { resource: 'food', action: 'buy', amount: 900, guild: false },
  { resource: 'wood', action: 'sell', amount: 200, guild: false },
  { resource: 'gold', action: 'buy', amount: 200, guild: false },
  { resource: 'food', action: 'sell', amount: 300, guild: true },
  { resource: 'wood', action: 'buy', amount: 200, guild: true },
  { resource: 'stone', action: 'buy', amount: 75, guild: true },
].map(({ guild, ...command }) => {
  merchant.doctrineId = guild ? 'fixture_trade_doctrine' : undefined;
  executeTradeCivicCommand(market, market.state, merchant, { ...command, type: 'market_trade', playerId: 0 });
  return { ...command, guild, stock: { ...merchant.resources }, prices: { ...market.state.marketPrices },
    quote: { ...effectiveMarketPrices(market, market.state, merchant) } };
});

const weather = new SeasonSystem();
const seasonYard = yard();
const seasonSteps = [0, 199, 200, 4799, 4800, 9600, 14399, 14400, 15119, 15120, 18720, 18721, 19200, 19400].map(tick => {
  seasonYard.tick = tick;
  weather.step(seasonYard, seasonYard.state);
  const event = seasonYard.state.pendingEvents.splice(0).find(e => e.type === 'season_changed');
  const hash = new StateHasher();
  weather.hash(hash);
  const snapshot = weather.snapshot();
  return { tick, season: snapshot.season, frozen: snapshot.waterFrozen, hash: hash.digest(),
    changed: !!event, bonus: weather.farmBonusPct };
});

function gatherWork(defId, base, tick, weary, modifier = 0) {
  const sim = yard();
  const owner = sim.players.get(0);
  owner.warWeariness = weary ? 61 : 60;
  const node = sim.spawnEntityAtTile(defId, 0, 10, 10, true);
  const villager = sim.spawnEntityAtTile('villager', 0, 10, 10, true);
  villager.x = node.x;
  villager.y = node.y;
  const def = sim.getDefForEntity(node);
  const resource = def.resourceNode.resourceType;
  const custom = { ...worker, gatherer: { ...worker.gatherer, gatherPerTickMilli: { [resource]: base } } };
  villager.action = 'gathering';
  villager.gatherTargetId = node.id;
  stepEconomySystem({
    candidates: [villager], tick, entities: sim.entities, players: sim.players, registry, nav: sim.nav,
    events: [], getDef: e => e === villager ? custom : sim.getDefForEntity(e), carriedFarmIds: new Map(),
    influenceBonusPct: () => modifier, auraBonus: (_, effect) => effect === 'miningGatherPct' ? modifier : 0,
    onBuildingCompleted: () => {}, onResourceDepleted: () => {},
  });
  return { defId, resource, base, tick, weary, modifier, work: villager.carryAmount * 1000 + villager.gatherAccumMilli };
}
const gatherRates = [
  ['oak_tree', 37, 12, false], ['oak_tree', 37, 92, true],
  ['farm', 137, 12345, false, 23], ['farm', 19, 638574, true, 37],
  ['berry_bush', 646, 523294, true], ['gold_mine', 629, 2147420450, true, 16],
  ['sheep', 625, 100, false], ['deer', 13, 340241, true],
  ['stone_mine', 57, 603, true, 41], ['stone_mine', 57, 604, true, 41],
].map(input => gatherWork(...input));

function repairWork(damage, powerMilli, woodLimit, stoneLimit) {
  const sim = yard();
  const owner = sim.players.get(0);
  const mason = sim.spawnEntityAtTile('villager', 0, 10, 10, true);
  const site = sim.spawnEntityAtTile('market', 0, 10, 10, true);
  const def = sim.getDefForEntity(site);
  const custom = { ...worker, gatherer: { ...worker.gatherer, buildPowerPerTick: powerMilli / 1000 } };
  const priced = { ...def, cost: { food: 0, gold: 0, wood: woodLimit === null ? 0 : 100, stone: stoneLimit === null ? 0 : 100 } };
  mason.x = site.x;
  mason.y = site.y;
  mason.action = 'repairing';
  mason.targetEntityId = site.id;
  site.hp = site.maxHp - damage;
  owner.resources.wood = woodLimit ?? 0;
  owner.resources.stone = stoneLimit ?? 0;
  stepEconomySystem({
    candidates: [mason], tick: 0, entities: sim.entities, players: sim.players, registry, nav: sim.nav,
    events: [], getDef: e => e === mason ? custom : e === site ? priced : sim.getDefForEntity(e),
    carriedFarmIds: new Map(), influenceBonusPct: () => 0, auraBonus: () => 0,
    onBuildingCompleted: () => {}, onResourceDepleted: () => {},
  });
  return { damage, powerMilli, woodLimit, stoneLimit, result: [
    site.maxHp - site.hp, (woodLimit ?? 0) - owner.resources.wood, (stoneLimit ?? 0) - owner.resources.stone,
  ] };
}
const repairs = [
  [38, 10_700, 3, 1], [111, 30_600, 1, 1], [7, 9_900, 4, 1], [281, 34_000, 10, null], [23, 980, null, null],
].map(input => repairWork(...input));

const defMap = { worker, tree, farm, dock, gate, mill, archer, circle };
const reachCases = [
  ['tree', 'gathering', 660, 490], ['tree', 'gathering', 500, 500],
  ['circle', 'gathering', 800, 0], ['circle', 'gathering', 850, 0],
  ['farm', 'gathering', 1100, 0], ['farm', 'gathering', 1101, 0],
  ['farm', 'repairing', 1500, 1500], ['farm', 'repairing', 1700, 1700],
  ['gate', 'repairing', 2067, 1030, 3, 1],
].map(([def, action, x, y, width, height]) => ({
  def, action, x, y, width, height,
  inReach: isWithinInteractReach({ action, x, y }, worker,
    { x: 0, y: 0, footprintTilesX: width, footprintTilesY: height }, defMap[def]),
}));
const validJobs = [
  ['worker', 'farm', 'food'], ['worker', 'tree', 'wood'], ['worker', 'dock', 'food'],
  ['archer', 'tree', 'wood'], ['archer', 'mill', 'wood'], ['worker', 'mill', 'food'],
].map(([actor, target, resource]) => ({
  actor, target, resource, gather: canGatherResource(defMap[actor], defMap[target]),
  deliver: canDeliverResource(defMap[actor], defMap[target], resource),
}));

const wallDef = registry.getEntity('palisade_wall');
const stoneWallDef = registry.getEntity('stone_wall');
const replacement = [[gate, wallDef], [wallDef, gate], [stoneWallDef, wallDef], [wallDef, stoneWallDef], [gate, mill]]
  .map(([incoming, existing]) => ({ incoming: incoming.id, existing: existing.id, allowed: canReplaceExistingBuilding(incoming, existing) }));
const wallPayment = wallReplacementCost({ getDefForEntity: () => stoneWallDef }, resources(50),
  [{ maxHp: 100, hp: 75, isComplete: true }, { maxHp: 100, constructionWorkTotal: 40, constructionWorkDone: 10, isComplete: false }]);

const fortress = yard();
const origin = fortress.spawnEntityAtTile('stone_wall', 0, 12, 12, true);
const north = fortress.spawnEntityAtTile('stone_wall', 0, 12, 11, true);
const south = fortress.spawnEntityAtTile('stone_wall', 0, 12, 13, true);
const east = fortress.spawnEntityAtTile('stone_wall', 0, 13, 12, true);
const diagonal = fortress.spawnEntityAtTile('stone_wall', 0, 11, 11, true);
const enemies = fortress.spawnEntityAtTile('stone_wall', 1, 11, 12, true);
syncWallAndGateOrientations(fortress, 12, 12, 1, 1, 0);
const archers = Array.from({ length: 12 }, (_, i) => fortress.spawnEntityAtTile('archer', 0, i, 8, true));
const approaching = new Map([[archers[1].id, { buildingId: origin.id }]]);
const wallAssignments = [...assignBattlements(fortress, { garrisonOrders: approaching }, origin, archers)]
  .map(([id, site]) => [id, site.id]);
const wallNetwork = {
  originId: origin.id, facing: origin.facingMilliDeg, approaching: [...approaching].map(([id, order]) => [id, order.buildingId]),
  walls: [origin, north, south, east, diagonal, enemies].map(({ id, tileX, tileY, ownerId }) => ({ id, x: tileX, y: tileY, ownerId })),
  unitIds: archers.map(unit => unit.id),
  expected: wallAssignments,
};

const fixture = {
  defs: Object.fromEntries([...Object.entries(defMap).filter(([key]) => key !== 'circle').map(([, def]) => def),
    wallDef, stoneWallDef, ...gatherRates.map(row => registry.getEntity(row.defId))].map(def => [def.id, def])),
  defAliases: Object.fromEntries(Object.entries(defMap).map(([alias, def]) => [alias, def.id])),
  circle, reachCases, validJobs, gatherRates, repairs,
  centerReach: computeInteractReach(tree, 320),
  production: { afterPayment, afterRefund, sameOwnerHash: sameOwnerHash.digest(),
    changedOwnerHash: changedOwnerHash.digest(), atCap, spawned },
  area: { areaFirst, areaSecond },
  tiles: { tileOverlap, tileWithin, tileRelocated, tileRemoved },
  assignments: { ordered, selected, released },
  marketSteps, seasonSteps, replacement, wallPayment, wallNetwork,
};
writeFileSync(new URL('./functions.json', import.meta.url), JSON.stringify(fixture) + '\n');
