import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../packages/data/src/index.js';
import { SimEngine } from '../../../../packages/sim/src/engine.js';
import { generateStarterMap } from '../../../../packages/sim/src/mapgen/starter-map.js';
import { isMutualAlly } from '../../../../packages/sim/src/systems/diplomacy.js';
import { baselineRegistry, fight } from '../matchups.js';
import { chooseForce } from '../force.js';
import { formation } from './deployment.js';
import { planFixture } from './fixture.js';
import type { BatchConfig, BatchResult } from './types.js';

function configuredRegistry(hp: Record<string, number>): ContentRegistry {
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  for (const [id, value] of Object.entries(hp)) {
    const def = registry.getEntity(id);
    if (!def.health || !Number.isSafeInteger(value) || value < 1) {
      throw new Error(`无效的生命上限设置 ${id}=${value}`);
    }
    // ContentRegistry parses fresh definitions; overrides are local to this runner.
    def.health.maxHp = value;
  }
  return registry;
}

function outcome(aAdvantage: number, timed: boolean): BatchResult['outcome'] {
  if (aAdvantage > 0) return timed ? 'limitA' : 'a';
  if (aAdvantage < 0) return timed ? 'limitB' : 'b';
  return timed ? 'limitDraw' : 'draw';
}

export function makeEngineRunner(config: BatchConfig): (index: number) => BatchResult {
  const registry = configuredRegistry(config.hp);
  const a = chooseForce(registry, config.units[0], config.budget);
  const b = chooseForce(registry, config.units[1], config.budget);
  const neutral = baselineRegistry(registry, a.def.id === b.def.id ? [a] : [a, b]);
  return index => {
    const fixture = planFixture(config.seed, index);
    const tiles = formation(fixture, a.count, b.count);
    const aWest = fixture.aWest;
    const round = fight(neutral, aWest ? a : b, aWest ? b : a, {
      seed: fixture.seed, ticks: config.ticks,
      west: aWest ? tiles.a : tiles.b, east: aWest ? tiles.b : tiles.a,
    });
    const advantage = round.winner === a ? 1 : round.winner === b ? -1 : 0;
    return {
      outcome: outcome(advantage, round.timedOut), ticks: round.ticks,
      aRemaining: aWest ? round.westRemaining : round.eastRemaining,
      bRemaining: aWest ? round.eastRemaining : round.westRemaining,
    };
  };
}

export function makeRtsRunner(config: BatchConfig): (index: number) => BatchResult {
  const registry = configuredRegistry(config.hp);
  for (const civ of config.civs) registry.getCivilization(civ);
  return index => {
    const { seed, aWest } = planFixture(config.seed, index);
    const map = generateStarterMap({ templateId: 'open_plains', seed, width: 64, height: 64, playerCount: 2 });
    const civs = aWest ? config.civs : [config.civs[1], config.civs[0]];
    const sim = new SimEngine(registry, { map, seed, players: civs.map((civId, playerId) => ({
      playerId, civId, team: playerId, colorIndex: playerId, name: civId, isAI: true, aiDifficulty: config.difficulty,
    })) });
    const a = sim.players.get(aWest ? 0 : 1)!;
    const b = sim.players.get(aWest ? 1 : 0)!;
    let finished = false;
    while (sim.tick < config.ticks) {
      sim.step();
      // In a two-player standard match, all official endings either defeat a seat or ally both.
      finished = a.defeated || b.defeated || isMutualAlly(a, b);
      if (finished) break;
    }
    let advantage = a.score - b.score;
    if (finished) {
      const ending = sim.getRenderSnapshot(0).events.find(event => event.type === 'game_over');
      // Simultaneous elimination can leave no surviving team and no game_over event.
      advantage = ending ? Number(ending.winnerTeam === a.team) - Number(ending.winnerTeam === b.team)
        : Number(b.defeated) - Number(a.defeated);
    }
    let aRemaining = 0, bRemaining = 0;
    for (const entity of sim.entities.roster.actors) {
      if (entity.hp <= 0 || entity.action === 'dead' || registry.getEntity(entity.defId).kind !== 'unit') continue;
      if (entity.ownerId === a.playerId) aRemaining++;
      if (entity.ownerId === b.playerId) bRemaining++;
    }
    return { outcome: outcome(advantage, !finished), ticks: sim.tick, aRemaining, bRemaining };
  };
}
