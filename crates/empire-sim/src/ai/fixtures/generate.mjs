// Run from the repository root after pnpm --filter @empire/sim build.
import { writeFileSync } from 'node:fs';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/dist/index.js';
import { OrderBudget, DIFFICULTIES, acceleratedOpening, advanceInterval, combatInterval } from '../../../../../packages/sim/dist/ai/ai-context.js';
import { resolveCivDoctrine } from '../../../../../packages/sim/dist/ai/civ-doctrine.js';
import { rankMilitary, trainedUnits } from '../../../../../packages/sim/dist/ai/civ-production.js';
import { resourcePriorities } from '../../../../../packages/sim/dist/ai/resource-priorities.js';
import { effectiveBurst, breaksBuildings, structurePriority } from '../../../../../packages/sim/dist/ai/siege-support.js';
import { boomingWorkerGoal } from '../../../../../packages/sim/dist/ai/macro-expansion.js';
import { assaultSize } from '../../../../../packages/sim/dist/ai/assault-waves.js';
import { allyCoverBonus } from '../../../../../packages/sim/dist/ai/ally-reports.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const resources = (food = 0, wood = 0, gold = 0, stone = 0) => ({ food, wood, gold, stone });
const difficulties = Object.keys(DIFFICULTIES);
const ages = ['dark', 'feudal', 'castle', 'imperial'];
const ids = ['barracks', 'stable', 'archery_range', 'siege_workshop', 'town_center', 'castle',
  'house', 'monastery', 'wonder', 'stone_wall'];

function compactEntity(def) {
  const { id, name, displayName, kind, age, tags, footprint, buildingAura, cost, trainTicks,
    health, locomotion, combat, gatherer, resourceNode, production, visualAssetKey } = def;
  return { id, name, displayName, kind, age, tags, footprint, buildingAura, cost, trainTicks,
    health, locomotion, combat: combat && { weapons: combat.weapons }, gatherer, resourceNode, visualAssetKey,
    production: production && { trainableIds: production.trainableIds, canAdvanceAge: production.canAdvanceAge } };
}

function budgetCase(difficulty, variant) {
  const rules = DIFFICULTIES[difficulty];
  const tick = 2400;
  const history = variant === 1 ? [900, 1200, ...Array(rules.apm - 4).fill(1201)] :
    variant === 2 ? Array(Math.ceil(rules.apm * 2 / 3)).fill(2300) : [];
  const tacticalHistory = variant === 2 ? [...history] : variant === 1 ? [800, 1200] : [];
  const order = (type, fields = {}) => ({ type, playerId: 1, ...fields });
  const issue = (command, cost) => ({ op: 'issue', command, cost });
  const gather = (id, resourceEntityId) => order('gather', { entityIds: [id], resourceEntityId });
  const operations = [
    { op: 'tactical', reserve: 1 },
    issue(gather(1, 100)), issue(gather(2, 100)), issue(gather(2, 101)),
    issue(order('train', { buildingId: 3, unitDefId: 'villager', count: 1 }), resources(51)),
    issue(order('train', { buildingId: 3, unitDefId: 'villager', count: 1 }), resources(30)),
    issue(order('garrison', { buildingId: 3, entityIds: [4] })),
    { op: 'economic' }, { op: 'emergency', active: true },
    issue(order('advance_age', { buildingId: 5, targetAge: 'feudal', builderIds: [7, 8] }), resources(20)),
    issue(order('stop', { entityIds: [7] })),
    { op: 'hold', ids: [9] }, issue(order('stop', { entityIds: [9] })),
    issue(order('set_rally', { buildingIds: [10, 11], target: { x: 7200, y: 3140 } })),
    issue(order('research', { buildingId: 10, techId: 'gold_mining' })),
    issue(order('set_diplomacy', { targetPlayerId: 2, stance: 'ally' })),
    ...Array.from({ length: 14 }, (_, i) => issue(order('stop', { entityIds: [20 + i] }))),
    issue(gather(1000, 100)), issue(gather(1001, 101)), issue(gather(1002, 102), resources()),
    { op: 'emergency', active: false },
  ];
  const funds = resources(50, 100, 150, 200);
  const input = {
    tick, funds, difficulty, history, tacticalHistory, countdown: variant === 1 && difficulty !== 'hard',
    contact: variant === 1 && difficulty === 'hard', operations,
  };
  const updated = [...history], tacticalUpdated = [...tacticalHistory];
  const budget = new OrderBudget({ tick, resources: funds,
    victoryCountdown: input.countdown ? {} : undefined,
    visibleEnemies: input.contact ? [{ ownerId: -1 }, { ownerId: 2 }] : [{ ownerId: -1 }],
  }, rules, updated, tacticalUpdated);
  const accepted = [];
  for (const op of operations) {
    switch (op.op) {
      case 'issue': accepted.push(budget.issue(structuredClone(op.command), op.cost)); break;
      case 'hold': budget.hold(op.ids); break;
      case 'tactical': budget.useTacticalLane(op.reserve); break;
      case 'economic': budget.useEconomicLane(); break;
      case 'emergency': budget.spendEmergencyReserve(op.active); break;
    }
  }
  return { input, expected: { accepted, funds: budget.funds, commands: budget.commands,
    history: updated, tacticalHistory: tacticalUpdated } };
}

