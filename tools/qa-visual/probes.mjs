import { setTimeout as delay } from 'node:timers/promises';
import { installBattlefieldSnapshot, readParadeEvidence } from './battlefield-snapshot.mjs';
import { exerciseVillager, installVillagerProbe } from './villager.mjs';
import { summarizeFrameTimes } from './frame-timing.mjs';
import { frameEpicBattle } from './epic-battle.mjs';

export async function installProbes(page) {
  await page.addInitScript(installBattlefieldSnapshot);
  await installVillagerProbe(page);
  await page.addInitScript(() => {
    performance.setResourceTimingBufferSize(4096);
    // Observe the context the game requested. Acquiring our own context could
    // select a different renderer or make an uninitialized canvas look ready.
    const getContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (type, ...args) {
      const context = getContext.call(this, type, ...args);
      if (this.id === 'game-canvas' && /^(webgl2?|experimental-webgl)$/.test(type) && context) {
        window.__empireQaGameContext = context;
      }
      return context;
    };
  });
}

async function waitForState(page, readState, description, timeoutMs, arg) {
  const deadline = performance.now() + timeoutMs;
  let state;
  do {
    state = await page.evaluate(readState, arg);
    if (state.ready) return;
    await delay(80);
  } while (performance.now() < deadline);
  throw new Error(`${description} timed out after ${timeoutMs} ms: ${JSON.stringify(state)}`);
}

export async function waitForGame(page, state = 'main', bootBudgetMs = 20_000) {
  await waitForState(page, state => {
    const canvas = document.querySelector('#game-canvas');
    const context = window.__empireQaGameContext;
    const webgl = Boolean(context && context.canvas === canvas && !context.isContextLost());
    if (state === 'home') {
      const home = document.querySelector('#home-screen')?.checkVisibility({ visibilityProperty: true });
      const art = document.querySelector('.home-key-art');
      const cover = Boolean(art?.complete && art.naturalWidth && art.checkVisibility({ opacityProperty: true, visibilityProperty: true }));
      return { ready: home && cover, home, cover };
    }
    const population = document.querySelector('#res-pop')?.textContent ?? '';
    const map = document.querySelector('#map-scale')?.textContent ?? '';
    return { ready: webgl && /\d/.test(population) && /\d/.test(map), map, population, webgl };
  }, state === 'home' ? 'home menu and decoded cover art' : `${state} canvas and first simulation snapshot`, bootBudgetMs, state);
  // The worker-backed labels can already be populated on the first, fully transparent
  // frame of bar-in. Wait for the presentation, not just the departing boot splash.
  // Keep a stuck cover or missing controls as failures for measure() and its screenshot.
  await page.evaluate(async state => {
    const visible = el => Boolean(el?.checkVisibility({ opacityProperty: true, visibilityProperty: true }));
    const deadline = performance.now() + 3000;
    do {
      const bar = document.querySelector(state === 'home' ? '#home-screen' : '#top-bar');
      const covered = [...document.querySelectorAll('#boot-splash, .loading-curtain')].some(el =>
        visible(el) || el.contains(document.elementFromPoint(innerWidth / 2, innerHeight / 2)));
      if (!covered && visible(bar) && [...bar.querySelectorAll('button')].some(visible)) return;
      await new Promise(resolve => setTimeout(resolve, 40));
    } while (performance.now() < deadline);
  }, state);
}

