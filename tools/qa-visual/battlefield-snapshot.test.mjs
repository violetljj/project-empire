import assert from 'node:assert/strict';
import { test } from 'node:test';
import { runInNewContext } from 'node:vm';
import { installBattlefieldSnapshot, readParadeEvidence } from './battlefield-snapshot.mjs';

function parade() {
  const players = Array.from({ length: 8 }, (_, i) => ({ playerId: 20 - i, civId: 'civ-' + i }));
  const entities = players.map(({ playerId }, i) => ({
    id: 100 + i, ownerId: playerId, kind: i % 2 ? 'unit' : 'building', hp: 1, action: 'idle', x: i * 1000 + 500, y: 500,
  }));
  return { scenarioId: 'civ_parade', snapshot: { tick: 67, mapWidth: 8, mapHeight: 1,
    fogGrid: new Uint8Array(8).fill(2), players, entities } };
}

test('parade counts eight distinct civilizations and records an actual visible entity for each', () => {
  const state = parade();
  state.snapshot.entities.push({ ...state.snapshot.entities[0], id: 150 });
  const result = readParadeEvidence(state);
  assert.deepEqual(result.failures, []);
  assert.equal(result.tick, 67);
  assert.equal(result.civilizations.length, 8);
  assert.deepEqual(result.civilizations.find(c => c.civId === 'civ-0'),
    { civId: 'civ-0', playerId: 20, entities: 2, exampleEntityId: 100 });
});

test('a player seat, neutral resource, dead unit or remembered entity cannot stand in for a civilization', () => {
  const state = parade();
  const { entities, fogGrid } = state.snapshot;
  entities[0].ownerId = -1;
  entities[1].hp = 0;
  entities[2].action = 'dead';
  entities[3].kind = 'resource';
  fogGrid[4] = 1;
  entities[5].x = -1000;
  entities[6].ownerId = 999;
  const result = readParadeEvidence(state);
  assert.equal(result.civilizations.length, 1);
  assert.match(result.failures[0], /1\/8 civilizations/);
  assert.equal(result.civilizations[0].civId, 'civ-7');
});

test('eight owners sharing seven civilizations fail, as does an eight-civilization snapshot from another scenario', () => {
  const state = parade();
  state.snapshot.players[7].civId = 'civ-0';
  assert.match(readParadeEvidence(state).failures[0], /7\/8/);
  assert.match(readParadeEvidence({ ...parade(), scenarioId: 'age_evolution' }).failures[0], /age_evolution/);
  assert.ok(readParadeEvidence(null).failures.length);
});

function observeWorkers() {
  class Worker extends EventTarget {
    sent = [];
    postMessage(...args) { this.sent.push(args); }
    receive(data) { this.dispatchEvent(new MessageEvent('message', { data })); }
  }
  const window = { Worker };
  runInNewContext('(' + installBattlefieldSnapshot.toString() + ')()', {
    window, document: { baseURI: 'http://localhost:5173/' }, URL,
  });
  return window;
}

test('worker observer follows the live game session without copying snapshots or generating commands', () => {
  const window = observeWorkers();
  const dev = new window.Worker('src/worker/sim.worker.ts?worker_file');
  const ready = { type: 'ready', ...parade(), map: { id: 'parade' } };
  dev.receive(ready);
  assert.equal(window.__empireQaBattlefield.map, ready.map);
  assert.equal(window.__empireQaBattlefield.snapshot, ready.snapshot);
  const unrelated = new window.Worker('other.worker.js');
  unrelated.receive({ ...ready, scenarioId: 'wrong' });
  assert.equal(window.__empireQaBattlefield.scenarioId, 'civ_parade');

  const next = { ...ready.snapshot, tick: 68 };
  dev.receive({ type: 'snapshot', snapshot: next });
  assert.equal(window.__empireQaBattlefield.snapshot, next);
  assert.equal(dev.sent.length, 0);
  const msg = { type: 'command', command: { type: 'gather', playerId: 0, entityIds: [12], resourceEntityId: 90 } };
  const transfer = [];
  dev.postMessage(msg, transfer);
  assert.equal(dev.sent.length, 1);
  assert.equal(dev.sent[0][0], msg);
  assert.equal(dev.sent[0][1], transfer);
  assert.deepEqual(structuredClone(window.__empireQaBattlefield.lastGather),
    { sequence: 1, tick: 68, playerId: 0, entityIds: [12], resourceEntityId: 90 });

  const built = new window.Worker('assets/sim.worker-AbC12_x.js');
  dev.receive(ready);
  assert.equal(window.__empireQaBattlefield, null);
  built.receive({ ...ready, scenarioId: 'age_evolution' });
  dev.receive({ type: 'snapshot', snapshot: next });
  assert.equal(window.__empireQaBattlefield.scenarioId, 'age_evolution');
  assert.equal(window.__empireQaBattlefield.snapshot, ready.snapshot);
  assert.equal(window.__empireQaBattlefield.lastGather, null);
});

test('only an epic battle opening is held, with one real 1× restart and no hold leaking to the next sandbox', () => {
  const window = observeWorkers();
  const worker = new window.Worker('assets/sim.worker-abc.js');
  const epic = { type: 'init_scenario', scenarioId: 'epic_late_war' };
  const speeds = () => worker.sent.flatMap(([m]) => m.type === 'set_speed' ? [m.speed] : []);
  worker.postMessage(epic);
  worker.postMessage({ type: 'set_speed', speed: 2 });
  worker.receive({ type: 'ready', scenarioId: epic.scenarioId, snapshot: { tick: 1 } });
  const resume = window.__empireQaBattlefield.resumeOpening;
  assert.deepEqual(speeds(), [0]);
  assert.equal(resume(), true);
  assert.equal(resume(), false);
  assert.deepEqual(speeds(), [0, 1]);
  worker.postMessage(epic);
  worker.postMessage({ type: 'init_scenario', scenarioId: 'civ_parade' });
  worker.postMessage({ type: 'set_speed', speed: 4 });
  worker.postMessage({ ...epic, showcase: true });
  assert.deepEqual(speeds(), [0, 1, 0, 4]);
});
