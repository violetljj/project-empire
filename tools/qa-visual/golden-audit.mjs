import { copyFile, mkdir, readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { parseArgs } from 'node:util';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import { cpus } from 'node:os';
import { acquireLock, busyFraction, roundSpread, sourceState, staleLibraries, waitForQuiet } from './audit-hygiene.mjs';
import { launchBrowser } from './browser.mjs';
import { frameEpicBattle } from './epic-battle.mjs';
import { summarizeFrameTimes } from './frame-timing.mjs';
import { installProbes, waitForGame } from './probes.mjs';
import { connectServer } from './server.mjs';

const { values: { tag, rounds, scenes, 'noise-audit': noiseAudit, 'reuse-server': reuseServer,
  'max-background-cpu': maxBackgroundCpu, 'quiet-timeout': quietTimeout, 'require-quiet': requireQuiet,
} } = parseArgs({ options: {
  tag: { type: 'string' }, rounds: { type: 'string', default: '1' }, scenes: { type: 'string' },
  'noise-audit': { type: 'boolean', default: false },
  // A shared dev server serves whatever another session has in its working tree. Opt in explicitly.
  'reuse-server': { type: 'string' },
  'max-background-cpu': { type: 'string', default: '0.2' }, 'quiet-timeout': { type: 'string', default: '180' },
  'require-quiet': { type: 'boolean', default: false },
} });
if (tag !== undefined && !/^[a-zA-Z0-9][a-zA-Z0-9_-]*$/.test(tag)) throw new Error('Invalid audit tag');
const roundCount = Number(rounds);
if (!/^[1-9]\d*$/.test(rounds) || !Number.isSafeInteger(roundCount)) throw new Error('--rounds requires a positive integer');
const backgroundLimit = Number(maxBackgroundCpu), quietMs = Number(quietTimeout) * 1000;
if (!(backgroundLimit > 0 && backgroundLimit <= 1)) throw new Error('--max-background-cpu requires a fraction in (0, 1]');
if (!(quietMs >= 0)) throw new Error('--quiet-timeout requires seconds >= 0');
const out = new URL(tag ? './out/' + tag + '/' : './out/', import.meta.url);
const repo = new URL('../../', import.meta.url);
const cases = [['main', 1], ['golden_town', 1], ['golden_town', 4], ['siege_battle', 1],
  ['epic_late_war', 1], ['epic_late_war', 4], ['material_calib', null]];
const windowMs = 8000;
const requested = scenes === undefined ? null : new Set(scenes.split(',').map(s => s.trim()));
for (const scene of requested ?? []) {
  if (!cases.some(([name]) => name === scene)) throw new Error('Unknown --scenes entry: ' + JSON.stringify(scene));
}
const selectedCases = cases.filter(([scene]) => !requested || requested.has(scene));

function median(values) {
  const sorted = [...values].sort((a, b) => a - b), middle = Math.floor(sorted.length / 2);
  return (sorted[middle] + sorted[Math.floor((sorted.length - 1) / 2)]) / 2;
}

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
  // The page queues its next loop from inside the current callback. Install before bootstrap
  // so even the first sampled game callback is bracketed. Ignore time between callbacks.
  const raf = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = callback => raf(stamp => {
    const samples = window.__goldenAuditBusy;
    if (!samples) return callback(stamp);
    const begin = performance.now();
    try { return callback(stamp); }
    finally { samples.set(stamp, (samples.get(stamp) ?? 0) + performance.now() - begin); }
  });
  window.Worker = new Proxy(window.Worker, {
    construct(Target, args, newTarget) {
      const worker = Reflect.construct(Target, args, newTarget);
      if (!/\/sim\.worker(?:-[\w-]+)?\.(?:ts|js)$/.test(new URL(args[0], document.baseURI).pathname)) return worker;
      const send = worker.postMessage.bind(worker);
      worker.addEventListener('message', ({ data }) => {
        // Ready carries the complete opening roster; subsequent packets can contain only changed entities.
        if (data.type === 'ready') window.__goldenAuditOpening = {
          tick: data.snapshot.tick,
          entityCount: data.snapshot.entities?.filter(e => e.hp > 0 && e.action !== 'dead').length ?? null,
        };
      });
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
  const busy = new Map(), stamps = [];
  let started, elapsedMs, endTick;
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
      stamps.push(stamp);
      triangles.push(0);
      last = stamp;
    }
    draws[draws.length - 1] += calls;
    triangles[triangles.length - 1] += tris;
    calls = tris = 0;
    if (stamp - first >= duration) finish();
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
    window.__goldenAuditBusy = busy;
    started = performance.now();
    battle.resumeOpening?.();
    window.__resumeGoldenAudit?.();
    const button = document.querySelector('.speed-btn[data-speed="'+speed+'"]');
    button.click();
    if (!button.classList.contains('active') || window.__goldenAuditSpeed !== speed) throw new Error('Speed not applied: '+speed);
    timer = setTimeout(finish, duration + 12000);
    await done;
    elapsedMs = performance.now() - started;
    endTick = battle.snapshot.tick;
  } finally {
    delete window.__goldenAuditBusy;
    active = false;
    clearTimeout(timer);
    for (const restore of undo) restore();
  }
  const meanComplete = values => Math.round(10 * values.slice(1, -1).reduce((sum,n) => sum+n, 0) / (values.length-2)) / 10;
  if (times.length < 3 || last - first < duration || endTick <= startTick ||
      document.hidden || gl.isContextLost()) throw new Error('Insufficient live frames or simulation did not advance');
  const cpu = stamps.slice(1, -1).map(stamp => busy.get(stamp)).sort((a,b) => a-b);
  if (!cpu.every(Number.isFinite)) throw new Error('Missing rAF CPU timing on a rendered frame');
  const cpuMedian = (cpu[Math.floor(cpu.length/2)] + cpu[Math.floor((cpu.length-1)/2)]) / 2;
  return { times, startTick, endTick, startHash, seed: battle.map.seed, gpu, windowMs: elapsedMs,
    measuredTps: Math.round((endTick - startTick) * 10000 / elapsedMs) / 10, cpuBusyMs: +cpuMedian.toFixed(2),
    buffer: [gl.drawingBufferWidth, gl.drawingBufferHeight],
    drawsPerFrame: meanComplete(draws), trianglesPerFrame: meanComplete(triangles) };
}

async function wheelSteps(page, steps) {
  await page.evaluate(async steps => {
    const canvas = document.querySelector('#game-canvas');
    for (let i = 0; i < Math.abs(steps); i++) canvas.dispatchEvent(new WheelEvent('wheel', {
      deltaY: 100 * Math.sign(steps), bubbles: true, cancelable: true,
    }));
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  }, steps);
}

async function capturePair(page, scene, noiseOnly) {
  const hud = scene + '_hud.png', nohud = scene + '_nohud.png';
  const shots = {};
  const previous = await page.evaluate(() => {
    const el = document.querySelector('#hud');
    if (!el?.checkVisibility()) throw new Error('HUD missing for paired capture');
    return { display: el.style.getPropertyValue('display'), priority: el.style.getPropertyPriority('display'),
      tick: window.__empireQaBattlefield.snapshot.tick };
  });
  if (!noiseOnly) await page.screenshot(fileURLToPath(new URL(hud, out)));
  try {
    await page.evaluate(async () => {
      const el = document.querySelector('#hud');
      el.style.setProperty('display','none','important');
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      if (el.checkVisibility()) throw new Error('HUD still visible');
    });
    if (noiseOnly) {
      // The camera starts at maximum overview. From the near stop four outward steps give the middle view.
      for (const [distance, steps] of [['close', -32], ['mid', 4], ['far', 32]]) {
        await wheelSteps(page, steps);
        await delay(500);
        shots[distance] = 'golden_town_' + distance + '_nohud.png';
        await page.screenshot(fileURLToPath(new URL(shots[distance], out)));
      }
    } else await page.screenshot(fileURLToPath(new URL(nohud, out)));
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
  if (noiseOnly) return { ...shots, tick: previous.tick, viewport: [1280, 800] };
  if (!tag && scene === 'golden_town') await copyFile(new URL(hud, out), new URL('golden_town_1280x800.png', out));
  return { hud, nohud, tick: previous.tick };
}

async function auditScene(browser, address, scene, speed, capture, noiseOnly = false) {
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
      await wheelSteps(page, scrolls);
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
      const gl = window.__empireQaGameContext;
      if (gl.drawingBufferWidth !== innerWidth || gl.drawingBufferHeight !== innerHeight)
        throw new Error('Expected native framebuffer, got ' + gl.drawingBufferWidth + '×' + gl.drawingBufferHeight);
      const opening = window.__goldenAuditOpening;
      return { seed: map.seed, startTick: snapshot.tick, startHash: snapshot.stateHash,
        entityCount: opening?.entityCount ?? null, entityCountTick: opening?.tick ?? null };
    }));
    if (capture && speed !== 4) row.screenshots = await capturePair(page, scene, noiseOnly);
    if (speed !== null) {
      const machineBefore = cpus();
      const { times, ...sample } = await page.evaluate(sampleLiveFrames, { duration: windowMs, speed }, windowMs + 25000);
      // Includes this audit's own browser. Compare it against backgroundCpu, which excludes it.
      row.windowCpu = +busyFraction(machineBefore, cpus()).toFixed(3);
      const stats = summarizeFrameTimes(times);
      times.sort((a, b) => a - b);
      const percentile = fraction => Math.round(times[Math.ceil(times.length*fraction)-1]*100)/100;
      Object.assign(row, sample, { intervals: times.length, avgFps: stats.fps, onePercentLowFps: stats.onePercentLowFps,
        p50Ms: percentile(.5), p95Ms: percentile(.95), p99Ms: stats.p99FrameMs, maxFrameMs: stats.maxFrameMs });
    }
  } catch (error) {
    failures.push(error.message);
  } finally {
    try { await page.close(); } catch (error) { failures.push('Closing audit page: ' + error.message); }
  }
  row.errors = issues.length + failures.length;
  return row;
}

