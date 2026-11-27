import { once } from 'node:events';
import { Worker } from 'node:worker_threads';

export async function runAudit(budget: number): Promise<string> {
  // Start the castle battles while the main thread loads the pack and the simulator.
  const castle = new Worker(new URL('./audit-matrix-worker.mjs', import.meta.url), { workerData: budget, execArgv: [] });
  try {
    const matrices = import('./audit-matrices.js');
    const battles = Promise.all([
      matrices.then(m => m.auditAgeMatrix('feudal', budget)),
      once(castle, 'message') as Promise<[string]>,
      matrices,
    ]).then(([feudal, [castleRows], m]) => m.matrixReport(budget, feudal, castleRows));
    const panels = await Promise.all([
      Promise.all([import('./audit-armor.js'), import('../../../packages/data/src/index.js')])
        .then(([m, data]) => m.auditArmor(data.BASE_CONTENT_PACK.entities)),
      import('./audit-roster.js').then(m => m.auditRoster()),
      battles,
      import('./audit-siege.js').then(m => m.auditSiege()),
      import('./audit-economy.js').then(m => m.auditEconomy()),
    ]);
    return ['# 基础内容包定量平衡审计', ...panels].join('\n\n');
  } finally {
    await castle.terminate();
  }
}
