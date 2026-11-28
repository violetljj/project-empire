import { AGE_ORDER, GAIA_PLAYER_ID, MILLI_TILE, type AgeDef, type EntityDef, type SimCommand, type TechDef, type Vec2i } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { isMutualAlly } from './diplomacy.js';
import { buildingArea, unitArea, type EntityAreaIndex } from './area-index.js';

const isComplete = (entity: SimEntity): boolean => entity.isComplete && entity.hp > 0 && entity.action !== 'dead';
const within = (a: Vec2i, b: Vec2i, radius: number): boolean => (a.x - b.x) ** 2 + (a.y - b.y) ** 2 <= radius ** 2;

export function prosperityTierDef(engine: Pick<SimEngine, 'registry'>, player?: SimPlayerState) {
  return engine.registry.prosperityTiers.find(def => def.tier === player?.prosperityTier);
}

export function recomputeProsperity(engine: SimEngine, player: SimPlayerState): void {
  updateProsperity(engine, player);
}

function updateProsperity(engine: SimEngine, only?: SimPlayerState): void {
  const counted = new Set<number>();
  const scores = new Map<number, Map<string, number>>();
  let local: EntityAreaIndex | undefined;
  for (const center of engine.entities.roster.buildings) {
    if ((only && center.ownerId !== only.playerId) || !isComplete(center) ||
        !engine.getDefForEntity(center).tags.includes('town_center')) continue;
    local ??= buildingArea(engine);
    let types = scores.get(center.ownerId);
    if (!types) scores.set(center.ownerId, types = new Map());
    for (const site of local.around(center, 9 * MILLI_TILE)) {
      if (site.ownerId !== center.ownerId || !isComplete(site) || counted.has(site.id) ||
          !within(site, center, 9 * MILLI_TILE) || !engine.getDefForEntity(site).prosperityPoints) continue;
      counted.add(site.id);
      types.set(site.defId, (types.get(site.defId) ?? 0) + 1);
    }
  }
  if (only) applyProsperity(engine, only, scores.get(only.playerId));
  else for (const p of engine.players.values()) if (!p.defeated) applyProsperity(engine, p, scores.get(p.playerId));
}

function applyProsperity(engine: SimEngine, player: SimPlayerState, countByType?: ReadonlyMap<string, number>): void {
  let score = 0;
  if (countByType) for (const [id, count] of countByType) {
    const def = player.resolvedDefs.get(id)!;
    const points = def.prosperityPoints!;
    score += def.tags.includes('house') ? Math.min(8, Math.min(count, 4) * points) : Math.min(count, 2) * points;
  }
  let tier = 0;
  // Tiers 1, 2 and 3 require 1, 3 and 5 distinct local building types.
  for (const def of engine.registry.prosperityTiers) {
    if (score >= def.minScore && (countByType?.size ?? 0) >= 2 * def.tier - 1) tier = def.tier;
  }
  player.prosperityScore = score;
  player.prosperityTier = tier;
}

type DepthCommand = Extract<SimCommand, { type: 'set_economic_policy' | 'adopt_doctrine' | 'set_trade_cargo' }>;

/** True when the dispatcher must rebuild this player's resolved definitions. */
export function executeDepthCommand(engine: SimEngine, player: SimPlayerState, cmd: DepthCommand): boolean {
  switch (cmd.type) {
    case 'set_economic_policy': {
      const policy = engine.registry.economicPolicies.get(cmd.policyId);
      if (!policy || player.economicPolicyId === policy.id || player.policyCooldownTicks) return false;
      player.economicPolicyId = policy.id;
      player.policyCooldownTicks = policy.cooldownTicks;
      return true;
    }
    case 'adopt_doctrine': {
      const doc = engine.registry.doctrines.get(cmd.doctrineId);
      if (!doc || player.doctrineId || AGE_ORDER.indexOf(player.age) < AGE_ORDER.indexOf(doc.minAge) ||
          (player.prestige ?? 0) < doc.prestigeCost) return false;
      player.prestige = (player.prestige ?? 0) - doc.prestigeCost;
      player.doctrineId = doc.id;
      return true;
    }
    case 'set_trade_cargo':
      for (const id of cmd.entityIds) {
        const cart = engine.entities.get(id);
        if (cart?.ownerId === player.playerId && isComplete(cart) && engine.getDefForEntity(cart).tags.includes('trade')) {
          cart.tradeCargoResource = cmd.resource;
        }
      }
      return false;
  }
}

