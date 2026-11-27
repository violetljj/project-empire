import { AGE_ORDER, type AgeId, type EntityId, type ResourceBundle } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { milliToTile, tileToMilliCenter } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import { recomputePopulations, setAge } from '../engine/entity-lifecycle.js';
import { clearSweep } from '../nav/clearance.js';
import type { SimEntity, SimPlayerState } from '../types.js';

export function abilityEffects(registry: ContentRegistry, unit: SimEntity) {
  if (unit.activeAbilityId && unit.activeAbilityTicks) return registry.abilities.get(unit.activeAbilityId)?.effects;
}

export function edictEffects(registry: ContentRegistry, player?: SimPlayerState) {
  if (player?.activeEdictId && player.activeEdictTicks) return registry.edicts.get(player.activeEdictId)?.effects;
}

export function edictGoldIncome(registry: ContentRegistry, player: SimPlayerState, baseGold: number): number {
  const bonus = edictEffects(registry, player)?.goldIncomeMultiplierPct ?? 0;
  return Math.trunc(baseGold * (100 + bonus) / 100);
}

export function addPrestige(player: SimPlayerState, amount: number): void {
  player.prestige = Math.max(0, Math.min(100, (player.prestige ?? 0) + Math.trunc(amount)));
}

function grantResources(player: SimPlayerState, gift?: ResourceBundle): void {
  if (!gift) return;
  for (const key of ['food', 'wood', 'gold', 'stone'] as const) player.resources[key] += gift[key];
}

function townCenter(engine: SimEngine, player: SimPlayerState): SimEntity | undefined {
  let home: SimEntity | undefined;
  for (const e of engine.entities.values()) {
    if (e.ownerId === player.playerId && e.action !== 'dead' && e.isComplete && (!home || e.id < home.id) &&
        engine.getDefForEntity(e).tags.includes('town_center')) home = e;
  }
  return home;
}

function grantUnits(engine: SimEngine, state: EngineState, player: SimPlayerState, home: SimEntity | undefined,
                    stacks: readonly { defId: string; count: number }[], fallbackId?: string): void {
  if (!home || !stacks.length) return;
  const disabled = engine.registry.getCivilization(player.civId).disabledEntityIds;
  const occupied = new Set<number>();
  for (const e of engine.entities.values()) {
    if (e.action !== 'dead' && e.garrisonedInId === undefined) occupied.add(engine.nav.index(milliToTile(e.x), milliToTile(e.y)));
  }
  const cx = milliToTile(home.x), cy = milliToTile(home.y);
  for (const stack of stacks) {
    const id = disabled.includes(stack.defId) ? fallbackId : stack.defId;
    if (!id || disabled.includes(id)) continue;
    const def = player.resolvedDefs.get(id);
    if (def?.kind !== 'unit') continue;
    const profile = { team: player.team, mask: def.footprint.passabilityMask, radius: def.footprint.radiusMilli ?? 0 };
    let remaining = stack.count;
    // Reserve distinct walkable centres, nearest ring first with stable row/column ties.
    const limit = Math.max(engine.map.width, engine.map.height);
    for (let r = 1; r < limit && remaining > 0; r++) {
      for (let y = Math.max(0, cy - r); y <= Math.min(engine.map.height - 1, cy + r) && remaining > 0; y++) {
        for (let x = Math.max(0, cx - r); x <= Math.min(engine.map.width - 1, cx + r) && remaining > 0; x++) {
          if (Math.max(Math.abs(x - cx), Math.abs(y - cy)) !== r) continue;
          const key = engine.nav.index(x, y);
          const point = { x: tileToMilliCenter(x), y: tileToMilliCenter(y) };
          if (occupied.has(key) || !clearSweep(engine.nav, point, point, profile)) continue;
          engine.spawnEntityAtTile(id, player.playerId, x, y, true);
          occupied.add(key);
          remaining--;
        }
      }
    }
  }
  recomputePopulations(engine, state);
}

