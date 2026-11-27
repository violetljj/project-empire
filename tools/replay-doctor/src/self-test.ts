import assert from 'node:assert/strict';
import type { ReplayDocument, SimCommand } from '../../../packages/contracts/dist/index.js';
import { BASE_CONTENT_PACK } from '../../../packages/data/dist/index.js';
import { compare, createEngine, prepare, verify } from './playback.js';
import { stateDiff } from './diff.js';

const forkTick = 137;
export function fixture(fork: 'none' | 'train' | 'temporary') {
  const doc: ReplayDocument = {
    formatVersion: 1, seed: 14014, packIds: [BASE_CONTENT_PACK.id], mapTemplateId: 'open_plains', mapSizeTiles: 64,
    players: BASE_CONTENT_PACK.civilizations.slice(0, 2).map((civ, i) => ({
      playerId: i, name: civ.displayName, civId: civ.id, team: i, colorIndex: i, isAI: false,
    })),
    commandLog: [], checksums: [],
  };
  const engine = createEngine(doc);
  const town = [...engine.entities.values()].find(e => e.ownerId === 0 && e.defId === 'town_center')!;
  const worker = [...engine.entities.values()].find(e => e.ownerId === 0 && e.defId === 'villager')!;
  for (let tick = 0; tick <= 300; tick++) {
    const commands: SimCommand[] = [];
    if (tick === 7) commands.push({ type: 'move', playerId: 0, entityIds: [worker.id], target: { x: worker.x + 2000, y: worker.y } });
    if (tick === forkTick && fork === 'train') commands.push({ type: 'train', playerId: 0, buildingId: town.id, unitDefId: 'villager', count: 1 });
    if (fork === 'temporary' && (tick === forkTick || tick === forkTick + 1)) {
      commands.push({ type: 'debug_set_flags', playerId: 0, instantBuild: tick === forkTick });
    }
    engine.step(commands);
  }
  return prepare(engine.exportReplay());
}

function testDepthFork(doc: ReplayDocument) {
  const recordings = ['agrarian', 'mercantile'].map(policyId => {
    const engine = createEngine(doc);
    engine.step([{ type: 'debug_spawn_entity', playerId: 0, ownerId: 0, defId: 'trade_cart', tileX: 16, tileY: 16 }]);
    const cart = [...engine.entities.values()].find(e => e.defId === 'trade_cart' && e.ownerId === 0)!;
    const commands: SimCommand[] = [{ type: 'set_economic_policy', playerId: 0, policyId }];
    if (policyId === 'mercantile') commands.push({ type: 'set_trade_cargo', playerId: 0, entityIds: [cart.id], resource: 'wood' });
    engine.step(commands);
    return prepare(engine.exportReplay());
  });
  const { split, verifiedA, verifiedB } = compare(recordings[0]!, recordings[1]!);
  assert.equal(verifiedA.mismatches + verifiedB.mismatches, 0);
  assert.ok(split?.reproduced);
  assert.equal(split.tick, 1);
  const fields = stateDiff(split.left, split.right);
  assert.ok(fields.includes('player[0].economicPolicyId: "agrarian" -> "mercantile"'));
  assert.ok(fields.some(line => line.startsWith('player[0].policyCooldownTicks:')));
  assert.ok(fields.some(line => line.includes('trade_cart].tradeCargoResource:') && line.endsWith(' -> "wood"')));
  console.log('[replay:doctor] PASS · M10A divergence at command tick 1:\n  ' + fields.join('\n  '));
}

export function selfTest() {
  const base = fixture('none'), changed = fixture('train');
  assert.equal(verify(base).mismatches, 0);
  assert.equal(verify(changed).mismatches, 0);
  assert.ok(base.checks.length >= 3);
  assert.equal(compare(base, base).split, undefined);
  const { split, verifiedA, verifiedB } = compare(base, changed);
  assert.ok(split);
  assert.equal(split.tick, forkTick);
  assert.ok(split.reproduced);
  assert.equal(verifiedA.mismatches + verifiedB.mismatches, 0);
  const fields = stateDiff(split.left, split.right);
  assert.ok(fields.some(line => line.includes('.resources.food')));
  assert.ok(fields.some(line => line.includes('town_center].productionQueue')));
  const tampered = verify(prepare({ ...changed.doc, checksums: base.checks }));
  assert.equal(tampered.first?.previous, 100);
  assert.equal(tampered.first?.tick, 200);
  assert.equal(tampered.mismatches, 2);
  const temporary = fixture('temporary');
  assert.deepEqual(base.checks, temporary.checks);
  assert.equal(compare(base, temporary).split?.tick, forkTick);
  console.log('[replay:doctor] PASS · 301 steps, ' + base.checks.length + '/' + base.checks.length
    + ' checkpoints. Single-file corruption: first failed checkpoint 200 (previous match 100).');
  console.log('[replay:doctor] First divergent command tick ' + split.tick + ' (A -> B):\n  ' + fields.join('\n  '));
  console.log('[replay:doctor] PASS · one-tick divergence at ' + forkTick + ' also detected despite all recorded checksums matching.');
  testDepthFork(base.doc);
}
