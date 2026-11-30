import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { cpus } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { build } from 'esbuild';
import { launchBrowser } from '../../qa-visual/browser.mjs';
import { acquireLock, waitForQuiet } from '../../qa-visual/audit-hygiene.mjs';
import { serveBuild } from '../build-server.mjs';
import { distribution } from '../report.mjs';
import { comparePictures, writeSummary } from './report.mjs';

const source = dirname(fileURLToPath(import.meta.url));
const repo = resolve(source, '../../..');
const outRoot = join(repo, 'tools/perf-bench/out');
const defaultModes = ['gl', 'gpu', 'gpu-bundle'];
const decoder = ['draco_decoder.js', 'draco_decoder.wasm', 'draco_wasm_wrapper.js'];
const json = (file, value) => writeFile(file, JSON.stringify(value, null, 2) + '\n');
const digest = data => createHash('sha256').update(data).digest('hex');

function options() {
  const { values } = parseArgs({ options: {
    help: { type: 'boolean' }, out: { type: 'string' }, fixture: { type: 'string' },
    runs: { type: 'string', default: '3' }, seconds: { type: 'string', default: '8' },
    width: { type: 'string', default: '1920' }, height: { type: 'string', default: '1009' },
    modes: { type: 'string', default: defaultModes.join(',') },
  } });
  if (values.help) return null;
  const number = (name, min, max) => {
    const value = Number(values[name]);
    if (!Number.isInteger(value) || value < min || value > max) throw new Error(`--${name} must be ${min}–${max}`);
    return value;
  };
  const modes = values.modes.split(',');
  if (new Set(modes).size !== modes.length || modes.some(mode => !defaultModes.includes(mode))) {
    throw new Error(`--modes must contain unique choices from ${defaultModes.join(',')}`);
  }
  return { out: resolve(values.out ?? join(outRoot, `webgpu-${new Date().toISOString().replace(/[:.]/g, '-')}`)),
    fixture: values.fixture && resolve(values.fixture), modes, runs: number('runs', 1, 12),
    seconds: number('seconds', 2, 60), width: number('width', 480, 3840), height: number('height', 360, 2160) };
}

async function stage(config) {
  await mkdir(dirname(config.out), { recursive: true });
  await mkdir(config.out);
  const site = join(config.out, 'site');
  await mkdir(join(site, 'captures'), { recursive: true });
  const fixturePath = join(config.out, 'fixture.json');
  if (config.fixture) await copyFile(config.fixture, fixturePath);
  else execFileSync(process.execPath, ['--import', 'tsx', join(source, 'capture.ts'), fixturePath], {
    cwd: repo, stdio: 'inherit', env: { ...process.env, TSX_TSCONFIG_PATH: join(repo, 'tools/balance-lab/tsconfig.quick.json') },
  });
  const fixtureBytes = await readFile(fixturePath);
  const fixture = JSON.parse(fixtureBytes);
  const urls = [...new Set([...fixture.models.map(model => model.url), ...decoder.map(name => `/assets/draco/${name}`)])];
  // Freeze the GLBs once so concurrent asset work cannot differ by variant.
  const assets = await Promise.all(urls.map(async url => {
    if (!/^\/assets\/(?:models|draco)\/[\w/.-]+$/.test(url) || url.split('/').includes('..')) {
      throw new Error(`Unexpected fixture asset ${url}`);
    }
    const path = join(site, url.slice(1));
    const bytes = await readFile(join(repo, 'packages/client/public', url.slice(1)));
    await mkdir(dirname(path), { recursive: true });
    await writeFile(path, bytes);
    return [url, digest(bytes)];
  }));
  await writeFile(join(site, 'fixture.json'), fixtureBytes);
  await writeFile(join(site, 'index.html'), '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><link rel="icon" href="data:,"><style>body{margin:0;overflow:hidden}canvas{display:block}</style><body><script type="module" src="/renderer.js"></script>');
  await build({ absWorkingDir: repo, entryPoints: [join(source, 'renderer.mjs')], outfile: join(site, 'renderer.js'),
    nodePaths: [join(repo, 'packages/client/node_modules')], bundle: true, platform: 'browser', format: 'esm',
    target: 'es2023', legalComments: 'none' });
  const { scene, seed, tick, stateHash, players, path, origin, totalEntities, missing } = fixture;
  const protocol = { config, head: execFileSync('git', ['rev-parse', 'HEAD'], { cwd: repo, encoding: 'utf8' }).trim(),
    cpu: cpus()[0]?.model, node: process.version, fixture: { scene, seed, tick, stateHash, players, path, origin,
      totalEntities, captured: fixture.entities.length, models: fixture.models.length, missing, sha256: digest(fixtureBytes) },
    rendererSha256: digest(await readFile(join(site, 'renderer.js'))), assetSha256: Object.fromEntries(assets),
    shadowMap: 2048, shadowHz: 8 };
  await json(join(config.out, 'protocol.json'), protocol);
  return { site, protocol };
}

