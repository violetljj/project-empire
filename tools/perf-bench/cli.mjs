import { mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
import { cpus, platform, release } from 'node:os';
import { setTimeout as delay } from 'node:timers/promises';
import { parseArgs } from 'node:util';
import { withBrowser } from './browser.mjs';
import { serveBuild } from './build-server.mjs';
import { installPage } from './page.mjs';
import { createFrameTelemetry } from './telemetry.mjs';
import { coldWorkFailure, markdown, summarize } from './report.mjs';
import { checkpoint, checkHashes, civs, opening, replayCommands, schedule, viewport } from './scenario.mjs';

const usage = `node tools/perf-bench/cli.mjs [--url http://127.0.0.1:5173/ | --build DIR]
  [--compare-url URL | --compare-build DIR] [--alternate]
  [--seconds 15] [--runs 2] [--view static|pan|zoom|combat] [--fog full|normal]
  [--speed 1|4] [--strict-shaders]
  [--browser chrome|edge-app] [--compare-browser chrome|edge-app] [--expected-hash INTEGER]
  Runs are per target. Use --seconds 60 --runs 5 --alternate for five A/B pairs.`;

function options(args) {
  const result = parseArgs({ args, options: {
    url: { type: 'string' }, build: { type: 'string' },
    'compare-url': { type: 'string' }, 'compare-build': { type: 'string' },
    seconds: { type: 'string', default: '15' }, runs: { type: 'string', default: '2' },
    view: { type: 'string', default: 'static' }, fog: { type: 'string', default: 'full' },
    speed: { type: 'string', default: '1' }, 'strict-shaders': { type: 'boolean', default: false },
    browser: { type: 'string', default: 'chrome' }, 'compare-browser': { type: 'string' },
    'expected-hash': { type: 'string' }, alternate: { type: 'boolean' }, help: { type: 'boolean', short: 'h' },
  } }).values;
  if (result.help) return { help: true };
  const seconds = Number(result.seconds), runs = Number(result.runs);
  if (!Number.isInteger(seconds) || seconds < 1 || seconds > 600 ||
      !Number.isInteger(runs) || runs < 1 || runs > 20) throw new Error('Expected seconds 1–600 and runs 1–20');
  if (!['static', 'pan', 'zoom', 'combat'].includes(result.view) || !['full', 'normal'].includes(result.fog)) {
    throw new Error('Invalid --view or --fog');
  }
  if (!['1', '4'].includes(result.speed)) throw new Error('Expected --speed 1 or 4');
  const a = { url: result.url, build: result.build, browser: result.browser, label: 'A' };
  if (!a.url && !a.build) a.url = 'http://127.0.0.1:5173/';
  const b = { url: result['compare-url'], build: result['compare-build'], browser: result['compare-browser'] ?? a.browser, label: 'B' };
  if (!b.url && !b.build && result['compare-browser']) {
    b.url = a.url;
    b.build = a.build;
  }
  const targets = b.url || b.build ? [a, b] : [a];
  if (result.alternate && targets.length !== 2) throw new Error('--alternate requires a B target');
  for (const target of targets) {
    if (target.url && target.build) throw new Error('Choose either URL or build directory per target');
    if (!['chrome', 'edge-app'].includes(target.browser)) throw new Error('Expected chrome or edge-app');
    if (target.url && !['http:', 'https:'].includes(new URL(target.url).protocol)) throw new Error('Expected an HTTP(S) URL');
  }
  const expectedHash = result['expected-hash'] === undefined ? undefined : Number(result['expected-hash']);
  if (expectedHash !== undefined && (!Number.isInteger(expectedHash) || expectedHash < 0 || expectedHash > 0xffffffff)) {
    throw new Error('Invalid --expected-hash');
  }
  return { seconds, runs, targets, expectedHash, alternate: !!result.alternate, view: result.view, fog: result.fog,
    speed: Number(result.speed), strictShaders: result['strict-shaders'] };
}

async function ready(page, id) {
  const deadline = performance.now() + 240_000;
  let state, reportedTick = 0;
  while (performance.now() < deadline) {
    if (page.faults.length) throw new Error(page.faults.join('\n'));
    state = await page.evaluate(() => globalThis.__empirePerf?.status());
    if (state?.errors?.length) throw new Error(state.errors.join('\n'));
    if (state?.ready) return state.checkpoint;
    if (state?.simTick >= reportedTick + 3000) {
      reportedTick = state.simTick;
      console.log(`[${id}] fast-forwarded to tick ${reportedTick}; presented tick ${state.presented ?? 'pending'}`);
    }
    await delay(500);
  }
  throw new Error(`Timed out reaching the rendered checkpoint: ${JSON.stringify(state)}; probes: ${[...page.patched.keys()]}`);
}

async function readPayload(page, bytes) {
  const chunks = [];
  const chunkSize = 128 * 1024;
  for (let offset = 0; offset < bytes; offset += chunkSize) {
    chunks.push(await page.evaluate(([start, size]) => globalThis.__empirePerf.payload.slice(start, start + size),
      [offset, chunkSize]));
  }
  await page.evaluate(() => { delete globalThis.__empirePerf.payload; });
  return chunks.join('');
}

async function collect(target, config, out) {
  const id = `${target.label}-${String(target.run).padStart(2, '0')}`;
  const url = new URL(target.url);
  url.searchParams.delete('scenario');
  url.searchParams.set('play', '1');
  return withBrowser(target.browser, async (page, browser) => {
    console.log(`[${id}] ${browser.product} · ${url.href}`);
    await page.navigate(url.href, installPage,
      { opening, replayCommands, checkpoint, view: config.view, fog: config.fog, speed: config.speed }, createFrameTelemetry);
    const state = await ready(page, id);
    if (state.width !== 96 || state.height !== 96 || state.viewer !== (config.fog === 'full' ? -1 : 0) ||
        JSON.stringify(state.players) !== JSON.stringify(civs) || !Number.isInteger(state.stateHash)) {
      throw new Error(`Unexpected checkpoint: ${JSON.stringify(state)}`);
    }
    if (config.expectedHash !== undefined && state.stateHash !== config.expectedHash) {
      throw new Error(`Tick ${checkpoint} stateHash ${state.stateHash} differs from expected ${config.expectedHash}`);
    }
    for (const kind of ['main', 'worker', 'three']) {
      if (!page.patched.has(kind)) throw new Error(`Could not instrument ${kind} for ${target.url}`);
    }
    console.log(`[${id}] tick ${checkpoint} hash ${state.stateHash}; draining model and shader queues`);
    const warmup = await page.evaluate(() => globalThis.__empirePerf.warm(), null, 140_000);
    if (warmup.canvas[0] !== viewport.width || warmup.canvas[1] !== viewport.height || warmup.tier !== 2) {
      throw new Error(`Expected native 1920×1009 R2 output: ${JSON.stringify(warmup)}`);
    }
    console.log(`[${id}] warmed ${warmup.programCount} programs; capturing checkpoint PNG`);
    const pngLength = await page.evaluate(async () => {
      const probe = globalThis.__empirePerf;
      const canvas = await probe.picture();
      const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
      if (!blob?.size) throw new Error('Could not encode the checkpoint PNG');
      const reader = new FileReader();
      probe.payload = await new Promise((resolve, reject) => {
        reader.onload = () => resolve(String(reader.result).split(',')[1]);
        reader.onerror = () => reject(reader.error);
        reader.readAsDataURL(blob);
      });
      return probe.payload.length;
    }, null, 25_000);
    const png = Buffer.from(await readPayload(page, pngLength), 'base64');
    if (png.readUInt32BE(16) !== viewport.width || png.readUInt32BE(20) !== viewport.height) {
      throw new Error('Checkpoint PNG did not match the benchmark viewport');
    }
    await writeFile(join(out, id + '.png'), png);
    console.log(`[${id}] sampling ${config.seconds}s at ${config.speed}×`);
    const sampleLength = await page.evaluate(async ([seconds, speed]) => {
      const probe = globalThis.__empirePerf;
      probe.payload = JSON.stringify(await probe.measure(seconds, speed));
      return probe.payload.length;
    }, [config.seconds, config.speed], (config.seconds + 15) * 1000);
    const result = JSON.parse(await readPayload(page, sampleLength));
    if (page.faults.length) throw new Error(page.faults.join('\n'));
    return { ...result, id, label: target.label, url: url.href, browser, checkpoint: state, warmup,
      probes: Object.fromEntries(page.patched), summary: summarize(result) };
  });
}

async function main() {
  const config = options(process.argv.slice(2));
  if (config.help) { console.log(usage); return; }
  const out = fileURLToPath(new URL(`out/${new Date().toISOString().replace(/[:.]/g, '-')}-${process.pid}/`, import.meta.url));
  await mkdir(out, { recursive: true });
  const save = (file, value) => writeFile(join(out, file), JSON.stringify(value, null, 2) + '\n');
  await save('protocol.json', { config, checkpoint, opening, replayCommands, viewport,
    host: { os: platform(), release: release(), cpu: cpus()[0]?.model, logicalCpus: cpus().length, node: process.version } });
  const servers = [], runs = [], knownHashes = new Map();
  async function saveSummary() {
    await writeFile(join(out, 'summary.md'), markdown(runs, config));
    await save('summary.json', runs.map(({ id, label, checkpoint, endTick, speed, hashChecks, accepted, summary }) =>
      ({ id, label, checkpoint, endTick, speed, hashChecks, accepted, ...summary })));
  }
  try {
    for (const target of config.targets) if (target.build) {
      const server = await serveBuild(target.build);
      servers.push(server);
      target.url = server.url;
    }
    for (const target of schedule(config.targets, config.runs, config.alternate)) {
      const result = await collect(target, config, out);
      const failed = coldWorkFailure(result.coldWork, config.strictShaders);
      result.accepted = !failed;
      await save(result.id + '.json', result);
      if (failed) {
        runs.push(result);
        await saveSummary();
        throw new Error(`[${result.id}] ${failed}. Diagnostics: ${out}`);
      }
      const first = runs[0];
      if (first) {
        result.hashChecks = checkHashes(knownHashes, result.hashes);
        for (const field of ['gpu', 'quality', 'tier']) if (first.warmup[field] !== result.warmup[field]) {
          throw new Error(`Comparison environment changed: ${field}`);
        }
        if (JSON.stringify(first.warmup.origin) !== JSON.stringify(result.warmup.origin)) {
          throw new Error('Camera checkpoint differs from the first run');
        }
        await save(result.id + '.json', result);
      }
      for (const [tick, hash] of result.hashes) knownHashes.set(tick, hash);
      runs.push(result);
      console.log(`[${result.id}] ${result.frames.length} frames, ${result.ticks.length} ticks, ${result.gpuQueries.disjoint} disjoint` +
        (result.hashChecks ? `, ${result.hashChecks} shared tick hashes match` : ''));
    }
    await saveSummary();
    console.log(`Results: ${out}`);
  } finally {
    await Promise.all(servers.map(server => server.close()));
  }
}

main().catch(error => { console.error('[perf-bench]', error.message); process.exitCode = 1; });
