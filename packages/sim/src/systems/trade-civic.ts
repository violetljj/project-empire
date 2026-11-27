import { GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain, type MarketPrices, type SimCommand, type Vec2i } from '@empire/contracts';
import { distMilli } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { BASE_MARKET_PRICES, type EngineState } from '../engine/engine-state.js';
import type { MatchAnalyticsTracker } from '../engine/match-analytics.js';
import { cancelMarch, marchingUnits, releaseGarrison } from '../engine/unit-orders.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { edictGoldIncome } from './abilities-edicts.js';
import { matchParam } from './civ-hooks.js';
import { isMutualAlly, marketFeePercent } from './diplomacy.js';
import { assignGatherTarget, isWithinInteractReach } from './economy.js';
import { tradeCargoValue, tradeYieldBonusPct } from './m10a-depth.js';
import { canInteract, interactionPath } from './relic-monk.js';

const MIN_TRADE_ROUTE_MILLI = 8 * MILLI_TILE;
const distanceSq = (a: Vec2i, b: Vec2i): number => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const complete = (e: SimEntity): boolean => e.isComplete && e.action !== 'dead';

function allied(engine: SimEngine, player: SimPlayerState, ownerId: number): boolean {
  const other = engine.players.get(ownerId);
  return ownerId === player.playerId || (!!other && isMutualAlly(player, other));
}

function isMarket(engine: SimEngine, entity: SimEntity): boolean {
  return complete(entity) && engine.getDefForEntity(entity).tags.includes('market');
}

function remoteMarket(engine: SimEngine, owner: SimPlayerState, entity: SimEntity): boolean {
  if (!complete(entity)) return false;
  if (entity.ownerId === owner.playerId) return engine.getDefForEntity(entity).buildingAura?.isDomesticTradeHub === true;
  if (entity.ownerId === GAIA_PLAYER_ID) {
    const def = engine.getDefForEntity(entity);
    return def.isTradeWaystation === true || def.tags.includes('neutral_market');
  }
  return isMarket(engine, entity) && allied(engine, owner, entity.ownerId);
}

export function effectiveMarketPrices(engine: SimEngine, state: EngineState, player?: SimPlayerState): Readonly<MarketPrices> {
  return player?.doctrineId && engine.registry.doctrines.get(player.doctrineId)?.marketNoPricePenalty
    ? BASE_MARKET_PRICES : state.marketPrices;
}

function exchange(engine: SimEngine, state: EngineState, player: SimPlayerState,
  cmd: Extract<SimCommand, { type: 'market_trade' }>): void {
  const { resource, action, amount } = cmd;
  if (resource === 'gold' || amount % 100 !== 0) return;
  const marketFee = marketFeePercent(engine, player);
  if (marketFee === undefined) return;
  const fee = Math.min(player.marketFeePercent ?? marketFee, marketFee);
  const discount = engine.registry.economicPolicies.get(player.economicPolicyId ?? 'agrarian')?.marketFeeDiscountPct ?? 0;
  const feeBasisPoints = fee * Math.max(0, 100 - discount);
  const prices = effectiveMarketPrices(engine, state, player);
  const stock = player.resources;
  for (let remaining = amount; remaining >= 100; remaining -= 100) {
    const price = prices[resource];
    if (action === 'buy') {
      if (stock.gold < price) break;
      stock.gold -= price;
      stock[resource] += 100;
      if (prices === state.marketPrices) state.marketPrices[resource] = Math.min(300, price + 3);
    } else {
      if (stock[resource] < 100) break;
      stock[resource] -= 100;
      stock.gold += Math.floor(price * (10_000 - feeBasisPoints) / 10_000);
      if (prices === state.marketPrices) state.marketPrices[resource] = Math.max(20, price - 3);
    }
  }
}

function clearOrder(state: EngineState, unit: SimEntity): void {
  cancelMarch(state, unit);
  unit.waypoints = [];
  unit.targetEntityId = undefined;
  unit.gatherTargetId = undefined;
  unit.dropOffTargetId = undefined;
}

