import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const withTs = process.argv[2] === '--with-ts';
const [glue, registryPath, ...traces] = process.argv.slice(withTs ? 3 : 2);
if (!glue || !registryPath || !traces.length) {
  throw new Error('Usage: node tools/sim-parity/wasm-check.mjs [--with-ts] <empire_sim.js> <registry.json> <trace.json>...');
}

const { initSync, WasmMatch } = await import(pathToFileURL(resolve(glue)).href);
initSync({ module: readFileSync(glue.replace(/\.js$/, '_bg.wasm')) });
const registry = readFileSync(registryPath);
const tsEngine = withTs ? await loadTsReference() : undefined;
for (const path of traces) {
  const trace = JSON.parse(readFileSync(path, 'utf8'));
  const instance = new WasmMatch(registry, JSON.stringify(trace.config));
  const reference = tsEngine?.(trace.config);
  try {
    assert.equal(instance.tick(), 0);
    assert.equal(instance.state_hash(), trace.hashes[0], `${path} initial state mismatch`);
    assert.throws(() => instance.step('[{"type":"unknown"}]'), /unknown variant/);
    assert.equal(instance.tick(), 0, 'a command decoding error leaves the engine at the same boundary');
    const orders = new Map(trace.commandLog.map(({ tick, commands }) => [tick, { commands, json: JSON.stringify(commands) }]));
    const samples = [];
    const tsSamples = [];
    let gameOver = null;
    for (let tick = 0; tick < trace.hashes.length - 1; tick++) {
      const order = orders.get(tick);
      const expected = trace.hashes[tick + 1];
      if (reference) {
        const started = performance.now();
        reference.step(order?.commands);
        tsSamples.push(performance.now() - started);
        assert.equal(reference.computeStateHash(), expected, `${path} TS fixed stream changed at boundary ${tick + 1}`);
        reference.drainRenderEvents(-1);
      }
      const start = performance.now();
      instance.step(order?.json ?? '[]');
      samples.push(performance.now() - start);
      const actual = instance.state_hash();
      assert.equal(actual, expected, `${path} first mismatch at boundary ${tick + 1}, TS=${expected}, WASM=${actual}`);
      for (const event of JSON.parse(instance.drain_events())) if (event.type === 'game_over') gameOver ??= event;
    }
    if (trace.auditEndgame) assert.deepEqual(gameOver, trace.gameOver, `${path} decision result`);
    assert.equal(instance.tick(), samples.length);
    const replay = JSON.parse(instance.export_replay());
    assert.equal(replay.finalTick, samples.length);
    assert.equal(replay.checksums.at(-1)?.stateHash, instance.checkpoint_hash());
    const ts = reference ? `, TS ${measure(tsSamples)}` : '';
    console.log(`${path} ${samples.length} ticks, finalHash=${trace.hashes.at(-1)}, WASM ${measure(samples)}${ts}`);
  } finally {
    instance.free();
  }
}

function measure(samples) {
  samples.sort((a, b) => a - b);
  const mean = samples.reduce((sum, sample) => sum + sample, 0) / samples.length;
  const p99 = samples[Math.ceil(samples.length * 0.99) - 1];
  return `step mean ${mean.toFixed(4)} ms, P99 ${p99.toFixed(4)} ms`;
}

async function loadTsReference() {
  const [{ BASE_CONTENT_PACK, ContentRegistry }, { SimEngine }] = await Promise.all([
    import('../../packages/data/dist/index.js'), import('../../packages/sim/dist/index.js'),
  ]);
  const compiled = new ContentRegistry([BASE_CONTENT_PACK]);
  return config => {
    const engine = new SimEngine(compiled, config);
    engine.aiControllers.clear();
    engine.setAIController = () => {};
    return engine;
  };
}
