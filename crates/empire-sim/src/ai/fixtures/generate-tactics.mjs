// Run from the repository root after pnpm --filter @empire/sim build.
import { writeFileSync } from 'node:fs';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/dist/index.js';
import { SimEngine } from '../../../../../packages/sim/dist/index.js';
import { DIFFICULTIES, OrderBudget } from '../../../../../packages/sim/dist/ai/ai-context.js';
import { CombinedArms } from '../../../../../packages/sim/dist/ai/combined-arms.js';
import { ScoutMemory } from '../../../../../packages/sim/dist/ai/scout-memory.js';
import { SightGrid } from '../../../../../packages/sim/dist/ai/sight-grid.js';
import { ResourceMemory } from '../../../../../packages/sim/dist/ai/resource-memory.js';
import { UnitMicro } from '../../../../../packages/sim/dist/ai/unit-micro.js';
import { CountdownStrategy, nextCountdownDecision } from '../../../../../packages/sim/dist/ai/countdown-crisis.js';
import { TreatyMuster, nextTreatyDecision } from '../../../../../packages/sim/dist/ai/treaty-muster.js';
import { DiplomacyAgent, diplomacyObservations } from '../../../../../packages/sim/dist/ai/diplomacy-agent.js';
import { PostureDirector, chooseBranch, chooseEdict, homeIncursion } from '../../../../../packages/sim/dist/ai/strategic-posture.js';
import { AgeAdvancement } from '../../../../../packages/sim/dist/ai/age-advancement.js';
import { WorkerShelter } from '../../../../../packages/sim/dist/ai/worker-shelter.js';
import { HarvestAssignments, lumberCrew } from '../../../../../packages/sim/dist/ai/harvest-assignments.js';
import { HarvestSafety } from '../../../../../packages/sim/dist/ai/harvest-sites.js';
import { SpatialBuckets } from '../../../../../packages/sim/dist/ai/ai-spatial.js';
import { EconomyManager } from '../../../../../packages/sim/dist/ai/economy-manager.js';
import { StrategicIntentPlanner } from '../../../../../packages/sim/dist/ai/strategic-intent.js';
import { BasePlanner } from '../../../../../packages/sim/dist/ai/base-planner.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const civs = [...registry.civilizations.values()].slice(0, 3);
const players = civs.map((civ, id) => ({
  playerId: id, name: `Seat ${id}`, civId: civ.id, team: id + 1, colorIndex: id, isAI: false,
}));
const formations = [
  ['capital', 'town_center', 0, 4, 5],
  ['knights', 'knight', 0, 13, 14],
  ['bow', 'archer', 0, 12, 14],
  ['bow2', 'archer', 0, 12, 13],
  ['pike', 'spearman', 0, 12, 12],
  ['healer', 'monk', 0, 7, 8],
  ['villager', 'villager', 0, 10, 10],
  ['horse', 'scout_cavalry', 1, 13, 12],
  ['rival', 'knight', 1, 14, 12],
  ['foeBow', 'archer', 1, 18, 14],
  ['screen', 'spearman', 1, 16, 14],
  ['foeTower', 'watch_tower', 1, 25, 13],
  ['foeWonder', 'wonder', 1, 29, 17],
  ['otherCenter', 'town_center', 2, 20, 6],
  ['otherKnight', 'knight', 2, 20, 8],
  ['nearOre', 'gold_mine', -1, 10, 11],
  ['farOre', 'stone_mine', -1, 43, 29],
  ['farAnimal', 'sheep', -1, 42, 29],
  ['sacred', 'sacred_site', -1, 33, 16],
  ['relic', 'relic', -1, 15, 18],
  ['timber', 'oak_tree', -1, 11, 11],
  ['berries', 'berry_bush', -1, 9, 12],
  ['extraCrew', 'villager', 0, 11, 9],
  ['moreCrew', 'villager', 0, 9, 9],
];
const placements = formations.map(([, defId, ownerId, tileX, tileY]) => ({
  defId, ownerId, tileX, tileY, facingMilliDeg: 0,
}));
const width = 48, height = 36, seed = 234;
const map = {
  formatVersion: 1, id: 'ai-tactics-fixture', name: 'AI tactics', templateId: 'open_plains', seed,
  width, height, terrain: Array(width * height).fill('grass'), elevation: Array(width * height).fill(0),
  placements, playerStarts: [],
};
const config = { seed, map, players, revealMode: 'visible' };
const sim = new SimEngine(registry, config);
const initial = sim.getPlayerView(0);
const entities = [...sim.entities.values()];
const id = Object.fromEntries(formations.map(([name, defId], index) => {
  if (entities[index]?.defId !== defId) throw new Error(`Fixture order at ${name}`);
  return [name, entities[index].id];
}));
const selected = new Set(placements.map(p => p.defId));
const landmark = registry.ages.get('feudal').branches.find(branch => branch.landmarkBuildingId).landmarkBuildingId;
for (const definition of ['house', 'barracks', 'mining_camp', landmark]) selected.add(definition);
const defs = new Map([...registry.entities].filter(([id]) => selected.has(id)));
const seatDefs = sim.players.get(0).resolvedDefs;
const abilities = [...registry.abilities.values()];
const ages = [...registry.ages.values()], edicts = [...registry.edicts.values()];
const referenceRegistry = {
  packIds: [BASE_CONTENT_PACK.id], mapTemplates: [], civilizations: civs,
  entities: [...defs.values()], abilities, ages, edicts,
  economicPolicies: [...registry.economicPolicies.values()],
};

