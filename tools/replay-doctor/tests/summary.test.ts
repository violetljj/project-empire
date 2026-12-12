import { expect, it } from 'vitest';
import type { ReplayDocument } from '../../../packages/contracts/dist/index.js';
import { summarizeReplay } from '../src/summary.js';

const doc: ReplayDocument = {
  formatVersion: 1, seed: 7, packIds: ['custom'], mapTemplateId: 'custom_map', mapSizeTiles: 64,
  players: [0, 1].map(id => ({
    playerId: id, team: id, name: 'Seat ' + id, civId: 'test', colorIndex: id, isAI: id === 1,
  })),
  commandLog: [], checksums: [],
};

it('measures command density through the last covered tick and keeps silent players in the report', () => {
  const report = summarizeReplay({
    ...doc, checksums: [{ tick: 1199, stateHash: 123 }],
    commandLog: [
      { tick: 200, commands: [{ type: 'adopt_doctrine', doctrineId: 'civic', playerId: 0 }] },
      { tick: 0, commands: [{ type: 'set_economic_policy', policyId: 'farm', playerId: 0 }] },
      { tick: 200, commands: [{ type: 'advance_age', buildingId: 5, targetAge: 'feudal', playerId: 0 }] },
    ],
  });
  expect(report).toContain('| 3 | 3.00 | 49.95 秒（tick 201–1199）');
  expect(report).toContain('| 0 | 0.00 | 60 秒（tick 0–1199）');
  expect(report).toContain('adopt_doctrine × 1');
  expect(report).toContain('| 0 | 0 | P0 | 经济政策 farm |\n| 200 | 10 | P0 | 采纳信条 civic |\n| 200 | 10 | P0 | 升代 feudal（队列） |');
});

it('handles empty coverage, same-tick orders and a long opening gap without replaying the map', () => {
  expect(summarizeReplay(doc)).toContain('| 0 | — | — | — |');
  const order = { type: 'set_player_autopilot', enabled: true, playerId: 0 } as const;
  const report = summarizeReplay({ ...doc, commandLog: [{ tick: 20, commands: [order, order] }] });
  expect(report).toContain('1 秒（tick 0–19）');
  expect(report).toContain('set_player_autopilot × 2');
  expect(report).toContain('托管期间自动决策由回放重建');
});

it('includes the recorded quiet tail in APM and idle periods', () => {
  const report = summarizeReplay({ ...doc, finalTick: 1200,
    commandLog: [{ tick: 0, commands: [{ type: 'set_economic_policy', policyId: 'farm', playerId: 0 }] }],
    checksums: [{ tick: 100, stateHash: 0 }] });
  expect(report).toContain('| 1 | 1.00 | 59.95 秒（tick 1–1199）');
});
