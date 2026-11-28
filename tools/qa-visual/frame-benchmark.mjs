import { parseArgs } from 'node:util';
import { setTimeout as delay } from 'node:timers/promises';
import { launchBrowser } from './browser.mjs';

const help = [
  'Measure complete foreground game frames against a served production build:',
  '  node tools/qa-visual/frame-benchmark.mjs --url http://127.0.0.1:4173/',
  '  Add --compare-url http://127.0.0.1:4174/ for a sequential A/B with isolated browser profiles.',
  '  --scene siege_battle|main|<sandbox>   --quality low|medium|high|ultra (default high)',
  '  --viewport 1920x1080 (default)        --seed 1000 (default)',
  '  --adapter-luid HIGH,LOW (D3D11 on Windows; decimal DXGI LUID for this boot)',
  '  --expect-gpu Intel (optional case-insensitive substring of the actual WebGL renderer)',
  '  --window-seconds 4 (default)          measure three consecutive windows at 1× after a fixed 40-tick warmup',
  '  --pan                                use real arrow keys in each window, including the first audio gesture',
  'JSON to stdout; failures exit nonzero.',
].join('\n');

// Injected into the isolated test page, before the production client starts.
function installProbe() {
  if (!/^https?:$/.test(location.protocol)) return;
  const params = new URLSearchParams(location.search);
  localStorage.setItem('empire.game.preferences', JSON.stringify({
    graphicsQuality: params.get('benchQuality'), edgeScroll: false, autosaveMinutes: 0,
  }));
  const probe = window.__frameProbe = { running: false, tick: null, ended: false };
  const visible = el => el?.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  probe.inBattle = () => !document.hidden && visible(document.getElementById('game-canvas')) && visible(document.querySelector('#top-bar')) &&
    !visible(document.querySelector('#boot-splash')) && !visible(document.querySelector('.loading-curtain')) &&
    !document.body.classList.contains('at-home') && !document.querySelector('dialog[open]');
  const get = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (type, ...args) {
    const gl = get.call(this, type, ...args);
    if (this.id === 'game-canvas' && type === 'webgl2' && gl) probe.gl = gl;
    return gl;
  };
  const post = Worker.prototype.postMessage;
  Worker.prototype.postMessage = function (msg, ...args) {
    if (msg?.type === 'init' || msg?.type === 'init_scenario') {
      probe.worker = this;
      this.addEventListener('message', ({ data }) => {
        if (this !== probe.worker) return;
        if (data.type === 'error') probe.error = data.message;
        if (data.type === 'ready') {
          probe.seed = data.map.seed;
          probe.scene = data.scenarioId ?? 'main';
        }
        if (data.type === 'ready' || data.type === 'snapshot') {
          probe.tick = data.snapshot.tick;
          probe.hash = data.snapshot.stateHash;
          if (data.snapshot.events.some(e => e.type === 'game_over')) probe.ended = true;
        }
      });
      post.call(this, { ...msg, seed: Number(params.get('benchSeed')) }, ...args);
      post.call(this, { type: 'set_speed', speed: 0 });
      return;
    }
    if (this === probe.worker && msg?.type === 'set_speed') {
      if (!probe.running && msg.speed > 0) return;
      probe.speed = msg.speed;
    }
    return post.call(this, msg, ...args);
  };
}

async function waitFor(page, probe, label) {
  const deadline = performance.now() + 60_000;
  while (performance.now() < deadline) {
    if (await page.evaluate(probe)) return;
    await delay(100);
  }
  throw new Error('Timed out waiting for ' + label);
}

