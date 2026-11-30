import { readFileSync } from 'node:fs';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../packages/data/dist/index.js';
import { SimEngine } from '../../packages/sim/dist/index.js';

const [tape] = process.argv.slice(2);
if (!tape) throw new Error('Usage: replay-profile.mjs <command-tape.json>');
const { config, hashes, commandLog, sampleStart = 0 } = JSON.parse(readFileSync(tape, 'utf8'));
const engine = new SimEngine(new ContentRegistry([BASE_CONTENT_PACK]), config);
// All decisions, including the deputy's orders, are on the tape.
engine.aiControllers.clear();
engine.setAIController = () => {};
const orders = new Map(commandLog.map(({ tick, commands }) => [tick, commands]));
const samples = [];
const overThousand = [];
let minUnits = Infinity;
let maxUnits = 0;
let maxTick = 0;
let max = 0;

if (engine.computeStateHash() !== hashes[0]) throw new Error('Initial state differs from the tape');
while (engine.tick < hashes.length - 1) {
  const tick = engine.tick;
  const commands = orders.get(tick) ?? [];
  if (tick < sampleStart) {
    engine.step(commands);
  } else {
    const units = engine.entities.roster.units.length;
    minUnits = Math.min(minUnits, units);
    maxUnits = Math.max(maxUnits, units);
    const start = performance.now();
    engine.step(commands);
    const elapsed = performance.now() - start;
    samples.push(elapsed);
    if (units > 1_000) overThousand.push(elapsed);
    if (elapsed > max) { max = elapsed; maxTick = tick; }
  }
  engine.drainRenderEvents(-1);
  if (engine.computeStateHash() !== hashes[engine.tick]) {
    throw new Error(`TS state hash differs at boundary ${engine.tick}`);
  }
}

function stats(samples) {
  const count = samples.length;
  const mean = samples.reduce((sum, time) => sum + time, 0) / count;
  const overBudget = samples.filter(ms => ms > 12.5).length;
  samples.sort((a, b) => a - b);
  return { count, mean, workTps: 1000 / mean, p99: samples[Math.ceil(count * 0.99) - 1],
    max: samples.at(-1), overBudget };
}

if (!samples.length) throw new Error('The tape has no ticks in the sample window');
console.log(JSON.stringify({ window: [sampleStart, engine.tick], minUnits, maxUnits, maxTick,
  lastHash: engine.computeStateHash(), total: stats(samples),
  over1000: overThousand.length ? stats(overThousand) : undefined }));
