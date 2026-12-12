import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../packages/data/src/index.js';
import { SimEngine } from '../../../../packages/sim/src/engine.js';
import { generateStarterMap } from '../../../../packages/sim/src/mapgen/starter-map.js';
import type { SimInitConfig } from '../../../../packages/sim/src/types.js';
import { baselineRegistry, fight } from '../matchups.js';
import { chooseForce } from '../force.js';
import { formation } from './deployment.js';
import { planFixture } from './fixture.js';
import type { ActiveMatch, BatchConfig, BatchResult, SquadConfig } from './types.js';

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

export function makeEngineRunner(config: SquadConfig): (index: number) => BatchResult {
  const ticks = config.ticks;
  if (ticks === null || config.untilVictory) throw new Error('小队交战需要固定 tick 上限');
  const registry = configuredRegistry(config.hp);
  const a = chooseForce(registry, config.units[0], config.budget);
  const b = chooseForce(registry, config.units[1], config.budget);
  const neutral = baselineRegistry(registry, a.def.id === b.def.id ? [a] : [a, b]);
  return index => {
    const fixture = planFixture(config.seed, index);
    const tiles = formation(fixture, a.count, b.count);
    const aWest = fixture.aWest;
    const round = fight(neutral, aWest ? a : b, aWest ? b : a, {
      seed: fixture.seed, ticks,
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

function playRts(registry: ContentRegistry, init: SimInitConfig, config: BatchConfig, index: number,
  active?: (game: ActiveMatch) => void) {
  if (!config.untilVictory) {
    if (config.ticks === null) throw new Error('定时 RTS 对局需要 tick 上限');
    const game = new SimEngine(registry, { ...init, retainHistory: false });
    while (game.tick < config.ticks && !game.officialResult) game.step();
    return game;
  }
  const game = SimEngine.forSettlement(registry, init);
  active?.({ index, seed: init.seed, tick: game.tick });
  while (!game.officialResult) {
    const next = game.tick + 2048;
    game.runUntilVictory(config.ticks === null ? next : Math.min(next, config.ticks));
    if (game.officialResult) break;
    const where = `index=${index} seed=${init.seed} tick=${game.tick}`;
    if ([...game.players.values()].every(player => player.defeated)) {
      throw new Error(`双方都已战败，无法触发正式胜利（${where}）`);
    }
    if (config.ticks !== null && game.tick >= config.ticks) {
      throw new Error(`达到 --ticks 保护上限仍无正式胜利（${where}）`);
    }
    active?.({ index, seed: init.seed, tick: game.tick });
  }
  return game;
}

export function makeRtsRunner(config: BatchConfig, active?: (game: ActiveMatch) => void): (index: number) => BatchResult {
  const registry = configuredRegistry(config.hp);
  for (const civ of config.civs) registry.getCivilization(civ);
  return index => {
    const { seed, aWest } = planFixture(config.seed, index);
    const map = generateStarterMap({ templateId: 'open_plains', seed, width: 64, height: 64, playerCount: 2 });
    const civs = aWest ? config.civs : [config.civs[1], config.civs[0]];
    const sim = playRts(registry, { map, seed, players: civs.map((civId, playerId) => ({
      playerId, civId, team: playerId, colorIndex: playerId, name: civId, isAI: true, aiDifficulty: config.difficulty,
    })) }, config, index, active);
    const a = sim.players.get(aWest ? 0 : 1)!;
    const b = sim.players.get(aWest ? 1 : 0)!;
    const ending = sim.officialResult;
    const advantage = ending
      ? Number(ending.winnerTeam === a.team) - Number(ending.winnerTeam === b.team)
      : a.score - b.score;
    let aRemaining = 0, bRemaining = 0;
    for (const entity of sim.entities.roster.actors) {
      if (entity.hp <= 0 || entity.action === 'dead' || registry.getEntity(entity.defId).kind !== 'unit') continue;
      if (entity.ownerId === a.playerId) aRemaining++;
      if (entity.ownerId === b.playerId) bRemaining++;
    }
    return { outcome: outcome(advantage, !ending), ticks: sim.tick, aRemaining, bRemaining,
      aGold: a.resources.gold, bGold: b.resources.gold };
  };
}
