import { mkdir, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { launchBrowser } from './browser.mjs';
import { captureGroup } from './capture-group.mjs';
import { groups } from './cli.mjs';
import { installShaderQueryProbe } from './shader-query-probe.mjs';
import * as probes from './probes.mjs';

const { values } = parseArgs({ options: {
  url: { type: 'string', default: 'http://127.0.0.1:4173/' },
  out: { type: 'string', default: 'tools/qa-visual/out/gather-trace' },
  seconds: { type: 'string' }, 'order-at-tick': { type: 'string' },
  direct: { type: 'boolean' }, 'no-trace': { type: 'boolean' }, 'shader-events': { type: 'boolean' }, help: { type: 'boolean' },
} });
if (values.help) {
  console.log('node tools/qa-visual/gather-trace.mjs --url <production build> --out <directory> [--no-trace] [--direct] [--seconds 20] [--order-at-tick 284] [--shader-events]\n' +
    'Default mirrors the main → narrow → villager QA sweep. --direct starts at the villager check.\n' +
    '--seconds keeps every draw interval in a single longer capture and samples the clicked worker every 200 ms.\n' +
    '--order-at-tick waits for this observed simulation tick just before the real right-click.\n' +
    '--shader-events records WebGL reflection calls taking over 3 ms, their shaders and caller stacks.\n' +
    'Import trace.json.gz into Chrome Performance. The Timings track marks the measured window and its slowest frames.');
} else {
  await run();
}

async function run() {
  const out = resolve(values.out), traced = !values['no-trace'];
  const seconds = values.seconds === undefined ? undefined : Number(values.seconds);
  if (seconds !== undefined && !(Number.isFinite(seconds) && seconds >= 1)) throw new Error('--seconds must be at least 1');
  const orderAtTick = values['order-at-tick'] === undefined ? undefined : Number(values['order-at-tick']);
  if (orderAtTick !== undefined && !(Number.isSafeInteger(orderAtTick) && orderAtTick >= 0)) {
    throw new Error('--order-at-tick must be a nonnegative integer');
  }
  await mkdir(out, { recursive: true });
  const browser = await launchBrowser();
  const only = values.direct ? ['villager'] : ['main', 'narrow', 'villager'];
  const [group] = groups({ only, scenarios: only, extras: [] }, values.url);
  const report = { browser: browser.description, checks: [], only, traced, seconds, orderAtTick };
  const beforeGather = orderAtTick === undefined ? undefined : async page => {
    report.tickAtDispatch = await page.evaluate(async target => {
      const battlefield = window.__empireQaBattlefield;
      let tick = battlefield.snapshot.tick, lastAdvance = performance.now();
      while (tick < target) {
        await new Promise(requestAnimationFrame);
        if (battlefield.snapshot.tick > tick) lastAdvance = performance.now();
        else if (performance.now() - lastAdvance > 20000) throw new Error('Simulation stalled before gather tick ' + target);
        tick = battlefield.snapshot.tick;
      }
      return tick;
    }, orderAtTick, Math.min(2147483647, orderAtTick * 100 + 30000));
  };
  let stopTrace, workerId;
  try {
    await captureGroup(browser, group, report, out, {
      ...probes,
      async installProbes(page) {
        await probes.installProbes(page);
        if (values['shader-events']) await page.addInitScript(installShaderQueryProbe);
      },
      async showScenario(page, state, previousState) {
        if (traced) {
          stopTrace = await browser.startTrace();
          await page.evaluate(() => { performance.mark('empire.gather.input'); });
        }
        if (values['shader-events']) await page.evaluate(() => window.__empireQaShaderQueries.begin());
        let evidence;
        try { evidence = await probes.showScenario(page, state, previousState, beforeGather); }
        catch (error) {
          if (values['shader-events']) report.shaderQueries = await page.evaluate(() => window.__empireQaShaderQueries.read());
          throw error;
        }
        workerId = evidence.gather.worker;
        if (traced) await page.evaluate(() => { performance.mark('empire.gather.confirmed'); });
        return evidence;
      },
      async measure(page, state) {
        const diagnostic = state === 'villager' && seconds ? { windowMs: seconds * 1000, workerId } : undefined;
        let metrics;
        try { metrics = await probes.measure(page, state, diagnostic); }
        finally {
          if (state === 'villager' && values['shader-events']) report.shaderQueries = await page.evaluate(() => window.__empireQaShaderQueries.read());
        }
        if (state !== 'villager' || !metrics.frameTimesMs?.length) return metrics;
        // Frame times are captured by the ordinary QA draw probe. Build the trace
        // annotations afterwards so even the diagnosed worst frame has no extra work.
        let start = metrics.firstFrameTimestampMs;
        const intervals = metrics.frameTimesMs.map((duration, index) => {
          const frame = { index, start, end: start + duration, duration };
          start = frame.end;
          return frame;
        });
        report.slowestFrames = intervals.toSorted((a, b) => b.duration - a.duration).slice(0, 5);
        report.environment = await page.evaluate(({ traced, first, last, slowest }) => {
          const gl = window.__empireQaGameContext, ext = gl.getExtension('WEBGL_debug_renderer_info');
          const seed = window.__empireQaBattlefield.map.seed;
          const bundles = Array.from(document.querySelectorAll('script[type="module"][src]'), s => s.src);
          if (traced) {
            performance.measure('empire.gather.measured', { start: first, end: last });
            for (const f of slowest) {
              performance.measure('empire.gather.frame.' + f.index, { start: f.start, end: f.end });
            }
          }
          const clock = traced ? performance.mark('empire.gather.clock').startTime : undefined;
          return { seed, bundles, gpu: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null, clockMs: clock };
        }, { traced, first: intervals[0].start, last: intervals.at(-1).end, slowest: report.slowestFrames });
        return metrics;
      },
    });
  } finally {
    try {
      await writeFile(join(out, 'report.json'), JSON.stringify(report, null, 2) + '\n');
      if (stopTrace) await stopTrace(join(out, 'trace.json.gz'));
    } finally { await browser.close(); }
  }
  const row = report.checks.at(-1), m = row?.metrics;
  console.log(row?.status, 'villager', '1% Low', m?.onePercentLowFps, 'FPS, P99', m?.p99FrameMs,
    'ms, longest', m?.maxFrameMs, 'ms.', join(out, 'report.json'));
  if (report.checks.some(row => !row.ok)) {
    console.error(report.checks.flatMap(row => [...row.failures, ...row.issues]));
    process.exitCode = 1;
  }
}