// Runs in the page. The probe only observes public Worker messages, GL and DOM;
// it never imports the game, reads private renderer state or times isolated draw calls.
async function sample({ seed, scene, quality, width, height, expectGpu, adapterLuid, windowSeconds }) {
  const p = window.__frameProbe, gl = p.gl;
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  const renderer = ext && gl.getParameter(ext.UNMASKED_RENDERER_WEBGL);
  if (!renderer || (expectGpu && !renderer.toLowerCase().includes(expectGpu.toLowerCase())) ||
      (adapterLuid && /swiftshader|llvmpipe|basic render driver/i.test(renderer))) throw new Error('Unexpected WebGL adapter: ' + renderer);
  const actualQuality = document.querySelector('#sp-graphicsQuality')?.value;
  if (p.seed !== seed || p.scene !== scene || actualQuality !== quality || width !== innerWidth || height !== innerHeight) {
    throw new Error('Configuration mismatch: ' + JSON.stringify({ seed: p.seed, scene: p.scene, actualQuality, width: innerWidth, height: innerHeight }));
  }
  const stats = values => {
    const sorted = values.toSorted((a, b) => a - b);
    const elapsedMs = values.reduce((a, b) => a + b, 0);
    return { frames: values.length, elapsedMs, fps: values.length * 1000 / elapsedMs,
      p95Ms: sorted[Math.ceil(values.length * 0.95) - 1], p99Ms: sorted[Math.ceil(values.length * 0.99) - 1],
      maxMs: sorted.at(-1), over50Ms: values.filter(ms => ms > 50).length,
      over100Ms: values.filter(ms => ms > 100).length };
  };
  const nextFrame = () => new Promise(requestAnimationFrame);
  // A healthy rAF clock alone can tick at 60 Hz on a motionless canvas. Observe
  // a single actual draw per window, then remove all hooks from the hot path.
  const expectDraw = () => {
    const methods = ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced'];
    const originals = methods.map(name => gl[name]);
    let drawn = false;
    methods.forEach((name, index) => {
      gl[name] = function (...args) {
        const result = originals[index].apply(this, args);
        drawn = true;
        methods.forEach((key, i) => { gl[key] = originals[i]; });
        return result;
      };
    });
    return () => drawn;
  };
  const startTick = p.tick, startHash = p.hash, windows = [], frames = [];
  let previous = await nextFrame();
  p.running = true;
  p.worker.postMessage({ type: 'set_speed', speed: 1 });
  for (let i = 0; i < 3; i++) {
    p.windowIndex = i;
    const windowTick = p.tick, started = previous, times = [], didDraw = expectDraw();
    let worstMs = 0, worstTick = windowTick;
    do {
      const now = await nextFrame();
      const duration = now - previous;
      if (duration > worstMs) { worstMs = duration; worstTick = p.tick; }
      times.push(duration);
      previous = now;
    } while (previous - started < windowSeconds * 1000);
    if (p.error || p.ended || p.speed !== 1 || p.tick <= windowTick || !p.inBattle() || !didDraw() || gl.isContextLost()) {
      throw new Error(p.error || 'Invalid frame window: match did not actively render and advance on the visible battlefield');
    }
    for (const duration of times) frames.push(duration);
    windows.push({ startTick: windowTick, endTick: p.tick, worstTick, drawingBuffer: [gl.drawingBufferWidth, gl.drawingBufferHeight], ...stats(times) });
  }
  return { seed, scene, renderer, qualityPreset: actualQuality, viewport: [innerWidth, innerHeight], devicePixelRatio,
    startTick, startHash, endTick: p.tick, ...stats(frames), windows };
}

async function panCamera(page, windowSeconds) {
  for (let windowIndex = 0; windowIndex < 3; windowIndex++) {
    await page.evaluate(async index => {
      while (!(window.__frameProbe.windowIndex >= index)) await new Promise(requestAnimationFrame);
    }, windowIndex, windowSeconds * 1000 + 30000);
    await page.press('ArrowRight', 300);
    await delay(600);
    await page.press('ArrowLeft', 300);
  }
}