const profiles = [];
for (const civ of registry.civilizations.values()) {
  profiles.push({ civ, expected: resolveCivDoctrine(civ, registry) });
  const fallback = { ...civ, aiProfile: undefined };
  profiles.push({ civ: fallback, expected: resolveCivDoctrine(fallback, registry) });
}
const expansion = { ...profiles.at(-1).civ, id: 'fixture_numeric_weights', modifiers: [
  { id: 'at_half_below', target: {}, stat: 'gatherer.gatherPerTickMilli.food', op: 'mul', value: 1.15 },
  { id: 'at_half_above', target: {}, stat: 'gatherer.gatherPerTickMilli.wood', op: 'mul', value: 1.35 },
  { id: 'saturate', target: {}, stat: 'gatherer.gatherPerTickMilli.gold', op: 'mul', value: 12 },
] };
profiles.push({ civ: expansion, expected: resolveCivDoctrine(expansion, registry) });
const disabledTechs = new Set(profiles.flatMap(({ civ }) => civ.disabledTechIds));
const techs = [...registry.techs.values()].filter(t => disabledTechs.has(t.id));
const doctrines = [...registry.doctrines.values()];
const definitions = [...registry.entities.values()].map(compactEntity);
const defs = registry.entities;
const first = (tag, when = () => true) => [...defs.values()]
  .find(def => def.kind === 'unit' && def.combat && def.tags.includes(tag) && when(def))?.id;
