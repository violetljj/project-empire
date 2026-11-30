import { readFile } from 'node:fs/promises';
import { join, relative } from 'node:path';
import type { Plugin } from 'esbuild';
import ts from 'typescript';
import { stages, type Stage } from './clock.js';

type Targets = Partial<Record<Stage, readonly string[]>>;

// The module contents are wrapped in the in-memory profiling build. Match source
// paths and AST names exactly so refactors cannot quietly produce zero timings.
const simHooks: Record<string, Targets> = {
  'engine.ts': {
    commands: ['SimEngine.dispatchTick'],
    'ai-context': ['SimEngine.getPlayerView'],
    snapshot: ['SimEngine.getIncrementalRenderSnapshot'],
    'history-analytics': ['SimEngine.computeStateHash'],
  },
  'engine/power-rating.ts': { 'ai-context': ['publicPowerRatings'] },
  'engine/movement-phase.ts': { 'movement-pathfinding': ['MovementPhase.step'] },
  'engine/unit-orders.ts': { 'movement-pathfinding': ['stepGarrisonOrders'] },
  'engine/production-phase.ts': { 'economy-production': ['stepProduction'] },
  'engine/tick-pipeline.ts': { 'economy-production': ['TickPipeline.stepRelics'] },
  'engine/match-setup.ts': { 'victory-diplomacy': ['stepTreaty'] },
  'engine/match-analytics.ts': {
    'history-analytics': ['MatchAnalyticsTracker.step', 'MatchAnalyticsTracker.observeTick',
      'MatchAnalyticsTracker.beforeCombat', 'MatchAnalyticsTracker.observeRegiments'],
  },
  'nav/orca.ts': { 'orca-contact': ['OrcaSolver.beginFrame', 'OrcaSolver.solve'] },
  'nav/contact.ts': { 'orca-contact': ['restingPush', 'resolveContacts'] },
  'nav/yield-motion.ts': { 'orca-contact': ['yieldToTraffic'] },
  'nav/march.ts': { 'movement-pathfinding': ['MarchPlanner.issue', 'MarchPlanner.refresh', 'planRoute'] },
  'nav/clearance-path.ts': { 'movement-pathfinding': ['findClearancePath'] },
  'nav/parked-path.ts': { 'movement-pathfinding': ['aroundParked'] },
  'nav/hpa-pathfinder.ts': { 'movement-pathfinding': ['HpaPathfinder.findPath'] },
  'nav/flow-field.ts': { 'movement-pathfinding': ['FlowFieldCache.get', 'FlowField.distance'] },
  'systems/building-auras.ts': { 'economy-production': ['stepBuildingAuras'] },
  'systems/influence.ts': { 'economy-production': ['currentInfluenceBonuses'] },
  'systems/economy.ts': { 'economy-production': ['stepEconomySystem'] },
  'systems/trade-civic.ts': { 'economy-production': ['stepTradeAndGatesSystem'] },
  'systems/combat.ts': { combat: ['stepCombatSystem'] },
  'systems/fog.ts': { fog: ['FogOfWarSystem.update'] },
  'systems/victory.ts': { 'victory-diplomacy': ['stepVictorySystem'] },
  'systems/terms.ts': { 'victory-diplomacy': ['stepTerms', 'executeTermsCommand'] },
  'systems/war-weariness.ts': { 'victory-diplomacy': ['stepWarWeariness'] },
  'ai/hierarchical-ai.ts': { 'ai-context': ['HierarchicalAIController.decide'] },
  'ai/unit-micro.ts': { 'ai-micro': ['UnitMicro.skirmish', 'UnitMicro.protectScout', 'UnitMicro.activateAbilities'] },
  'ai/civic-micro.ts': { 'ai-micro': ['CivicMicro.manage', 'CivicMicro.exchange'] },
  'ai/economy-manager.ts': {
    'ai-micro': ['EconomyManager.gather', 'EconomyManager.repair', 'EconomyManager.startCrew', 'EconomyManager.recover'],
  },
  'ai/tactical-micro.ts': {
    'ai-micro': ['TacticalMicro.protectWorkers'],
    'ai-tactics': ['TacticalMicro.defend', 'TacticalMicro.maneuver'],
  },
  'ai/field-defenses.ts': { 'ai-tactics': ['FieldDefenses.run'] },
  'ai/coast-survey.ts': { 'ai-tactics': ['CoastSurvey.run'] },
  'ai/naval-ai.ts': { 'ai-tactics': ['NavalAI.run'] },
  'ai/wildlife-ai.ts': { 'ai-tactics': ['WildlifeAI.run'] },
  'ai/adaptive-campaign.ts': { 'ai-campaign': ['AdaptiveCampaign.plan', 'AdaptiveCampaign.limitedWar'] },
  'ai/campaign-directives.ts': { 'ai-campaign': ['CampaignCommander.run'] },
  'ai/strategic-intent.ts': { 'ai-campaign': ['StrategicIntentPlanner.decide'] },
  'ai/strategic-director.ts': { 'ai-campaign': ['StrategicDirector.plan', 'StrategicDirector.enactEdict'] },
  'ai/strategic-production.ts': { 'ai-campaign': ['StrategicProduction.produce', 'StrategicProduction.startPaidSignature'] },
  'ai/construction-priorities.ts': { 'ai-campaign': ['developSettlement'] },
  'ai/diplomacy-agent.ts': { 'ai-diplomacy-endgame': ['DiplomacyAgent.run'] },
  'ai/countdown-crisis.ts': { 'ai-diplomacy-endgame': ['CountdownStrategy.plan'] },
  'ai/countdown-battle.ts': { 'ai-diplomacy-endgame': ['CountdownBattle.run'] },
  'ai/ally-coordination.ts': { 'ai-diplomacy-endgame': ['AllyCoordination.respond', 'AllyCoordination.prepareAssault'] },
  'ai/imperial-governance.ts': { 'ai-diplomacy-endgame': ['ImperialGovernance.govern'] },
};

