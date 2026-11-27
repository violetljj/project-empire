import type { PlayerId } from '@empire/contracts';
import { milliToTile } from '@empire/math';
import type { SimEngine } from '../engine.js';
import type { EngineState } from '../engine/engine-state.js';
import type { SimEntity, SimPlayerState } from '../types.js';
import { isMutualAlly } from './diplomacy.js';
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

export function stepVictorySystem(engine: SimEngine, state: EngineState): void {
  if (state.gameOver) return;
  const standard = state.victoryMode === 'standard';
  const king = state.victoryMode === 'regicide' ? engine.registry.entities.get('king') : undefined;
  const roster = engine.entities.roster;
  const alive = (entity: SimEntity) => entity.action !== 'dead' && entity.hp > 0;
  const players = [...engine.players.values()].sort((a, b) => a.playerId - b.playerId);
  let kingJustLost = false;
  for (const p of players) {
    if (p.defeated) continue;
    if (king && roster.actors.some(e => e.ownerId === p.playerId && e.defId === king.id && !alive(e))) {
      kingJustLost = true;
      p.defeated = true;
    } else if (!roster.forces.some(e => e.ownerId === p.playerId && alive(e))) {
      p.defeated = true;
    }
  }
  const sacredSites = roster.sacredSites.filter(alive);
  stepSacredSites(engine, sacredSites, state.pendingEvents);
  const survivors = players.filter(p => !p.defeated);
  state.allPlayersDefeated = players.length > 0 && survivors.length === 0;
  // A single-seat sandbox has no opponents to conquer.
  if (players.length > 1 && survivors.length && allied(survivors)) {
    state.victoryCountdown = undefined;
    gameOver(engine, state, survivors[0]!.team, kingJustLost ? 'regicide' : 'conquest');
    return;
  }
  if (!standard) return;
  if (!state.victoryCountdown && !roster.wonders.length &&
      !sacredSites.some(site => site.sacredOwnerId !== undefined) &&
      (!roster.relics.length || roster.relics.some(relic => alive(relic) && relic.garrisonedInId === undefined))) return;

  const wonderOwners = new Set(roster.wonders.filter(e => e.isComplete && alive(e)).map(e => e.ownerId));
  const relicOwners = new Set<PlayerId>();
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
  const holders = survivors.filter(p => relicOwners.has(p.playerId));
  const relicLeader = !unclaimedRelic && holders.length === relicOwners.size && allied(holders)
    ? holders[0] : undefined;
  const sacredOwners = new Set(sacredSites.map(site => site.sacredOwnerId));
  const sacredHolders = survivors.filter(p => sacredOwners.has(p.playerId));
  const sacredLeader = sacredHolders.length === sacredOwners.size && allied(sacredHolders)
    ? sacredHolders[0] : undefined;
  const current = state.victoryCountdown;
  const incumbent = current && survivors.find(p => p.playerId === current.ownerPlayerId);
  if (current && incumbent && (
    (current.kind === 'wonder' && wonderOwners.has(incumbent.playerId)) ||
    (current.kind === 'relics' && relicLeader && holders.every(p => isMutualAlly(incumbent, p))) ||
    (current.kind === 'sacred_sites' && sacredLeader && sacredHolders.every(p => isMutualAlly(incumbent, p)))
  )) {
    current.remainingTicks--;
    if (current.remainingTicks === 0) {
      // winnerTeam names the leader's starting team; the player flags also identify cross-team allies.
      const winners = current.kind === 'relics' ? holders : current.kind === 'sacred_sites' ? sacredHolders : [incumbent];
      for (const player of survivors) {
        if (!winners.every(winner => isMutualAlly(winner, player))) player.defeated = true;
      }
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
    kind, ownerPlayerId: owner.playerId, ownerTeam: owner.team, totalTicks, remainingTicks: totalTicks,
  };
  state.pendingEvents.push({
    type: 'victory_countdown_started', tick: engine.tick, kind, ownerPlayerId: owner.playerId, totalTicks,
  });
}