function assignTrade(engine: SimEngine, state: EngineState, player: SimPlayerState,
  cmd: Extract<SimCommand, { type: 'trade' }>): void {
  const remote = engine.entities.get(cmd.targetMarketId);
  if (!remote || !remoteMarket(engine, player, remote)) return;
  const homes = [...engine.entities.values()].filter(e => e.ownerId === player.playerId &&
    isMarket(engine, e) && distanceSq(e, remote) >= MIN_TRADE_ROUTE_MILLI ** 2);
  for (const cart of marchingUnits(engine, cmd.entityIds, player.playerId)) {
    if (!engine.getDefForEntity(cart).tags.includes('trade')) continue;
    const home = homes.reduce<SimEntity | undefined>((best, e) => {
      const d = distanceSq(cart, e);
      return !best || d < distanceSq(cart, best) || (d === distanceSq(cart, best) && e.id < best.id) ? e : best;
    }, undefined);
    if (!home) continue;
    if (cart.action === 'trading' && cart.tradeHomeMarketId === home.id && cart.tradeRemoteMarketId === remote.id) continue;
    clearOrder(state, cart);
    cart.action = 'trading';
    cart.tradeHomeMarketId = home.id;
    cart.tradeRemoteMarketId = remote.id;
    cart.tradeLeg = 'to_remote';
    cart.tradeGoldCarried = 0;
  }
}

function stepCart(engine: SimEngine, cart: SimEntity, owner: SimPlayerState, bonuses: ReadonlyMap<number, number>,
  analytics?: MatchAnalyticsTracker): void {
  const home = engine.entities.get(cart.tradeHomeMarketId!);
  const remote = engine.entities.get(cart.tradeRemoteMarketId!);
  if (!home || home.ownerId !== cart.ownerId || !isMarket(engine, home) || !remote ||
      distanceSq(home, remote) < MIN_TRADE_ROUTE_MILLI ** 2 || !remoteMarket(engine, owner, remote)) {
    cart.waypoints = [];
    cart.action = 'idle';
    cart.tradeHomeMarketId = cart.tradeRemoteMarketId = cart.tradeLeg = undefined;
    cart.tradeGoldCarried = 0;
    return;
  }
  const outbound = cart.tradeLeg === 'to_remote';
  const target = outbound ? remote : home;
  if (!canInteract(engine, cart, target)) {
    if (!cart.waypoints.length) cart.waypoints = interactionPath(engine, cart, target);
    return;
  }
  if (outbound) {
    const distance = distMilli(home.x, home.y, remote.x, remote.y);
    const baseGold = Math.max(15, Math.min(180, Math.floor(distance * 24 / 10_000)));
    const bonusPct = (bonuses.get(home.id) ?? 0) + matchParam(engine, owner, 'tradeBonusGoldPct') + tradeYieldBonusPct(engine, owner);
    cart.tradeGoldCarried = Math.max(0, Math.floor(baseGold * (100 + bonusPct) / 100));
  } else {
    const cargo = cart.tradeCargoResource ?? 'gold';
    const value = tradeCargoValue(cart);
    if (cargo === 'gold') {
      const gold = edictGoldIncome(engine.registry, owner, value);
      owner.resources.gold += gold;
      analytics?.recordTradeGold(owner.playerId, gold);
    } else {
      owner.resources[cargo] += value;
    }
    owner.resources.food += matchParam(engine, owner, 'tradeBonusFood');
    cart.tradeGoldCarried = 0;
  }
  cart.tradeLeg = outbound ? 'to_home' : 'to_remote';
  cart.waypoints = interactionPath(engine, cart, outbound ? home : remote);
}

function assignRepair(engine: SimEngine, state: EngineState, player: SimPlayerState,
  cmd: Extract<SimCommand, { type: 'repair' }>): void {
  const target = engine.entities.get(cmd.targetEntityId);
  if (!target || !complete(target) || target.garrisonedInId !== undefined ||
      target.hp >= target.maxHp || !allied(engine, player, target.ownerId)) return;
  const def = engine.getDefForEntity(target);
  if (def.kind !== 'building' && !def.tags.includes('siege')) return;
  for (const worker of marchingUnits(engine, cmd.entityIds, player.playerId)) {
    if (!engine.getDefForEntity(worker).gatherer) continue;
    clearOrder(state, worker);
    worker.action = 'repairing';
    worker.targetEntityId = target.id;
    if (!isWithinInteractReach(worker, engine.getDefForEntity(worker), target, def)) {
      worker.waypoints = interactionPath(engine, worker, target);
    }
  }
}

