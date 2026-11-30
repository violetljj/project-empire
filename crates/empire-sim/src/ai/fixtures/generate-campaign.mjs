// Run from the repository root after pnpm --filter @empire/sim build.
import { writeFileSync } from 'node:fs';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/dist/index.js';
import { SimEngine } from '../../../../../packages/sim/dist/index.js';
import { DIFFICULTIES, OrderBudget } from '../../../../../packages/sim/dist/ai/ai-context.js';
import { CampaignCommander, livingCampaignMember } from '../../../../../packages/sim/dist/ai/campaign-directives.js';
import { ResourceMemory } from '../../../../../packages/sim/dist/ai/resource-memory.js';
import { ScoutMemory } from '../../../../../packages/sim/dist/ai/scout-memory.js';
import { SightGrid } from '../../../../../packages/sim/dist/ai/sight-grid.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const civilizations = [...registry.civilizations.values()].slice(0, 2);
const players = civilizations.map((civ, playerId) => ({
  playerId, name: `Seat ${playerId}`, civId: civ.id, team: playerId + 1, colorIndex: playerId, isAI: false,
}));
const units = [
  ['home', 'town_center', 0, 4, 6],
  ['horse', 'knight', 0, 7, 13],
  ['pike', 'spearman', 0, 9, 12],
  ['bow', 'archer', 0, 10, 14],
  ['bowTwin', 'archer', 0, 10, 14],
  ['screen', 'scout_cavalry', 0, 6, 13],
  ['scout', 'scout_cavalry', 0, 12, 15],
  ['wounded', 'scout_cavalry', 0, 12, 13],
  ['ram', 'battering_ram', 0, 11, 12],
  ['guardBow', 'archer', 1, 24, 20],
  ['guardPike', 'spearman', 1, 23, 22],
  ['guardHorse', 'knight', 1, 27, 20],
  ['villager', 'villager', 1, 26, 20],
  ['trader', 'trade_cart', 1, 28, 26],
  ['defended', 'villager', 1, 30, 14],
  ['fort', 'watch_tower', 1, 30, 13],
  ['ore', 'gold_mine', -1, 25, 22],
];
const placements = units.map(([, defId, ownerId, tileX, tileY]) => ({
  defId, ownerId, tileX, tileY, facingMilliDeg: 0,
}));
const width = 48, height = 36, seed = 234;
const config = {
  seed, players, revealMode: 'visible', map: {
    formatVersion: 1, id: 'ai-campaign-fixture', name: 'AI campaign', templateId: 'open_plains', seed,
    width, height, terrain: Array(width * height).fill('grass'), elevation: Array(width * height).fill(0),
    placements, playerStarts: [],
  },
};
const sim = new SimEngine(registry, config);
const initial = sim.getPlayerView(0);
const entities = [...sim.entities.values()];
const id = Object.fromEntries(units.map(([label, defId], index) => {
  if (entities[index]?.defId !== defId) throw new Error(`Fixture entity ${label} misplaced`);
  return [label, entities[index].id];
}));
const labels = Object.fromEntries(Object.entries(id).map(([label, id]) => [id, label]));
const selected = new Set(placements.map(p => p.defId));
const defs = new Map([...registry.entities].filter(([id]) => selected.has(id)));
const directive = (kind, changes = {}) => ({
  kind, x: 25000, y: 20000, radiusTiles: 8, retreatLossPct: 35, avoidCastles: false,
  issuedTick: 4, initialArmyCount: 8, ...changes,
});
const marchingPike = { pike: { x: 24400, y: 20000, action: 'attacking' } };
const cases = [
  { name: 'seize, halt on arrival and reissue at forty ticks', order: directive('seize_hold'), turns: [
    { tick: 10, edits: marchingPike },
    { tick: 25, edits: { ...marchingPike, horse: { action: 'moving' } } },
    { tick: 50, edits: { ...marchingPike, horse: { action: 'moving' } } },
    { tick: 55, enemies: ['guardBow', 'guardPike', 'villager'] },
  ] },
  { name: 'feint selects healthy fast reserves and backs away from a picket', explicit: false,
    order: directive('feint_pressure'), screen: ['screen'], turns: [
      { tick: 10, busy: ['scout'], edits: { wounded: { hp: 1 } } },
      { tick: 20, enemies: ['guardBow', 'guardPike', 'guardHorse'], edits: {
        horse: { x: 24500, y: 20500 }, bow: { x: 24500, y: 20500 }, bowTwin: { x: 24500, y: 20500 },
        pike: { x: 24500, y: 20500 },
      } },
  ] },
  { name: 'winter raid prioritizes the selected target and returns to its rally', explicit: false,
    order: directive('raid_economy', { avoidCastles: true }), raid: {
      members: ['horse', 'pike', 'bow'], target: 'trader', rally: { x: 19000, y: 23000 },
    }, turns: [
      { tick: 10, enemies: ['villager', 'trader'] },
      { tick: 20, enemies: ['defended', 'fort', 'villager'], edits: { villager: { y: 26500 } } },
      { tick: 30, enemies: ['defended', 'fort'] },
      { tick: 40, returnRaid: true, enemies: ['fort'], busy: ['pike'] },
    ],
  },
  { name: 'raid marches to a remembered neutral deposit', order: directive('raid_economy', { x: 24000 }), turns: [
    { tick: 10, handoff: true },
  ] },
  { name: 'handoff losses and confirmed deaths recall the original roster but not passengers',
    order: directive('defend_zone', { initialArmyCount: 9 }), turns: [
      { tick: 10, armyCount: 8, hidden: ['bowTwin'] },
      { tick: 20, armyCount: 7, hidden: ['wounded', 'pike'], passengers: ['pike'] },
      { tick: 30, armyCount: 6, hidden: ['wounded', 'pike', 'scout'], passengers: ['pike'] },
      { tick: 60, armyCount: 6, hidden: ['wounded', 'scout'] },
    ],
  },
  { name: 'an autonomous seize-to-hold transition keeps the recalled roster', explicit: false,
    order: directive('seize_hold', { retreatLossPct: 25 }), turns: [
      { tick: 10 },
      { tick: 20, hidden: ['bow', 'bowTwin'] },
      { tick: 30, kind: 'defend_zone' },
    ],
  },
  { name: 'fort on the march splits direct, detoured and stranded troops',
    order: directive('defend_zone', { x: 45000, y: 16500, avoidCastles: true }), turns: [
      { tick: 10, enemies: ['fort'], edits: {
        horse: { x: 35000, y: 26000 },
        pike: { x: 30800, y: 10200, action: 'moving' },
      } },
    ],
  },
  { name: 'a breach switches from visible target to an assault on its last position', breach: 'fort',
    order: directive('seize_hold', { x: 30500, y: 13500, avoidCastles: true }), turns: [
      { tick: 10, enemies: ['fort'], edits: { fort: { hp: 1 } } },
      { tick: 20 },
    ],
  },
];

