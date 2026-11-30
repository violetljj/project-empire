import type { PlayerId, SimEvent } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import { killEntity, recomputePopulations } from '../engine/entity-lifecycle.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { isMutualAlly, sovereign } from './diplomacy.js';
import { stepSacredSites } from './influence.js';

export function startRegicide(engine: SimEngine, state: EngineState): void {
  if (state.victoryMode !== 'regicide') return;
  const king = engine.registry.entities.get('king');
  if (!king) return;

  const placed = [...engine.entities.values()].sort((a, b) => a.id - b.id);
  for (const p of [...engine.players.values()].sort((a, b) => a.playerId - b.playerId)) {
    const own = placed.filter(e => e.ownerId === p.playerId);
    if (own.some(e => e.defId === king.id)) continue;
    const home = own.find(e => engine.getDefForEntity(e).tags.includes('town_center'));
    if (!home) continue;
    const tile = engine.nav.findNearestWalkableTile(
      milliToTile(home.x), home.tileY! - 1, king.footprint.passabilityMask,
      Math.max(engine.map.width, engine.map.height), p.team,
    );
    if (tile) engine.spawnEntityAtTile(king.id, p.playerId, tile.x, tile.y, true);
  }
}

function allied(players: SimPlayerState[]): boolean {
  for (let i = 0; i < players.length - 1; i++) {
    for (let j = i + 1; j < players.length; j++) {
      if (!isMutualAlly(players[i]!, players[j]!)) return false;
    }
  }
  return true;
}

function gameOver(engine: SimEngine, state: EngineState, winnerTeam: number, reason: string): void {
  state.gameOver = Object.freeze({ type: 'game_over', tick: engine.tick, winnerTeam, reason });
  state.pendingEvents.push(state.gameOver);
}

class VictoryFrame {
  readonly players: SimPlayerState[] = [];
  readonly survivors: SimPlayerState[] = [];
  readonly sites: SimEntity[] = [];
  readonly missingForces = new Set<PlayerId>();
  readonly fallen = new Map<PlayerId, PlayerId | undefined>();
  readonly wonders = new Set<PlayerId>();
  readonly relicOwners = new Set<PlayerId>();
  readonly sacredOwners = new Set<PlayerId | undefined>();
  readonly holders: SimPlayerState[] = [];
  readonly sacredHolders: SimPlayerState[] = [];
}
const frames = new WeakMap<SimEngine, VictoryFrame>();
const alive = (e: SimEntity) => e.action !== 'dead' && e.hp > 0;

export function defeatPlayer(engine: SimEngine, state: EngineState, player: SimPlayerState,
  reason: Extract<SimEvent, { type: 'player_defeated' }>['reason'], byPlayerId?: PlayerId): void {
  if (player.defeated) return;
  player.defeated = true;
  for (const subject of engine.players.values()) {
    if (subject.overlordId !== player.playerId) continue;
    subject.overlordId = player.overlordId;
    subject.vassalTaxRemainders = undefined;
  }
  player.overlordId = undefined;
  player.vassalTaxRemainders = undefined;
  state.pendingEvents.push({ type: 'player_defeated', tick: engine.tick, playerId: player.playerId,
    reason, ...(byPlayerId !== undefined && { byPlayerId }) });
}

export function removeDefeatedAssets(engine: SimEngine, state: EngineState): void {
  // The historical roster stays in ID order as killEntity releases passengers and drops relics.
  for (const entity of engine.entities.roster.actors) {
    if (entity.action === 'dead' || !engine.players.get(entity.ownerId)?.defeated) continue;
    const { kind } = engine.getDefForEntity(entity);
    if (kind === 'unit' || kind === 'building') killEntity(engine, state, entity);
  }
  recomputePopulations(engine, state);
  engine.fog.update(engine.entities.roster.sightSources, engine.players, engine.registry);
}