function restoreJob(engine: SimEngine, worker: SimEntity): void {
  const saved = worker.savedJob;
  worker.savedJob = undefined;
  worker.action = 'idle';
  worker.waypoints = [];
  if (!saved) return;
  const target = engine.entities.get(saved.targetId);
  if (!target || target.action === 'dead') return;
  if (saved.action === 'building') {
    if (target.isComplete || target.ownerId !== worker.ownerId) return;
    worker.targetEntityId = target.id;
  } else {
    if ((target.resourceRemaining ?? 0) <= 0) return;
    assignGatherTarget(engine.entities, e => engine.getDefForEntity(e), worker, target);
    return;
  }
  worker.action = saved.action;
}

function townBell(engine: SimEngine, state: EngineState, player: SimPlayerState,
  cmd: Extract<SimCommand, { type: 'town_bell' }>): void {
  const tc = engine.entities.get(cmd.buildingId);
  if (!tc || tc.ownerId !== player.playerId || !complete(tc)) return;
  const def = engine.getDefForEntity(tc);
  if (!def.tags.includes('town_center') || !def.garrison) return;
  if (!cmd.ring) {
    if (!tc.townBellActive) return;
    tc.townBellActive = false;
    const residents = [...tc.garrisonedIds];
    releaseGarrison(engine, tc);
    for (const [id, order] of state.garrisonOrders) {
      if (order.buildingId !== tc.id) continue;
      state.garrisonOrders.delete(id);
      residents.push(id);
    }
    for (const id of residents) {
      const worker = engine.entities.get(id);
      if (worker && worker.action !== 'dead' && worker.garrisonedInId === undefined) restoreJob(engine, worker);
    }
    return;
  }

  tc.townBellActive = true;
  let available = def.garrison.capacity - tc.garrisonedIds.length;
  for (const order of state.garrisonOrders.values()) if (order.buildingId === tc.id) available--;
  if (available <= 0) return;
  const nearby = [...engine.entities.values()].filter(e => {
    if (e.ownerId !== tc.ownerId || e.garrisonedInId !== undefined || distanceSq(tc, e) > 14_000 ** 2) return false;
    if (e.action !== 'idle' && e.action !== 'gathering' && e.action !== 'returning' && e.action !== 'building') return false;
    const unitDef = engine.getDefForEntity(e);
    return unitDef.gatherer && unitDef.tags.some(t => def.garrison!.allowedTags.includes(t));
  }).sort((a, b) => distanceSq(tc, a) - distanceSq(tc, b) || a.id - b.id);
  for (const worker of nearby.slice(0, available)) {
    worker.savedJob = worker.action === 'building' && worker.targetEntityId !== undefined
      ? { action: 'building', targetId: worker.targetEntityId }
      : worker.gatherTargetId !== undefined ? { action: 'gathering', targetId: worker.gatherTargetId } : undefined;
    clearOrder(state, worker);
    worker.action = 'moving';
    state.garrisonOrders.set(worker.id, { buildingId: tc.id, revision: -1 });
  }
}

// NavGrid stamps accept a single team. For a diplomatic ally's path query, use the
// owner's existing stamp on this gate tile only. Terrain and overlapping walls still apply.
interface GateAccess { gate: SimEntity; ownerTeam: number; allies: Set<number> }
const gatesByMatch = new WeakMap<EngineState, Map<number, GateAccess>>();