async function runVariant(url, config, mode, round) {
  const noise = await waitForQuiet({ limit: 0.20, timeoutMs: 25_000, sampleMs: 1000 });
  console.log(`[${round}] ${mode}: loading the frozen battlefield`);
  const browser = await launchBrowser();
  const issues = [], pictures = {};
  const run = { mode, round, browser: browser.description, ...noise, issues, pictures };
  try {
    const page = await browser.newPage(config.width, config.height);
    page.onIssue(issue => issues.push({ ...issue, stage: run.stage }));
    try {
      run.stage = 'loading';
      await page.goto(`${url}?mode=${mode}`);
      run.meta = await page.evaluate(async () => (await window.battlefield).meta, undefined, 90_000);
      run.stage = 'warmup';
      run.warmup = await page.evaluate(async () => (await window.battlefield).warm(), undefined, 120_000);
      run.stage = 'timed frames';
      run.frames = await page.evaluate(async seconds => (await window.battlefield).measure(seconds), config.seconds,
        (config.seconds + 30) * 1000);
      run.stage = 'GPU timestamps';
      run.gpu = await page.evaluate(async () => (await window.battlefield).measureGPU(), undefined, 120_000);
      run.stage = 'visual checks';
      if (round === 1) for (const [label, phase, shadows] of [['near', 0, true], ['far', 4, true], ['far-unlit', 4, false]]) {
        const result = await page.evaluate(async ([phase, shadows]) => (await window.battlefield).picture(phase, shadows), [phase, shadows]);
        const file = `${mode}-${label}.png`;
        await page.screenshot(join(config.out, 'site/captures', file));
        pictures[label] = { file, ...result };
      }
      if (!run.frames.some(frame => frame.shadowPasses) || run.frames.length < config.seconds * 5) {
        throw new Error('Too few rendered frames or shadow refreshes to compare');
      }
      if (mode === 'gpu-bundle' && !run.frames.some(frame => frame.bundleUses && !frame.bundleEncodes)) {
        throw new Error('The timed run did not reuse any WebGPU render bundles');
      }
      if (issues.length) throw new Error(`${issues.length} browser issues: ${issues.slice(0, 4).map(issue => issue.message).join('\n')}`);
    } finally { await page.close(); }
  } catch (error) {
    run.error = `${run.stage ?? 'browser setup'}: ${error.message}`;
  } finally {
    await browser.close();
    await json(join(config.out, `${mode}-${round}.json`), run);
  }
  if (run.error) console.error(`[${round}] ${mode}: ${run.error}`);
  else {
    const interval = distribution(run.frames.map(frame => frame.frameMs));
    console.log(`[${round}] ${mode}: ${run.frames.length} frames, interval P95/P99 ${interval.p95.toFixed(1)}/${interval.p99.toFixed(1)} ms`);
  }
  return run;
}

const config = options();
if (!config) {
  console.log('node tools/perf-bench/webgpu/cli.mjs [--fixture FILE] [--out NEW_DIR] [--runs 3] [--seconds 8] [--width 1920] [--height 1009] [--modes gl,gpu,gpu-bundle]');
} else {
  const { site, protocol } = await stage(config);
  const qaOut = join(repo, 'tools/qa-visual/out');
  await mkdir(qaOut, { recursive: true });
  const release = await acquireLock(join(qaOut, '.golden-audit.lock'), { tag: 'webgpu', timeoutMs: 120_000 });
  try {
    const server = await serveBuild(site);
    try {
      const runs = [];
      let pictures = [], comparison;
      for (let round = 1; round <= config.runs; round++) {
        for (let j = 0; j < config.modes.length; j++) {
          const mode = config.modes[(j + round - 1) % config.modes.length];
          runs.push(await runVariant(server.url, config, mode, round));
        }
        if (round === 1) pictures = await comparePictures(server.url, runs);
        comparison = await writeSummary(config.out, protocol, runs, pictures);
        if (!comparison.passed) break;
      }
      console.log(`WebGPU experiment: ${join(config.out, 'summary.md')}`);
      if (!comparison?.passed) process.exitCode = 1;
    } finally { await server.close(); }
  } finally { await release(); }
}
