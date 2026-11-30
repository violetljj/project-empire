// Paired TS input for tools/sim-parity/nav-profile.rs. Compile packages/sim before running.
import { performance } from 'node:perf_hooks';
import { SpatialHashGrid, StateHasher } from '../../../../../packages/math/dist/index.js';
import { NavGrid } from '../../../../../packages/sim/dist/nav/nav-grid.js';
import { OrcaSolver } from '../../../../../packages/sim/dist/nav/orca.js';
import { resolveContacts } from '../../../../../packages/sim/dist/nav/contact.js';
import { toward } from '../../../../../packages/sim/dist/nav/motion-recovery.js';
import { terrainVelocity } from '../../../../../packages/sim/dist/nav/yield-motion.js';

const units = Number(process.argv[2] ?? 2000);
const ticks = Number(process.argv[3] ?? 320);
const warmup = 60;
if (!(Number.isInteger(units) && units > 0 && units <= 2000 && Number.isInteger(ticks) && ticks > 0)) {
  throw new Error('Pass 1–2000 units and a positive sample count');
}
const width = 160, height = 116;
const nav = new NavGrid({
  formatVersion: 1, id: 'nav-perf', name: 'Navigation benchmark', templateId: 'fixture', seed: 0,
  width, height, elevation: Array(width * height).fill(0), terrain: Array(width * height).fill('grass'),
  placements: [], playerStarts: [], triggers: [],
});
for (const [y, h] of [[0, 40], [48, 16], [72, 44]]) nav.stampObstacle(78, y, 2, h, 1);
const profile = { mask: 1, radius: 300 };
const agents = new Map();
for (let i = 0; i < units; i++) {
  const column = Math.floor(i / 2) % 25;
  const row = Math.floor(i / 2 / 25);
  agents.set(i + 1, {
    id: i + 1, x: i % 2 === 0 ? 29_500 + column * 940 : 128_500 - column * 940,
    y: 35_700 + row * 930, vx: 0, vy: 0, radius: 300, speed: 132 + i % 11, moving: true, layer: 0,
  });
}
const grid = new SpatialHashGrid();
const solver = new OrcaSolver();
const velocities = new Map();
const contacts = new Map([...agents.keys()].map(id => [id, { radius: -1, ids: [] }]));
const samples = [];
const checksum = new StateHasher();

for (let tick = 0; tick < warmup + ticks; tick++) {
  const started = performance.now();
  grid.clear();
  velocities.clear();
  for (const a of agents.values()) grid.insertOrUpdate(a.id, a.x, a.y);
  solver.beginFrame(agents);
  for (const a of agents.values()) {
    const opening = Math.floor(a.id / 2 / 25) < 20 ? 43_500 : 67_500;
    const target = { x: a.id % 2 === 1 ? 125_000 : 33_000, y: opening + (a.id % 8 - 4) * 340 };
    const preferred = toward(a, target, a.speed);
    velocities.set(a.id, terrainVelocity(nav, a, solver.solve(a, preferred, grid, agents, contacts.get(a.id)), profile, preferred));
  }
  resolveContacts(agents, velocities, grid, 300, id => contacts.get(id));
  for (const a of agents.values()) {
    const v = velocities.get(a.id);
    a.vx = v.x;
    a.vy = v.y;
    a.x += v.x;
    a.y += v.y;
  }
  if (tick >= warmup) samples.push(performance.now() - started);
  for (const { x, y } of agents.values()) {
    checksum.writeInt(x);
    checksum.writeInt(y);
  }
}
const mean = samples.reduce((sum, t) => sum + t, 0) / ticks;
const late = samples.filter(t => t > 12.5).length;
samples.sort((a, b) => a - b);
const output = {
  units, warmup, samples: ticks, target_tps: 80, work_tps: (1000 / mean).toFixed(3), mean_ms: mean.toFixed(3),
  p99_ms: samples[Math.ceil(ticks * 0.99) - 1].toFixed(3), max_ms: samples[ticks - 1].toFixed(3),
  over_12_5ms: late, checksum: checksum.digest(),
};
console.log(Object.entries(output).map(([name, value]) => name + '=' + value).join(' '));