export function hasPendingAge(engine: SimEngine, player: SimPlayerState): boolean {
  for (const entity of engine.entities.values()) {
    if (entity.ownerId !== player.playerId || entity.action === 'dead' || entity.hp <= 0) continue;
    if ((!entity.isComplete && entity.landmarkAgeTarget) || entity.productionQueue.some(order => order.kind === 'age')) return true;
  }
  return false;
}

export function landmarkForSite(engine: SimEngine, player: SimPlayerState, age: AgeDef, tile: Vec2i,
                               branchId?: string): EntityDef | undefined {
  const id = age.branches.find(branch => branch.id === branchId)?.landmarkBuildingId;
  const def = id ? player.resolvedDefs.get(id) : undefined;
  if (!def || def.kind !== 'building' || engine.registry.getCivilization(player.civId).disabledEntityIds.includes(def.id)) return;
  const { tilesX = 1, tilesY = 1 } = def.footprint;
  if (!engine.nav.canPlaceBuilding(tile.x, tile.y, tilesX, tilesY)) return;
  let prerequisites = 0;
  for (const site of engine.entities.values()) {
    if (site.ownerId !== player.playerId || !isComplete(site)) continue;
    const building = engine.getDefForEntity(site);
    if (building.kind === 'building' && building.age === player.age) prerequisites++;
  }
  if (prerequisites >= age.requiredPreviousAgeBuildings) return def;
}

export function hasExclusiveResearchConflict(engine: SimEngine, player: SimPlayerState, tech: TechDef): boolean {
  if (!tech.exclusiveGroup) return false;
  const conflicts = (id: string): boolean =>
    id !== tech.id && engine.registry.techs.get(id)?.exclusiveGroup === tech.exclusiveGroup;
  for (const id of player.researchedTechIds) if (conflicts(id)) return true;
  for (const entity of engine.entities.values()) {
    if (entity.ownerId === player.playerId && entity.action !== 'dead' &&
        entity.productionQueue.some(order => order.kind === 'tech' && conflicts(order.id))) return true;
  }
  return false;
}

export function tradeCargoValue(cart: SimEntity): number {
  const value = cart.tradeGoldCarried ?? 0;
  return cart.tradeCargoResource === 'stone' ? Math.floor(value * 75 / 100) : value;
}

export function commanderBonus(ctx: Pick<SimEngine, 'players'>, unit: SimEntity, owner: SimPlayerState,
                               commanders: readonly SimEntity[]): number {
  for (const commander of commanders) {
    if (commander.veteranRank !== 3 || !isComplete(commander) || commander.garrisonedInId !== undefined ||
        !within(unit, commander, 4 * MILLI_TILE)) continue;
    const ally = ctx.players.get(commander.ownerId);
    if (ally && !ally.defeated && isMutualAlly(owner, ally)) return 8;
  }
  return 0;
}

export function tradeYieldBonusPct(engine: SimEngine, player: SimPlayerState): number {
  let stations = 0;
  for (const site of engine.entities.roster.waystations) {
    if (site.waystationOwnerId === player.playerId && isComplete(site) && ++stations === 2) break;
  }
  const policy = engine.registry.economicPolicies.get(player.economicPolicyId ?? '');
  const doctrine = engine.registry.doctrines.get(player.doctrineId ?? '');
  return stations * 25 + (policy?.tradeYieldPct ?? 0) + (doctrine?.tradeYieldPct ?? 0);
}

