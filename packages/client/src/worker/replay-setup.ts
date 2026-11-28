import type { ReplayDocument, SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SANDBOX_SCENARIOS, SimEngine, createSandboxScenario, generateStarterMap, type SandboxScenarioId } from '@empire/sim';
import { assignPlayerStarts } from './roster-builder.js';

export const currentSimulation = { BASE_CONTENT_PACK, ContentRegistry, SANDBOX_SCENARIOS, SimEngine,
  createSandboxScenario, generateStarterMap, assignPlayerStarts };
export type ReplayRules = Pick<ReplayDocument, 'victoryMode' | 'maxPopulationCap' | 'diplomacyLocked' |
  'startingAge' | 'startingResourcesMode' | 'revealMode' | 'treatyMinutes' | 'seasonsEnabled' | 'spawnLayout'>;

export function replayRules(config: ReplayRules): ReplayRules {
  const { victoryMode, maxPopulationCap, diplomacyLocked, startingAge, startingResourcesMode,
    revealMode, treatyMinutes, seasonsEnabled, spawnLayout } = config;
  return { victoryMode, maxPopulationCap, diplomacyLocked, startingAge, startingResourcesMode,
    revealMode, treatyMinutes, seasonsEnabled, spawnLayout };
}

export function createReplayWorld(replay: ReplayDocument, registry: ContentRegistry, rules: typeof currentSimulation,
  scenarioId: SandboxScenarioId | undefined, resume: boolean, orders: ReadonlyMap<number, SimCommand[]>,
  observeSetup?: (engine: SimEngine) => void, setupThrough = Infinity): SimEngine {
  const { seed, mapTemplateId, mapSizeTiles, players, spawnLayout } = replay;
  const scenario = scenarioId && rules.createSandboxScenario(scenarioId, registry, seed);
  const generated = scenario ? scenario.map : rules.generateStarterMap({
    templateId: mapTemplateId, seed, width: mapSizeTiles, height: mapSizeTiles, playerCount: players.length,
  });
  // Old recordings with no layout used the generator's unmodified starting slots.
  const map = !scenario && spawnLayout ? rules.assignPlayerStarts(generated, players, spawnLayout) : generated;
  const sim = new rules.SimEngine(registry, { ...replayRules(replay), seed, map, players });
  if (resume) {
    if (scenario) scenario.setup(sim);
    return sim;
  }
  sim.aiControllers.clear();
  if (!scenario) return sim;

  // Setup can install a patrol and step once, or advance an entire multi-tick gallery.
  // Reapply its world setup, but drive each of those ticks from the actual recorded orders.
  const step = sim.step;
  const stop = Symbol();
  const clearScriptedControllers = () => {
    for (const id of sim.aiControllers.keys()) {
      if (!sim.players.get(id)?.autopilotEnabled) sim.aiControllers.delete(id);
    }
  };
  sim.step = () => {
    if (sim.tick > setupThrough) throw stop;
    clearScriptedControllers();
    step.call(sim, orders.get(sim.tick));
    observeSetup?.(sim);
  };
  try { scenario.setup(sim); } catch (error) { if (error !== stop) throw error; }
  finally {
    sim.step = step;
    clearScriptedControllers();
  }
  return sim;
}
