import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, renameSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { MapSkeletonDefSchema } from '../../packages/contracts/src/skeleton.ts';
import { BASE_MAP_SKELETONS } from './skeletons.mjs';
import { previewDriver } from './driver.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const source = 'packages/data/src/packs/base/map-skeletons.ts';
const registry = 'crates/empire-client/src/host/registry.generated.json';

function run(command, args, options = {}) {
  const result = spawnSync(command, args, {
    cwd: root, windowsHide: true, encoding: 'utf8', stdio: ['pipe', 'pipe', 'inherit'], ...options,
  });
  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error(`${command} exited with ${result.status ?? result.signal}`);
  return result.stdout;
}

function parseOptions() {
  const { values } = parseArgs({
    options: {
      skeleton: { type: 'string' }, seats: { type: 'string' }, seeds: { type: 'string' },
      competitive: { type: 'boolean', default: false },
    },
  });
  const authored = BASE_MAP_SKELETONS.find(item => item.id === values.skeleton);
  if (!authored) throw new Error(`Choose --skeleton from: ${BASE_MAP_SKELETONS.map(item => item.id).join(', ')}`);
  const skeleton = MapSkeletonDefSchema.parse(authored);
  const seats = Number(values.seats);
  if (!skeleton.sizes.some(size => size.seats === seats)) {
    throw new Error(`${skeleton.id} supports --seats ${skeleton.sizes.map(size => size.seats).join(', ')}`);
  }
  const match = /^(-?\d+)(?:-(-?\d+))?$/.exec(values.seeds ?? '');
  if (!match) throw new Error('Expected --seeds 1-200 or a single integer seed');
  const [from, to] = [Number(match[1]), Number(match[2] ?? match[1])];
  if (!Number.isSafeInteger(from) || !Number.isSafeInteger(to) || from > to) {
    throw new Error('Seed bounds must be ordered safe integers');
  }
  return { skeleton, from, to, seats, competitive: values.competitive };
}

function main() {
  const options = parseOptions();
  const { skeleton, seats, competitive, from, to } = options;
  const driverStart = performance.now();
  const { bytes, cached, buildMs } = previewDriver(root, run);
  const ready = performance.now();
  const driverPreparationMs = Math.round(ready - driverStart);
  const folder = `${seats}p-${competitive ? 'competitive' : 'standard'}-${from}-${to}`;
  const out = join(root, 'tools/map-preview/out', encodeURIComponent(skeleton.id), folder);
  mkdirSync(out, { recursive: true });
  // Keep intermediates on the same volume so completed outputs can be published by rename.
  const scratch = mkdtempSync(join(out, '.batch-'));
  try {
    // Run the verified bytes even if a different checkout replaces the shared release executable.
    const executable = join(scratch, process.platform === 'win32' ? 'driver.exe' : 'driver');
    writeFileSync(executable, bytes, { mode: 0o755 });
    run(executable, [], { input: JSON.stringify({ ...options, registry: join(root, registry), scratch }) });
    const rows = JSON.parse(readFileSync(join(scratch, 'rows.json'), 'utf8'));
    const passed = rows.filter(row => row.passed).length;
    const firstAttempt = rows.filter(row => row.passed && row.attempts.length === 1).length;
    const sheets = Array.from({ length: Math.ceil(rows.length / 200) }, (_, index) =>
      rows.length <= 200 ? 'sheet.png' : `sheet-${String(index + 1).padStart(3, '0')}.png`);
    const name = skeleton.displayName;
    const size = skeleton.sizes.find(size => size.seats === seats).sizeTiles;
    const luckSites = Object.fromEntries(skeleton.sites.filter(site =>
      (!site.seatCounts || site.seatCounts.includes(seats)) && (site.candidates.length > 1 ||
        (site.pick && site.pick.min !== site.pick.max) || site.contents.some(item => item.count.min !== item.count.max)))
      .map(site => [site.id, site.kind]));
    writeFileSync(join(scratch, 'sheet-meta.json'), JSON.stringify({
      skeleton: skeleton.id, name, size, seats, competitive, sheets, luckSites,
    }));
    run('python', ['-B', 'tools/map-preview/sheet.py', scratch]);
    for (const sheet of sheets) renameSync(join(scratch, sheet), join(out, sheet));
    const batchMs = Math.round(performance.now() - ready);
    const report = {
      skeleton: skeleton.id, source, registry, seats, sizeTiles: size,
      minSpawnPathTiles: skeleton.minSpawnPathTiles, competitive, from, to, sheets,
      summary: {
        total: rows.length, passed, failed: rows.length - passed, firstAttempt,
        passRate: passed / rows.length, batchMs, driverPreparationMs, buildMs,
        elapsedToReportMs: Math.round(performance.now()), reusedDriver: cached,
      },
      seeds: rows,
    };
    writeFileSync(join(scratch, 'report.json'), JSON.stringify(report, null, 2) + '\n');
    renameSync(join(scratch, 'report.json'), join(out, 'report.json'));
    console.log(`${passed}/${rows.length} passed (${firstAttempt} on the first attempt); generation + sheets ${batchMs} ms; ` +
      `driver setup ${driverPreparationMs} ms (${cached ? 'reused' : 'Cargo'})\n${out}`);
    if (passed !== rows.length) process.exitCode = 2;
  } finally {
    rmSync(scratch, { recursive: true });
  }
  console.log(`Preview process elapsed ${Math.round(performance.now())} ms`);
}

try {
  main();
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