const bow = first('archer'), pike = first('anti_cavalry'), horse = first('heavy_cavalry');
const siege = first('siege', def => breaksBuildings(def));
const cannon = first('anti_siege', def => def.tags.includes('siege') && !breaksBuildings(def));
const infantry = first('infantry'), monk = 'monk';
const repeats = (id, count) => Array(count).fill(id);
const cast = (ids) => ids.map((defId, id) => ({ id, defId }));
const ship = first('ship');
const rosters = [];
const scores = [];
for (const { civ, expected: profile } of profiles.filter(({ civ }) => !civ.aiProfile && civ.id !== expansion.id)) {
  const buildings = [...ids, civ.uniqueBuildingId, ...(civ.extraUniqueBuildingIds ?? [])].filter(id => defs.has(id));
  const uniqueUnits = [civ.uniqueUnitId, ...(civ.extraUniqueUnitIds ?? [])];
  const uniqueBuildings = [civ.uniqueBuildingId, ...(civ.extraUniqueBuildingIds ?? [])].filter(Boolean);
  const disabled = [...civ.disabledEntityIds, ...[...registry.civilizations.values()]
    .filter(other => other.id !== civ.id).flatMap(other => [other.uniqueUnitId, ...(other.extraUniqueUnitIds ?? [])])]
    .filter(id => !uniqueUnits.includes(id));
  for (const age of ages) {
    const frame = { view: { age }, defs, uniqueUnit: civ.uniqueUnitId, disabled: new Set(disabled) };
    rosters.push({
      age, uniqueUnit: civ.uniqueUnitId, disabled,
      expected: buildings.map(id => [id, trainedUnits(defs.get(id), frame).map(d => d.id)]),
    });
  }
  const scenarios = [
    ['standard', 'feudal', 'pressure', 0, false, 8, 55, [], [], resources(200, 350, 270), false, undefined],
    ['hard', 'castle', 'boom', 0, false, 14, 85, [], [...repeats(horse, 3), pike, monk], resources(630, 700, 7), true, [9, 1, 2, 0]],
    ['grandmaster', 'castle', 'defend', 0, false, 21, 95, [horse, infantry, ship], [...repeats(bow, 6), pike, monk], resources(900, 790, 850), true, [0, 12, 1, 1]],
    ['hard', 'imperial', 'siege', 6, true, 24, 160, [horse, cannon, cannon, siege], [...repeats(pike, 4), cannon, 'castle'], resources(2100, 1900, 480, 400), true, [2, 2, 12, 1]],
    ['grandmaster', 'imperial', 'siege', 2, true, 23, 100, repeats(infantry, 65), [...repeats(infantry, 15), siege, 'stone_wall'], resources(1800, 1400, 1180), true, undefined],
    ['casual', 'imperial', 'raid', 4, false, 2, 50, [], [siege, cannon, ship], resources(400, 200, 100), false, undefined],
    ['grandmaster', 'imperial', 'raid', 0, false, 11, 125, [horse, bow, pike], [...repeats(pike, 3), horse], resources(365, 490, 93), false, [4, 0, 4, 0]],
  ];
  for (const [index, values] of scenarios.entries()) {
    const [difficulty, age, posture, siegeGoal, fortified, workerCount, populationCap, army,
      contacts, funds, hasLogger, allyArms] = values;
    if ([...army, ...contacts].some(id => !defs.has(id))) {
      throw new Error(`Unknown selected fixture unit: ${[...army, ...contacts].filter(id => !defs.has(id))}`);
    }
    const enemySiege = contacts.some(id => defs.get(id)?.tags.includes('siege'));
    const crisis = index === 5;
    const fallbackTags = ['archer', 'infantry'];
    const expectation = index === 5 ? undefined : profile;
    const ownDefIds = [['town_center'], ['town_center', 'barracks'], ['archery_range'], ['castle']][index % 4];
    const overridden = Object.values(civ.replacesEntities).filter(id => defs.has(id));
    const effective = new Map(defs);
    const replacements = (index === 3 ? [...new Set([...overridden, siege, horse])] : [])
      .map(id => registry.resolveEntityDef(id, civ.id, age, new Set(), new Set(['imperial_arsenal'])));
    for (const def of replacements) effective.set(def.id, def);
    const input = {
      civ: civ.id, difficulty, age, posture, siegeGoal, fortified, enemySiege, crisis, funds,
      profile: expectation, fallbackTags, ownDefIds, army, contacts, buildings, disabled,
      uniqueUnit: civ.uniqueUnitId, uniqueUnits, uniqueBuildings, hasLogger, workerCount,
      populationCap, allyArms, replacements: replacements.map(compactEntity),
    };
    const view = { age, populationCap, tick: 5000, alliedPlayerIds: [80],
      alliedFlares: allyArms && [{ playerId: 80, tick: 4985, intent: 'ping',
        note: `驻地军报：骑${allyArms[0]} 射${allyArms[1]} 步${allyArms[2]} 械${allyArms[3]}；短缺：无` }] };
    const result = rankMilitary({
      rules: DIFFICULTIES[difficulty], view, army: cast(army), workers: Array(workerCount).fill({ id: 901 }),
      defs: effective, enemyDefs: defs, budget: new OrderBudget({ ...view, resources: funds, visibleEnemies: [] }, DIFFICULTIES[difficulty], []),
      buildings: buildings.map(id => effective.get(id)), disabled: new Set(disabled),
      uniqueUnits: new Set(uniqueUnits), uniqueUnit: civ.uniqueUnitId, uniqueBuildings: new Set(uniqueBuildings),
      profile: expectation, own: cast(ownDefIds), crisis: crisis ? {} : undefined, harvestJob: () => hasLogger && 'wood',
    }, { contacts: cast(contacts) }, fallbackTags, posture, siegeGoal, fortified ? {} : undefined, enemySiege);
    scores.push({ input, expected: {
      producers: result.producers.map(({ def, value }) => [def.id, value]), scores: [...result.unitScores],
      counterUnits: [...result.counterUnits].sort(), vulnerableUnits: [...result.vulnerableUnits].sort(),
      preferredYard: result.preferredYard?.id,
    } });
  }
}

