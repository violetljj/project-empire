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

export function sovereign(engine: SimEngine, player: SimPlayerState): SimPlayerState {
  while (player.overlordId !== undefined) {
    const lord = engine.players.get(player.overlordId);
    if (!lord || lord.defeated) break;
    player = lord;
  }
  return player;
}

export function hasTermsTruce(player: SimPlayerState, target: PlayerId, tick: number): boolean {
  return (player.truces?.get(target) ?? 0) > tick;
}

function realm(engine: SimEngine, ruler: SimPlayerState): SimPlayerState[] {
  return [...engine.players.values()].filter(p => !p.defeated && sovereign(engine, p) === ruler)
    .sort((a, b) => a.playerId - b.playerId);
}

function setStance(state: EngineState, tick: number, from: SimPlayerState, to: SimPlayerState,
  stance: DiplomaticStance, changed: Set<PlayerId>): void {
  if (getStance(from, to.playerId) === stance) return;
  from.diplomacy!.set(to.playerId, stance);
  changed.add(from.playerId);
  changed.add(to.playerId);
  state.pendingEvents.push({ type: 'diplomacy_changed', tick, playerId: from.playerId, targetPlayerId: to.playerId, stance });
}

function refreshRelations(engine: SimEngine, changed: Set<PlayerId>): void {
  if (!changed.size) return;
  const { roster } = engine.entities;
  const gates = new Map<PlayerId, Set<number>>();
  for (const gate of roster.tradeRepairGates) {
    if (!roster.isGate(gate) || !changed.has(gate.ownerId)) continue;
    const owner = engine.players.get(gate.ownerId)!;
    let teams = gates.get(gate.ownerId);
    if (!teams) gates.set(gate.ownerId, teams = allowedGateTeams(engine, owner));
    syncGateAccess(engine, gate, owner, teams);
  }
  engine.fog.update(roster.sightSources, engine.players, engine.registry);
}

function protectTruce(a: SimPlayerState, b: SimPlayerState, expires: number): void {
  (a.truces ??= new Map()).set(b.playerId, expires);
  (b.truces ??= new Map()).set(a.playerId, expires);
}

/** Both the issuing country and the target can represent a whole realm. */
export function setRealmStance(engine: SimEngine, state: EngineState, from: SimPlayerState, to: SimPlayerState,
  stance: DiplomaticStance, mutual = false, truceUntil = 0): void {
  const ruler = sovereign(engine, from), other = sovereign(engine, to);
  if (ruler === other) return;
  const senders = realm(engine, ruler), recipients = realm(engine, other);
  const changed = new Set<PlayerId>();
  for (const a of senders) for (const b of recipients) {
    if (stance === 'enemy' && hasTermsTruce(a, b.playerId, engine.tick)) return;
  }
  for (const a of senders) for (const b of recipients) {
    setStance(state, engine.tick, a, b, stance, changed);
    if (mutual) setStance(state, engine.tick, b, a, stance, changed);
    if (truceUntil) protectTruce(a, b, truceUntil);
  }
  refreshRelations(engine, changed);
}

export function swearFealty(engine: SimEngine, state: EngineState, subject: SimPlayerState, lord: SimPlayerState): void {
  subject.overlordId = lord.playerId;
  subject.vassalTaxRemainders = undefined;
  const members = realm(engine, lord), changed = new Set<PlayerId>();
  for (const a of members) for (const b of members) {
    setStance(state, engine.tick, a, b, 'ally', changed);
    a.truces?.delete(b.playerId);
  }
  // Preserve any peace guarantees either realm gave before the oath.
  const rulers = [...engine.players.values()].filter(p => p !== lord && !p.defeated && p.overlordId === undefined)
    .sort((a, b) => a.playerId - b.playerId);
  for (const other of rulers) {
    const outsiders = realm(engine, other);
    let until = 0;
    for (const a of members) for (const b of outsiders) until = Math.max(until, a.truces?.get(b.playerId) ?? 0);
    const protectedPeace = until > engine.tick;
    const outward = protectedPeace ? 'neutral' : getStance(lord, other.playerId);
    const inward = protectedPeace ? 'neutral' : getStance(other, lord.playerId);
    for (const a of members) for (const b of outsiders) {
      setStance(state, engine.tick, a, b, outward, changed);
      setStance(state, engine.tick, b, a, inward, changed);
      if (protectedPeace) protectTruce(a, b, until);
    }
  }
  refreshRelations(engine, changed);
}

export function releaseVassal(engine: SimEngine, state: EngineState, subject: SimPlayerState,
  lord: SimPlayerState, stance: 'enemy' | 'neutral'): void {
  subject.overlordId = undefined;
  subject.vassalTaxRemainders = undefined;
  if (stance === 'enemy') state.pendingEvents.push({
    type: 'vassal_rebelled', tick: engine.tick, vassalId: subject.playerId, overlordId: lord.playerId,
  });
  setRealmStance(engine, state, subject, lord, stance, true);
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
  if (!target || target === player || target.defeated) return;
  if (cmd.type === 'set_diplomacy') {
    if (state.diplomacyLocked) return;
    if (target.overlordId === player.playerId && cmd.stance === 'neutral') {
      releaseVassal(engine, state, target, player, 'neutral');
      return;
    }
    if (player.overlordId === undefined && getStance(player, target.playerId) !== cmd.stance)
      setRealmStance(engine, state, player, target, cmd.stance);
    return;
  }

  if (!Number.isSafeInteger(cmd.amount) || cmd.amount <= 0 || player.resources[cmd.resource] < cmd.amount) return;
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
    if (event.type === 'terms_offered' && event.offer.toPlayerId !== viewer) {
      if (state.termsOffers.has(event.offer.id)) state.pendingEvents.push(event);
      continue;
    }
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
