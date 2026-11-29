import { SIM_TPS, type AlliedFlareView, type DiplomaticStance, type PlayerId, type SimCommand, type SimEvent } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import type { SimEntity, SimPlayerState } from '../types.js';

export function initializeDiplomacy(players: ReadonlyMap<PlayerId, SimPlayerState>): void {
  for (const player of players.values()) {
    player.diplomacy = new Map();
    for (const other of players.values()) {
      player.diplomacy.set(other.playerId, player.team === other.team ? 'ally' : 'enemy');
    }
  }
}

export function getStance(player: SimPlayerState, targetId: PlayerId): DiplomaticStance {
  return player.playerId === targetId ? 'ally' : player.diplomacy?.get(targetId) ?? 'enemy';
}

export function isMutualAlly(a: SimPlayerState, b: SimPlayerState): boolean {
  return getStance(a, b.playerId) === 'ally' && getStance(b, a.playerId) === 'ally';
}

export function isHostile(a: SimPlayerState, b: SimPlayerState): boolean {
  return getStance(a, b.playerId) === 'enemy';
}

export function allowedGateTeams(engine: SimEngine, owner: SimPlayerState): Set<number> {
  const allowed = new Set<number>();
  for (const player of engine.players.values()) if (!player.defeated) allowed.add(player.team);
  // Navigation keys are team-wide. A split allegiance invalidates even the owner's team key.
  for (const player of engine.players.values()) {
    if (!player.defeated && !isMutualAlly(owner, player)) allowed.delete(player.team);
  }
  return allowed;
}

export function syncGateAccess(engine: SimEngine, gate: SimEntity, owner: SimPlayerState,
  allies = allowedGateTeams(engine, owner), lockChanged = false): void {
  const nav = engine.nav;
  nav.setGateAccess(nav.index(gate.tileX!, gate.tileY!), !!gate.gateLocked, owner.team, allies,
    engine.getDefForEntity(gate).footprint, lockChanged);
}

/** A completed market enables trade and the owner's declared fee discounts. */
export function marketFeePercent(engine: SimEngine, player: SimPlayerState): number | undefined {
  const hasMarket = engine.entities.roster.buildings.some(e => e.ownerId === player.playerId &&
    e.action !== 'dead' && e.isComplete && engine.getDefForEntity(e).tags.includes('market'));
  if (!hasMarket) return;
  const hooks = [...engine.registry.getCivilization(player.civId).hooks];
  for (const tech of player.researchedTechIds) hooks.push(...engine.registry.getTech(tech).hooks);
  let fee = 20;
  for (const hook of hooks) {
    const rate = hook.params.marketFeePercent;
    if (typeof rate === 'number' && Number.isInteger(rate) && rate >= 0) fee = Math.min(fee, rate);
  }
  return fee;
}

export function discountedFeeBasisPoints(engine: SimEngine, player: SimPlayerState, feePercent: number): number {
  const discount = engine.registry.economicPolicies.get(player.economicPolicyId ?? '')?.marketFeeDiscountPct ?? 0;
  return feePercent * Math.max(0, 100 - discount);
}

type Flare = Extract<SimEvent, { type: 'map_flare' }>;
const flareRecipients = new WeakMap<Flare, Set<PlayerId>>();

export function expireFlares(state: EngineState, tick: number): void {
  if (state.recentTributes.length) expireTributes(state, tick);
  const flares = state.recentFlares;
  let count = 0;
  while (count < flares.length && tick - flares[count]!.flare.tick >= 60 * SIM_TPS) count++;
  if (count) flares.splice(0, count);
}

const NO_FLARES: readonly AlliedFlareView[] = Object.freeze([]);

function expireTributes(state: EngineState, tick: number): void {
  const ledger = state.recentTributes;
  let expired = 0;
  while (expired < ledger.length && tick - ledger[expired]!.tick >= 180 * SIM_TPS) expired++;
  if (expired) ledger.splice(0, expired);
}

export function receivedTributes(state: EngineState, tick: number, viewer: PlayerId): ReadonlyMap<PlayerId, number> {
  expireTributes(state, tick);
  const receipts = new Map<PlayerId, number>();
  for (const gift of state.recentTributes) {
    if (gift.toPlayerId === viewer) receipts.set(gift.fromPlayerId, (receipts.get(gift.fromPlayerId) ?? 0) + gift.netAmount);
  }
  return receipts;
}