async function run(address, config) {
  const url = new URL(address);
  if (!['http:', 'https:'].includes(url.protocol)) throw new Error('Pass an HTTP(S) URL for a served production build');
  for (const arg of ['dev', 'play', 'scenario']) url.searchParams.delete(arg);
  url.searchParams.set(config.scene === 'main' ? 'play' : 'scenario', config.scene === 'main' ? '1' : config.scene);
  url.searchParams.set('benchSeed', String(config.seed));
  url.searchParams.set('benchQuality', config.quality);
  const browser = await launchBrowser({ adapterLuid: config.adapterLuid });
  try {
    const page = await browser.newPage(config.width, config.height);
    let renderError;
    page.onIssue(({ kind, message }) => { if (kind === 'pageerror' || kind === 'webgl') renderError ??= message; });
    await page.addInitScript(installProbe);
    await page.goto(url.href);
    await waitFor(page, () => {
      const p = window.__frameProbe;
      if (p?.error) throw new Error(p.error);
      return p?.gl && p.tick !== null && !!document.querySelector('#map-scale')?.textContent.match(/\d/);
    }, 'the actual game canvas and first worker snapshot');
    await waitFor(page, () => window.__frameProbe.inBattle(), 'the uncovered battle HUD');
    const navigationToBattleHudMs = await page.evaluate(() => Math.round(performance.now()));
    await page.evaluate(() => {
      const p = window.__frameProbe;
      // An initial debug order may advance the paused game after 'ready'.
      p.warmupTarget = p.tick + 40;
      p.worker.postMessage({ type: 'step_ticks', ticks: 40 });
    });
    await waitFor(page, () => {
      const p = window.__frameProbe;
      return p.tick === p.warmupTarget && document.querySelector('#hash-readout')?.textContent === 'SYNC 0x' + p.hash.toString(16).padStart(8, '0');
    }, 'the fixed opening tick applied to the HUD');
    await delay(2700); // Let assets and the fixed opening view settle before live play.
    if (!await page.evaluate(() => window.__frameProbe.inBattle())) throw new Error('Game covered before measurement');
    const [result] = await Promise.all([
      page.evaluate(sample, config, config.windowSeconds * 3000 + 30000),
      config.pan && panCamera(page, config.windowSeconds),
    ]);
    if (renderError) throw new Error(renderError);
    return { url: address, browser: browser.description, navigationToBattleHudMs, pan: config.pan, ...result };
  } finally {
    await browser.close();
  }
}

async function main() {
  const string = { type: 'string' };
  const { values: v } = parseArgs({ options: { url: string, 'compare-url': string, scene: { ...string, default: 'siege_battle' },
    quality: { ...string, default: 'high' }, seed: { ...string, default: '1000' }, viewport: { ...string, default: '1920x1080' },
    'adapter-luid': string, 'expect-gpu': string, 'window-seconds': { ...string, default: '4' },
    pan: { type: 'boolean', default: false }, help: { type: 'boolean', short: 'h' } } });
  if (v.help) { console.log(help); return; }
  const viewport = /^([1-9]\d*)x([1-9]\d*)$/.exec(v.viewport);
  const seed = Number(v.seed);
  const windowSeconds = Number(v['window-seconds']);
  if (!v.url || !viewport || !['low', 'medium', 'high', 'ultra'].includes(v.quality) ||
      !Number.isInteger(windowSeconds) || windowSeconds < (v.pan ? 2 : 1) || windowSeconds > 600 ||
      !/^\d+$/.test(v.seed) || !Number.isSafeInteger(seed) || seed > 0xffffffff) throw new Error(help);
  const config = { seed, scene: v.scene, quality: v.quality, width: Number(viewport[1]), height: Number(viewport[2]),
    adapterLuid: v['adapter-luid'], expectGpu: v['expect-gpu'], windowSeconds, pan: v.pan };
  const before = await run(v.url, config);
  if (!v['compare-url']) { console.log(JSON.stringify(before, null, 2)); return; }
  const after = await run(v['compare-url'], config);
  if (before.renderer !== after.renderer || before.startTick !== after.startTick || before.startHash !== after.startHash) {
    throw new Error('A/B mismatched renderer or opening simulation state: ' + JSON.stringify({ before, after }));
  }
  console.log(JSON.stringify({ before, after, fpsChangePct: 100 * (after.fps / before.fps - 1),
    p95ChangePct: 100 * (after.p95Ms / before.p95Ms - 1) }, null, 2));
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
