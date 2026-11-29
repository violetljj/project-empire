import { GAIA_PLAYER_ID, MILLI_TILE, PassabilityDomain, type MarketPrices, type SimCommand, type Vec2i } from '@empire/contracts';
import { distMilli, milliToTile, type StateHasher } from '@empire/math';
import type { SimEngine } from '../engine.js';
import { BASE_MARKET_PRICES, type EngineState } from '../engine/engine-state.js';
import type { MatchAnalyticsTracker } from '../engine/match-analytics.js';
import { cancelMarch, marchingUnits, releaseGarrison } from '../engine/unit-orders.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { edictGoldIncome } from './abilities-edicts.js';
import { matchParam } from './civ-hooks.js';
import { allowedGateTeams, discountedFeeBasisPoints, isHostile, isMutualAlly, marketFeePercent, syncGateAccess } from './diplomacy.js';
import { assignGatherTarget, isWithinInteractReach } from './economy.js';
import { tradeCargoValue, tradeYieldBonusPct } from './m10a-depth.js';
import { unitArea, type EntityAreaIndex } from './area-index.js';
import { canInteract, interactionPath } from './relic-monk.js';
import { createStealthQuery } from './tactics-m10b.js';
import { isInsideGarrison } from './wall-battlements.js';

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

const MARKET_STEP = 3;
function protectedMarket(engine: SimEngine, player?: SimPlayerState): boolean {
  return !!player?.doctrineId && !!engine.registry.doctrines.get(player.doctrineId)?.marketNoPricePenalty;
}

// The guild absorbs up to 15 gold of drift on each lot; sustained demand still raises the next quote.
function guildQuote(resource: keyof MarketPrices, price: number): number {
  return price + Math.max(-15, Math.min(15, BASE_MARKET_PRICES[resource] - price));
}

export function effectiveMarketPrices(engine: SimEngine, state: EngineState, player?: SimPlayerState): Readonly<MarketPrices> {
  const prices = state.marketPrices;
  if (!protectedMarket(engine, player)) return prices;
  return { food: guildQuote('food', prices.food), wood: guildQuote('wood', prices.wood), stone: guildQuote('stone', prices.stone) };
}

