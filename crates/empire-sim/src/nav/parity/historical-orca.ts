// Run with pnpm exec tsx --tsconfig tools/sim-profile/tsconfig.json <this file> <out> [ticks].
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { performance } from 'node:perf_hooks';
import { ReplayDocumentSchema, type Vec2i } from '@empire/contracts';
import { SpatialHashGrid } from '@empire/math';
import { createWorkload } from '../../../../../tools/sim-profile/src/scenarios.js';
import { OrcaSolver, type OrcaAgent } from '../../../../../packages/sim/src/nav/orca.js';

type AgentRow = [id: number, x: number, y: number, vx: number, vy: number, radius: number,
  speed: number, moving: boolean, layer: number | null];
type RequestRow = [id: number, preferred: Vec2i, actual: Vec2i];
interface Frame {
  agents: AgentRow[];
  requests: RequestRow[];
  maxSpeed: number;
  maxRadius: number;
}
interface Sample {
  tick: number;
  population: number;
  frames: Frame[];
}

const baseBegin = OrcaSolver.prototype.beginFrame;
const baseSolve = OrcaSolver.prototype.solve;

function tape(id: 'blackwood' | 'six-kingdoms', count: number, fixture: ReturnType<typeof ReplayDocumentSchema.parse>): Sample[] {
  const { engine, start, end, commands } = createWorkload(id, fixture);
  while (engine.tick < start) {
    engine.step(commands.get(engine.tick));
    if (engine.tick % 160 === 0) engine.drainRenderEvents(-1);
  }
  const samples: Sample[] = [];
  let frames: Frame[] = [];
  let bySolver = new WeakMap<OrcaSolver, Frame>();
  OrcaSolver.prototype.beginFrame = function (agents, maxSpeed, maxRadius, indexed) {
    baseBegin.call(this, agents, maxSpeed, maxRadius, indexed);
    const ordered = [...agents.values()];
    const frame = {
      agents: ordered.map((a): AgentRow => [a.id, a.x, a.y, a.vx, a.vy, a.radius, a.speed, a.moving, a.layer ?? null]),
      requests: [],
      maxSpeed: maxSpeed ?? ordered.reduce((best, a) => Math.max(best, a.speed), 0),
      maxRadius: maxRadius ?? ordered.reduce((best, a) => Math.max(best, a.radius), 0),
    };
    bySolver.set(this, frame);
    frames.push(frame);
  };
  OrcaSolver.prototype.solve = function (a, goal, spatial, agents, contacts) {
    const v = baseSolve.call(this, a, goal, spatial, agents, contacts);
    bySolver.get(this)?.requests.push([a.id, { ...goal }, { ...v }]);
    return v;
  };
  try {
    while (engine.tick < Math.min(start + count, end)) {
      frames = [];
      bySolver = new WeakMap();
      const sample = { tick: engine.tick, population: engine.entities.roster.units.length, frames };
      engine.step(commands.get(engine.tick));
      samples.push(sample);
    }
  } finally {
    OrcaSolver.prototype.beginFrame = baseBegin;
    OrcaSolver.prototype.solve = baseSolve;
  }
  return samples;
}

function replay(samples: Sample[], warmup: number) {
  const grid = new SpatialHashGrid(4000);
  const solvers = [new OrcaSolver(), new OrcaSolver()];
  const agents = new Map<number, OrcaAgent>();
  const buffer = new Map<number, OrcaAgent>();
  const times: number[] = [];
  let verified = 0;
  for (const [i, sample] of samples.entries()) {
    const then = performance.now();
    for (const [slot, frame] of sample.frames.entries()) {
      const solver = solvers[slot] ??= new OrcaSolver();
      grid.clear();
      agents.clear();
      for (const [id, x, y, vx, vy, radius, speed, moving, layer] of frame.agents) {
        const current = buffer.get(id) ?? { id, x, y, vx, vy, radius, speed, moving };
        Object.assign(current, { x, y, vx, vy, radius, speed, moving, layer: layer ?? undefined });
        buffer.set(id, current);
        agents.set(id, current);
        grid.insertOrUpdate(id, x, y);
      }
      solver.beginFrame(agents, frame.maxSpeed, frame.maxRadius);
      for (const [id, preferred, expected] of frame.requests) {
        const agent = agents.get(id);
        if (!agent) throw new Error('Captured request is missing its agent');
        const v = solver.solve(agent, preferred, grid, agents);
        if (v.x !== expected.x || v.y !== expected.y) {
          throw new Error('Replay input mismatch at tick ' + sample.tick + ', entity ' + id);
        }
        verified++;
      }
    }
    if (i >= warmup) times.push(performance.now() - then);
  }
  times.sort((a, b) => a - b);
  const mean = times.reduce((sum, x) => sum + x, 0) / times.length;
  return {
    verified, mean_ms: mean, capacity_tps: 1000 / mean, p99_ms: times[Math.ceil(times.length * 0.99) - 1],
    max_ms: times.at(-1), over_budget: times.filter(x => x > 12.5).length,
  };
}

const output = process.argv[2];
const count = Number(process.argv[3] ?? '400');
const warmup = 60;
if (!output || !Number.isInteger(count) || count <= warmup) throw new Error('Output and more than 60 ticks required');
const fixture = ReplayDocumentSchema.parse(JSON.parse(readFileSync(
  new URL('../../../../../empire-native/bench/fixtures/forest-t7180.replay.json', import.meta.url), 'utf8',
)));
const results = (['blackwood', 'six-kingdoms'] as const).map(id => {
  const samples = tape(id, count, fixture);
  const ts = replay(samples, warmup);
  console.log(JSON.stringify({ id, ticks: samples.length, warmup, ts }));
  return { id, warmup, ts, samples };
});
mkdirSync(dirname(output), { recursive: true });
writeFileSync(output, JSON.stringify(results) + '\n');
