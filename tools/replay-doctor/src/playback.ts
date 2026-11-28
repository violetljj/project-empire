import { isDeepStrictEqual } from 'node:util';
import { ReplayDocumentSchema, type ReplayDocument, type SimCommand } from '../../../packages/contracts/dist/index.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/dist/index.js';
import type { SimEngine } from '../../../packages/sim/dist/index.js';
import { createReplayWorld, currentSimulation } from '../../../packages/client/src/worker/replay-setup.js';
import { candidateVersions, loadSimulation, type ReplaySimulation } from '../../../packages/client/src/worker/replay-versions.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const setupHashes = new WeakMap<SimEngine, number[]>();
export type Recording = ReturnType<typeof prepare>;

export function prepare(input: unknown) {
  const doc = ReplayDocumentSchema.parse(input);
  if (!isDeepStrictEqual(doc.packIds, registry.packIds)) {
    throw new Error('Unavailable replay pack selection: ' + JSON.stringify(doc.packIds) + '; installed: ' + registry.packIds.join(', '));
  }
  if (new Set(doc.players.map(p => p.playerId)).size !== doc.players.length) throw new Error('Duplicate player ID');
  const orders = new Map<number, SimCommand[]>();
  let lastTick = (doc.finalTick ?? 0) - 1;
  for (const { tick, commands } of doc.commandLog) {
    if (!Number.isSafeInteger(tick)) throw new Error('Invalid command tick: ' + tick);
    const prior = orders.get(tick);
    if (prior) for (const command of commands) prior.push(command);
    else orders.set(tick, [...commands]);
    lastTick = Math.max(lastTick, tick);
  }
  const checks = [...doc.checksums].sort((a, b) => a.tick - b.tick);
  for (const { tick, stateHash } of checks) {
    if (!Number.isSafeInteger(tick) || tick < 0 || stateHash < 0 || stateHash > 0xffffffff) {
      throw new Error('Invalid replay checkpoint: ' + JSON.stringify({ tick, stateHash }));
    }
    lastTick = Math.max(lastTick, tick);
  }
  return { doc, orders, checks, lastTick, rules: currentSimulation };
}

/** A damaged recording still needs a useful first bad tick. Prefer the kernel with the longest
 * matching checkpoint prefix; an exact match can be returned immediately. */
export async function prepareCompatible(input: unknown): Promise<Recording> {
  const rec = prepare(input);
  const versions = candidateVersions(rec.doc.simulationVersion, !!rec.checks.length);
  if (versions.length === 1) return { ...rec, rules: await loadSimulation(versions[0]!) };
  let best: Recording | undefined;
  let bestPrefix = -1;
  for (const version of versions) {
    const attempt = { ...rec, rules: await loadSimulation(version) };
    try {
      const engine = createEngine(rec.doc, rec.orders, Infinity, attempt.rules);
      let prefix = 0;
      for (const check of rec.checks) {
        advance(engine, attempt, check.tick);
        if ((setupHashes.get(engine)?.[check.tick] ?? recordedHash(engine)) !== check.stateHash) break;
        prefix++;
      }
      if (prefix === rec.checks.length) return attempt;
      if (prefix > bestPrefix) { best = attempt; bestPrefix = prefix; }
    } catch (error) {
      if (!best && version === versions.at(-1)) throw error;
    }
  }
  return best ?? rec;
}

export function createEngine(doc: ReplayDocument, orders = prepare(doc).orders, through = Infinity, rules: ReplaySimulation = currentSimulation) {
  const { mapTemplateId: templateId, mapSizeTiles: size } = doc;
  const activeRegistry = rules === currentSimulation ? registry : new rules.ContentRegistry([rules.BASE_CONTENT_PACK]);
  const scenario = rules.SANDBOX_SCENARIOS.find(s => s.id === templateId);
  if (!scenario && !activeRegistry.mapTemplates.has(templateId)) throw new Error('Unknown replay map template: ' + templateId);
  const hashes: number[] = [];
  const engine = createReplayWorld(doc, activeRegistry, rules, scenario?.id, false, orders,
    sim => hashes.push(recordedHash(sim)), through);
  if (engine.map.width !== size || engine.map.height !== size) throw new Error('Replay size differs from the registered map: ' + size);
  if (hashes.length) setupHashes.set(engine, hashes);
  return engine;
}

function advance(engine: SimEngine, rec: Recording, through: number) {
  while (engine.tick <= through) engine.step(rec.orders.get(engine.tick));
}

export function engineAt(rec: Recording, through: number) {
  const engine = createEngine(rec.doc, rec.orders, through, rec.rules);
  advance(engine, rec, through);
  return engine;
}

