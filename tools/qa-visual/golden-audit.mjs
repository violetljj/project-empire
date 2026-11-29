import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { parseArgs } from 'node:util';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import { launchBrowser } from './browser.mjs';
import { frameEpicBattle } from './epic-battle.mjs';
import { summarizeFrameTimes } from './frame-timing.mjs';
import { installProbes, waitForGame } from './probes.mjs';
import { connectServer } from './server.mjs';

const { values: { tag } } = parseArgs({ options: { tag: { type: 'string' } } });
if (tag !== undefined && !/^[a-zA-Z0-9][a-zA-Z0-9_-]*$/.test(tag)) throw new Error('Invalid audit tag');
const out = new URL(tag ? './out/' + tag + '/' : './out/', import.meta.url);
const repo = new URL('../../', import.meta.url);
const cases = [['main', 1], ['golden_town', 1], ['golden_town', 4], ['siege_battle', 1],
  ['epic_late_war', 1], ['epic_late_war', 4], ['material_calib', null]];
const windowMs = 8000;

async function clientFingerprint() {
  const git = args => execFileSync('git', args, { cwd: repo, encoding: 'utf8' }).trim();
  const files = git(['ls-files', '-co', '--exclude-standard', '--', 'packages/client/index.html', 'packages/client/src']);
  const hash = createHash('sha256');
  for (const file of files.split('\n').sort()) {
    const contents = await readFile(new URL(file, repo)).catch(e => { if (e.code !== 'ENOENT') throw e; });
    if (contents) hash.update(file+'\0').update(contents);
  }
  return { commit: git(['rev-parse', 'HEAD']), clientSourceSha256: hash.digest('hex') };
}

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
            window.__resumeGoldenAudit = () => { held = false; };
          }
        } else if (!(held && message.type === 'set_speed' && message.speed > 0)) {
          if (message.type === 'set_speed') window.__goldenAuditSpeed = message.speed;
          send(message, ...rest);
        }
      };
      return worker;
    },
  });
}

// Count submissions on the game canvas only. The first/last display frames
// may be partial; use only the intervening complete frames for draws/frame.
async function sampleLiveFrames({ duration, speed }) {
  const gl = window.__empireQaGameContext;
  const battle = window.__empireQaBattlefield;
  const extension = gl.getExtension('WEBGL_debug_renderer_info');
  const gpu = gl.getParameter(extension?.UNMASKED_RENDERER_WEBGL ?? gl.RENDERER);
  const startTick = battle.snapshot.tick;
  const startHash = battle.snapshot.stateHash;
  const times = [], draws = [], triangles = [], undo = [];
  let first, last, calls = 0, tris = 0, queued = false, active = true, timer, finish;
  const done = new Promise(resolve => { finish = resolve; });
  function flush() {
    queued = false;
    if (!active) return;
    const stamp = document.timeline.currentTime;
    if (stamp !== last) {
      if (first === undefined) first = stamp;
      else times.push(stamp - last);
      draws.push(0);
      triangles.push(0);
      last = stamp;
    }
    draws[draws.length - 1] += calls;
    triangles[triangles.length - 1] += tris;
    calls = tris = 0;
    if (stamp - first >= duration && times.length >= 200) finish();
  }
  try {
    for (const name of ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced', 'drawRangeElements']) {
      const fn = gl[name], descriptor = Object.getOwnPropertyDescriptor(gl, name);
      if (typeof fn !== 'function') continue;
      const countIndex = name === 'drawRangeElements' ? 3 : name.startsWith('drawArrays') ? 2 : 1;
      const instanceIndex = name === 'drawArraysInstanced' ? 3 : name === 'drawElementsInstanced' ? 4 : -1;
      gl[name] = function (...args) {
        const result = fn.apply(this, args);
        calls++;
        const mode = args[0], count = args[countIndex];
        const faces = mode === gl.TRIANGLES ? Math.floor(count / 3) :
          mode === gl.TRIANGLE_STRIP || mode === gl.TRIANGLE_FAN ? Math.max(0, count - 2) : 0;
        tris += faces * (instanceIndex < 0 ? 1 : args[instanceIndex]);
        if (!queued) { queued = true; queueMicrotask(flush); }
        return result;
      };
      undo.push(() => descriptor ? Object.defineProperty(gl, name, descriptor) : delete gl[name]);
    }
    battle.resumeOpening?.();
    window.__resumeGoldenAudit?.();
    const button = document.querySelector('.speed-btn[data-speed="'+speed+'"]');
    button.click();
    if (!button.classList.contains('active') || window.__goldenAuditSpeed !== speed) throw new Error('Speed not applied: '+speed);
    timer = setTimeout(finish, duration + 12000);
    await done;
  } finally {
    active = false;
    clearTimeout(timer);
    for (const restore of undo) restore();
  }
  const meanComplete = values => Math.round(10 * values.slice(1, -1).reduce((sum,n) => sum+n, 0) / (values.length-2)) / 10;
  if (times.length < 100 || last - first < duration || battle.snapshot.tick <= startTick ||
      document.hidden || gl.isContextLost()) throw new Error('Insufficient live frames or simulation did not advance');
  return { times, startTick, endTick: battle.snapshot.tick, startHash, seed: battle.map.seed, gpu,
    buffer: [gl.drawingBufferWidth, gl.drawingBufferHeight],
    drawsPerFrame: meanComplete(draws), trianglesPerFrame: meanComplete(triangles) };
}