function summarizeRounds(rounds) {
  const row = { ...rounds[0], rounds, issues: rounds.flatMap(r => r.issues), failures: rounds.flatMap(r => r.failures) };
  row.errors = row.issues.length + row.failures.length;
  if (row.speed === null) return row;
  Object.assign(row, roundSpread(rounds), {
    contendedRounds: rounds.filter(r => r.contended).length,
    backgroundCpu: Math.max(...rounds.map(r => r.backgroundCpu ?? 0)),
  });
  if (rounds.length === 1) return row;
  // Invalid or incomplete pairs remain inspectable. Never silently compute a median over fewer rounds.
  for (const key of ['avgFps', 'onePercentLowFps', 'p50Ms', 'p95Ms', 'p99Ms', 'drawsPerFrame', 'trianglesPerFrame',
    'measuredTps', 'cpuBusyMs']) {
    row[key] = row.errors ? null : +median(rounds.map(r => r[key])).toFixed(key === 'measuredTps' ? 1 : 3);
  }
  row.maxFrameMs = row.errors ? null : Math.max(...rounds.map(r => r.maxFrameMs));
  return row;
}

async function main() {
  await mkdir(new URL('./out/', import.meta.url), { recursive: true });
  const release = await acquireLock(fileURLToPath(new URL('./out/.golden-audit.lock', import.meta.url)),
    { tag, timeoutMs: 30 * 60_000 });
  try { await measure(); } finally { await release(); }
}