export function stepVictorySystem(engine: SimEngine, state: EngineState): void {
  if (state.gameOver) return;
  const standard = state.victoryMode === 'standard';
  const king = state.victoryMode === 'regicide' ? engine.registry.entities.get('king') : undefined;
  const roster = engine.entities.roster;
  let frame = frames.get(engine);
  if (!frame) frames.set(engine, frame = new VictoryFrame());
  const { players, survivors, missingForces, fallen, sites: sacredSites } = frame;
  let playerCount = 0;
  missingForces.clear();
  for (const p of engine.players.values()) {
    players[playerCount++] = p;
    if (!p.defeated) missingForces.add(p.playerId);
  }
  players.length = playerCount;
  players.sort((a, b) => a.playerId - b.playerId);
  for (const force of roster.forces) {
    if (alive(force)) missingForces.delete(force.ownerId);
    if (!missingForces.size) break;
  }
  fallen.clear();
  if (king) for (const royal of roster.actorsOfDefinition(king.id)) {
    if (!alive(royal)) fallen.set(royal.ownerId, state.regicideKills.get(royal.id));
  }
  let kingJustLost = false;
  let eliminated = false;
  let livingPlayers = 0;
  for (const p of players) {
    if (p.defeated) continue;
    if (fallen.has(p.playerId) || missingForces.has(p.playerId)) {
      kingJustLost ||= fallen.has(p.playerId);
      eliminated = true;
      defeatPlayer(engine, state, p, fallen.has(p.playerId) ? 'regicide' : 'conquest',
        fallen.get(p.playerId) ?? p.lastHostileKillerId);
    } else survivors[livingPlayers++] = p;
  }
  survivors.length = livingPlayers;
  if (eliminated && players.length > 1 && survivors.length > 0) removeDefeatedAssets(engine, state);
  let siteCount = 0;
  for (const site of roster.sacredSites) if (alive(site)) sacredSites[siteCount++] = site;
  sacredSites.length = siteCount;
  stepSacredSites(engine, sacredSites, state.pendingEvents);
  state.allPlayersDefeated = players.length > 0 && survivors.length === 0;
  // A single-seat sandbox has no opponents to conquer.
  if (players.length > 1 && survivors.length && allied(survivors)) {
    state.victoryCountdown = undefined;
    gameOver(engine, state, sovereign(engine, survivors[0]!).team, kingJustLost ? 'regicide' : 'conquest');
    return;
  }
  if (!standard) return;
  if (!state.victoryCountdown && !roster.wonders.length &&
      !sacredSites.some(site => site.sacredOwnerId !== undefined) &&
      (!roster.relics.length || roster.relics.some(relic => alive(relic) && relic.garrisonedInId === undefined))) return;

  const { wonders: wonderOwners, relicOwners, sacredOwners, holders, sacredHolders } = frame;
  wonderOwners.clear();
  relicOwners.clear();
  for (const wonder of roster.wonders) if (wonder.isComplete && alive(wonder)) wonderOwners.add(wonder.ownerId);
  let unclaimedRelic = false;
  for (const relic of roster.relics) {
    if (!alive(relic)) continue;
    const host = relic.garrisonedInId === undefined ? undefined : engine.entities.get(relic.garrisonedInId);
    if (host && alive(host) && host.isComplete) {
      const def = engine.getDefForEntity(host);
      if (def.kind === 'building' && def.tags.includes('religious')) {
        relicOwners.add(host.ownerId);
        continue;
      }
    }
    // A relic on the ground or in a monk's hands breaks the monopoly.
    unclaimedRelic = true;
    break;
  }
  let holding = 0, holdingSites = 0;
  sacredOwners.clear();
  for (const site of sacredSites) sacredOwners.add(site.sacredOwnerId);
  for (const p of survivors) {
    if (relicOwners.has(p.playerId)) holders[holding++] = p;
    if (sacredOwners.has(p.playerId)) sacredHolders[holdingSites++] = p;
  }
  holders.length = holding;
  sacredHolders.length = holdingSites;
  const relicLeader = !unclaimedRelic && holders.length === relicOwners.size && allied(holders)
    ? holders[0] : undefined;
  const sacredLeader = sacredHolders.length === sacredOwners.size && allied(sacredHolders)
    ? sacredHolders[0] : undefined;
  const current = state.victoryCountdown;
  const incumbent = current && survivors.find(p => p.playerId === current.ownerPlayerId);
  if (current && incumbent && (
    (current.kind === 'wonder' && wonderOwners.has(incumbent.playerId)) ||
    (current.kind === 'relics' && relicLeader && holders.every(p => isMutualAlly(incumbent, p))) ||
    (current.kind === 'sacred_sites' && sacredLeader && sacredHolders.every(p => isMutualAlly(incumbent, p)))
  )) {
    current.ownerTeam = sovereign(engine, incumbent).team;
    current.remainingTicks--;
    if (current.remainingTicks === 0) {
      const winners = current.kind === 'relics' ? holders : current.kind === 'sacred_sites' ? sacredHolders : [incumbent];
      for (const player of survivors) {
        if (!winners.every(winner => isMutualAlly(winner, player)))
          defeatPlayer(engine, state, player, 'countdown', incumbent.playerId);
      }
      removeDefeatedAssets(engine, state);
      gameOver(engine, state, current.ownerTeam, current.kind);
    }
    return;
  }

  // The snapshot has one clock. Keep a valid clock above, then break simultaneous starts by kind and player ID.
  const wonderOwner = survivors.find(p => wonderOwners.has(p.playerId));
  const owner = wonderOwner ?? relicLeader ?? sacredLeader;
  if (!owner) {
    state.victoryCountdown = undefined;
    return;
  }
  const kind = wonderOwner ? 'wonder' : relicLeader ? 'relics' : 'sacred_sites';
  const totalTicks = wonderOwner ? 6000 : relicLeader ? 4000 : 4800;
  state.victoryCountdown = {
    kind, ownerPlayerId: owner.playerId, ownerTeam: sovereign(engine, owner).team, totalTicks, remainingTicks: totalTicks,
  };
  state.pendingEvents.push({
    type: 'victory_countdown_started', tick: engine.tick, kind, ownerPlayerId: owner.playerId, totalTicks,
  });
}