async function capturePair(page, scene) {
  const hud = scene + '_hud.png', nohud = scene + '_nohud.png';
  const previous = await page.evaluate(() => {
    const el = document.querySelector('#hud');
    if (!el?.checkVisibility()) throw new Error('HUD missing for paired capture');
    return { display: el.style.getPropertyValue('display'), priority: el.style.getPropertyPriority('display'),
      tick: window.__empireQaBattlefield.snapshot.tick };
  });
  await page.screenshot(fileURLToPath(new URL(hud, out)));
  try {
    await page.evaluate(async () => {
      const el = document.querySelector('#hud');
      el.style.setProperty('display','none','important');
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      if (el.checkVisibility()) throw new Error('HUD still visible');
    });
    await page.screenshot(fileURLToPath(new URL(nohud, out)));
  } finally {
    await page.evaluate(({display,priority}) => {
      const el = document.querySelector('#hud');
      if (display) el.style.setProperty('display',display,priority);
      else el.style.removeProperty('display');
      if (!el.checkVisibility()) throw new Error('Could not restore HUD');
    }, previous);
  }
  if (await page.evaluate(() => window.__empireQaBattlefield.snapshot.tick) !== previous.tick)
    throw new Error('Simulation moved during paired capture');
  if (!tag && scene === 'golden_town') await copyFile(new URL(hud, out), new URL('golden_town_1280x800.png', out));
  return { hud, nohud, tick: previous.tick };
}