// exportReplay labels the state AFTER applying these orders and BEFORE tick++.
// Only relabel the private replay instance while calling the read-only hasher.
function recordedHash(engine: SimEngine) {
  const nextTick = engine.tick;
  try {
    engine.tick = nextTick - 1;
    return engine.computeStateHash();
  } finally { engine.tick = nextTick; }
}

// Bisect the equality of whole ranges. Equal end hashes do not imply equal
// histories: a changed order can be cancelled before the next checkpoint.
function firstMismatch(left: ArrayLike<number>, right: ArrayLike<number>) {
  const equal = (from: number, to: number) => {
    for (let i = from; i < to; i++) if (left[i] !== right[i]) return false;
    return true;
  };
  let lo = 0, hi = left.length;
  if (equal(lo, hi)) return -1;
  while (hi - lo > 1) {
    const mid = lo + Math.floor((hi - lo) / 2);
    if (equal(lo, mid)) lo = mid;
    else hi = mid;
  }
  return lo;
}

function finishVerification(rec: Recording, engine: SimEngine, actual: number[]) {
  for (const check of rec.checks.slice(actual.length)) {
    advance(engine, rec, check.tick);
    actual.push(setupHashes.get(engine)?.[check.tick] ?? recordedHash(engine));
  }
  advance(engine, rec, rec.lastTick);
  const index = firstMismatch(rec.checks.map(c => c.stateHash), actual);
  const first = rec.checks[index];
  return {
    checked: actual.length,
    mismatches: actual.filter((hash, i) => hash !== rec.checks[i]!.stateHash).length,
    first: first ? { ...first, actual: actual[index]!, previous: rec.checks[index - 1]?.tick } : undefined,
  };
}

export function verify(rec: Recording) {
  return finishVerification(rec, createEngine(rec.doc, rec.orders, Infinity, rec.rules), []);
}

function sample(rec: Recording, engine: SimEngine, actual: number[], tick: number) {
  let hash = setupHashes.get(engine)?.[tick];
  if (hash === undefined) {
    engine.step(rec.orders.get(tick));
    hash = recordedHash(engine);
  }
  while (rec.checks[actual.length]?.tick === tick) actual.push(hash);
  return hash;
}

function firstFork(a: Recording, b: Recording, left: SimEngine, right: SimEngine, actualA: number[], actualB: number[]) {
  const initialA = (left.tick ? engineAt(a, -1) : left).computeStateHash();
  const initialB = (right.tick ? engineAt(b, -1) : right).computeStateHash();
  if (initialA !== initialB) return { tick: 0, initial: true, leftHash: initialA, rightHash: initialB };
  const end = Math.min(a.lastTick, b.lastTick);
  let start = 0;
  const boundaries = [...new Set([...a.checks, ...b.checks].map(c => c.tick)
    .filter(t => t >= start && t <= end).concat(end))].sort((x, y) => x - y);
  for (const boundary of boundaries) {
    while (start <= boundary) {
      // Cap memory even for third-party documents with very sparse hashes.
      const len = Math.min(boundary - start + 1, 256);
      const ha = new Uint32Array(len), hb = new Uint32Array(len);
      for (let i = 0; i < len; i++) {
        ha[i] = sample(a, left, actualA, start + i);
        hb[i] = sample(b, right, actualB, start + i);
      }
      const index = firstMismatch(ha, hb);
      if (index >= 0) {
        return { tick: start + index, initial: false, leftHash: ha[index]!, rightHash: hb[index]! };
      }
      start += len;
    }
  }
}

export function compare(a: Recording, b: Recording) {
  // Run two independent engines even with identical inputs: determinism is under test.
  const left = createEngine(a.doc, a.orders, Infinity, a.rules), right = createEngine(b.doc, b.orders, Infinity, b.rules);
  const actualA: number[] = [], actualB: number[] = [];
  const fork = firstFork(a, b, left, right, actualA, actualB);
  const verifiedA = finishVerification(a, left, actualA);
  const verifiedB = finishVerification(b, right, actualB);
  if (!fork) return { verifiedA, verifiedB };
  const through = fork.initial ? -1 : fork.tick;
  const atA = engineAt(a, through), atB = engineAt(b, through);
  const hash = (e: SimEngine) => fork.initial ? e.computeStateHash() : recordedHash(e);
  const reproduced = hash(atA) === fork.leftHash && hash(atB) === fork.rightHash;
  return { verifiedA, verifiedB, split: { ...fork, left: atA, right: atB, reproduced } };
}
