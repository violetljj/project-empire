import { SIM_TPS, type AlliedFlareView, type DiplomaticStance, type PlayerId, type SimCommand, type SimEvent } from '@empire/contracts';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import type { SimPlayerState } from '../types.js';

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

/** A completed market enables trade and the owner's declared fee discounts. */
export function marketFeePercent(engine: SimEngine, player: SimPlayerState): number | undefined {
  const hasMarket = [...engine.entities.values()].some(e => e.ownerId === player.playerId &&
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

type Flare = Extract<SimEvent, { type: 'map_flare' }>;
const flareRecipients = new WeakMap<Flare, Set<PlayerId>>();

export function expireFlares(state: EngineState, tick: number): void {
  const flares = state.recentFlares;
  let count = 0;
  while (count < flares.length && tick - flares[count]!.flare.tick >= 60 * SIM_TPS) count++;
  if (count) flares.splice(0, count);
}

const NO_FLARES: readonly AlliedFlareView[] = Object.freeze([]);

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
    state.pendingEvents.push({ type: 'diplomacy_changed', tick, playerId: player.playerId,
      targetPlayerId: target.playerId, stance: cmd.stance });
    engine.fog.update(engine.entities.values(), engine.players, engine.registry);
    return;
  }

  if (target.defeated || !Number.isSafeInteger(cmd.amount) || cmd.amount <= 0 || player.resources[cmd.resource] < cmd.amount) return;
  const fee = marketFeePercent(engine, player);
  if (fee === undefined && !isMutualAlly(player, target)) return;
  const netAmount = Math.floor(cmd.amount * (100 - (fee ?? 30)) / 100);
  player.resources[cmd.resource] -= cmd.amount;
  target.resources[cmd.resource] += netAmount;
  state.pendingEvents.push({ type: 'tribute_sent', tick, fromPlayerId: player.playerId, toPlayerId: target.playerId,
    resource: cmd.resource, amount: cmd.amount, netAmount });
}

/** A snapshot consumes ordinary events once; each ally can read their own copy of a live flare. */
export function takeSnapshotEvents(engine: SimEngine, state: EngineState, viewer: PlayerId): SimEvent[] {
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