export function alliedFlares(engine: SimEngine, state: EngineState, player: SimPlayerState): readonly AlliedFlareView[] {
  if (!state.recentFlares.length) return NO_FLARES;
  const result: AlliedFlareView[] = [];
  for (const { flare, recipients } of state.recentFlares) {
    if (recipients.includes(player.playerId) && isMutualAlly(player, engine.players.get(flare.playerId)!)) {
      result.push({ ...flare });
    }
  }
  return result.length ? result : NO_FLARES;
}

type DiplomacyCommand = Extract<SimCommand, { type: 'set_diplomacy' | 'tribute' | 'map_flare' }>;
export function executeDiplomacyCommand(engine: SimEngine, state: EngineState, player: SimPlayerState, cmd: DiplomacyCommand): void {
  const tick = engine.tick;
  if (cmd.type === 'map_flare') {
    const flare: AlliedFlareView = { tick, playerId: player.playerId, x: cmd.target.x, y: cmd.target.y,
      intent: cmd.intent ?? 'ping', ...(cmd.note !== undefined && { note: cmd.note }) };
    const recipients = [...engine.players.values()].filter(p => p !== player && isMutualAlly(player, p))
      .map(p => p.playerId).sort((a, b) => a - b);
    state.recentFlares.push({ flare, recipients });
    const event: Flare = { type: 'map_flare', ...flare };
    flareRecipients.set(event, new Set([player.playerId, ...recipients]));
    state.pendingEvents.push(event);
    return;
  }

  const target = engine.players.get(cmd.targetPlayerId);
  if (!target || target === player) return;
  if (cmd.type === 'set_diplomacy') {
    if (state.diplomacyLocked || getStance(player, target.playerId) === cmd.stance) return;
    player.diplomacy!.set(target.playerId, cmd.stance);
    // Later commands in this same turn can already ask navigation for a gate crossing.
    const { roster } = engine.entities;
    const ownTeams = allowedGateTeams(engine, player), targetTeams = allowedGateTeams(engine, target);
    for (const gate of roster.tradeRepairGates) {
      if (!roster.isGate(gate)) continue;
      if (gate.ownerId === player.playerId) syncGateAccess(engine, gate, player, ownTeams);
      else if (gate.ownerId === target.playerId) syncGateAccess(engine, gate, target, targetTeams);
    }
    state.pendingEvents.push({ type: 'diplomacy_changed', tick, playerId: player.playerId,
      targetPlayerId: target.playerId, stance: cmd.stance });
    engine.fog.update(engine.entities.values(), engine.players, engine.registry);
    return;
  }

  if (target.defeated || !Number.isSafeInteger(cmd.amount) || cmd.amount <= 0 || player.resources[cmd.resource] < cmd.amount) return;
  const fee = marketFeePercent(engine, player);
  if (fee === undefined && !isMutualAlly(player, target)) return;
  const feeBasisPoints = discountedFeeBasisPoints(engine, player, fee ?? 30);
  const netAmount = Math.floor(cmd.amount * (10_000 - feeBasisPoints) / 10_000);
  if (netAmount < 1) return;
  player.resources[cmd.resource] -= cmd.amount;
  target.resources[cmd.resource] += netAmount;
  expireTributes(state, tick);
  state.recentTributes.push({ tick, fromPlayerId: player.playerId, toPlayerId: target.playerId, netAmount });
  state.pendingEvents.push({ type: 'tribute_sent', tick, fromPlayerId: player.playerId, toPlayerId: target.playerId,
    resource: cmd.resource, amount: cmd.amount, netAmount });
}

/** A snapshot consumes ordinary events once; each ally can read their own copy of a live flare. */
export function takeSnapshotEvents(engine: SimEngine, state: EngineState, viewer: PlayerId): SimEvent[] {
  if (state.recentTributes.length) expireTributes(state, engine.tick);
  const events: SimEvent[] = [];
  for (const event of state.pendingEvents.splice(0)) {
    if (event.type !== 'map_flare') {
      events.push(event);
      continue;
    }
    const recipients = flareRecipients.get(event);
    if (!recipients || engine.tick - event.tick > 5 * SIM_TPS) continue;
    const player = engine.players.get(viewer);
    if (recipients.delete(viewer) && player && isMutualAlly(player, engine.players.get(event.playerId)!)) events.push({ ...event });
    if (recipients.size) state.pendingEvents.push(event);
  }
  return events;
}