// Runs in Chromium. The open attribute matters even when CSS makes a modal look transparent.
function readScreenCover({ state, requireDialog = true }) {
  const expected = { lobby: 'skirmish-lobby-modal', techtree: 'tech-tree-modal' }[state];
  const openDialogs = [...document.querySelectorAll('dialog[open]')].map(dialog => dialog.id || '(unnamed)');
  const splash = document.querySelector('#boot-splash');
  const bootSplashVisible = Boolean(splash?.checkVisibility({ opacityProperty: true, visibilityProperty: true }) ||
    (splash && splash.contains(document.elementFromPoint(innerWidth / 2, innerHeight / 2))));
  const curtain = document.querySelector('.loading-curtain');
  const loadingCurtainVisible = Boolean(curtain?.checkVisibility({ opacityProperty: true, visibilityProperty: true }) ||
    (curtain && curtain.contains(document.elementFromPoint(innerWidth / 2, innerHeight / 2))));
  const failures = [];
  if (bootSplashVisible) failures.push('#boot-splash still covers the scene');
  if (loadingCurtainVisible) failures.push('.loading-curtain still covers the scene');
  for (const id of openDialogs) {
    if (id !== expected) failures.push('Unexpected open dialog: ' + (id === '(unnamed)' ? 'dialog[open]' : '#' + id + '[open]'));
  }
  if (expected && requireDialog && !openDialogs.includes(expected)) failures.push('Missing #' + expected + '[open]');
  return { width: innerWidth, height: innerHeight, bootSplashVisible, loadingCurtainVisible, openDialogs, failures };
}

export async function showScenario(page, name, previousState = 'main', beforeGather) {
  const before = await page.evaluate(readScreenCover, { state: previousState, requireDialog: false });
  if (before.failures.length) throw new Error(before.failures.join(', '));
  if (before.openDialogs.length) await page.press('Escape');
  if (name === 'villager') return exerciseVillager(page, beforeGather);
  // New match lives in the game menu on desktop; the compact bar still shows its own button.
  if (name === 'lobby') {
    const direct = await page.evaluate(() => Boolean(document.querySelector('#btn-lobby')?.getClientRects().length));
    if (direct) await page.click('#btn-lobby');
    else { await page.click('#btn-settings'); await page.click('#settings-popover [data-new-match]'); }
  }
  else if (name === 'techtree') await page.press('t');
  else throw new Error(`Unknown HUD scenario: ${name}`);

  await waitForState(page, scenario => {
    const visible = selector => {
      const el = document.querySelector(selector);
      return Boolean(el && el.getClientRects().length && getComputedStyle(el).visibility === 'visible');
    };
    const lobby = scenario === 'lobby';
    const dialog = lobby ? '#skirmish-lobby-modal[open]' : '#tech-tree-modal[open]';
    const civs = new Set(Array.from(document.querySelectorAll(`${dialog} button[data-civ]`))
      .filter(el => el.checkVisibility({ opacityProperty: true, visibilityProperty: true })).map(el => el.dataset.civ)).size;
    const contents = visible(`${dialog} ${lobby ? '#lobby-launch-btn' : '.tt-card[data-kind="tech"]'}`);
    return { ready: visible(dialog) && contents && civs >= 8, dialog, civs, contents };
  }, `HUD state "${name}"`, 4_000, name);
}

export async function measure(page, state = 'main', diagnostic) {
  if (state !== 'epic_late_war') return measureScene(page, state, diagnostic);
  try {
    return await measureScene(page, state, diagnostic);
  } finally {
    // A failed camera or HUD assertion must not leave the following check paused.
    await page.evaluate(() => window.__empireQaBattlefield?.resumeOpening?.());
  }
}