async function measure() {
  const source = await clientFingerprint();
  const repoDir = fileURLToPath(repo);
  const state = sourceState(repoDir), stale = await staleLibraries(repoDir);
  const warnings = [];
  if (reuseServer) warnings.push('Reused ' + reuseServer + ': it may serve another session\'s working tree');
  if (state.dirty) warnings.push(state.dirtyFileCount + ' uncommitted runtime source file(s); `commit` does not pin the measured code');
  if (stale.length) warnings.push('Stale dist for ' + stale.join(', ') + ': the browser loads older library code (run their builds)');
  if (roundCount < 3) warnings.push('Fewer than 3 rounds: single-run differences under ~25% are within machine noise');
  for (const warning of warnings) console.warn('[golden-audit] warning: ' + warning);
  await mkdir(out, { recursive: true });
  const server = await connectServer(reuseServer ?? 'http://127.0.0.1:5173/', { reuse: !!reuseServer });
  try {
    const browser = await launchBrowser();
    try {
      const results = [];
      for (const scene of new Set(selectedCases.map(([name]) => name))) {
        const speeds = selectedCases.filter(([name]) => name === scene).map(([, speed]) => speed);
        const runs = new Map(speeds.map(speed => [speed, []]));
        let opening;
        for (let round = 1; round <= (speeds[0] === null ? 1 : roundCount); round++) {
          for (const speed of speeds) {
            // Check between pages, while this audit's browser is idle, so the reading is other work only.
            const quiet = speed === null ? null : await waitForQuiet({ limit: backgroundLimit, timeoutMs: quietMs });
            console.log('[golden-audit] ' + scene + (speed ? ' '+speed+'×' : ' paired capture') + ' round ' + round +
              (quiet ? ' (background CPU ' + (quiet.backgroundCpu * 100).toFixed(0) + '%)' : ''));
            const run = await auditScene(browser, server.url, scene, speed, round === 1);
            run.round = round;
            if (quiet) Object.assign(run, quiet);
            if (quiet?.contended && requireQuiet) { run.failures.push('Machine stayed busy before this run'); run.errors++; }
            if (run.errors) console.error('[golden-audit]', scene, speed, 'round', round, run.failures, run.issues);
            if (!run.errors) {
              opening ??= run;
              if (['startHash', 'startTick', 'seed', 'entityCount'].some(key => run[key] !== opening[key])) {
                run.failures.push('Opening hash, tick, seed or entity count differs across paired runs');
                run.errors++;
              }
            }
            runs.get(speed).push(run);
          }
        }
        for (const samples of runs.values()) results.push(summarizeRounds(samples));
      }
      const golden = results.find(r => r.scene === 'golden_town' && r.speed === 1);
      if (noiseAudit && golden) {
        // Keep camera changes out of timing runs. Match the baseline's native pixel grid for image comparisons.
        await browser.close();
        const noiseBrowser = await launchBrowser();
        try {
          const shots = await auditScene(noiseBrowser, server.url, golden.scene, null, true, true);
          golden.noiseAudit = shots;
          if (!shots.errors && shots.startHash !== golden.startHash) {
            shots.failures.push('Noise capture opening differs from the performance opening'); shots.errors++;
          }
          golden.issues.push(...shots.issues); golden.failures.push(...shots.failures); golden.errors += shots.errors;
        } finally { await noiseBrowser.close(); }
      }
      const report = { recordedAt: new Date().toISOString(), browser: browser.description, url: server.url,
        ...source, ...state, staleLibraries: stale, reusedServer: server.reused, viewport: [1280, 800], quality: 'high',
        windowMs, roundCount, maxBackgroundCpu: backgroundLimit, warnings,
        cpuBusySource: 'median summed main-thread rAF callback wall time per complete rendered frame (ms)', results };
      for (const row of results) {
        if (row.contendedRounds) warnings.push(`${row.scene} ${row.speed}×: ${row.contendedRounds} round(s) ran on a busy machine`);
        if (row.noisy) warnings.push(`${row.scene} ${row.speed}×: cpuBusyMs spread ${(row.cpuBusySpread * 100).toFixed(0)}% across rounds`);
      }
      if ((await clientFingerprint()).clientSourceSha256 !== source.clientSourceSha256)
        throw new Error('Client source changed during audit; rerun to freeze one version');
      await writeFile(new URL('profiling.json', out), JSON.stringify(report, null, 2) + '\n');
      if (!tag) await copyFile(new URL('profiling.json', out), new URL('m32a-profiling.json', out));
      console.table(results, ['scene','speed','avgFps','onePercentLowFps','p50Ms','p95Ms','p99Ms','maxFrameMs',
        'drawsPerFrame','trianglesPerFrame','measuredTps','entityCount','cpuBusyMs','cpuBusySpread','backgroundCpu',
        'contendedRounds','errors']);
      for (const warning of warnings) console.warn('[golden-audit] warning: ' + warning);
      for (const row of results) if (row.errors) {
        console.error(row.scene, row.failures, row.issues);
        process.exitCode = 1;
      }
    } finally { await browser.close(); }
  } finally { await server.close(); }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