function exchange(engine: SimEngine, state: EngineState, player: SimPlayerState,
  cmd: Extract<SimCommand, { type: 'market_trade' }>): void {
  const { resource, action, amount } = cmd;
  if (resource === 'gold' || amount % 100 !== 0) return;
  const marketFee = marketFeePercent(engine, player);
  if (marketFee === undefined) return;
  const fee = Math.min(player.marketFeePercent ?? marketFee, marketFee);
  const feeBasisPoints = discountedFeeBasisPoints(engine, player, fee);
  const guild = protectedMarket(engine, player);
  const guildInMarket = action === 'sell' && (guild || [...engine.players.values()].some(p => !p.defeated && protectedMarket(engine, p)));
  const stock = player.resources;
  for (let remaining = amount; remaining >= 100; remaining -= 100) {
    const market = state.marketPrices[resource];
    const price = guild ? guildQuote(resource, market) : market;
    if (action === 'buy') {
      if (stock.gold < price) break;
      stock.gold -= price;
      stock[resource] += 100;
      state.marketPrices[resource] = Math.min(300, market + MARKET_STEP);
    } else {
      if (stock[resource] < 100) break;
      stock[resource] -= 100;
      const next = Math.max(20, market - MARKET_STEP);
      // Any buyer (including an ally) could reverse this sale at the next quote. Keep
      // the bid below that cheapest ask, including when policy discounts erase most of the fee.
      const buyback = guildInMarket ? Math.min(next, guildQuote(resource, next)) : next;
      stock.gold += Math.min(buyback, Math.floor(price * (10_000 - feeBasisPoints) / 10_000));
      state.marketPrices[resource] = next;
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
  const homes = engine.entities.roster.buildings.filter(e => e.ownerId === player.playerId &&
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

function shelterWorker(state: EngineState, worker: SimEntity, host: SimEntity): void {
  worker.savedJob = worker.action === 'building' && worker.targetEntityId !== undefined
    ? { action: 'building', targetId: worker.targetEntityId }
    : worker.gatherTargetId !== undefined ? { action: 'gathering', targetId: worker.gatherTargetId } : undefined;
  clearOrder(state, worker);
  worker.action = 'moving';
  state.garrisonOrders.set(worker.id, { buildingId: host.id, revision: -1 });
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
  const nearby = engine.entities.roster.liveGatherers.filter(e => {
    if (e.ownerId !== tc.ownerId || e.garrisonedInId !== undefined || distanceSq(tc, e) > 14_000 ** 2) return false;
    if (e.action !== 'idle' && e.action !== 'gathering' && e.action !== 'returning' && e.action !== 'building') return false;
    const unitDef = engine.getDefForEntity(e);
    return unitDef.gatherer && unitDef.tags.some(t => def.garrison!.allowedTags.includes(t));
  }).sort((a, b) => distanceSq(tc, a) - distanceSq(tc, b) || a.id - b.id);
  for (let i = 0; i < Math.min(available, nearby.length); i++) {
    shelterWorker(state, nearby[i]!, tc);
  }
}

interface Refuge { members: Set<number>; safeSince?: number }
interface ShelterWatch { hits: Map<number, number>; refuges: Map<number, Refuge> }
const shelterWatches = new WeakMap<SimPlayerState, ShelterWatch>();
const shelterScan = 10, shelterCalm = 120;

function watchFor(player: SimPlayerState): ShelterWatch {
  let watch = shelterWatches.get(player);
  if (!watch) shelterWatches.set(player, watch = { hits: new Map(), refuges: new Map() });
  return watch;
}

export function noteShelterHit(player: SimPlayerState, target: SimEntity, tick: number): void {
  watchFor(player).hits.set(target.id, tick);
}

export function hashAutoShelter(h: StateHasher, player: SimPlayerState): void {
  const watch = shelterWatches.get(player);
  h.writeInt(watch?.hits.size ?? 0);
  if (watch) for (const [id, tick] of [...watch.hits].sort(([a], [b]) => a - b)) {
    h.writeInt(id); h.writeInt(tick);
  }
  h.writeInt(watch?.refuges.size ?? 0);
  if (watch) for (const [id, refuge] of [...watch.refuges].sort(([a], [b]) => a - b)) {
    h.writeInt(id); h.writeInt(refuge.safeSince ?? -1); h.writeInt(refuge.members.size);
    for (const worker of [...refuge.members].sort((a, b) => a - b)) h.writeInt(worker);
  }
}

function dismissRefuge(engine: SimEngine, state: EngineState, player: SimPlayerState, hostId: number, refuge: Refuge): void {
  const host = engine.entities.get(hostId);
  if (host && host.ownerId === player.playerId && host.garrisonedIds.some(id => refuge.members.has(id))) {
    // Use the normal collision-checked exits with just this shelter's passengers.
    const passengers = { ...host, garrisonedIds: host.garrisonedIds.filter(id => refuge.members.has(id)) };
    releaseGarrison(engine, passengers);
    host.garrisonedIds = host.garrisonedIds.filter(id => !refuge.members.has(id) || passengers.garrisonedIds.includes(id));
  }
  for (const id of refuge.members) {
    const worker = engine.entities.get(id);
    if (worker?.garrisonedInId === hostId) continue; // No free exit yet.
    refuge.members.delete(id);
    if (!worker || worker.ownerId !== player.playerId || worker.action === 'dead') continue;
    const enRoute = state.garrisonOrders.get(id)?.buildingId === hostId;
    if (enRoute) state.garrisonOrders.delete(id);
    if (enRoute || worker.garrisonedInId === undefined && worker.action === 'idle') restoreJob(engine, worker);
    else worker.savedJob = undefined;
  }
}

export function endAutoShelter(engine: SimEngine, state: EngineState, player: SimPlayerState): void {
  const watch = shelterWatches.get(player);
  if (!watch) return;
  for (const [id, refuge] of watch.refuges) {
    if (!engine.entities.get(id)?.townBellActive) dismissRefuge(engine, state, player, id, refuge);
  }
  shelterWatches.delete(player);
}

export function stepAutoShelter(engine: SimEngine, state: EngineState): void {
  let units: EntityAreaIndex | undefined;
  let visible: ReturnType<typeof createStealthQuery> | undefined;
  const scan = engine.tick % shelterScan === 0;
  for (const player of engine.players.values()) {
    if (!player.autoShelterVillagers || player.defeated) continue;
    const watch = watchFor(player);
    if (!scan && !watch.refuges.size) continue;
    const danger = (at: Vec2i, radius: number): boolean => !state.treatyRemainingTicks &&
      (units ??= unitArea(engine)).around(at, radius).some(e => {
        const enemy = engine.players.get(e.ownerId);
        if (!enemy || !isHostile(player, enemy) || !complete(e) || isInsideGarrison(e)) return false;
        const def = engine.getDefForEntity(e);
        return !def.gatherer && !!def.combat?.weapons.length && distanceSq(at, e) <= radius ** 2 &&
          engine.fog.isTileVisibleForPlayer(player.playerId, milliToTile(e.x), milliToTile(e.y)) &&
          (visible ??= createStealthQuery(engine))(player, e);
      });
    for (const [id, refuge] of watch.refuges) {
      const host = engine.entities.get(id);
      if (!host || !complete(host) || host.ownerId !== player.playerId) dismissRefuge(engine, state, player, id, refuge);
      else {
        for (const member of refuge.members) {
          const worker = engine.entities.get(member);
          if (worker?.garrisonedInId === id || state.garrisonOrders.get(member)?.buildingId === id) continue;
          refuge.members.delete(member);
          if (worker?.ownerId === player.playerId && worker.savedJob) {
            if (worker.action === 'idle' && worker.garrisonedInId === undefined) restoreJob(engine, worker);
            else worker.savedJob = undefined;
          }
        }
        if (host.townBellActive || danger(host, 12 * MILLI_TILE)) refuge.safeSince = undefined;
        else refuge.safeSince ??= engine.tick;
        if (refuge.safeSince !== undefined && engine.tick - refuge.safeSince >= shelterCalm)
          dismissRefuge(engine, state, player, id, refuge);
      }
      if (!refuge.members.size) watch.refuges.delete(id);
    }
    if (!scan) continue;
    for (const [id, tick] of watch.hits) if (engine.tick - tick > shelterScan) watch.hits.delete(id);
    const spaces = new Map<SimEntity, number>();
    for (const host of engine.entities.roster.buildings) {
      if (!complete(host) || host.ownerId !== player.playerId || host.townBellActive) continue;
      const def = engine.getDefForEntity(host);
      if (!def.garrison || !(def.tags.includes('town_center') || def.tags.includes('tower') || def.tags.includes('outpost'))) continue;
      spaces.set(host, def.garrison.capacity - host.garrisonedIds.length);
    }
    for (const order of state.garrisonOrders.values()) {
      const host = engine.entities.get(order.buildingId);
      if (host && spaces.has(host)) spaces.set(host, spaces.get(host)! - 1);
    }
    if (!spaces.size) continue;
    for (const worker of engine.entities.roster.liveGatherers) {
      if (worker.ownerId !== player.playerId || worker.garrisonedInId !== undefined || state.garrisonOrders.has(worker.id)) continue;
      const workerTags = engine.getDefForEntity(worker).tags;
      if (!workerTags.includes('villager') || !watch.hits.has(worker.id) && !danger(worker, 5 * MILLI_TILE)) continue;
      const hosts = [...spaces].filter(([host, n]) => n > 0 && distanceSq(worker, host) <= 14_000 ** 2 &&
        engine.getDefForEntity(host).garrison!.allowedTags.some(t => workerTags.includes(t)))
        .sort(([a], [b]) => distanceSq(worker, a) - distanceSq(worker, b) || a.id - b.id);
      for (const [host, n] of hosts) {
        const adjacent = canInteract(engine, worker, host);
        const route = adjacent ? [] : interactionPath(engine, worker, host);
        if (!adjacent && !route.length) continue;
        shelterWorker(state, worker, host);
        worker.waypoints = route;
        state.garrisonOrders.get(worker.id)!.revision = engine.nav.revision;
        let refuge = watch.refuges.get(host.id);
        if (!refuge) watch.refuges.set(host.id, refuge = { members: new Set() });
        refuge.members.add(worker.id);
        spaces.set(host, n - 1);
        break;
      }
    }
  }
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
        const lockChanged = !!gate.gateLocked !== cmd.locked;
        gate.gateLocked = cmd.locked;
        if (cmd.locked) gate.gateOpen = false;
        syncGateAccess(engine, gate, player, undefined, lockChanged);
      }
      break;
    }
    default: return false;
  }
  return true;
}

export function stepTradeAndGatesSystem(engine: SimEngine, state: EngineState, bonuses: ReadonlyMap<number, number>): void {
  const { roster } = engine.entities;
  let units: EntityAreaIndex | undefined;
  let rights: Map<number, Set<number>> | undefined;
  for (const entity of roster.tradeRepairGates) {
    if (entity.action === 'dead') continue;
    const gate = roster.isGate(entity);
    if (!gate && entity.action !== 'trading' && entity.action !== 'repairing') continue;
    const owner = engine.players.get(entity.ownerId);
    if (!owner || (!entity.isComplete && !gate) || entity.garrisonedInId !== undefined) continue;
    if (entity.action === 'trading') stepCart(engine, entity, owner, bonuses, state.analytics);
    if (entity.action === 'repairing' && !entity.waypoints.length && entity.targetEntityId !== undefined) {
      const target = engine.entities.get(entity.targetEntityId);
      if (target && !isWithinInteractReach(entity, engine.getDefForEntity(entity), target, engine.getDefForEntity(target))) {
        entity.waypoints = interactionPath(engine, entity, target);
      }
    }
    if (!gate) continue;
    rights ??= new Map();
    let allies = rights.get(owner.playerId);
    if (!allies) rights.set(owner.playerId, allies = allowedGateTeams(engine, owner));
    syncGateAccess(engine, entity, owner, allies);
    entity.gateOpen = false;
    if (!entity.isComplete || entity.gateLocked) continue;
    units ??= unitArea(engine);
    // Measure from the line joining the first and last aperture tile centres.
    const halfX = ((entity.footprintTilesX ?? 1) - 1) * (MILLI_TILE / 2);
    const halfY = ((entity.footprintTilesY ?? 1) - 1) * (MILLI_TILE / 2);
    for (const unit of units.around(entity, 1800 + Math.max(halfX, halfY))) {
      const dx = Math.max(0, Math.abs(unit.x - entity.x) - halfX);
      const dy = Math.max(0, Math.abs(unit.y - entity.y) - halfY);
      if (unit.action !== 'dead' && unit.garrisonedInId === undefined && dx * dx + dy * dy <= 1800 ** 2 &&
          allied(engine, owner, unit.ownerId)) {
        entity.gateOpen = true;
        break;
      }
    }
  }
}