/** Record the branch before resolving stats and grant its rewards at the completed landmark or TC. */
export function applyAgeBranch(engine: SimEngine, state: EngineState, player: SimPlayerState,
                               newAge: AgeId, branchId?: string, rewardSite?: SimEntity): void {
  if (AGE_ORDER.indexOf(newAge) !== AGE_ORDER.indexOf(player.age) + 1) return;
  const { branches } = engine.registry.getAge(newAge);
  const focus = engine.registry.getCivilization(player.civId).aiPreferredStrategy === 'boom_eco' ? 'economy' : 'military';
  const branch = branches.find(b => b.id === branchId) ?? branches.find(b => b.focus === focus) ?? branches[0];
  if (branch) (player.chosenAgeBranches ??= {})[newAge] = branch.id;
  player.score += 500;
  setAge(engine, state, player, newAge);
  addPrestige(player, 15);
  if (!branch) return;
  const origin = rewardSite ?? townCenter(engine, player);
  grantResources(player, branch.grantResources);
  grantUnits(engine, state, player, origin, branch.grantUnits, branch.fallbackUnitDefId);
  state.pendingEvents.push({ type: 'civ_bonus_triggered', tick: engine.tick, playerId: player.playerId,
    title: branch.displayName, detail: branch.description, x: origin?.x, y: origin?.y });
}

export function enactEdict(engine: SimEngine, state: EngineState, player: SimPlayerState, edictId: string): void {
  const edict = engine.registry.edicts.get(edictId);
  if (!edict || player.activeEdictId || player.edictCooldownTicks || (player.prestige ?? 0) < edict.prestigeCost) return;
  addPrestige(player, -edict.prestigeCost);
  player.activeEdictId = edict.id;
  player.activeEdictTicks = edict.durationTicks;
  player.edictCooldownTicks = edict.cooldownTicks;
  const tc = townCenter(engine, player);
  grantResources(player, edict.grantResources);
  grantUnits(engine, state, player, tc, edict.spawnUnitsAtTc);
  state.pendingEvents.push({ type: 'edict_enacted', tick: engine.tick, playerId: player.playerId,
    edictId: edict.id, label: edict.displayName, x: tc?.x, y: tc?.y });
}

export function useAbility(engine: SimEngine, state: EngineState, player: SimPlayerState,
                           entityIds: readonly EntityId[], abilityId: string): void {
  const ability = engine.registry.abilities.get(abilityId);
  if (!ability) return;
  let first: SimEntity | undefined;
  for (const id of entityIds) {
    const e = engine.entities.get(id);
    if (!e || e.ownerId !== player.playerId || e.action === 'dead' || e.hp <= 0 || e.abilityCooldownTicks) continue;
    const def = engine.getDefForEntity(e);
    if (def.kind !== 'unit' || !(ability.appliesToDefIds.includes(def.id) ||
        ability.appliesToTags.some(tag => def.tags.includes(tag)))) continue;
    e.activeAbilityId = ability.id;
    e.activeAbilityTicks = ability.durationTicks;
    e.abilityCooldownTicks = ability.cooldownTicks;
    if (ability.effects.chargeInstant) {
      e.chargeReady = true;
      e.chargeDistMilli = 0;
    }
    first ??= e;
  }
  if (first) state.pendingEvents.push({ type: 'ability_activated', tick: engine.tick, playerId: player.playerId,
    entityId: first.id, abilityId: ability.id, label: ability.displayName, x: first.x, y: first.y });
}

/** Apply the activation tick's effects before consuming that tick of duration. */
export function stepAbilityEdictTimers(engine: SimEngine): void {
  for (const p of engine.players.values()) {
    if (!p.defeated && (engine.tick + 1) % 60 === 0) addPrestige(p, 1);
    if (p.activeEdictTicks && --p.activeEdictTicks === 0) p.activeEdictId = undefined;
    if (p.edictCooldownTicks) p.edictCooldownTicks--;
  }
  for (const e of engine.entities.roster.units) {
    if (e.activeAbilityTicks && --e.activeAbilityTicks === 0) e.activeAbilityId = undefined;
    if (e.abilityCooldownTicks) e.abilityCooldownTicks--;
  }
}
