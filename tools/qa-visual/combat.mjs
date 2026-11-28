import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { ensureClientBuild } from '../desktop-launcher/src/client-build.js';
import { startDesktopHost } from '../desktop-launcher/src/launcher.js';
import { launchBrowser } from './browser.mjs';
import { installProbes, measure, waitForGame } from './probes.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const scenario = 'siege_battle';
const tickBatch = 20;

// Install only in the QA tab. Hold the scenario at its opening snapshot until
// the real client has rendered and received the player's input.
function installCombatControl() {
  // Keep the battle sounds, while avoiding soundtrack streaming and crossfades
  // in the isolated benchmark profile.
  localStorage.setItem('empire.audio', JSON.stringify({ musicEnabled: false }));
  const seed = Number(new URLSearchParams(location.search).get('combatSeed'));
  const state = window.__empireQaCombat = { orders: [], error: null, running: false };
  const post = Worker.prototype.postMessage;
  Worker.prototype.postMessage = function (message, ...transfer) {
    if (message?.type === 'init_scenario' && message.scenarioId === 'siege_battle') {
      state.worker = this;
      this.addEventListener('message', ({ data }) => {
        if (data.type === 'error') state.error = data.message;
      });
      post.call(this, { ...message, seed }, ...transfer);
      return post.call(this, { type: 'set_speed', speed: 0 });
    }
    if (this === state.worker) {
      if (message.type === 'set_speed' && message.speed > 0 && !state.running) return;
      if (message.type === 'command') state.orders.push(message.command);
    }
    return post.call(this, message, ...transfer);
  };
}

function readOpening({ scenario, seed }) {
  const { map, scenarioId, snapshot } = window.__empireQaBattlefield;
  if (scenarioId !== scenario || map.seed !== seed) throw new Error(`Unexpected battlefield: ${scenarioId}, seed ${map.seed}`);
  const local = snapshot.viewerPlayerId;
  const unit = snapshot.entities.find(e => e.kind === 'unit' && e.ownerId === local && e.hp > 0);
  const sides = snapshot.players.map(p => p.playerId);
  const canvas = document.getElementById('game-canvas');
  const rect = canvas.getBoundingClientRect();
  const point = { x: rect.left + rect.width * 0.55, y: rect.top + rect.height * 0.5 };
  if (!unit || sides.length !== 2 || document.elementFromPoint(point.x, point.y) !== canvas) {
    throw new Error('The siege opening has no controllable unit, opponent, or clickable battlefield.');
  }
  return { local, unit: unit.id, point };
}

// Advance through the same Worker and capture evidence only after the HUD has
// consumed the corresponding snapshot. Each batch leaves the browser a paint.
async function runBattle({ opening, ticks, batch, realtime }) {
  const control = window.__empireQaCombat;
  const read = () => window.__empireQaBattlefield.snapshot;
  const order = control.orders.find(c => c.type === 'attack_move' && c.playerId === opening.local && c.entityIds.includes(opening.unit));
  if (!order) throw new Error('The keyboard and canvas click did not issue the selected unit an attack-move.');
  const initial = read();
  const limit = initial.tick + ticks;
  const sides = initial.players.map(p => p.playerId);
  const previous = new Map(initial.entities.filter(e => sides.includes(e.ownerId)).map(e => [e.id, e]));
  const impacts = new Map(sides.map(id => [id, { playerId: id, healthLost: 0, casualties: 0, firstObservedTick: null }]));
  const deaths = new Set();
  const started = performance.now();
  const deadline = started + Math.max(8000, realtime ? ticks * 65 : 0);
  const nextFrame = () => new Promise(requestAnimationFrame);
  const painted = (snapshot) => document.getElementById('hash-readout')?.textContent ===
    'SYNC 0x' + snapshot.stateHash.toString(16).padStart(8, '0');

  if (realtime) {
    control.running = true;
    control.worker.postMessage({ type: 'set_speed', speed: 1 });
  }
  let snapshot = initial;
  try {
    while (snapshot.tick < limit) {
      const from = snapshot.tick;
      const target = realtime ? from + 1 : Math.min(from + batch, limit);
      if (!realtime) control.worker.postMessage({ type: 'step_ticks', ticks: target - from });
      do {
        await nextFrame();
        if (control.error) throw new Error(control.error);
        if (performance.now() > deadline) throw new Error(`Timed out waiting for a painted tick after ${from}.`);
        snapshot = read();
      } while (snapshot.tick < target || !painted(snapshot));

      for (const entity of snapshot.entities) {
        const prior = previous.get(entity.id);
        const impact = impacts.get(entity.ownerId);
        if (prior?.ownerId === entity.ownerId && impact && entity.hp < prior.hp) {
          impact.healthLost += prior.hp - entity.hp;
          impact.firstObservedTick ??= snapshot.tick;
        }
        if (impact) previous.set(entity.id, entity);
      }
      for (const event of snapshot.events) {
        if (event.type !== 'entity_died' || deaths.has(event.entityId)) continue;
        const impact = impacts.get(event.ownerId);
        if (!impact) continue;
        deaths.add(event.entityId);
        impact.casualties++;
        impact.firstObservedTick ??= snapshot.tick;
      }
    }
    const evidence = [...impacts.values()];
    if (evidence.some(side => side.firstObservedTick === null)) {
      throw new Error(`No two-sided combat damage through tick ${snapshot.tick}: ${JSON.stringify(evidence)}`);
    }
    return { startTick: initial.tick, endTick: snapshot.tick, stateHash: snapshot.stateHash, order: order.type,
      target: order.target, combatMs: Math.round(performance.now() - started), sides: evidence };
  } finally {
    if (realtime) control.worker.postMessage({ type: 'set_speed', speed: 0 });
  }
}

