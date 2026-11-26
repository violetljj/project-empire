import { describe, expect, it } from 'vitest';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/src/index.js';
import { generateStarterMap, SimEngine, StarterAIController } from '../../../packages/sim/src/index.js';
import { runEconomy } from '../src/economy.js';
import { runMatchups } from '../src/matchups.js';

describe('balance lab', () => {
  it('plays each pair in both seats and flags a declared counter that loses both rounds', () => {
    const pack = structuredClone(BASE_CONTENT_PACK);
    const militia = pack.entities.find(e => e.id === 'militia')!;
    const copy = structuredClone(militia);
    copy.id = 'lab_champion';
    copy.displayName = '校验重装兵';
    copy.tags.push('armored');
    copy.health!.maxHp = militia.health!.maxHp * 10;
    copy.combat!.weapons[0]!.damageByClass = { melee: 500 };
    militia.tags.push('anti_armored');
    pack.entities.push(copy);
    const r = new ContentRegistry([pack]);
    const report = runMatchups(r, [militia.id, copy.id], 1);
    expect(report).toContain(`| ${militia.displayName} | ${copy.displayName} | ${copy.displayName} |`);
    expect(report).toContain(`| ${copy.displayName} | ${militia.displayName} | ${copy.displayName} |`);
    expect(report).toContain('换边战绩 0 胜、2 负');
    expect(report).toContain('保底 1 名，超预算');
    expect(runMatchups(r, [militia.id, copy.id], 1)).toBe(report);
  });

  it('measures income separately from spending and leaves the uninstrumented end state intact', () => {
    const civ = BASE_CONTENT_PACK.civilizations[0]!;
    const r = new ContentRegistry([{ ...BASE_CONTENT_PACK, civilizations: [civ] }]);
    const ticks = 900;
    const map = generateStarterMap({ templateId: 'open_plains', seed: 1000, width: 64, height: 64, playerCount: 2 });
    const engine = new SimEngine(r, { seed: 1000, map, players: [
      { playerId: 0, team: 0, colorIndex: 0, name: civ.displayName, civId: civ.id, isAI: true, aiDifficulty: 'standard' },
    ] });
    engine.setAIController(0, new StarterAIController('standard', r));
    let deposited = 0;
    for (let tick = 0; tick < ticks; tick++) {
      // Independent counter for this early opening, which has neither relics nor trade.
      const loads = [...engine.entities.values()].filter(e => e.ownerId === 0 && e.carryAmount > 0)
        .map(e => ({ worker: e, amount: e.carryAmount, resource: e.carryType }));
      engine.step();
      for (const { worker, amount, resource } of loads) {
        if (worker.carryAmount === 0 && worker.carryType === resource) deposited += amount;
      }
    }
    const hash = engine.computeStateHash().toString(16).padStart(8, '0');
    const report = runEconomy(r, ticks);
    const row = report.split('\n').find(line => line.startsWith(`| ${civ.displayName} |`))!.split('|');
    expect(deposited).toBeGreaterThan(0);
    expect(Number(row[4])).toBe(deposited);
    expect(Number(row[6])).toBeLessThan(Number(row[3]) + deposited);
    expect(report).toContain(`0x${hash}`);
  });
});
