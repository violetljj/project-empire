import { describe, expect, it } from 'vitest';
import type { PlayerView, VisibleEntityView } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { marchColumns } from '../src/ai/assault-waves.js';
import { AdaptiveCampaign } from '../src/ai/adaptive-campaign.js';
import { CampaignCommander } from '../src/ai/campaign-directives.js';
import { StrategicIntentPlanner } from '../src/ai/strategic-intent.js';
import { ScoutMemory } from '../src/ai/scout-memory.js';
import { canStorm } from '../src/ai/siege-support.js';
import { TacticalMicro } from '../src/ai/tactical-micro.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function unit(id: number, defId: string, x: number, ownerId = 0): VisibleEntityView {
  const maxHp = registry.getEntity(defId).health!.maxHp;
  return { id, defId, x, y: 16000, ownerId, maxHp, hp: maxHp, action: 'idle' };
}

function battlefield(army: VisibleEntityView[], contacts: VisibleEntityView[]): AIFrame {
  const home = unit(1, 'town_center', 8000);
  const view: PlayerView = { playerId: 0, civId: 'aegis_kingdom', age: 'castle', tick: 0,
    resources: { food: 0, wood: 0, gold: 0, stone: 0 }, population: army.length, populationCap: 80,
    mapWidth: 64, mapHeight: 64, exploredRatio: 0.5, ownEntities: [home, ...army],
    visibleEnemies: contacts, visibleResources: [] };
  const rules = DIFFICULTIES.grandmaster;
  return { view, rules, army, home, own: view.ownEntities, workers: [], defs: registry.entities,
    enemyDefs: registry.entities, buildings: [], techs: [], uniqueUnits: new Set(), uniqueBuildings: new Set(), uniqueTechs: new Set(),
    disabled: new Set(), researched: new Set(), budget: new OrderBudget(view, rules, []), safeLeg: () => true };
}

