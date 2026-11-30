import { createHash } from 'node:crypto';
import { SIM_TPS, type SimEvent, type TermsKind } from '../../../packages/contracts/src/index.js';
import type { ContentRegistry } from '../../../packages/data/dist/index.js';
import { SimEngine } from '../../../packages/sim/src/engine.js';
import { computePowerRatings } from '../../../packages/sim/src/engine/power-rating.js';
import { generateStarterMap } from '../../../packages/sim/src/mapgen/starter-map.js';
import { assignPlayerStarts, createRoster, defaultLobbySeats, openingAutopilot } from '../../../packages/client/src/worker/roster-builder.js';

// Independent of the previously published M28/M29 seeds. All three use the
// same dark-age 六国乱世 lobby rules; the map and four random seats vary by seed.
export const ENDGAME_SEEDS = [216001, 216002, 216003] as const;
export const ENDGAME_TICKS = 45 * 60 * SIM_TPS;

export function sixKingdoms(registry: ContentRegistry, seed: number) {
  const config = { seed, matchFormat: 'ffa6', playerCivId: 'aegis_kingdom', enemyCivId: 'steppe_khanate',
    aiDifficulty: 'standard' } as const;
  const seats = defaultLobbySeats(config);
  seats[0]!.autopilot = true;
  const players = createRoster(registry, { ...config, seats });
  const generated = generateStarterMap({ seed, templateId: 'open_plains', playerCount: seats.length, width: 80, height: 80 });
  const map = assignPlayerStarts(generated, players, 'together');
  const sim = new SimEngine(registry, { seed, map, players, victoryMode: 'standard', maxPopulationCap: 200,
    startingAge: 'dark', startingResourcesMode: 'standard', revealMode: 'normal', diplomacyLocked: false,
    treatyMinutes: 0, seasonsEnabled: true, retainHistory: true });
  return { sim, opening: openingAutopilot(seats[0])!, seats: players.map(p => p.civId),
    mapHash: createHash('sha256').update(JSON.stringify(map)).digest('hex') };
}

const counts = (): Record<TermsKind, number> => ({ peace: 0, vassalage: 0, surrender: 0 });
type EndgameEvent = Extract<SimEvent, { type: 'terms_resolved' | 'vassal_rebelled' | 'player_defeated' }>;

export class EndgameEvents {
  readonly offered = counts();
  readonly accepted = counts();
  readonly declinedOrExpired = counts();
  readonly timeline: EndgameEvent[] = [];
  rebellions = 0;

  observe(event: SimEvent): void {
    switch (event.type) {
      case 'terms_offered':
        this.offered[event.offer.kind]++;
        break;
      case 'terms_resolved':
        if (event.accepted) { this.accepted[event.kind]++; this.timeline.push(event); }
        else this.declinedOrExpired[event.kind]++;
        break;
      case 'vassal_rebelled':
        this.rebellions++;
        this.timeline.push(event);
        break;
      case 'player_defeated':
        this.timeline.push(event);
        break;
    }
  }
}

export function runEndgame(registry: ContentRegistry, seed: number) {
  const started = performance.now();
  const { sim, opening, seats, mapHash } = sixKingdoms(registry, seed);
  const events = new EndgameEvents();
  while (sim.tick < ENDGAME_TICKS && !sim.officialResult) {
    sim.step(sim.tick === 0 ? [opening] : undefined);
    for (const event of sim.drainRenderEvents(-1)) events.observe(event);
    if (sim.tick % (5 * 60 * SIM_TPS) === 0) {
      const alive = [...sim.players.values()].filter(p => !p.defeated).length;
      console.error(`[endgame ${seed}] ${sim.tick / (60 * SIM_TPS)}/45 min, ${alive}/6 alive, ${Math.round((performance.now() - started) / 1000)} s elapsed`);
    }
  }
  const result = sim.officialResult ?? null;
  const power = computePowerRatings(sim);
  const endState = [...sim.players.values()].map(p => {
    const view = sim.getPlayerView(p.playerId, power);
    let townCenters = 0, military = 0, militaryWithLiveTargets = 0;
    for (const entity of sim.entities.roster.liveEntities) {
      if (entity.ownerId !== p.playerId) continue;
      const def = sim.getDefForEntity(entity);
      if (def.tags.includes('town_center') && entity.isComplete) townCenters++;
      if (def.kind !== 'unit' || !def.tags.includes('military')) continue;
      military++;
      const target = sim.entities.get(entity.explicitAttackTargetId ?? entity.targetEntityId ?? -1);
      if (target && target.hp > 0 && target.ownerId >= 0 && target.ownerId !== p.playerId) militaryWithLiveTargets++;
    }
    return { playerId: p.playerId, age: p.age, defeated: p.defeated, overlordId: p.overlordId ?? null,
      power: power.get(p.playerId)?.total ?? 0, warWeariness: p.warWeariness ?? 0, townCenters,
      military, militaryWithLiveTargets, visibleEnemies: view.visibleEnemies.length };
  });
  return { seed, seats, mapHash, elapsedTicks: sim.tick, limitTicks: ENDGAME_TICKS, result,
    decisionSeconds: result ? result.tick / SIM_TPS : null, events, endState,
    countdown: sim.getPlayerView(0, power).victoryCountdown ?? null,
    stateHash: sim.computeStateHash().toString(16).padStart(8, '0'), wallSeconds: +((performance.now() - started) / 1000).toFixed(2) };
}

type Outcome = { result: ReturnType<typeof runEndgame>['result']; events: Pick<EndgameEvents, 'accepted' | 'rebellions'> };
export function summarizeEndgames(matches: readonly Outcome[]) {
  const victories = matches.flatMap(match => match.result ? [match.result] : []);
  const nonWonder = victories.filter(result => result.reason !== 'wonder').length;
  return { matches: matches.length, limitMinutes: ENDGAME_TICKS / (60 * SIM_TPS), decided: victories.length, nonWonder,
    goalMet: matches.length === ENDGAME_SEEDS.length && victories.length >= 2 && nonWonder > 0,
    vassalages: matches.reduce((n, m) => n + m.events.accepted.vassalage, 0),
    surrenders: matches.reduce((n, m) => n + m.events.accepted.surrender, 0),
    rebellions: matches.reduce((n, m) => n + m.events.rebellions, 0) };
}
