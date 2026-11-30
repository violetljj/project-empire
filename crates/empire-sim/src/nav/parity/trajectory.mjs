// Export TS inputs and per-tick movement traces for an otherwise unchanged sandbox.
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/dist/index.js';
import { StateHasher } from '../../../../../packages/math/dist/index.js';
import { createSandboxScenario, SimEngine } from '../../../../../packages/sim/dist/index.js';

const [output, scenarioId = 'slope_march', limit = '600', mode = 'movement'] = process.argv.slice(2);
const ticks = Number(limit);
if (!output || !['slope_march', 'siege_battle'].includes(scenarioId)
    || !Number.isInteger(ticks) || ticks <= 0 || !['movement', 'full'].includes(mode)) {
  throw new Error('Usage: node trajectory.mjs output.json slope_march|siege_battle [ticks] [movement|full]');
}
const seed = 230001;
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const scenario = createSandboxScenario(scenarioId, registry, seed);
const config = {
  seed, map: scenario.map, players: scenario.players, initialDebugFlags: scenario.initialDebugFlags,
  revealMode: 'visible', seasonsEnabled: false,
};
const engine = new SimEngine(registry, config);
if (mode === 'movement') {
  const pipeline = engine.pipeline;
  pipeline.step = () => {
    pipeline.movement.tick = engine.tick;
    pipeline.movement.mobile = engine.entities.roster.mobile;
    engine.state.motion.step(pipeline.movement);
  };
}
const rows = [];
const motionDigests = [];
function record() {
  const mobile = engine.entities.roster.mobile;
  rows.push(mobile.map(e => [e.id, e.x, e.y, e.z, e.facingMilliDeg, e.action,
    e.waypoints.length, e.waypoints[0]?.x ?? null, e.waypoints[0]?.y ?? null]));
  motionDigests.push(mobile.map(e => {
    const h = new StateHasher();
    engine.state.motion.hashEntity(h, e, engine.state.march.orders.get(e.id));
    return [e.id, h.digest()];
  }));
}
record();
scenario.setup(engine);
record();
while (engine.tick < ticks) {
  engine.step();
  record();
}
const { commandLog } = engine.exportReplay();
if (!commandLog.some(row => row.commands.some(c => c.type === 'move' || c.type === 'attack_move'))) {
  throw new Error('The TS trajectory oracle must issue a movement command');
}
mkdirSync(dirname(output), { recursive: true });
writeFileSync(output, JSON.stringify({ scenarioId, mode, config, commandLog, rows, motionDigests }) + '\n');
console.log(scenarioId + ' ' + mode + ' ticks=' + ticks + ' commandBatches=' + commandLog.length);
