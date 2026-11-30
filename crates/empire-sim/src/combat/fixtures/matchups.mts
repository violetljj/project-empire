import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/src/index.js';
import { SimEngine } from '../../../../../packages/sim/src/engine.js';
import { MATCHUP_TICK_LIMIT, simulateMatchups } from '../../../../../tools/balance-lab/src/matchups.js';
import type { SimCommand } from '../../../../../packages/contracts/src/index.js';

const defaults = 'militia,spearman,archer,skirmisher,knight,imperial_camel';
const units = (process.argv[2] ?? defaults).split(',');
const directory = resolve(process.argv[3] ??
  fileURLToPath(new URL('../../../../../tools/sim-parity/out', import.meta.url)));
const originalStep = SimEngine.prototype.step;
const rounds: Array<{ engine: SimEngine; orders: readonly SimCommand[] }> = [];

// Capture the production lab's actual setup and commands without duplicating its line-up.
SimEngine.prototype.step = function (commands = []) {
  if (this.tick === 0) rounds.push({ engine: this, orders: commands });
  return originalStep.call(this, commands);
};

try {
  const source = new ContentRegistry([BASE_CONTENT_PACK]);
  const results = simulateMatchups(source, units, 1000).rounds;
  const neutral = rounds[0]!.engine.registry;
  const registry = {
    packIds: ['matchup_lab'],
    entities: [...neutral.entities.values()],
    civilizations: [...neutral.civilizations.values()],
    mapTemplates: [],
  };
  const fixtures = rounds.map(({ engine, orders }, index) => ({
    config: {
      map: engine.map,
      seed: engine.map.seed,
      retainHistory: false,
      players: [...engine.players.values()].map(({ playerId, civId, team, colorIndex }) => ({
        playerId, civId, team, colorIndex, name: String(playerId), isAI: false,
      })),
    },
    orders,
    units: [results[index]!.west.def.id, results[index]!.east.def.id],
    outcome: {
      ticks: results[index]!.ticks,
      hp: [0, 1].map(side => [...engine.entities.values()].reduce(
        (sum, unit) => sum + (unit.ownerId === side ? unit.hp : 0), 0)),
      remaining: [results[index]!.westRemaining, results[index]!.eastRemaining],
      winner: results[index]!.winner?.def.id ?? null,
    },
  }));
  mkdirSync(directory, { recursive: true });
  writeFileSync(resolve(directory, 'combat-matchups.json'),
    `${JSON.stringify({ registry, fixtures, tickLimit: MATCHUP_TICK_LIMIT })}\n`);
  console.log(JSON.stringify({ rounds: fixtures.length }));
} finally {
  SimEngine.prototype.step = originalStep;
}
