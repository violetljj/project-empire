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
async function selectSimulation(input: unknown): Promise<{ rec: Recording; matched?: SimEngine }> {
  const rec = prepare(input);
  const versions = candidateVersions(rec.doc.simulationVersion, !!rec.checks.length);
  if (versions.length === 1) return { rec: { ...rec, rules: await loadSimulation(versions[0]!) } };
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
      if (prefix === rec.checks.length) return { rec: attempt, matched: engine };
      if (prefix > bestPrefix) { best = attempt; bestPrefix = prefix; }
    } catch (error) {
      if (!best && version === versions.at(-1)) throw error;
    }
  }
  return { rec: best ?? rec };
}

export async function prepareCompatible(input: unknown): Promise<Recording> {
  return (await selectSimulation(input)).rec;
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

interface Verification {
  checked: number;
  mismatches: number;
  first?: { tick: number; stateHash: number; actual: number; previous?: number };
}

const progress = (checked = 0): Verification => ({ checked, mismatches: 0 });
type FailureContext = (engine: SimEngine, rec: Recording, tick: number, previous?: number) => void;

function account(rec: Recording, result: Verification, actual: number): void {
  const index = result.checked++;
  const expected = rec.checks[index]!;
  if (expected.stateHash === actual) return;
  result.mismatches++;
  result.first ??= { ...expected, actual, previous: rec.checks[index - 1]?.tick };
}

function finishVerification(rec: Recording, engine: SimEngine, result: Verification, capture?: FailureContext) {
  while (result.checked < rec.checks.length) {
    const { tick } = rec.checks[result.checked]!;
    advance(engine, rec, tick);
    account(rec, result, setupHashes.get(engine)?.[tick] ?? recordedHash(engine));
    if (capture && result.first) {
      // Sandbox bootstrap can advance past a failed setup tick; only that
      // exceptional case needs a second world to recover the exact fields.
      capture(engine.tick === tick + 1 ? engine : engineAt(rec, tick), rec, tick, result.first.previous);
      capture = undefined;
    }
  }
  advance(engine, rec, rec.lastTick);
  return result;
}

export function verify(rec: Recording) {
  return finishVerification(rec, createEngine(rec.doc, rec.orders, Infinity, rec.rules), progress());
}

/** A perfect legacy version probe has already replayed and checked the whole
 * recorded prefix. Continue *that engine* through the quiet tail. No cache;
 * ambiguous or damaged inputs are still checked completely on the best kernel. */
export async function inspectRecording(input: unknown, capture?: FailureContext) {
  const { rec, matched } = await selectSimulation(input);
  const engine = matched ?? createEngine(rec.doc, rec.orders, Infinity, rec.rules);
  const verified = finishVerification(rec, engine, progress(matched ? rec.checks.length : 0), capture);
  return { rec, verified };
}

function sample(rec: Recording, engine: SimEngine, result: Verification, tick: number) {
  let hash = setupHashes.get(engine)?.[tick];
  if (hash === undefined) {
    engine.step(rec.orders.get(tick));
    hash = recordedHash(engine);
  }
  while (rec.checks[result.checked]?.tick === tick) account(rec, result, hash);
  return hash;
}

function firstFork(a: Recording, b: Recording, left: SimEngine, right: SimEngine, actualA: Verification, actualB: Verification) {
  const initialA = (left.tick ? engineAt(a, -1) : left).computeStateHash();
  const initialB = (right.tick ? engineAt(b, -1) : right).computeStateHash();
  if (initialA !== initialB) return { tick: 0, initial: true, leftHash: initialA, rightHash: initialB };
  const end = Math.min(a.lastTick, b.lastTick);
  // Compare as we step: a transient divergence can disappear even before the
  // following checkpoint. After a fork, both passes still verify every checksum.
  for (let tick = 0; tick <= end; tick++) {
    const leftHash = sample(a, left, actualA, tick);
    const rightHash = sample(b, right, actualB, tick);
    if (leftHash !== rightHash) return { tick, initial: false, leftHash, rightHash };
  }
}

export function compare(a: Recording, b: Recording) {
  // Run two independent engines even with identical inputs: determinism is under test.
  const left = createEngine(a.doc, a.orders, Infinity, a.rules), right = createEngine(b.doc, b.orders, Infinity, b.rules);
  const actualA = progress(), actualB = progress();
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

/** First changed input, not necessarily the cause of a state divergence.
 * An ignored or redundant order is still valuable evidence. Command bundles
 * may be unsorted, or split between multiple entries at the same tick. */
export function firstChangedOrder(a: Recording, b: Recording) {
  let tick = Infinity;
  for (const [t, commands] of a.orders) {
    if (t < tick && !isDeepStrictEqual(commands, b.orders.get(t) ?? [])) tick = t;
  }
  for (const [t, commands] of b.orders) {
    if (t < tick && commands.length && !a.orders.has(t)) tick = t;
  }
  if (!Number.isFinite(tick)) return;
  const left = a.orders.get(tick) ?? [], right = b.orders.get(tick) ?? [];
  let slot = 0;
  while (slot < left.length && slot < right.length && isDeepStrictEqual(left[slot], right[slot])) slot++;
  return { tick, slot, left: left[slot], right: right[slot] };
}