const scoringDefinitions = [...new Set([...ids, bow, pike, horse, siege, cannon, monk, infantry, ship])]
  .map(id => defs.get(id)).filter(Boolean);
const attacks = scoringDefinitions.map(attacker => ({
  id: attacker.id,
  breaksBuildings: breaksBuildings(attacker),
  structurePriority: structurePriority(attacker),
  outcomes: scoringDefinitions.map(target => [target.id, effectiveBurst(attacker, target)]),
  allyBonuses: [undefined, [1, 1, 1, 1], [4, 0, 4, 0], [1, 1, 4, 1], [0, 18, 2, 1], [1, 0, 1, 5]]
    .map(arms => [arms ?? null, allyCoverBonus(arms, attacker)]),
}));

const priorities = [];
const openings = [
  { tick: 0, age: 'dark', startingResourcesMode: 'high', resources: resources() },
  { tick: 20, age: 'dark', startingResourcesMode: 'deathmatch', resources: resources() },
  { tick: 5, age: 'dark', startingAge: 'castle', resources: resources() },
  { tick: 3600, age: 'imperial', startingResourcesMode: 'deathmatch', resources: resources(9000, 9000) },
  { tick: 3599, age: 'feudal', resources: resources(3000, 3000) },
  { tick: 3599, age: 'feudal', resources: resources(3000, 2999) },
  { tick: 3599, age: 'dark', resources: resources(5000, 7000) },
].map(view => ({ view, expected: acceleratedOpening(view) }));
const rules = difficulties.map(difficulty => {
  const rules = DIFFICULTIES[difficulty];
  const ticks = [-9, -1, 0, 1, 2, 5, 7, 8, 15, 32]
    .map(id => [id, Math.floor(id % 8 * rules.cadence / 8)]);
  return { difficulty, rules, ticks, combatInterval: combatInterval(rules), advanceInterval: advanceInterval(rules) };
});
const thresholds = difficulties.flatMap(difficulty => ages.flatMap(age =>
  [0, 1, 29, 50, 77, 125, 200].map(populationCap => ({ difficulty, age, populationCap,
    workerGoal: boomingWorkerGoal({ view: { age, populationCap }, rules: DIFFICULTIES[difficulty] }, 3),
    assaultSizes: profiles.map(({ expected }) => assaultSize(age, expected)),
  }))));
const goals = [
  { priority: 81, cost: resources(320, 180, 100, 40), investment: true },
  { priority: 40, cost: resources(150, 150), copies: 3 },
  { priority: 30, cost: resources(250, 260, 220, 410), investment: true },
  { priority: 30, cost: resources(30, 30, 25, 25), investment: false },
  { priority: 0, cost: resources(900, 900, 900, 900) },
  { priority: 100 },
];
for (const age of ages) {
  for (const workerCount of [0, 5, 6, 19]) {
    const opening = resources(71, 31, 18, 5);
    const stock = resources(239 + workerCount, 240, 201, workerCount * 31);
    const weights = workerCount ? profiles[workerCount % profiles.length].expected.ecoPriorityWeights : undefined;
    priorities.push({ age, workerCount, opening, stock, weights, goals,
      expected: resourcePriorities({ budget: { funds: stock }, view: { age }, workers: Array(workerCount),
        profile: weights && { ecoPriorityWeights: weights } }, opening, [...goals]) });
  }
}

const reference = {
  definitions, techs, doctrines, profiles, scores, attacks, rosters, priorities, openings, rules, thresholds,
  budgets: difficulties.flatMap(difficulty => [0, 1, 2].map(variant => budgetCase(difficulty, variant))),
};
const lines = Object.entries(reference).map(([key, entries]) =>
  `  "${key}": [\n${entries.map(item => `    ${JSON.stringify(item)}`).join(',\n')}\n  ]`);
writeFileSync(new URL('./pure.json', import.meta.url), `{\n${lines.join(',\n')}\n}\n`);