async function measureScene(page, state, diagnostic) {
  const initial = await page.evaluate(readScreenCover, { state });
  if (initial.failures.length) return initial;
  const focus = state === 'epic_late_war' ? await frameEpicBattle(page) : null;
  const metrics = await page.evaluate(async ({ state, diagnostic }) => {
    const failures = [];
    const home = state === 'home';
    const visible = el => Boolean(el?.checkVisibility({ opacityProperty: true, visibilityProperty: true }));
    const topBar = document.querySelector('#top-bar');
    const controls = home ? document.querySelector('#home-screen') : topBar;
    const buttons = [...controls?.querySelectorAll('button') ?? []].filter(visible);
    if (!visible(controls) || !buttons.length) failures.push(`Missing visible ${home ? '#home-screen' : '#top-bar'} or controls`);
    if (home) {
      for (const selector of ['#top-bar', '#minimap-canvas', '#command-grid']) {
        if (visible(document.querySelector(selector))) failures.push(`Battle HUD visible on home screen: ${selector}`);
      }
      for (const label of ['遭遇战', '快速开始', '文明百科', '沙盒阅兵场', '游戏设置']) {
        const button = buttons.find(el => el.textContent.includes(label));
        if (!button) { failures.push(`Missing home entry: ${label}`); continue; }
        const bounds = button.getBoundingClientRect();
        const target = document.elementFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
        if (button.disabled || !button.contains(target)) failures.push(`Home entry cannot receive input: ${label}`);
      }
    }
    let controlsOverflowPx = 0;
    const dialog = document.querySelector('dialog[open]');
    const elements = controls ? [controls, ...buttons] : [];
    if (dialog) elements.push(dialog);
    for (const el of elements) {
      const bounds = el.getBoundingClientRect();
      const vertical = home || el === dialog;
      const overflow = Math.max(0, bounds.right - innerWidth, -bounds.left, vertical ? bounds.bottom - innerHeight : 0, vertical ? -bounds.top : 0);
      controlsOverflowPx = Math.max(controlsOverflowPx, overflow);
      if (overflow > 0) {
        const name = el.id ? `#${el.id}` : `button[${el.title || el.textContent.trim()}]`;
        failures.push(`${name} crosses viewport by ${overflow.toFixed(1)} px`);
      }
    }
    const documentOverflowPx = Math.max(0, ...[document.documentElement, document.body].map(el =>
      Math.max(el.scrollWidth - el.clientWidth, home ? el.scrollHeight - innerHeight : 0)));
    if (documentOverflowPx > 0) failures.push(`Document overflow: ${documentOverflowPx} px`);
    const metrics = {
      width: innerWidth, height: innerHeight, buttons: buttons.length,
      overflowPx: Math.ceil(Math.max(controlsOverflowPx, documentOverflowPx)), topBarOverflowPx: home ? 0 : controlsOverflowPx, documentOverflowPx,
      frames: 0, frameTimesMs: [], drawCallsPerFrame: null, peakDrawCalls: null, pixelSamples: 0, litPixelFraction: 0, failures,
    };
    if (home) {
      const art = document.querySelector('.home-key-art');
      const feature = document.querySelector('[data-home-feature]');
      if (!visible(art) || !art.complete || !art.naturalWidth || !art.naturalHeight) failures.push('Home illustration is missing or undecoded');
      if (!visible(feature)) failures.push('Featured civilization link is missing');
      else {
        const bounds = feature.getBoundingClientRect();
        if (!feature.contains(document.elementFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2)))
          failures.push('Featured civilization link cannot receive input');
      }
      metrics.coverArtwork = art?.currentSrc;
      const gameAssets = performance.getEntriesByType('resource').filter(entry => {
        const path = new URL(entry.name, location.href).pathname;
        return path.startsWith('/assets/textures/') || path.endsWith('.glb');
      });
      metrics.battlefieldAssetRequests = gameAssets.length;
      if (gameAssets.length || window.__empireQaGameContext) failures.push('Fresh home screen loaded battlefield resources or created a WebGL renderer');
      return metrics;
    }
    const gl = window.__empireQaGameContext;
    const canvas = document.querySelector('#game-canvas');
    if (!gl || gl.isContextLost() || !canvas || gl.canvas !== canvas || !gl.drawingBufferWidth || !gl.drawingBufferHeight) {
      failures.push('#game-canvas has no active WebGL drawing buffer');
      return metrics;
    }
    const rect = canvas.getBoundingClientRect();
    if (!rect.width || !rect.height || !canvas.checkVisibility({ opacityProperty: true, visibilityProperty: true })) {
      failures.push('#game-canvas is not visible');
    }
    const epic = state === 'epic_late_war';
    const world = epic && window.__empireQaWorldScene?.();
    if (epic && !world) {
      failures.push('No active world scene exposes the visible epic battle unit count');
      return metrics;
    }
    const army = () => {
      const { scenarioId, snapshot } = window.__empireQaBattlefield;
      return { scenarioId, tick: snapshot.tick, visibleUnits: world.userData.visibleUnitCount,
        liveUnits: snapshot.entities.filter(e => e.kind === 'unit' && e.hp > 0).length };
    };

    // Sample before Chromium discards the default WebGL drawing buffer at
    // compositing time. Only actual draws on the game's GL context count.
    // Multiple passes or draw calls in the same display frame count once.
    const thumbnail = document.createElement('canvas');
    thumbnail.width = 48;
    thumbnail.height = 32;
    const ctx = thumbnail.getContext('2d', { willReadFrequently: true });
    let firstStamp;
    let lastStamp;
    const draws = [];
    const samples = [];
    function sample() {
      ctx.drawImage(canvas, 0, 0, thumbnail.width, thumbnail.height);
      const rgba = ctx.getImageData(0, 0, thumbnail.width, thumbnail.height).data;
      let lit = 0;
      let low = 255;
      let high = 0;
      for (let i = 0; i < rgba.length; i += 4) {
        const value = Math.max(rgba[i], rgba[i + 1], rgba[i + 2]) * rgba[i + 3] / 255;
        low = Math.min(low, value);
        high = Math.max(high, value);
        if (value > 12) lit++;
      }
      return { lit: lit / (rgba.length / 4), range: high - low };
    }

    let queued = false;
    let calls = 0;
    let active = true;
    let measuring = true;
    // At 15–25 FPS a large battle needs longer to supply two whole tail frames.
    const minimumSpanMs = diagnostic?.windowMs ?? 1000;
    const windowLimit = diagnostic ? minimumSpanMs + 4500 : epic ? 16_000 : 4500;
    const timingDeadline = performance.now() + windowLimit;
    let lastPixelStamp = -Infinity;
    let done;
    const observation = new Promise(resolve => { done = resolve; });
    const onDraw = () => {
      calls++;
      if (queued) return;
      queued = true;
      queueMicrotask(() => {
        queued = false;
        const count = calls;
        calls = 0;
        const stamp = document.timeline.currentTime;
        if (!active || stamp === null) return;
        if (measuring) {
          if (stamp === lastStamp) {
            draws[draws.length - 1] += count;
            return;
          }
          if (firstStamp === undefined) firstStamp = stamp;
          else metrics.frameTimesMs.push(stamp - lastStamp);
          lastStamp = stamp;
          draws.push(count);
          // Aim for at least two tail frames and one second, with a bounded
          // capture time on slow hardware. Keep every observed interval.
          if ((metrics.frameTimesMs.length < 200 || stamp - firstStamp < minimumSpanMs) && stamp < timingDeadline) return;
          measuring = false;
          if (epic) metrics.epicBattle.end = army();
        }
        // End with two real colour samples. Synchronous GPU readbacks never
        // enter the distribution, and a late black frame still fails the check.
        if (stamp - lastPixelStamp >= 210) {
          try {
            samples.push(sample());
            lastPixelStamp = stamp;
            if (samples.length === 2) done();
          } catch (error) {
            failures.push(`#game-canvas pixel read failed: ${error.message}`);
            done();
          }
        }
      });
    };
    const restore = [];
    const timer = setTimeout(done, windowLimit + 1500);
    let stateTimer;
    if (diagnostic) {
      metrics.gatherTimeline = [];
      const sampleWorker = () => {
        const snapshot = window.__empireQaBattlefield.snapshot;
        const unit = snapshot.entities.find(e => e.id === diagnostic.workerId);
        metrics.gatherTimeline.push({
          timestampMs: performance.now(), tick: snapshot.tick, action: unit?.action,
          target: unit?.interactTargetId, carried: unit?.carryAmount ?? 0, type: unit?.carryType,
          x: unit?.x, y: unit?.y, submittedFrames: draws.length, lastFrameMs: metrics.frameTimesMs.at(-1),
          lastFrameDrawCalls: draws.at(-1), heapBytes: performance.memory?.usedJSHeapSize,
        });
      };
      sampleWorker();
      stateTimer = setInterval(sampleWorker, 200);
    }
    try {
      for (const name of ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced', 'drawRangeElements']) {
        const method = gl[name];
        if (typeof method !== 'function') continue;
        const own = Object.getOwnPropertyDescriptor(gl, name);
        gl[name] = function () {
          const result = method.apply(this, arguments);
          onDraw();
          return result;
        };
        restore.push(() => { if (own) Object.defineProperty(gl, name, own); else delete gl[name]; });
      }
      if (epic) {
        metrics.epicBattle = { start: army() };
        if (!window.__empireQaBattlefield.resumeOpening?.()) throw new Error('Epic battle opening did not resume at 1×');
      }
      await observation;
    } finally {
      active = false;
      clearTimeout(timer);
      if (stateTimer !== undefined) clearInterval(stateTimer);
      for (const undo of restore) undo();
    }
    metrics.frames = draws.length;
    // Together with the unrounded intervals this anchors every submitted frame
    // on the document timeline without instrumenting the per-draw hot path.
    metrics.firstFrameTimestampMs = firstStamp;
    if (epic) {
      const { start } = metrics.epicBattle;
      const end = metrics.epicBattle.end;
      if (metrics.frameTimesMs.length < 100) failures.push('Epic battle supplied fewer than 100 frame intervals for the 1% low');
      if (!end || start.scenarioId !== state || end.scenarioId !== state) failures.push('Epic battle worker changed during capture');
      else if (end.tick <= start.tick) failures.push(`Epic battle simulation did not advance from tick ${start.tick} during capture`);
    }
    const elapsed = firstStamp === undefined ? 0 : lastStamp - firstStamp;
    if (diagnostic && elapsed < minimumSpanMs) failures.push(`Gather window ended early at ${elapsed.toFixed(1)} ms`);
    // The hooks may attach or detach partway through the first and last display frames.
    const complete = draws.slice(1, -1);
    if (complete.length) {
      metrics.drawCallsPerFrame = Math.round(10 * complete.reduce((sum, count) => sum + count, 0) / complete.length) / 10;
      metrics.peakDrawCalls = Math.max(...complete);
    }
    metrics.pixelSamples = samples.length;
    metrics.litPixelFraction = samples.at(-1)?.lit ?? 0;
    if (metrics.frames < 3 || elapsed < 500) failures.push(`#game-canvas stopped rendering: ${metrics.frames} WebGL frames over ${Math.round(elapsed)} ms`);
    if (samples.length < 2 || samples.slice(-2).some(s => s.lit < 0.01 || s.range < 6)) {
      failures.push(`#game-canvas black or flat: last samples ${JSON.stringify(samples.slice(-2))}`);
    }
    return metrics;
  }, { state, diagnostic }, diagnostic ? diagnostic.windowMs + 12_000 : undefined);
  if (metrics.epicBattle) metrics.epicBattle.focusTile = focus;
  Object.assign(metrics, summarizeFrameTimes(metrics.frameTimesMs));
  if (state === 'civ_parade') {
    const { failures, ...evidence } = await page.evaluate(readParadeEvidence);
    metrics.parade = evidence;
    metrics.failures.push(...failures);
  }
  const cover = await page.evaluate(readScreenCover, { state });
  metrics.bootSplashVisible = cover.bootSplashVisible;
  metrics.loadingCurtainVisible = cover.loadingCurtainVisible;
  metrics.openDialogs = cover.openDialogs;
  metrics.failures.push(...cover.failures);
  return metrics;
}
