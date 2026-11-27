import { setTimeout as delay } from 'node:timers/promises';

export async function installProbes(page) {
  await page.addInitScript(() => {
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

export async function waitForGame(page) {
  await waitForState(page, () => {
    const canvas = document.querySelector('#game-canvas');
    const context = window.__empireQaGameContext;
    const population = document.querySelector('#res-pop')?.textContent ?? '';
    const map = document.querySelector('#map-scale')?.textContent ?? '';
    const webgl = Boolean(context && context.canvas === canvas && !context.isContextLost());
    return { ready: webgl && /\d/.test(population) && /\d/.test(map), map, population, webgl };
  }, 'Game canvas and first simulation snapshot', 20_000);
}

export async function showScenario(page, name) {
  const openModal = await page.evaluate(() => document.querySelector('dialog[open]')?.id ?? '');
  if (openModal) await page.press('Escape');

  if (name === 'villager') await page.click('#btn-idle-vil');
  else if (name === 'lobby') await page.click('#btn-lobby');
  else if (name === 'techtree') await page.press('t');
  else throw new Error(`Unknown HUD scenario: ${name}`);

  await waitForState(page, scenario => {
    const visible = selector => {
      const el = document.querySelector(selector);
      return Boolean(el && el.getClientRects().length && getComputedStyle(el).visibility === 'visible');
    };
    if (scenario === 'villager') {
      const title = document.querySelector('#sel-title')?.textContent ?? '';
      const buildTabs = visible('#vil-build-tabs');
      const commands = visible('#command-grid button');
      return { ready: Boolean(title && visible('#selection-panel') && buildTabs && commands), title, buildTabs, commands };
    }
    const lobby = scenario === 'lobby';
    const dialog = lobby ? '#skirmish-lobby-modal[open]' : '#tech-tree-modal[open]';
    const civs = new Set(Array.from(document.querySelectorAll(`${dialog} button[data-civ]`), el => el.dataset.civ)).size;
    const contents = visible(`${dialog} ${lobby ? '#lobby-launch-btn' : '.tt-card[data-kind="tech"]'}`);
    return { ready: visible(dialog) && contents && civs >= 8, dialog, civs, contents };
  }, `HUD state "${name}"`, 4_000, name);
}

export async function measure(page) {
  return page.evaluate(async () => {
    const failures = [];
    const topBar = document.querySelector('#top-bar');
    const buttons = [...document.querySelectorAll('#top-bar button')].filter(el => el.getClientRects().length);
    if (!topBar?.getClientRects().length || !buttons.length) failures.push('Missing visible #top-bar or controls');
    let topBarOverflowPx = 0;
    for (const el of topBar ? [topBar, ...buttons] : []) {
      const bounds = el.getBoundingClientRect();
      const overflow = Math.max(0, bounds.right - innerWidth, -bounds.left);
      topBarOverflowPx = Math.max(topBarOverflowPx, overflow);
      if (overflow > 1) {
        const name = el.id ? `#${el.id}` : `button[${el.title || el.textContent.trim()}]`;
        failures.push(`${name} crosses viewport by ${overflow.toFixed(1)} px (left=${bounds.left.toFixed(1)}, right=${bounds.right.toFixed(1)}, width=${innerWidth})`);
      }
    }
    const documentOverflowPx = Math.max(0, ...[document.documentElement, document.body].map(el => el.scrollWidth - el.clientWidth));
    if (documentOverflowPx > 0) failures.push(`Document horizontal overflow: ${documentOverflowPx} px`);
    const metrics = {
      width: innerWidth, height: innerHeight, buttons: buttons.length,
      overflowPx: Math.ceil(Math.max(topBarOverflowPx, documentOverflowPx)), topBarOverflowPx, documentOverflowPx,
      frames: 0, fps: 0, drawCallsPerFrame: null, peakDrawCalls: null, pixelSamples: 0, litPixelFraction: 0, failures,
    };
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

    // Sample before Chromium discards the default WebGL drawing buffer at
    // compositing time. Only actual draws on the game's GL context count.
    // Multiple passes or draw calls in the same display frame count once.
    const thumbnail = document.createElement('canvas');
    thumbnail.width = 48;
    thumbnail.height = 32;
    const ctx = thumbnail.getContext('2d', { willReadFrequently: true });
    const stamps = [];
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
    let lastSample = -Infinity;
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
        if (stamp === stamps.at(-1)) {
          draws[draws.length - 1] += count;
          return;
        }
        stamps.push(stamp);
        draws.push(count);
        try {
          if (stamp - lastSample >= 210) {
            samples.push(sample());
            lastSample = stamp;
          }
          if (stamps.length >= 3 && stamp - stamps[0] >= 500) done();
        } catch (error) {
          failures.push(`#game-canvas pixel read failed: ${error.message}`);
          done();
        }
      });
    };
    const restore = [];
    const timer = setTimeout(done, 5_000);
    try {
      for (const name of ['drawArrays', 'drawElements', 'drawArraysInstanced', 'drawElementsInstanced', 'drawRangeElements']) {
        const method = gl[name];
        if (typeof method !== 'function') continue;
        const own = Object.getOwnPropertyDescriptor(gl, name);
        gl[name] = function (...args) {
          const result = method.apply(this, args);
          onDraw();
          return result;
        };
        restore.push(() => { if (own) Object.defineProperty(gl, name, own); else delete gl[name]; });
      }
      await observation;
    } finally {
      active = false;
      clearTimeout(timer);
      for (const undo of restore) undo();
    }
    metrics.frames = stamps.length;
    const elapsed = stamps.length ? stamps.at(-1) - stamps[0] : 0;
    metrics.fps = elapsed > 0 ? Math.round((stamps.length - 1) * 10000 / elapsed) / 10 : 0;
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
  });
}