for (const test of cases) {
  const commander = new CampaignCommander();
  const history = [], sight = new SightGrid(), resources = new ResourceMemory(), memory = new ScoutMemory();
  const screen = test.screen?.map(name => id[name]);
  const order = { ...test.order };
  if (test.raid) {
    const { members, target, rally } = test.raid;
    order.winterRaid = { members: new Set(members.map(name => id[name])), targetId: id[target], rally, returning: false };
  }
  if (test.breach) {
    const target = initial.visibleEnemies.find(e => e.id === id[test.breach]);
    if (!target) throw new Error(`Missing breach target ${test.breach}`);
    order.breachTarget = { ...target, hp: 1 };
  }
  for (const step of test.turns) {
    const edit = unit => ({ ...unit, ...step.edits?.[labels[unit.id]] });
    const own = initial.ownEntities.filter(e => !step.hidden?.includes(labels[e.id])).map(edit);
    const visibleEnemies = initial.visibleEnemies.filter(e => step.enemies?.includes(labels[e.id])).map(edit);
    const passengers = new Set(step.passengers?.map(name => id[name]));
    const view = { ...initial, tick: step.tick, ownEntities: own, visibleEnemies, campaignArmyCount: step.armyCount,
      [livingCampaignMember]: id => passengers.has(id) || own.some(unit => unit.id === id && unit.hp > 0) };
    sight.observe(view, defs);
    view.visibleResources = resources.observe(view, defs, sight, step.handoff ?? false);
    memory.observe(view, defs, defs, sight);
    const army = own.filter(e => {
      const def = defs.get(e.defId);
      return def.kind === 'unit' && def.combat && !def.gatherer &&
        !['monk', 'healer', 'trade', 'ship'].some(tag => def.tags.includes(tag));
    });
    const rules = DIFFICULTIES.hard;
    const budget = new OrderBudget(view, rules, history);
    budget.hold(step.busy?.map(name => id[name]) ?? []);
    const home = own.find(e => e.id === id.home);
    const frame = { view, own, rules, defs, enemyDefs: defs, army, home, budget,
      safeLeg: memory.safeLeg.bind(memory), campaign: { screen: screen && { ids: screen } } };
    if (step.returnRaid) order.winterRaid.returning = true;
    if (step.kind) order.kind = step.kind;
    commander.run(frame, memory, order, test.explicit ?? true);
    step.expected = budget.commands.map(command => command.target ? {
      ...command, target: { x: command.target.x, y: command.target.y },
    } : command);
    step.held = army.filter(e => !budget.available(e.id)).map(e => e.id);
    if (order.winterRaid) step.raidReturning = order.winterRaid.returning;
    if (order.returningMembers) step.returningMembers = [...order.returningMembers].sort((a, b) => a - b);
  }
}

writeFileSync(new URL('./campaign.json', import.meta.url), JSON.stringify({
  registry: { packIds: [BASE_CONTENT_PACK.id], mapTemplates: [], civilizations, entities: [...defs.values()] },
  config: { width, height, placements, players, seed }, id, cases,
}, null, 2) + '\n');