describe('scouted battlefield decisions', () => {
  it('keeps distant fresh recruits out of a vanguard’s target selection independent of input order', () => {
    const force = [11500, 34500, 11800, 34300, 34900, 12000].map((x, i) => unit(i + 10, 'militia', x));
    const objective = unit(80, 'town_center', 40000, 1);
    const ranks = (units: VisibleEntityView[]) => marchColumns(units, objective).map(column => column.map(u => u.id));
    expect(ranks(force)).toEqual([[14, 11, 13], [15, 12, 10]]);
    expect(ranks([...force].reverse())).toEqual(ranks(force));
  });

  it('judges the same defended town centre differently for intact masonry and a nearly open breach', () => {
    const bows = Array.from({ length: 10 }, (_, i) => unit(10 + i, 'archer', 20000 + i * 100));
    const fort = unit(80, 'town_center', 25000, 1);
    const frame = battlefield(bows, [fort]);
    expect(canStorm(frame, bows, fort)).toBe(false);
    expect(canStorm(frame, bows, { ...fort, hp: 60 })).toBe(true);
    const column = [...bows, unit(30, 'battering_ram', 19500), unit(31, 'battering_ram', 19600)];
    expect(canStorm(frame, column, fort)).toBe(true);
  });

  it('breaches a scouted hostile centre with a capable column, keeping other forts and weaker detachments outside', () => {
    const fort = unit(80, 'town_center', 35000, 1);
    const bows = Array.from({ length: 10 }, (_, i) => unit(10 + i, 'archer', 9000 + 100 * i));
    const column = [...bows, unit(30, 'battering_ram', 10000), unit(31, 'battering_ram', 10050)];
    function operation(army: VisibleEntityView[], forts: VisibleEntityView[], hidden = false) {
      const frame = battlefield(army, forts), memory = new ScoutMemory();
      frame.view.resources.gold = 1000;
      memory.observe(frame.view, registry.entities);
      frame.safeLeg = (a, b, id) => memory.safeLeg(a, b, id);
      frame.knownStronghold = memory.contacts.find(e => e.id === fort.id);
      if (hidden) frame.view.visibleEnemies = [];
      const sees = () => !hidden;
      const intent = new StrategicIntentPlanner().decide(frame, sees, () => undefined);
      const order = new AdaptiveCampaign().limitedWar(frame, sees, intent);
      if (order) new CampaignCommander().run(frame, memory, order, false);
      return { intent, order, commands: frame.budget.commands, memory, frame };
    }
    const ready = operation(column, [fort]);
    expect(ready.order?.breachTarget?.id).toBe(fort.id);
    expect(ready.commands).toContainEqual(expect.objectContaining({ type: 'attack_target', targetEntityId: fort.id }));
    const remembered = operation(column, [fort], true);
    expect(remembered.commands).toContainEqual(expect.objectContaining({ type: 'attack_move', target: { x: fort.x, y: fort.y } }));
    expect(operation(bows, [fort]).order?.breachTarget).toBeUndefined();
    // A different tower's firing envelope intersects the road, even with the target's own arc exempted.
    const tower = unit(81, 'watch_tower', 22000, 1);
    const shielded = operation(column, [fort, tower]);
    expect(shielded.memory.safeLeg(shielded.frame.home!, fort, fort.id)).toBe(false);
    expect(shielded.order?.breachTarget?.id).not.toBe(fort.id);
  });

  it.each(['neutral', 'ally'] as const)('removes remembered fortifications on public %s diplomacy even outside sight', stance => {
    const target = unit(80, 'town_center', 45000, 1), memory = new ScoutMemory();
    const frame = battlefield([], [target]);
    memory.observe(frame.view, registry.entities);
    const view = { ...frame.view, tick: 1, visibleEnemies: [], otherPlayers: [{ playerId: 1, team: 1, civId: frame.view.civId,
      age: 'feudal' as const, score: 0, defeated: false, ourStance: stance, theirStance: stance }] };
    memory.observe(view, registry.entities);
    expect(memory.campaignContacts).toEqual([]);
    expect(memory.safeLeg(frame.home!, target)).toBe(true);
  });

  it('retains an advancing column’s route and sends only a small group around an observed jam', () => {
    const units = Array.from({ length: 20 }, (_, i) => unit(10 + i, 'militia', 14000 + 50 * i));
    const target = unit(80, 'town_center', 45000, 1);
    const memory = new ScoutMemory(), tactics = new TacticalMicro();
    function march(tick: number, force: VisibleEntityView[]) {
      const frame = battlefield(force, [target]);
      frame.view.tick = tick;
      memory.observe(frame.view, registry.entities);
      tactics.maneuver(frame, memory, 'pressure');
      return frame.budget.commands;
    }
    expect(march(0, units).some(c => c.type === 'attack_move')).toBe(true);
    const walking = units.map(u => ({ ...u, x: u.x + 2700, action: 'moving' as const }));
    expect(march(180, walking).some(c => c.type === 'attack_move')).toBe(false);
    const detour = march(500, walking).find(c => c.type === 'move');
    expect(detour?.type === 'move' && detour.entityIds.length).toBe(6);
  });

  it('sends a wounded mounted unit to an observed monk, then holds until it heals', () => {
    const horse = { ...unit(10, 'knight', 24000), hp: 7 };
    const monk = unit(20, 'monk', 18500);
    const frame = battlefield([horse, monk], []);
    const micro = new TacticalMicro(), scout = new ScoutMemory();
    micro.defend(frame, scout, []);
    const move = frame.budget.commands.find(c => c.type === 'move' && c.entityIds.includes(horse.id));
    expect(move).toMatchObject({ target: { x: monk.x, y: monk.y } });
    const healing = { ...horse, x: monk.x + 1500, hp: Math.trunc(horse.maxHp / 2) };
    const next = battlefield([healing, monk], []);
    next.view.tick = 60;
    micro.defend(next, scout, []);
    expect(next.budget.available(horse.id)).toBe(false);
  });

  it('only treats a scouted tower as an active danger when its observed construction is near completion', () => {
    const fort = unit(80, 'watch_tower', 22000, 1);
    const frame = battlefield([], [{ ...fort, constructionProgress: 0.25 }]);
    const memory = new ScoutMemory();
    memory.observe(frame.view, registry.entities);
    expect(memory.safeLeg(frame.home!, fort)).toBe(true);
    memory.observe({ ...frame.view, tick: 120, visibleEnemies: [{ ...fort, constructionProgress: 0.91 }] }, registry.entities);
    expect(memory.safeLeg(frame.home!, fort)).toBe(false);
  });
});
