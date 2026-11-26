import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, generateStarterMap } from '@empire/sim';

function parseArg(flag: string, fallback: number): number {
  const idx = process.argv.indexOf(flag);
  if (idx >= 0 && process.argv[idx + 1]) {
    const n = Number(process.argv[idx + 1]);
    if (Number.isFinite(n) && n > 0) return Math.floor(n);
  }
  return fallback;
}

const matches = parseArg('--matches', 2);
const ticks = parseArg('--ticks', 600);
const civIds = ['aegis_kingdom', 'steppe_khanate', 'xuanyao_dynasty', 'crescent_sultanate'];

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function runOnce(seed: number, civA: string, civB: string, totalTicks: number) {
  const map = generateStarterMap({
    templateId: 'open_plains',
    seed,
    width: 64,
    height: 64,
    playerCount: 2,
  });
  const engine = new SimEngine(registry, {
    seed,
    map,
    players: [
      {
        playerId: 0,
        name: `AI_${civA}`,
        civId: civA,
        team: 0,
        colorIndex: 0,
        isAI: true,
        aiDifficulty: 'standard',
      },
      {
        playerId: 1,
        name: `AI_${civB}`,
        civId: civB,
        team: 1,
        colorIndex: 1,
        isAI: true,
        aiDifficulty: 'standard',
      },
    ],
  });

  const t0 = performance.now();
  for (let i = 0; i < totalTicks; i++) {
    engine.step();
  }
  const elapsedMs = performance.now() - t0;
  return {
    hash: engine.computeStateHash(),
    elapsedMs,
    players: Array.from(engine.players.values()).map((p) => ({
      civId: p.civId,
      pop: p.population,
      popCap: p.populationCap,
      res: p.resources,
      score: p.score,
    })),
  };
}

console.log(`[sim-arena] Running ${matches} deterministic AI matches x ${ticks} ticks...`);
let allPassed = true;

for (let m = 0; m < matches; m++) {
  const seed = 1000 + m * 97;
  const civA = civIds[(m * 2) % civIds.length]!;
  const civB = civIds[(m * 2 + 1) % civIds.length]!;

  const run1 = runOnce(seed, civA, civB, ticks);
  const run2 = runOnce(seed, civA, civB, ticks);

  const deterministic = run1.hash === run2.hash;
  if (!deterministic) allPassed = false;

  const tps = Math.round((ticks / Math.max(1, run1.elapsedMs)) * 1000);
  console.log(
    `  Match #${m + 1} (${civA} vs ${civB}, seed=${seed}): ` +
      `hash=0x${run1.hash.toString(16).padStart(8, '0')} ` +
      `${deterministic ? 'OK [100% DETERMINISTIC]' : 'FAIL [DESYNC!]'} ` +
      `| ${run1.elapsedMs.toFixed(1)}ms (${tps} ticks/s)`,
  );
  for (const p of run1.players) {
    console.log(
      `    - ${p.civId}: pop=${p.pop}/${p.popCap}, F=${p.res.food} W=${p.res.wood} G=${p.res.gold} S=${p.res.stone}, score=${p.score}`,
    );
  }
}

if (!allPassed) {
  console.error('[sim-arena] FAILED: Determinism check failed.');
  process.exit(1);
}
console.log('[sim-arena] ALL DETERMINISM CHECKS PASSED.');
