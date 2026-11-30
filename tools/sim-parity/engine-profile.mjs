import { readFileSync } from 'node:fs';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../packages/data/dist/index.js';
import { SimEngine } from '../../packages/sim/dist/index.js';
import { stepGarrisonOrders } from '../../packages/sim/dist/engine/unit-orders.js';

const warmUp = 200;
const count = 2400;
const { config } = JSON.parse(readFileSync(new URL('./out/engine-empty.json', import.meta.url), 'utf8'));
const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function create(scope, timings) {
  const engine = new SimEngine(registry, config);
  if (scope === 'bare') {
    engine.pipeline.step = () => {};
    return engine;
  }
  const { state } = engine;
  const timed = (name, run) => timings ? () => {
    if (engine.tick < warmUp) return run();
    const start = performance.now();
    run();
    timings[name] += performance.now() - start;
  } : run;
  const garrison = timed('garrison', () => stepGarrisonOrders(engine, state));
  const beforeCombat = timed('before_combat_analytics', () => state.analytics?.beforeCombat(engine));
  const regiments = timed('regiment_analytics', () => state.analytics?.observeRegiments(engine));
  const visibility = timed('fog', () => {
    engine.fog.update(engine.entities.roster.sightSources, engine.players, registry);
  });
  const analytics = timed('observe_tick_analytics', () => state.analytics?.observeTick(engine, state.pendingEvents));
  engine.pipeline.step = () => {
    garrison();
    beforeCombat();
    regiments();
    if (engine.tick % 2 === 0) visibility();
    analytics();
  };
  return engine;
}

function measure(scope) {
  const engine = create(scope);
  for (let tick = 0; tick < warmUp; tick++) engine.step();
  const entities = engine.entities.roster.liveEntities.length;
  const population = [...engine.players.values()].reduce((sum, player) => sum + player.population, 0);
  const samples = [];
  const started = performance.now();
  for (let tick = 0; tick < count; tick++) {
    const before = performance.now();
    engine.step();
    samples.push(performance.now() - before);
  }
  const duration = performance.now() - started;
  const maxTick = samples.indexOf(Math.max(...samples)) + warmUp;
  const over = samples.filter(ms => ms > 12.5).length;
  samples.sort((a, b) => a - b);
  const hash = engine.computeStateHash();
  console.log(`TS ${scope} ${entities} entities, ${population} population, tick ${warmUp}..${engine.tick}, `
    + `TPS ${(1000 * count / duration).toFixed(2)}, P99 ${samples[Math.ceil(count * 0.99) - 1].toFixed(3)} ms, `
    + `max ${samples.at(-1).toFixed(3)} ms at tick ${maxTick}, over 12.5 ms ${over}/${count}, final hash ${hash}`);
  return hash;
}

measure('bare');
const hash = measure('core');
const times = { garrison: 0, before_combat_analytics: 0, regiment_analytics: 0, fog: 0, observe_tick_analytics: 0 };
const profiled = create('core', times);
for (let tick = 0; tick < warmUp + count; tick++) profiled.step();
if (profiled.computeStateHash() !== hash) throw new Error('Profiling changed the TS state');
for (const [phase, total] of Object.entries(times)) console.log(`${phase} mean_ms_per_tick=${(total / count).toFixed(6)}`);