async function main() {
  const { values } = parseArgs({ options: {
    url: { type: 'string' }, seed: { type: 'string', default: '1000' },
    ticks: { type: 'string', default: '240' }, realtime: { type: 'boolean' }, help: { type: 'boolean', short: 'h' },
  } });
  if (values.help) {
    console.log('pnpm qa:combat [--url http://127.0.0.1:18787/] [--seed 1000] [--ticks 240] [--realtime]');
    return;
  }
  const seed = Number(values.seed), ticks = Number(values.ticks);
  if (!Number.isSafeInteger(seed) || seed < 0 || seed > 0x7fffffff ||
      !Number.isInteger(ticks) || ticks < 1 || ticks > 6000) throw new Error('Seed must be a nonnegative 31-bit integer and ticks must be 1–6000.');
  const started = performance.now();
  let server, browser;
  let interrupted = false;
  const interrupt = () => {
    interrupted = true;
    void browser?.close().catch(() => {});
  };
  process.once('SIGINT', interrupt);
  process.once('SIGTERM', interrupt);
  try {
    const setup = await Promise.allSettled([
      (async () => { if (!values.url) server = await startDesktopHost(await ensureClientBuild(root), 0, '127.0.0.1'); })(),
      launchBrowser().then(launched => { browser = launched; }),
    ]);
    for (const task of setup) if (task.status === 'rejected') throw task.reason;
    if (interrupted) throw new Error('Combat check interrupted.');
    const url = new URL(values.url ?? server.url);
    url.search = '';
    url.searchParams.set('scenario', scenario);
    url.searchParams.set('combatSeed', String(seed));
    const page = await browser.newPage(1280, 800);
    const issues = [];
    page.onIssue(issue => issues.push(issue));
    await installProbes(page);
    await page.addInitScript(installCombatControl);
    await page.goto(url.href);
    await waitForGame(page);
    const opening = await page.evaluate(readOpening, { scenario, seed });
    const readyMs = Math.round(performance.now() - started);
    await page.press('a');
    await page.clickAt(opening.point.x, opening.point.y);
    const result = await page.evaluate(runBattle, { opening, ticks, batch: tickBatch, realtime: !!values.realtime },
      Math.max(12000, values.realtime ? ticks * 65 + 3000 : 0));
    const { failures, fps, frames } = await measure(page, scenario);
    if (issues.length || failures.length) throw new Error(JSON.stringify({ issues, failures }));
    console.log(JSON.stringify({ status: 'PASS', scenario, seed, readyMs, ...result, fps, frames,
      elapsedMs: Math.round(performance.now() - started) }, null, 2));
  } finally {
    process.off('SIGINT', interrupt);
    process.off('SIGTERM', interrupt);
    const cleanup = await Promise.allSettled([browser?.close(), server?.close()]);
    for (const result of cleanup) {
      if (result.status === 'rejected') {
        console.error('[qa:combat] Cleanup failed: ' + result.reason);
        process.exitCode = 1;
      }
    }
  }
}

main().catch(error => { console.error('[qa:combat] ' + error.message); process.exitCode = 1; });