function syncGateAccess(engine: SimEngine, state: EngineState, gate: SimEntity, owner: SimPlayerState): void {
  const nav = engine.nav;
  let tiles = gatesByMatch.get(state);
  if (!tiles) {
    const gates = new Map<number, GateAccess>();
    gatesByMatch.set(state, gates);
    const walkable = nav.isWalkable.bind(nav);
    nav.isWalkable = (x, y, mask, team) => {
      if (team === undefined || (mask & PassabilityDomain.AIR) !== 0) return walkable(x, y, mask, team);
      const entry = gates.get(nav.index(x, y));
      if (!entry || entry.gate.action === 'dead') return walkable(x, y, mask, team);
      return !entry.gate.gateLocked && entry.allies.has(team) && walkable(x, y, mask, entry.ownerTeam);
    };
    tiles = gates;
  }
  const tile = nav.index(gate.tileX!, gate.tileY!);
  const previous = tiles.get(tile);
  const allies = new Set([owner.team]);
  for (const player of engine.players.values()) {
    if (isMutualAlly(owner, player)) allies.add(player.team);
  }
  // A path carries a team, so a foreign team with mixed diplomatic stances cannot share a key.
  for (const player of engine.players.values()) {
    if (player.team !== owner.team && !isMutualAlly(owner, player)) allies.delete(player.team);
  }
  if (previous?.gate === gate && previous.allies.size === allies.size && [...allies].every(t => previous.allies.has(t))) return;
  const entry = { gate, ownerTeam: owner.team, allies };
  const fp = engine.getDefForEntity(gate).footprint;
  for (let y = 0; y < (fp.tilesY ?? 1); y++) for (let x = 0; x < (fp.tilesX ?? 1); x++) {
    tiles.set(nav.index(gate.tileX! + x, gate.tileY! + y), entry);
  }
  refreshGate(engine, gate, owner.team);
}

function refreshGate(engine: SimEngine, gate: SimEntity, team: number): void {
  // Touch the original stamp so cached pathfinding chunks see a lock or diplomacy change.
  const fp = engine.getDefForEntity(gate).footprint;
  const bounds = [gate.tileX!, gate.tileY!, fp.tilesX ?? 1, fp.tilesY ?? 1] as const;
  engine.nav.stampObstacle(...bounds, -1, team);
  engine.nav.stampObstacle(...bounds, 1, team);
}

export function executeTradeCivicCommand(engine: SimEngine, state: EngineState, player: SimPlayerState, cmd: SimCommand): boolean {
  switch (cmd.type) {
    case 'market_trade': exchange(engine, state, player, cmd); break;
    case 'trade': assignTrade(engine, state, player, cmd); break;
    case 'repair': assignRepair(engine, state, player, cmd); break;
    case 'town_bell': townBell(engine, state, player, cmd); break;
    case 'toggle_auto_reseed': player.autoReseedFarms = cmd.enabled; break;
    case 'toggle_gate_lock': {
      const gate = engine.entities.get(cmd.buildingId);
      if (gate && gate.ownerId === player.playerId && complete(gate) && engine.getDefForEntity(gate).footprint.isGate) {
        syncGateAccess(engine, state, gate, player);
        if (!!gate.gateLocked !== cmd.locked) refreshGate(engine, gate, player.team);
        gate.gateLocked = cmd.locked;
        if (cmd.locked) gate.gateOpen = false;
      }
      break;
    }
    default: return false;
  }
  return true;
}

export function stepTradeAndGatesSystem(engine: SimEngine, state: EngineState, bonuses: ReadonlyMap<number, number>): void {
  const { roster } = engine.entities;
  for (const entity of roster.tradeRepairGates) {
    if (entity.action === 'dead') continue;
    const gate = roster.isGate(entity);
    if (!gate && entity.action !== 'trading' && entity.action !== 'repairing') continue;
    const owner = engine.players.get(entity.ownerId);
    if (!owner || !entity.isComplete || entity.garrisonedInId !== undefined) continue;
    if (entity.action === 'trading') stepCart(engine, entity, owner, bonuses, state.analytics);
    if (entity.action === 'repairing' && !entity.waypoints.length && entity.targetEntityId !== undefined) {
      const target = engine.entities.get(entity.targetEntityId);
      if (target && !isWithinInteractReach(entity, engine.getDefForEntity(entity), target, engine.getDefForEntity(target))) {
        entity.waypoints = interactionPath(engine, entity, target);
      }
    }
    if (!gate) continue;
    syncGateAccess(engine, state, entity, owner);
    entity.gateOpen = false;
    if (entity.gateLocked) continue;
    for (const unit of engine.entities.roster.units) {
      if (unit.action !== 'dead' && unit.garrisonedInId === undefined && distanceSq(unit, entity) <= 1800 ** 2 &&
          allied(engine, owner, unit.ownerId)) {
        entity.gateOpen = true;
        break;
      }
    }
  }
}