const hostile = ['horse', 'rival', 'foeBow', 'screen', 'foeTower', 'foeWonder', 'otherCenter', 'otherKnight'];
const playersClock = (remainingTicks, ownerPlayerId = 1, kind = 'wonder') =>
  ({ remainingTicks, totalTicks: 4000, ownerPlayerId, ownerTeam: ownerPlayerId + 1, kind });
const tests = [
  { name: 'focus remains attached to the last visible point', difficulty: 'hard', turns: [
    { tick: 5, op: 'focus', targets: ['horse', 'rival'], focus: 'horse' },
    { tick: 22, op: 'breakFocus', targets: ['horse', 'rival'], edits: { horse: { x: 14300, y: 13300 } } },
    { tick: 40, op: 'breakFocus', targets: ['rival'] },
  ] },
  { name: 'wounded cavalry withdrawal and archer kite', difficulty: 'grandmaster', turns: [
    { tick: 40, op: 'skirmish', targets: ['horse', 'rival'], edits: {
      knights: { hp: 12, action: 'attacking' }, bow: { action: 'attacking' }, horse: { x: 12800, y: 14000 },
    } },
    { tick: 50, op: 'skirmish', targets: ['horse', 'rival'], edits: {
      knights: { hp: 22, action: 'moving' }, bow: { action: 'attacking' }, horse: { x: 12800, y: 14000 },
    } },
  ] },
  { name: 'volley allocation and screen maneuver', difficulty: 'grandmaster', turns: [
    { tick: 10, op: 'engage', targets: ['foeBow', 'screen', 'rival'], edits: { rival: { hp: 2 } } },
    { tick: 95, op: 'engage', targets: ['foeBow', 'screen', 'rival'], edits: { foeBow: { hp: 2 }, screen: { hp: 3 } } },
    { tick: 158, op: 'regroup', targets: ['rival', 'foeBow', 'screen', 'otherKnight'], edits: {
      knights: { hp: 4 }, pike: { hp: 4 }, bow: { hp: 3 }, bow2: { hp: 5 }, otherKnight: { x: 16000, y: 15500 },
    } },
  ] },
  { name: 'recon itinerary and retargeting', difficulty: 'hard', turns: [
    { tick: 10, op: 'scout', targets: [], handoff: true },
    { tick: 50, op: 'scout', targets: ['foeTower'], edits: { knights: { action: 'moving' } } },
    { tick: 310, op: 'scout', targets: ['foeTower'], edits: { knights: { x: 26000, y: 14000, action: 'moving' } } },
    { tick: 370, op: 'protectScout', targets: ['rival', 'foeTower'], edits: {
      knights: { x: 26000, y: 14000, hp: 43, action: 'moving' }, rival: { x: 29000, y: 12700, action: 'attacking' },
    } },
  ] },
  { name: 'ability observability and cooldown', difficulty: 'standard', turns: [
    { tick: 10, op: 'abilities', targets: ['horse', 'rival'], edits: { knights: { action: 'attacking' } } },
    { tick: 41, op: 'abilities', targets: ['horse', 'rival'], edits: { knights: { action: 'attacking' } } },
    { tick: 52, op: 'abilities', targets: ['horse', 'rival'], edits: { knights: { action: 'attacking' } } },
  ] },
  { name: 'treaty wake and victory countdown observation', difficulty: 'hard', turns: [
    { tick: 80, op: 'treaty', targets: [], treaty: 601 },
    { tick: 81, op: 'treaty', targets: [], treaty: 600 },
    { tick: 155, op: 'treaty', targets: ['foeTower', 'otherKnight'], treaty: 526 },
    { tick: 690, op: 'countdown', targets: ['foeTower', 'otherCenter'], clock: playersClock(3601) },
    { tick: 692, op: 'countdown', targets: ['foeTower', 'otherCenter'], clock: playersClock(3500) },
    { tick: 860, op: 'countdown', targets: hostile, clock: playersClock(1400) },
    { tick: 930, op: 'countdown', targets: [], clock: playersClock(1000) },
    { tick: 1020, op: 'countdown', targets: ['otherCenter'], clock: playersClock(900, 0) },
  ] },
  { name: 'home threat and military age branch', difficulty: 'hard', turns: [
    { tick: 10, op: 'posture', age: 'castle', targets: ['rival', 'foeTower'], edits: {
      rival: { x: 9000, y: 9000, action: 'attacking' },
    } },
    { tick: 800, op: 'posture', age: 'castle', targets: ['foeTower'] },
  ] },
  { name: 'coalition purchase and stance cooldown', difficulty: 'hard', turns: [
    { tick: 10, op: 'diplomacy', targets: ['rival', 'otherKnight'], diplomacy: {
      personality: 'guardian', power: 1000, weariness: 10, attackers: [1],
      rivals: [{ power: 2200 }, { power: 850, theirStance: 'neutral' }],
    } },
    { tick: 400, op: 'diplomacy', targets: ['rival', 'otherKnight'], diplomacy: {
      personality: 'guardian', power: 1000, weariness: 10, attackers: [1],
      rivals: [{ power: 2200 }, { power: 850, theirStance: 'neutral' }],
    } },
  ] },
  { name: 'accepted terms, locked offers and public tribute', difficulty: 'grandmaster', turns: [
    { tick: 15, op: 'diplomacy', targets: ['foeTower'], diplomacy: {
      personality: 'mercantile', power: 210, weariness: 48,
      rivals: [{ power: 1000 }, { power: 950 }], human: [1],
      offers: [{ id: 30, fromPlayerId: 1, toPlayerId: 0, kind: 'peace', subjectId: 0, expiresTick: 100 }],
    } },
    { tick: 21, op: 'diplomacy', targets: [], diplomacy: {
      personality: 'mercantile', power: 210, weariness: 48, locked: true,
      rivals: [{ power: 1000 }, { power: 950 }], human: [1],
      offers: [{ id: 31, fromPlayerId: 1, toPlayerId: 0, kind: 'peace', subjectId: 0, expiresTick: 100 }],
    } },
    { tick: 401, op: 'diplomacy', targets: [], diplomacy: {
      personality: 'mercantile', power: 1550, weariness: 0,
      rivals: [{ power: 1242, ourStance: 'ally', theirStance: 'ally' }, { power: 900 }],
      funds: { food: 3000, wood: 2100, gold: 1800, stone: 2500 },
      reserve: { food: 1200, wood: 0, stone: 2300, gold: 0 },
    } },
  ] },
  { name: 'edicts and the age research order', difficulty: 'hard', turns: [
    { tick: 100, op: 'edict', age: 'castle', prestige: 700, targets: ['rival'],
      edits: { knights: { action: 'attacking' }, bow: { action: 'moving' } } },
    { tick: 130, op: 'edict', age: 'castle', prestige: 700, targets: [], activeEdict: 'other',
      edits: { knights: { action: 'moving' }, bow: { action: 'moving' } } },
    { tick: 360, op: 'ageAdvance', targets: [],
      funds: { food: 9000, wood: 9000, gold: 9000, stone: 9000 } },
    { tick: 390, op: 'ageAdvance', targets: [],
      funds: { food: 0, wood: 0, gold: 0, stone: 0 } },
  ] },
  { name: 'garrison release resumes an observed job', difficulty: 'hard', turns: [
    { tick: 10, op: 'shelter', targets: ['rival'], edits: { rival: { x: 11000, y: 11000, action: 'attacking' } } },
    { tick: 42, op: 'shelter', targets: [], hiddenOwn: ['villager'] },
    { tick: 43, op: 'shelter', targets: [], edits: { villager: { x: 6300, y: 7500, action: 'idle' } } },
  ] },
  { name: 'worker quota, existing jobs and stalled workfaces', difficulty: 'hard', turns: [
    { tick: 10, op: 'harvest', targets: [] },
    { tick: 25, op: 'harvest', targets: [], edits: {
      villager: { action: 'gathering' }, extraCrew: { action: 'returning' }, moreCrew: { action: 'gathering' },
    } },
    { tick: 185, op: 'harvest', targets: [], edits: {
      villager: { action: 'gathering' }, extraCrew: { action: 'gathering' }, moreCrew: { action: 'gathering' },
    } },
    { tick: 235, op: 'harvest', targets: ['rival'], edits: {
      villager: { action: 'gathering' }, extraCrew: { action: 'gathering' }, moreCrew: { action: 'gathering' },
      rival: { x: 10500, y: 10500, action: 'attacking' },
    } },
  ] },
  { name: 'repairing a safe damaged capital', difficulty: 'standard', turns: [
    { tick: 30, op: 'repair', targets: [], edits: { capital: { hp: 500 } } },
    { tick: 60, op: 'repair', targets: ['rival'], edits: {
      capital: { hp: 500 }, rival: { x: 7600, y: 7200, action: 'attacking' },
    } },
  ] },
  { name: 'strategic commitment, recall and public countdown', difficulty: 'hard', turns: [
    { tick: 10, op: 'intent', targets: [], funds: { food: 150, wood: 200, gold: 40, stone: 50 } },
    { tick: 100, op: 'intent', targets: [] },
    { tick: 105, op: 'intent', targets: ['rival'], edits: { rival: { x: 7600, y: 7200, action: 'attacking' } } },
    { tick: 125, op: 'intent', targets: [] },
    { tick: 450, op: 'intent', targets: [] },
    { tick: 480, op: 'intent', targets: [], clock: playersClock(800) },
    { tick: 500, op: 'intent', targets: ['foeWonder'], clock: playersClock(780) },
    { tick: 520, op: 'intent', targets: [], clock: playersClock(760) },
  ] },
  { name: 'building lots and rejected foundation backoff', difficulty: 'hard', turns: [
    { tick: 10, op: 'buildSite', targets: [], buildSite: { definition: 'house' }, funds: { food: 900, wood: 900, gold: 100, stone: 100 } },
    { tick: 12, op: 'buildSite', targets: [], buildSite: { definition: 'house' }, funds: { food: 900, wood: 900, gold: 100, stone: 100 } },
    { tick: 85, op: 'buildSite', targets: [], buildSite: { definition: 'house' }, funds: { food: 900, wood: 900, gold: 100, stone: 100 } },
    { tick: 120, op: 'buildSite', targets: [], buildSite: { definition: 'mining_camp', anchor: 'nearOre' }, funds: { food: 900, wood: 900, gold: 100, stone: 100 } },
    { tick: 160, op: 'buildSite', targets: [], buildSite: { definition: 'barracks', innerCity: true }, age: 'feudal', funds: { food: 900, wood: 900, gold: 100, stone: 100 } },
  ] },
  { name: 'landmark lots rotate only after accepted orders', difficulty: 'grandmaster', turns: [
    { tick: 1, op: 'landmarkSite', targets: [], buildSite: { definition: landmark }, edits: {
      villager: { x: 7500, y: 6500 }, extraCrew: { x: 8500, y: 7000 }, moreCrew: { x: 8500, y: 8000 },
    } },
    { tick: 17, op: 'landmarkSite', targets: [], buildSite: { definition: landmark, acceptLandmark: true }, edits: {
      villager: { x: 7500, y: 6500 }, extraCrew: { x: 8500, y: 7000 }, moreCrew: { x: 8500, y: 8000 },
    } },
    { tick: 34, op: 'landmarkSite', targets: [], buildSite: { definition: landmark }, edits: {
      villager: { x: 7500, y: 6500 }, extraCrew: { x: 8500, y: 7000 }, moreCrew: { x: 8500, y: 8000 },
    } },
  ] },
  { name: 'stalled construction progress and threat', difficulty: 'hard', turns: [
    { tick: 5, op: 'resumeSite', targets: [], edits: { capital: { constructionPercent: 25 } } },
    { tick: 170, op: 'resumeSite', targets: ['rival'], edits: { capital: { constructionPercent: 25 }, rival: { x: 7600, y: 7200 } } },
    { tick: 180, op: 'resumeSite', targets: [], edits: { capital: { constructionPercent: 25 } } },
    { tick: 342, op: 'resumeSite', targets: [], edits: { capital: { constructionPercent: 50 } } },
  ] },
];
const point = ({ x, y }) => ({ x, y });
const labels = Object.fromEntries(Object.entries(id).map(([name, n]) => [n, name]));
const weaponReference = (fixture, step, views) => {
  const { memory, scout, tactic, sight, resources, history, tacticalHistory, treaty, countdown, diplomacy, posture, advancement, shelter, harvesting, harvestSafety, economy, strategy, base } = views;
  const edits = step.edits ?? {};
  const update = view => {
    const { constructionPercent, ...editsForEntity } = edits[labels[view.id]] ?? {};
    return { ...view, ...editsForEntity, constructionProgress: constructionPercent === undefined
      ? view.constructionProgress : constructionPercent / 100 };
  };
  const own = initial.ownEntities.filter(e => !step.hiddenOwn?.includes(labels[e.id])).map(update);
  const visibleEnemies = initial.visibleEnemies.filter(e => step.targets.includes(labels[e.id])).map(update);
  const view = { ...initial, ownEntities: own, visibleEnemies,
    tick: step.tick, treatyRemainingTicks: step.treaty, victoryCountdown: step.clock, age: step.age ?? initial.age };
  if (step.funds) view.resources = step.funds;
  if (step.prestige !== undefined) view.prestige = step.prestige;
  if (step.activeEdict) view.activeEdictId = step.activeEdict;
  if (step.diplomacy) {
    const dip = step.diplomacy;
    view.diplomacyLocked = dip.locked ?? false;
    view.otherPlayers = view.otherPlayers.map((rival, index) => ({ ...rival, ...dip.rivals[index] }));
    view[diplomacyObservations] = {
      ownPower: dip.power, warWeariness: dip.weariness, incomingOffers: dip.offers,
      humanOffererIds: new Set(dip.human), visibleAttackers: dip.attackers ?? [],
    };
    if (dip.funds) view.resources = dip.funds;
  }
  const rules = DIFFICULTIES[fixture.difficulty];
  sight.observe(view, seatDefs);
  view.visibleResources = resources.observe(view, seatDefs, sight, step.handoff ?? false);
  memory.observe(view, seatDefs, defs, sight);
  const budget = new OrderBudget(view, rules, history, tacticalHistory);
  const army = own.filter(entity => ['knights', 'bow', 'bow2', 'pike'].includes(labels[entity.id]));
  const home = own.find(e => e.id === id.capital);
  const frame = { view, own, rules, defs: seatDefs, enemyDefs: defs, army, home, budget,
    workers: own.filter(e => seatDefs.get(e.defId)?.gatherer), safeLeg: memory.safeLeg.bind(memory) };
  const orders = {
    focus: (units, enemy) => scout.focus(frame, units, enemy),
    move: (units, key, target, formation, interval) => scout.move(frame, units, key, target, false, formation, interval),
  };
  const mounted = army.find(unit => unit.id === id.knights);
  let plan;
  let posturePlan;
  let edict;
  let advance;
  let assignments;
  let inspectedSources;
  let intent;
  let lot;
  switch (step.op) {
    case 'focus': scout.focus(frame, [mounted], visibleEnemies.find(e => e.id === id[step.focus])); break;
    case 'breakFocus': scout.breakLostFocus(frame); break;
    case 'skirmish': scout.skirmish(frame, army); break;
    case 'engage': tactic.engage(frame, army, visibleEnemies, orders); break;
    case 'regroup': tactic.regroup(frame, army, orders); break;
    case 'abilities': scout.activateAbilities(frame, abilities); break;
    case 'scout': scout.scout(frame, memory, mounted, home); break;
    case 'protectScout': scout.protectScout(frame, memory, mounted, abilities); break;
    case 'treaty': treaty.stage(frame, memory); break;
    case 'countdown': plan = countdown.plan(frame, memory); break;
    case 'posture': {
      const threat = homeIncursion(frame);
      const stance = posture.evaluate(frame, memory, 'balanced', threat);
      const branch = chooseBranch({ ...frame, disabled: new Set() }, stance, ages.find(age => age.id === 'imperial'),
        { food: 46, wood: 21, gold: 64, stone: 0 });
      posturePlan = { threat: threat?.id, stance, branch };
      break;
    }
    case 'diplomacy': diplomacy.run(frame, step.diplomacy.personality, step.diplomacy.reserve); break;
    case 'edict':
      edict = chooseEdict({ ...frame, disabled: new Set() }, 'siege', edicts,
        ages.find(age => age.id === 'imperial'), 2)?.id;
      break;
    case 'ageAdvance': {
      advancement.observe(view);
      const age = ages.find(age => age.id === 'feudal');
      advance = advancement.start({ ...frame, disabled: new Set() }, age, age.branches[0]?.id, home, true);
      break;
    }
    case 'shelter':
      shelter.update({ ...frame, harvestJob: () => 'gold', harvestNode: () => id.nearOre }, visibleEnemies);
      break;
    case 'repair': economy.repair(frame); break;
    case 'buildSite': {
      const { definition, anchor, innerCity } = step.buildSite;
      const building = seatDefs.get(definition);
      frame.buildings = [building];
      base.build(frame, building, view.visibleResources.find(node => node.id === id[anchor]), innerCity);
      break;
    }
    case 'landmarkSite': {
      const { definition, acceptLandmark } = step.buildSite;
      frame.disabled = new Set();
      lot = base.placeLandmark(frame, seatDefs.get(definition));
      if (lot && acceptLandmark) budget.issue({ type: 'advance_age', playerId: view.playerId,
        buildingId: home.id, targetAge: 'feudal', ...lot });
      break;
    }
    case 'resumeSite': base.resume(frame); break;
    case 'intent': {
      const op = strategy.decide(frame, site => sight.sees(site), () => undefined);
      intent = [op.intent, op.site?.id ?? null, op.fieldKind ?? null, op.recall ?? false];
      break;
    }
    case 'harvest': {
      const demand = { food: 40, wood: 40, gold: 18, stone: 10, oreShortfall: { gold: 170, stone: 0 } };
      const sources = view.visibleResources.filter(node => [id.nearOre, id.timber, id.berries].includes(node.id))
        .map(node => {
          const def = seatDefs.get(node.defId), isWood = def.resourceNode.resourceType === 'wood';
          const radius = def.footprint.radiusMilli ?? (def.footprint.tilesX ?? 1) * 500;
          const haul = isWood ? 1800 : 2500;
          return {
            ...point(node), node, type: def.resourceNode.resourceType, farm: false, depotId: home.id,
            capacity: isWood ? 2 : 3, circular: def.footprint.shape === 'circle', faceRadius: radius + 240,
            productivity: 100, yieldBonus: 0, ratePct: node.id === id.nearOre ? 120 : 100, haul, haul2: haul ** 2,
          };
        });
      harvestSafety.observe(frame);
      harvesting.assign(frame, demand, sources, new SpatialBuckets(sources), new Map(), 1, harvestSafety, false);
      assignments = frame.workers.map(worker => ({
        workerId: worker.id, job: harvesting.harvestJob(worker.id), node: harvesting.jobs.get(worker.id)?.nodeId,
      }));
      inspectedSources = economy.sources(frame).map(source => [source.node.id, source.type,
        source.capacity, source.haul, source.haul2, source.ratePct, source.faceRadius, source.depotId]);
      break;
    }
  }
  return {
    expected: budget.commands.map(command => command.type === 'move' || command.type === 'attack_move'
      ? { ...command, target: point(command.target) } : command),
    scoutGoal: scout.scoutMarch?.target,
    focusEnemy: memory.focusEnemyId,
    objective: memory.campaignObjective?.id,
    resources: view.visibleResources.map(e => e.id),
    contacts: memory.contacts.map(e => ({ id: e.id, vacated: e.vacated ?? false, lastSeen: e.lastSeenTick })),
    countdown: plan && { mode: plan.mode, target: plan.target && point(plan.target),
      anchor: plan.anchor?.id, visibleTarget: plan.visibleTarget?.id },
    countdownWake: nextCountdownDecision(view),
    treatyWake: nextTreatyDecision(view),
    posturePlan,
    edict,
    advance,
    assignments,
    inspectedSources,
    intent,
    lot,
    workerWake: shelter.urgentDecision(step.tick + 1),
  };
};
for (const fixture of tests) {
  const micro = new UnitMicro();
  if (fixture.name === 'recon itinerary and retargeting') micro.scoutId = id.knights;
  const state = {
    memory: new ScoutMemory(), scout: micro, tactic: new CombinedArms(), sight: new SightGrid(),
    resources: new ResourceMemory(), history: [], tacticalHistory: [], treaty: new TreatyMuster(),
    countdown: new CountdownStrategy(),
    diplomacy: new DiplomacyAgent(), posture: new PostureDirector(),
    advancement: new AgeAdvancement(),
    shelter: new WorkerShelter(),
    harvesting: new HarvestAssignments(), harvestSafety: new HarvestSafety(), economy: new EconomyManager(),
    strategy: new StrategicIntentPlanner(),
    base: new BasePlanner(),
  };
  for (const step of fixture.turns) {
    Object.assign(step, weaponReference(fixture, step, state));
  }
}
writeFileSync(new URL('./tactics.json', import.meta.url), JSON.stringify({
  registry: referenceRegistry, config: { seed, width, height, placements, players }, id, tests,
}, null, 2) + '\n');
