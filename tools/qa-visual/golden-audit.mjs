import { mkdir, writeFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import { launchBrowser } from './browser.mjs';
import { frameEpicBattle } from './epic-battle.mjs';
import { summarizeFrameTimes } from './frame-timing.mjs';
import { installProbes, waitForGame } from './probes.mjs';
import { connectServer } from './server.mjs';

const scenes = ['main', 'golden_town', 'siege_battle', 'epic_late_war'];
const out = new URL('./out/', import.meta.url);
const screenshot = new URL('golden_town_1280x800.png', out);
const windowMs = 8000;

// Keep simulation time out of the asset-loading race. The shared epic probe
// already holds its own opening until the bridge camera has been framed.
function holdOpening() {
  if (!/^https?:$/.test(location.protocol)) return;
  localStorage.setItem('empire.game.preferences', JSON.stringify({
    graphicsQuality: 'high', edgeScroll: false, autosaveMinutes: 0,
  }));
  window.Worker = new Proxy(window.Worker, {
    construct(Target, args, newTarget) {
      const worker = Reflect.construct(Target, args, newTarget);
      if (!/\/sim\.worker(?:-[\w-]+)?\.(?:ts|js)$/.test(new URL(args[0], document.baseURI).pathname)) return worker;
      const send = worker.postMessage.bind(worker);
      let held = false;
      worker.postMessage = (message, ...rest) => {
        if (message.type === 'init' || message.type === 'init_scenario') {
          send({ ...message, seed: 202611 }, ...rest);
          held = message.scenarioId !== 'epic_late_war';
          if (held) {
            send({ type: 'set_speed', speed: 0 });
            window.__resumeGoldenAudit = () => { held = false; send({ type: 'set_speed', speed: 1 }); };
          }
        } else if (!(held && message.type === 'set_speed' && message.speed > 0)) {
          send(message, ...rest);
        }
      };
      return worker;
    },
  });
}

// Count submissions on the game canvas only. The first/last display frames
// may be partial; use only the intervening complete frames for draws/frame.
async function sampleLiveFrames(duration) {
  const gl = window.__empireQaGameContext;
  const battle = window.__empireQaBattlefield;
  const extension = gl.getExtension('WEBGL_debug_renderer_info');
  const gpu = gl.getParameter(extension?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
  const startTick = battle.snapshot.tick;
  const startHash = battle.snapshot.stateHash;
  const times = [], draws = [], undo = [];
  let first, last, calls = 0, queued = false, active = true, timer, finish;
  const done = new Promise(resolve => { finish = resolve; });
  function flush() {
    queued = false;
    if (!active) return;
    const stamp = document.timeline.currentTime;
    if (stamp !== last) {
      if (first === undefined) first = stamp;
      else times.push(stamp - last);
      draws.push(0);
      last = stamp;
    }
    draws[draws.length - 1] += calls;
    calls = 0;
    if (stamp - first >= duration && times.length >= 200) finish();
  }
  try {
    for (const name of ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced', 'drawRangeElements']) {
      const fn = gl[name], descriptor = Object.getOwnPropertyDescriptor(gl, name);
      if (typeof fn !== 'function') continue;
      gl[name] = function (...args) {
        const result = fn.apply(this, args);
        calls++;
        if (!queued) { queued = true; queueMicrotask(flush); }
        return result;
      };
      undo.push(() => descriptor ? Object.defineProperty(gl, name, descriptor) : delete gl[name]);
    }
    if (battle.resumeOpening) battle.resumeOpening();
    else window.__resumeGoldenAudit();
    timer = setTimeout(finish, duration + 12000);
    await done;
  } finally {
    active = false;
    clearTimeout(timer);
    for (const restore of undo) restore();
  }
  const complete = draws.slice(1, -1);
  if (times.length < 100 || last - first < duration || battle.snapshot.tick <= startTick ||
      document.hidden || gl.isContextLost()) throw new Error('Insufficient live frames or simulation did not advance');
  return { times, startTick, endTick: battle.snapshot.tick, startHash, seed: battle.map.seed, gpu,
    buffer: [gl.drawingBufferWidth, gl.drawingBufferHeight],
    drawsPerFrame: Math.round(10 * complete.reduce((sum, n) => sum + n, 0) / complete.length) / 10 };
}

async function auditScene(browser, address, scene) {
  const page = await browser.newPage(1280, 800);
  const issues = [], failures = [];
  const row = { scene, avgFps: null, onePercentLowFps: null, p95Ms: null, p99Ms: null,
    maxFrameMs: null, drawsPerFrame: null, issues, failures };
  page.onIssue(issue => issues.push(issue));
  try {
    await page.addInitScript(holdOpening);
    await installProbes(page);
    const url = new URL('/', address);
    url.searchParams.set(scene === 'main' ? 'play' : 'scenario', scene === 'main' ? '1' : scene);
    await page.goto(url.href);
    await waitForGame(page, 'main', 90000);
    const active = await page.evaluate(() => window.__empireQaBattlefield?.scenarioId ?? 'main');
    if (active !== scene) throw new Error('Requested ' + scene + ', loaded ' + active);
    if (scene === 'epic_late_war') {
      row.camera = { ...await frameEpicBattle(page), zoom: 'maximum overview' };
    } else if (scene === 'main') {
      row.camera = { focus: 'opening town center', zoom: 'default' };
    } else {
      const tile = scene === 'golden_town' ? { tileX: 30, tileY: 28 } : { tileX: 34, tileY: 32 };
      const point = await page.evaluate(({ tileX, tileY }) => {
        const minimap = document.querySelector('#minimap-canvas'), rect = minimap.getBoundingClientRect();
        const { width, height } = window.__empireQaBattlefield.map;
        const scale = Math.min(rect.width / width, rect.height / height);
        const x = rect.left + (rect.width - scale * width) / 2 + tileX * scale;
        const y = rect.top + (rect.height - scale * height) / 2 + tileY * scale;
        if (document.elementFromPoint(x, y) !== minimap) throw new Error('Minimap camera target is covered');
        return { x, y };
      }, tile);
      await page.clickAt(point.x, point.y);
      await page.move(640, 400);
      await page.evaluate(() => {
        const canvas = document.querySelector('#game-canvas');
        for (let i = 0; i < 32; i++) canvas.dispatchEvent(new WheelEvent('wheel', { deltaY: 100, bubbles: true, cancelable: true }));
      });
      row.camera = { ...tile, zoom: 'maximum overview' };
    }
    if (scene === 'golden_town') {
      await page.press('Escape'); // Deselect the opening villager and uncover the southern gate.
      await page.move(840, 774); // Park over open ground, outside the civic and unit tooltips.
    }
    await delay(3200);
    const covered = await page.evaluate(() => document.hidden || !!document.querySelector('dialog[open]') ||
      [...document.querySelectorAll('#boot-splash, .loading-curtain')].some(el =>
        el.checkVisibility({ opacityProperty: true, visibilityProperty: true })));
    if (covered) throw new Error('Battlefield is hidden or covered');
    if (scene === 'golden_town') await page.screenshot(fileURLToPath(screenshot));
    const { times, ...sample } = await page.evaluate(sampleLiveFrames, windowMs, windowMs + 20000);
    const stats = summarizeFrameTimes(times);
    times.sort((a, b) => a - b);
    Object.assign(row, sample, { intervals: times.length, avgFps: stats.fps, onePercentLowFps: stats.onePercentLowFps,
      p95Ms: Math.round(times[Math.ceil(times.length * .95) - 1] * 100) / 100, p99Ms: stats.p99FrameMs,
      maxFrameMs: stats.maxFrameMs });
  } catch (error) {
    failures.push(error.message);
  } finally {
    await page.close();
  }
  row.errors = issues.length + failures.length;
  return row;
}

async function main() {
  await mkdir(out, { recursive: true });
  const server = await connectServer('http://127.0.0.1:5173/');
  try {
    const browser = await launchBrowser();
    try {
      const results = [];
      for (const scene of scenes) {
        console.log('[golden-audit] ' + scene);
        results.push(await auditScene(browser, server.url, scene));
      }
      const report = { recordedAt: new Date().toISOString(), browser: browser.description, url: server.url,
        reusedServer: server.reused, viewport: [1280, 800], quality: 'high', speed: 1, windowMs, results };
      await writeFile(new URL('m32a-profiling.json', out), JSON.stringify(report, null, 2) + '\n');
      console.table(results.map(({ scene, avgFps, onePercentLowFps, p95Ms, p99Ms, maxFrameMs, drawsPerFrame, errors }) =>
        ({ scene, avgFps, onePercentLowFps, p95Ms, p99Ms, maxFrameMs, drawsPerFrame, errors })));
      for (const row of results) if (row.errors) {
        console.error(row.scene, row.failures, row.issues);
        process.exitCode = 1;
      }
    } finally { await browser.close(); }
  } finally { await server.close(); }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