const targetsByPath: Record<string, Targets> = {
  ...Object.fromEntries(Object.entries(simHooks).map(([file, targets]) => [`packages/sim/src/${file}`, targets])),
  'packages/math/src/spatial.ts': {
    'spatial-index': ['SpatialHashGrid.clear', 'SpatialHashGrid.insertOrUpdate', 'SpatialHashGrid.remove', 'SpatialHashGrid.queryRadiusInto'],
  },
};

function functionBodies(file: ts.SourceFile): Map<string, ts.Block> {
  const bodies = new Map<string, ts.Block>();
  for (const statement of file.statements) {
    if (ts.isFunctionDeclaration(statement) && statement.name && statement.body) {
      bodies.set(statement.name.text, statement.body);
    } else if (ts.isClassDeclaration(statement) && statement.name) {
      for (const member of statement.members) {
        if (ts.isMethodDeclaration(member) && ts.isIdentifier(member.name) && member.body) {
          bodies.set(`${statement.name.text}.${member.name.text}`, member.body);
        }
      }
    }
  }
  return bodies;
}

function wrapFunctions(path: string, source: string, targets: Targets, clockPath: string): string {
  const file = ts.createSourceFile(path, source, ts.ScriptTarget.Latest, true);
  const bodies = functionBodies(file);
  const patches: Array<{ at: number; text: string }> = [];
  for (const [index, stage] of stages.entries()) {
    for (const name of targets[stage] ?? []) {
      const body = bodies.get(name);
      if (!body) throw new Error(`Missing profiling hook ${path}#${name}`);
      patches.push(
        { at: body.getStart(file) + 1, text: `const __profileParent = __profileEnter(${index}); try {` },
        { at: body.getEnd() - 1, text: '} finally { __profileLeave(__profileParent); }' },
      );
    }
  }
  let result = source;
  for (const patch of patches.sort((a, b) => b.at - a.at)) {
    result = result.slice(0, patch.at) + patch.text + result.slice(patch.at);
  }
  return `import { enterPhase as __profileEnter, leavePhase as __profileLeave } from ${JSON.stringify(clockPath)};\n${result}`;
}

export function profileHooks(root: string): Plugin {
  const remaining = new Set(Object.keys(targetsByPath));
  const clockPath = join(root, 'tools/sim-profile/src/clock.ts');
  return {
    name: 'sim-profile',
    setup(builder) {
      builder.onLoad({ filter: /[\\/]packages[\\/](sim|math)[\\/]src[\\/].+\.ts$/ }, async ({ path }) => {
        const key = relative(root, path).replaceAll('\\', '/');
        const targets = targetsByPath[key];
        if (!targets) return;
        remaining.delete(key);
        return { loader: 'ts', contents: wrapFunctions(key, await readFile(path, 'utf8'), targets, clockPath) };
      });
      builder.onEnd(() => ({ errors: [...remaining].map(path => ({ text: `Unloaded profiling module ${path}` })) }));
    },
  };
}