async function auditScene(browser, address, scene, speed) {
  const page = await browser.newPage(1280, 800);
  const issues = [], failures = [];
  const row = { scene, speed, issues, failures };
  page.onIssue(issue => issues.push(issue));
  try {
    await page.addInitScript(holdOpening);
    await installProbes(page);
    const url = new URL('/', address);
    url.searchParams.set(scene === 'main' ? 'play' : 'scenario', scene === 'main' ? '1' : scene);
    try { await page.goto(url.href); }
    catch (error) { if (!error.message.startsWith('Timed out loading ')) throw error; }
    await waitForGame(page, 'main', 90000);
    const active = await page.evaluate(() => window.__empireQaBattlefield?.scenarioId ?? 'main');
    if (active !== scene) throw new Error('Requested ' + scene + ', loaded ' + active);
    if (scene === 'epic_late_war') {
      row.camera = { ...await frameEpicBattle(page), zoom: 'maximum overview' };
    } else if (scene === 'main') {
      row.camera = { focus: 'opening town center', zoom: 'default' };
    } else {
      const tile = scene === 'golden_town' ? { tileX: 30, tileY: 28 } :
        scene === 'material_calib' ? { tileX: 32, tileY: 32 } : { tileX: 34, tileY: 32 };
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
      const scrolls = scene === 'material_calib' ? 1 : 32;
      await page.evaluate(scrolls => {
        const canvas = document.querySelector('#game-canvas');
        for (let i = 0; i < scrolls; i++) canvas.dispatchEvent(new WheelEvent('wheel', { deltaY: 100, bubbles: true, cancelable: true }));
      }, scrolls);
      row.camera = { ...tile, zoom: scrolls === 1 ? 'one step out' : 'maximum overview' };
    }
    if (scene === 'golden_town' || scene === 'material_calib') {
      await page.press('Escape'); // Deselect the opening villager and uncover the southern gate.
      await page.move(840, 774); // Park over open ground, outside the civic and unit tooltips.
    }
    await delay(3200);
    const covered = await page.evaluate(() => document.hidden || !!document.querySelector('dialog[open]') ||
      [...document.querySelectorAll('#boot-splash, .loading-curtain')].some(el =>
        el.checkVisibility({ opacityProperty: true, visibilityProperty: true })));
    if (covered) throw new Error('Battlefield is hidden or covered');
    Object.assign(row, await page.evaluate(() => {
      const { map, snapshot } = window.__empireQaBattlefield;
      return { seed: map.seed, startTick: snapshot.tick, startHash: snapshot.stateHash };
    }));
    if (speed !== 4) row.screenshots = await capturePair(page, scene);
    if (speed !== null) {
      const { times, ...sample } = await page.evaluate(sampleLiveFrames, { duration: windowMs, speed }, windowMs + 25000);
      const stats = summarizeFrameTimes(times);
      times.sort((a, b) => a - b);
      const percentile = fraction => Math.round(times[Math.ceil(times.length*fraction)-1]*100)/100;
      Object.assign(row, sample, { intervals: times.length, avgFps: stats.fps, onePercentLowFps: stats.onePercentLowFps,
        p50Ms: percentile(.5), p95Ms: percentile(.95), p99Ms: stats.p99FrameMs, maxFrameMs: stats.maxFrameMs });
    }
  } catch (error) {
    failures.push(error.message);
  } finally {
    await page.close();
  }
  row.errors = issues.length + failures.length;
  return row;
}

async function main() {
  const source = await clientFingerprint();
  await mkdir(out, { recursive: true });
  const server = await connectServer('http://127.0.0.1:5173/');
  try {
    const browser = await launchBrowser();
    try {
      const results = [];
      for (const [scene, speed] of cases) {
        console.log('[golden-audit] ' + scene + (speed ? ' '+speed+'×' : ' paired capture'));
        const row = await auditScene(browser, server.url, scene, speed);
        const opening = results.find(other => other.scene === scene && !other.errors);
        if (opening && opening.startHash !== row.startHash) {
          row.failures.push('Start hash differs between playback speeds'); row.errors++;
        }
        results.push(row);
      }
      const report = { recordedAt: new Date().toISOString(), browser: browser.description, url: server.url,
        ...source, reusedServer: server.reused, viewport: [1280, 800], quality: 'high', windowMs, results };
      if ((await clientFingerprint()).clientSourceSha256 !== source.clientSourceSha256)
        throw new Error('Client source changed during audit; rerun to freeze one version');
      await writeFile(new URL('profiling.json', out), JSON.stringify(report, null, 2) + '\n');
      if (!tag) await copyFile(new URL('profiling.json', out), new URL('m32a-profiling.json', out));
      console.table(results, ['scene','speed','avgFps','onePercentLowFps','p50Ms','p95Ms','p99Ms','maxFrameMs',
        'drawsPerFrame','trianglesPerFrame','errors']);
      for (const row of results) if (row.errors) {
        console.error(row.scene, row.failures, row.issues);
        process.exitCode = 1;
      }
    } finally { await browser.close(); }
  } finally { await server.close(); }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