function captureWaystation(engine: SimEngine, site: SimEntity, local: readonly SimEntity[]): void {
  let owner = engine.players.get(site.waystationOwnerId ?? GAIA_PLAYER_ID);
  if (owner?.defeated) {
    site.waystationOwnerId = undefined;
    owner = undefined;
  }
  const present = new Set<number>();
  for (const unit of local) {
    if (unit.ownerId === GAIA_PLAYER_ID || unit.garrisonedInId !== undefined || !isComplete(unit) ||
        !within(site, unit, 4500) || engine.players.get(unit.ownerId)?.defeated !== false) continue;
    const tags = engine.getDefForEntity(unit).tags;
    if (tags.includes('military') || tags.includes('monk')) present.add(unit.ownerId);
  }
  if (present.size === 0) {
    const remaining = owner ? 100 : Math.max(0, (site.waystationCaptureProgress ?? 0) - 2);
    site.waystationCaptureProgress = remaining;
    if (owner || remaining === 0) site.waystationCapturingPlayerId = undefined;
    return;
  }
  const claimants = [...present].sort((a, b) => a - b).map(id => engine.players.get(id)!);
  const contested = claimants.some((p, i) => claimants.some((other, j) => j > i && !isMutualAlly(p, other)));
  if (contested) return;
  if (owner && claimants.every(p => isMutualAlly(p, owner))) {
    site.waystationCapturingPlayerId = undefined;
    site.waystationCaptureProgress = 100;
    return;
  }
  const previous = engine.players.get(site.waystationCapturingPlayerId ?? GAIA_PLAYER_ID);
  const claimant = claimants.find(p => p === previous) ?? claimants[0]!;
  const progress = previous && isMutualAlly(previous, claimant) ? site.waystationCaptureProgress ?? 0 : 0;
  site.waystationCaptureProgress = Math.min(100, progress + 2);
  site.waystationCapturingPlayerId = claimant.playerId;
  if (site.waystationCaptureProgress === 100) {
    site.waystationOwnerId = claimant.playerId;
    site.waystationCapturingPlayerId = undefined;
  }
}

/** A change of station ownership also invalidates cached fog outside the normal vision tick. */
export function stepM10aDepth(engine: SimEngine): boolean {
  const elapsed = engine.tick + 1;
  const payday = elapsed % 60 === 0;
  let repairs: Map<number, number> | undefined;
  if (elapsed % 20 === 0) updateProsperity(engine);
  for (const player of engine.players.values()) {
    if (player.policyCooldownTicks) player.policyCooldownTicks--;
    if (player.defeated) continue;
    if (payday) {
      const tax = prosperityTierDef(engine, player)?.taxGoldPer60Ticks ?? 0;
      const bonus = engine.registry.economicPolicies.get(player.economicPolicyId ?? '')?.prosperityTaxBonusPct ?? 0;
      player.resources.gold += Math.max(0, Math.floor(tax * (100 + bonus) / 100));
    }
    if (elapsed % 40 === 0 && player.doctrineId) {
      const heal = engine.registry.doctrines.get(player.doctrineId)?.fortRepairPer40Ticks;
      if (heal) (repairs ??= new Map()).set(player.playerId, heal);
    }
  }
  if (repairs) {
    for (const e of engine.entities.roster.buildings) {
      const heal = repairs.get(e.ownerId);
      if (heal && isComplete(e) && e.hp < e.maxHp && engine.getDefForEntity(e).tags.includes('defense')) {
        e.hp = Math.min(e.maxHp, e.hp + heal);
      }
    }
  }
  const stations = engine.entities.roster.waystations;
  if (!stations.length) return false;
  let guards: EntityAreaIndex | undefined;
  let visionChanged = false;
  for (const site of stations) {
    if (site.ownerId !== GAIA_PLAYER_ID || !isComplete(site)) continue;
    const priorOwner = site.waystationOwnerId;
    guards ??= unitArea(engine);
    captureWaystation(engine, site, guards.around(site, 4500));
    if (priorOwner !== site.waystationOwnerId) visionChanged = true;
    const holder = engine.players.get(site.waystationOwnerId ?? GAIA_PLAYER_ID);
    if (payday && holder) holder.resources.gold += 5;
  }
  return visionChanged;
}
