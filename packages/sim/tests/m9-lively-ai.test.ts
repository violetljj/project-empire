import { describe, expect, it } from 'vitest';
import {
  GAIA_PLAYER_ID, type MapEntityPlacement, type PlayerView, type SimCommand, type TechDef, type Vec2i, type VisibleEntityView,
} from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { DIFFICULTIES, OrderBudget, type AIFrame } from '../src/ai/ai-context.js';
import { BasePlanner } from '../src/ai/base-planner.js';
import { researchOptions } from '../src/ai/research-planner.js';
import { ResourceMemory } from '../src/ai/resource-memory.js';
import { StarterAIController } from '../src/ai/starter-ai.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
// A ruleset without activatable abilities isolates role assignments from casts spending the same APM slot.
const formations = new ContentRegistry([{ ...BASE_CONTENT_PACK, abilities: [] }]);
const distanceSq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

function entity(id: number, defId: string, x: number, y: number, ownerId = 0): VisibleEntityView {
  const def = registry.getEntity(defId);
  const maxHp = def.health?.maxHp ?? 1;
  return { id, defId, ownerId, x, y, hp: maxHp, maxHp, action: 'idle', resourceRemaining: def.resourceNode?.initialAmount };
}

const home = entity(1, 'town_center', 8000, 16000);
function observed(own: VisibleEntityView[], enemies: VisibleEntityView[] = [], resources: VisibleEntityView[] = []): PlayerView {
  return {
    tick: 0, playerId: 0, civId: 'aegis_kingdom', age: 'castle', population: own.length, populationCap: 80,
    mapWidth: 48, mapHeight: 48, exploredRatio: 0.5, resources: { food: 0, wood: 0, gold: 0, stone: 0 },
    ownEntities: [home, ...own], visibleEnemies: enemies, visibleResources: resources,
  };
}

function moved(commands: SimCommand[], id: number) {
  return commands.filter(c => c.type === 'move').find(c => c.entityIds.includes(id))?.target;
}

function assigned(commands: SimCommand[], targetId: number) {
  return commands.filter(c => c.type === 'attack_target').filter(c => c.targetEntityId === targetId).flatMap(c => c.entityIds);
}

function placement(defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement {
  return { defId, ownerId, tileX, tileY, facingMilliDeg: 0 };
}

function planningFrame(view: PlayerView, techs: TechDef[] = []): AIFrame {
  const own = [...view.ownEntities], rules = DIFFICULTIES.hard;
  return {
    view, rules, own, home: own[0], workers: own.filter(e => registry.getEntity(e.defId).gatherer),
    army: own.filter(e => registry.getEntity(e.defId).tags.includes('military')),
    defs: registry.entities, enemyDefs: registry.entities,
    buildings: [...registry.entities.values()].filter(e => e.kind === 'building'),
    disabled: new Set(), uniqueUnits: new Set(), uniqueTechs: new Set(), researched: new Set(), techs,
    safeLeg: () => true, budget: new OrderBudget(view, rules, []),
  };
}

function field(placements: MapEntityPlacement[], homeCiv = 'aegis_kingdom') {
  const width = 32;
  return new SimEngine(registry, {
    seed: 69, map: { formatVersion: 1, id: 'field', name: 'Field', templateId: 'open_plains', seed: 69,
      width, height: width, terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(1),
      playerStarts: [], triggers: [], placements: [
        placement('town_center', 0, 2, 6), placement('town_center', 1, 26, 26), ...placements,
      ] },
    players: [homeCiv, 'aegis_kingdom'].map((civId, id) => ({ playerId: id, name: String(id), civId, team: id, colorIndex: id, isAI: false })),
  });
}

describe('M9 battlefield decisions', () => {
  it('kites a pursuing melee unit and sends a wounded knight toward home on standard', () => {
    const archer = entity(10, 'archer', 20000, 16000);
    archer.action = 'attacking';
    const knight = { ...entity(11, 'knight', 21200, 16800), hp: 10 };
    const enemy = entity(80, 'militia', 21200, 15900, 1);
    const commands = new StarterAIController('standard', registry).decide(observed([archer, knight], [enemy]));
    const step = moved(commands, archer.id), retreat = moved(commands, knight.id);
    expect(step).toBeDefined();
    expect(retreat).toBeDefined();
    expect(distanceSq(step!, enemy)).toBeGreaterThan(distanceSq(archer, enemy));
    expect(distanceSq(retreat!, home)).toBeLessThan(distanceSq(knight, home));
  });

  it('diverts a standard scout from its route when fast cavalry appears', () => {
    const scout = entity(10, 'scout_cavalry', 22000, 16000);
    const enemy = entity(80, 'knight', 24200, 16000, 1);
    const ai = new StarterAIController('standard', registry);
    const view = observed([scout]);
    expect(moved(ai.decide(view), scout.id)).toBeDefined();
    scout.action = 'moving';
    const escape = moved(ai.decide({ ...view, tick: 30, visibleEnemies: [enemy] }), scout.id);
    expect(escape).toBeDefined();
    expect(distanceSq(escape!, enemy)).toBeGreaterThan(distanceSq(scout, enemy));
    expect(distanceSq(escape!, home)).toBeLessThan(distanceSq(scout, home));
  });

  it('casts on confirmed contact on standard and respects the volley cooldown', () => {
    const bows = Array.from({ length: 4 }, (_, i) => entity(10 + i, 'archer', 22000, 16000 + 200 * i));
    bows.forEach(bow => { bow.action = 'attacking'; });
    const view = observed(bows, [entity(80, 'archer', 24600, 16200, 1)]);
    const ai = new StarterAIController('standard', registry);
    const casts = (tick: number) => ai.decide({ ...view, tick }).filter(c => c.type === 'use_ability');
    expect(casts(0)).toEqual([]);
    const used = casts(30).flatMap(c => c.entityIds);
    expect(used.length).toBeGreaterThan(0);
    expect(casts(60).flatMap(c => c.entityIds).some(id => used.includes(id))).toBe(false);
  });

  it('reissues an interrupted engagement within 90 ticks and a march within 180', () => {
    const force = [0, 1, 2].map(i => entity(10 + i, 'militia', 20000, 16000 + 300 * i));
    for (const [x, latest, order] of [[23500, 90, 'attack_target'], [39000, 180, 'attack_move']] as const) {
      const ai = new StarterAIController('grandmaster', formations);
      const view = observed(force, [entity(80, 'house', x, 16000, 1)]);
      const orders = (tick: number) => ai.decide({ ...view, tick }).filter(c => c.type === order);
      expect(orders(0).length).toBeGreaterThan(0);
      const retry: number[] = [];
      for (let tick = 10; tick <= latest; tick += 10) if (orders(tick).length) retry.push(tick);
      expect(retry[0]).toBeGreaterThanOrEqual(order === 'attack_target' ? 40 : 140);
      expect(retry[0]).toBeLessThanOrEqual(latest);
    }
  });

  it('screens cavalry with spears and reserves only one arrow against a one-HP archer', () => {
    const spears = [0, 1].map(i => entity(10 + i, 'spearman', 22000, 15700 + 300 * i));
    const archers = Array.from({ length: 6 }, (_, i) => entity(20 + i, 'archer', 20800, 15600 + 150 * i));
    const knight = entity(80, 'knight', 23400, 16000, 1);
    const weak = { ...entity(81, 'archer', 24400, 16100, 1), hp: 1 };
    const other = entity(82, 'archer', 24500, 16100, 1);
    const own = [...spears, ...archers], enemies = [knight, weak, other];
    const decision = (units: VisibleEntityView[], foes: VisibleEntityView[]) =>
      new StarterAIController('grandmaster', formations).decide(observed(units, foes));
    const orders = decision(own, enemies);
    expect(decision([...own].reverse(), [...enemies].reverse())).toEqual(orders);
    expect(assigned(orders, knight.id)).toEqual(expect.arrayContaining(spears.map(u => u.id)));
    const volley = (id: number) => assigned(orders, id).filter(shooter => archers.some(u => u.id === shooter));
    expect(volley(weak.id)).toHaveLength(1);
    expect(volley(other.id).length).toBeGreaterThan(0);
  });

  it('routes cavalry around the spear screen, then attacks the exposed back line', () => {
    const knights = [0, 1, 2].map(i => entity(10 + i, 'knight', 20000, 15800 + 200 * i));
    const spear = entity(80, 'spearman', 22700, 16000, 1);
    const back = entity(81, 'archer', 25300, 16000, 1);
    const ai = new StarterAIController('hard', formations);
    const view = observed(knights, [spear, back]);
    const first = ai.decide(view);
    const point = moved(first, knights[0]!.id);
    expect(point).toBeDefined();
    expect(Math.abs(point!.y - spear.y)).toBeGreaterThan(1000);
    expect(assigned(first, spear.id)).toEqual([]);
    const arrived = knights.map((unit, i) => ({ ...unit, x: point!.x, y: point!.y + i * 50 }));
    const orders = ai.decide({ ...observed(arrived, [spear, back]), tick: 64 });
    expect(assigned(orders, back.id)).toEqual(expect.arrayContaining(knights.map(k => k.id)));
  });

  it('regroups an outnumbered detachment under friendly cover on the open field', () => {
    const troops = [0, 1, 2].map(i => entity(10 + i, 'militia', 23000, 16100 + i * 300));
    const opponents = Array.from({ length: 8 }, (_, i) => entity(80 + i, 'knight', 25600, 15000 + i * 300, 1));
    const orders = new StarterAIController('hard', formations).decide(observed(troops, opponents));
    for (const troop of troops) {
      const retreat = moved(orders, troop.id);
      expect(retreat).toBeDefined();
      expect(distanceSq(retreat!, home)).toBeLessThan(distanceSq(troop, home));
    }
    expect(orders.some(c => c.type === 'attack_target' || c.type === 'attack_move')).toBe(false);
  });

  it('boards a ram with eligible infantry, keeps an escort and unloads when enemy cavalry reaches it', () => {
    const infantry = [[13, 11], [14, 11], [15, 11], [13, 12], [15, 12], [14, 13]];
    const sim = field([placement('battering_ram', 0, 14, 12), placement('stone_wall', 1, 20, 12),
      placement('archer', 0, 16, 13), ...infantry.map(([x, y]) => placement('militia', 0, x!, y!))]);
    const ai = new StarterAIController('hard', registry), start = sim.getPlayerView(0);
    const ram = sim.entities.get(start.ownEntities.find(e => e.defId === 'battering_ram')!.id)!;
    expect(start.visibleEnemies.some(e => e.defId === 'stone_wall')).toBe(true);
    const first = ai.decide(start), boarding = first.find(c => c.type === 'garrison');
    expect(boarding?.buildingId).toBe(ram.id);
    expect(boarding!.entityIds.length).toBeGreaterThan(0);
    expect(boarding!.entityIds.length).toBeLessThanOrEqual(infantry.length - 1);
    expect(boarding!.entityIds.every(id => sim.entities.get(id)?.defId === 'militia')).toBe(true);
    sim.step(first);
    for (let i = 0; i < 70 && !ram.garrisonedIds.length; i++) sim.step(ai.decide(sim.getPlayerView(0)));
    const passengers = [...ram.garrisonedIds];
    expect(passengers.length).toBeGreaterThan(0);
    sim.spawnEntityAtTile('knight', 1, Math.floor(ram.x / 1000) + 1, Math.floor(ram.y / 1000), true);
    let unloaded = false;
    for (let i = 0; i < 80 && !unloaded; i++) {
      const orders = ai.decide(sim.getPlayerView(0));
      unloaded = orders.some(c => c.type === 'ungarrison' && c.buildingId === ram.id);
      sim.step(orders);
    }
    expect(unloaded).toBe(true);
    expect(ram.garrisonedIds).toHaveLength(0);
    expect(passengers.every(id => sim.getPlayerView(0).ownEntities.some(e => e.id === id))).toBe(true);
  });
});

describe('M9 strategic decisions', () => {
  it('pivots the same economic opening to a military age branch and emergency reinforcements when raiders appear', () => {
    const workers = Array.from({ length: 12 }, (_, i) => entity(10 + i, 'villager', 4500 + 300 * i, 19500));
    const view = observed([entity(2, 'house', 5000, 11000), entity(3, 'barracks', 9000, 10000), ...workers]);
    view.age = 'dark';
    view.civId = 'crescent_sultanate';
    const invaders = [0, 1, 2, 3].map(i => entity(80 + i, 'scout_cavalry', 13900 + i * 350, 15000, 1));
    function choices(enemies: VisibleEntityView[]) {
      const ai = new StarterAIController('standard', registry);
      ai.decide(view);
      const commands = ai.decide({ ...view, tick: 30, prestige: 100, visibleEnemies: enemies,
        resources: { ...view.resources, food: 500 } });
      const age = commands.find(c => c.type === 'advance_age');
      const edict = commands.find(c => c.type === 'enact_edict');
      return { branch: registry.ages.get('feudal')!.branches.find(b => b.id === age?.branchId)?.focus,
        edict: edict && registry.edicts.get(edict.edictId) };
    }
    const peace = choices([]), threatened = choices(invaders);
    expect(peace.branch).toBe('economy');
    expect(threatened.branch).toBe('military');
    expect(peace.edict?.spawnUnitsAtTc ?? []).toHaveLength(0);
    expect(threatened.edict?.spawnUnitsAtTc.length).toBeGreaterThan(0);
  });

  it('places a foundry within its declared mining and training aura radius of both beneficiaries', () => {
    const foundry = registry.getEntity('steam_foundry'), barracks = entity(2, 'barracks', 13500, 14000);
    const view = observed([barracks, entity(10, 'villager', 12000, 16000)], [],
      [entity(80, 'gold_mine', 18300, 16800, GAIA_PLAYER_ID), entity(81, 'stone_mine', 19400, 17700, GAIA_PLAYER_ID)]);
    view.resources = { food: 0, wood: 300, gold: 0, stone: 150 };
    const planner = new BasePlanner();
    planner.build(planningFrame(view), foundry);
    const frame = planningFrame({ ...view, tick: 16 });
    planner.build(frame, foundry);
    const order = frame.budget.commands.find(c => c.type === 'build');
    expect(order?.buildingDefId).toBe(foundry.id);
    const center = { x: order!.tileX * 1000 + foundry.footprint.tilesX! * 500,
      y: order!.tileY * 1000 + foundry.footprint.tilesY! * 500 };
    const radius = foundry.buildingAura!.radiusTiles * 1000;
    expect(distanceSq(center, barracks)).toBeLessThanOrEqual(radius ** 2);
    expect(view.visibleResources.some(mine => distanceSq(center, mine) <= radius ** 2)).toBe(true);
  });

  it('changes the best equal-cost gathering upgrade when the working villagers switch resources', () => {
    const template = registry.getTech('double_bit_axe'), host = registry.getEntity('lumber_camp');
    const techs = (['wood', 'gold'] as const).map(resource => ({ ...template, id: 'improve_' + resource,
      modifiers: [{ ...template.modifiers[0]!, stat: 'gatherer.gatherPerTickMilli.' + resource }] }));
    for (const [resource, defId] of [['wood', 'oak_tree'], ['gold', 'gold_mine']] as const) {
      const workers = Array.from({ length: 6 }, (_, i) => ({
        ...entity(10 + i, 'villager', 18000 + i * 120, 16000), action: 'gathering' as const }));
      const view = observed(workers, [], [entity(80, defId, 18300, 16300, GAIA_PLAYER_ID)]);
      const options = researchOptions(planningFrame(view, techs), host, new Map());
      expect(options[0]?.id).toBe('improve_' + resource);
    }
  });

  it('values armor matching the observed enemy weapon over an equally priced alternative', () => {
    const template = registry.getTech('scale_mail_armor'), host = registry.getEntity('blacksmith');
    const techs = (['melee', 'pierce'] as const).map(damage => ({ ...template, id: 'armor_' + damage,
      modifiers: [{ ...template.modifiers[0]!, stat: 'health.armorByClass.' + damage }] }));
    for (const [unit, damage] of [['militia', 'melee'], ['archer', 'pierce']] as const) {
      const infantry = [0, 1, 2, 3].map(i => entity(10 + i, 'militia', 18000, 16000 + i * 150));
      const enemies = [0, 1, 2, 3].map(i => entity(80 + i, unit, 20800, 16100 + i * 150, 1));
      const options = researchOptions(planningFrame(observed(infantry, enemies), techs), host, new Map());
      expect(options[0]?.id).toBe('armor_' + damage);
    }
  });

  it('keeps a near-funded Castle advance on time while allowing improvements paid from spare timber', () => {
    const template = registry.getTech('double_bit_axe'), host = registry.getEntity('lumber_camp');
    const techs = [false, true].map(requiresGold => ({ ...template, id: requiresGold ? 'use_gold' : 'use_wood',
      cost: { food: 0, wood: requiresGold ? 0 : 60, gold: requiresGold ? 60 : 0, stone: 0 } }));
    const worker = { ...entity(10, 'villager', 13500, 16000), action: 'gathering' as const };
    const view = observed([worker], [], [entity(80, 'oak_tree', 13800, 16000, GAIA_PLAYER_ID)]);
    view.age = 'feudal';
    view.resources = { food: 780, wood: 150, gold: 200, stone: 0 };
    const frame = planningFrame(view, techs);
    expect(researchOptions(frame, host, new Map()).map(t => t.id).sort()).toEqual(['use_gold', 'use_wood']);
    expect(researchOptions(frame, host, new Map(), registry.ages.get('castle')).map(t => t.id)).toEqual(['use_wood']);
  });

  it('uses a Castle monastery to train a monk when a safe relic is first spotted', () => {
    const abbey = entity(2, 'monastery', 13000, 16000);
    const workers = Array.from({ length: 8 }, (_, i) => entity(10 + i, 'villager', 14500 + 220 * i, 14500));
    const view = observed([abbey, ...workers]);
    view.resources.gold = registry.getEntity('monk').cost!.gold;
    const ai = new StarterAIController('hard', registry);
    expect(ai.decide(view).some(c => c.type === 'train' && c.buildingId === abbey.id)).toBe(false);
    const relic = entity(80, 'relic', 17500, 16000, GAIA_PLAYER_ID);
    const commands = ai.decide({ ...view, tick: 16, visibleResources: [relic] });
    expect(commands).toContainEqual(expect.objectContaining({ type: 'train', buildingId: abbey.id, unitDefId: 'monk' }));
  });
});

describe('M9 civic decisions', () => {
  it('remembers only the last observed ore stock and drops mobile animals after sight is lost', () => {
    function hiddenWorld(remaining: number) {
      const sim = field([placement('scout_cavalry', 0, 19, 7), placement('gold_mine', GAIA_PLAYER_ID, 22, 7),
        placement('sheep', GAIA_PLAYER_ID, 22, 10), placement('deer', GAIA_PLAYER_ID, 23, 10)]);
      const memory = new ResourceMemory(), first = sim.getPlayerView(0);
      const facts = memory.observe(first, registry.entities);
      const ore = facts.find(e => e.defId === 'gold_mine')!;
      expect(facts.map(e => e.defId)).toEqual(expect.arrayContaining(['gold_mine', 'sheep', 'deer']));
      const scout = sim.entities.get(first.ownEntities.find(e => e.defId === 'scout_cavalry')!.id)!;
      const retreat = first.ownEntities.find(e => e.defId === 'town_center')!;
      scout.x = retreat.x;
      scout.y = retreat.y + 3000;
      sim.entities.get(ore.id)!.resourceRemaining = remaining;
      sim.fog.update([...sim.entities.values()], sim.players, registry);
      const raw = sim.getPlayerView(0);
      expect(sim.fog.isTileVisibleForPlayer(0, 22, 7)).toBe(false);
      expect(raw.visibleResources.find(e => e.id === ore.id)?.resourceRemaining ?? 0).toBe(remaining);
      const known = memory.observe(raw, registry.entities);
      expect(known).toEqual([ore]);
      return known;
    }
    expect(hiddenWorld(27)).toEqual(hiddenWorld(0));
  });

  it('claims visible neutral sheep with the scout, then moves the owned animal home', () => {
    const sim = field([placement('scout_cavalry', 0, 9, 13), placement('sheep', GAIA_PLAYER_ID, 9, 8)]);
    const start = sim.getPlayerView(0);
    const sheep = start.visibleResources.find(e => e.defId === 'sheep')!;
    const tc = start.ownEntities.find(e => e.defId === 'town_center')!;
    const scout = start.ownEntities.find(e => e.defId === 'scout_cavalry')!;
    const ai = new StarterAIController('standard', registry);
    const first = ai.decide(start);
    const approach = moved(first, scout.id);
    expect(approach).toBeDefined();
    expect(distanceSq(approach!, sheep)).toBeLessThan(distanceSq(scout, sheep));
    expect(moved(first, sheep.id)).toBeUndefined();
    sim.step(first);
    let recalled = false;
    for (let i = 0; i < 210 && distanceSq(sim.entities.get(sheep.id)!, tc) > 4500 ** 2; i++) {
      const view = sim.getPlayerView(0), orders = ai.decide(view);
      const animal = view.ownEntities.find(e => e.id === sheep.id);
      const recall = moved(orders, sheep.id);
      if (recall) {
        expect(animal).toBeDefined();
        expect(distanceSq(recall, tc)).toBeLessThanOrEqual(4500 ** 2);
        recalled = true;
      }
      sim.step(orders);
    }
    expect(recalled).toBe(true);
    expect(distanceSq(sim.entities.get(sheep.id)!, tc)).toBeLessThanOrEqual(4500 ** 2);
  });

  it('collects a visible relic and delivers it to the monastery through normal simulation', () => {
    const sim = field([placement('monastery', 0, 7, 11), placement('monk', 0, 12, 11),
      placement('relic', GAIA_PLAYER_ID, 14, 11), placement('relic', GAIA_PLAYER_ID, 26, 2)]);
    const ai = new StarterAIController('hard', registry);
    const start = sim.getPlayerView(0);
    const visible = start.visibleResources.filter(e => e.defId === 'relic');
    expect(visible).toHaveLength(1);
    const first = ai.decide(start);
    const monk = start.ownEntities.find(e => e.defId === 'monk')!;
    expect(first.filter(c => c.type === 'gather')).toEqual([
      expect.objectContaining({ entityIds: [monk.id], resourceEntityId: visible[0]!.id }),
    ]);
    sim.step(first);
    const abbey = sim.entities.get(start.ownEntities.find(e => e.defId === 'monastery')!.id)!;
    for (let tick = 0; tick < 300 && !abbey.relicCount; tick++) sim.step(ai.decide(sim.getPlayerView(0)));
    expect(abbey.relicCount).toBe(1);
  });

  it('assigns monks to wounded allies, isolated valuable enemies and safe observed sacred sites', () => {
    const monk = entity(10, 'monk', 16000, 16000);
    const patient = { ...entity(11, 'knight', 18200, 16000), hp: 60 };
    const foe = entity(80, 'knight', 21500, 16000, 1);
    const site = entity(90, 'sacred_site', 22000, 17000, GAIA_PLAYER_ID);
    const orders = (view: PlayerView) => new StarterAIController('hard', registry).decide(view);
    expect(assigned(orders(observed([monk, patient], [foe], [site])), patient.id)).toContain(monk.id);
    expect(assigned(orders(observed([monk], [foe])), foe.id)).toContain(monk.id);
    const capture = moved(orders(observed([monk], [], [site])), monk.id);
    expect(capture).toBeDefined();
    expect(distanceSq(capture!, site)).toBeLessThanOrEqual(3000 ** 2);
    expect(moved(orders(observed([monk])), monk.id)).toBeUndefined();
  });

  it('captures a sacred site when the observation includes the site inside the monk’s current vision', () => {
    const sim = field([placement('monk', 0, 14, 11), placement('sacred_site', GAIA_PLAYER_ID, 19, 11)]);
    const site = [...sim.entities.values()].find(e => e.defId === 'sacred_site')!;
    const visibleSite = entity(site.id, site.defId, site.x, site.y, GAIA_PLAYER_ID);
    const ai = new StarterAIController('hard', registry);
    for (let i = 0; i < 220 && site.sacredOwnerId === undefined; i++) {
      const view = sim.getPlayerView(0);
      // The current host omits Gaia sites. Supply this one only while its tile is actually visible.
      const supplied = sim.fog.isTileVisibleForPlayer(0, Math.floor(site.x / 1000), Math.floor(site.y / 1000))
        ? [visibleSite] : [];
      sim.step(ai.decide({ ...view, visibleResources: supplied }));
    }
    expect(site.sacredOwnerId).toBe(0);
  });

  it('trades surplus stock at a completed market and dispatches carts to supplied trade posts', () => {
    const market = entity(2, 'market', 9500, 12500), cart = entity(3, 'trade_cart', 12000, 12500);
    const post = entity(80, 'neutral_market', 23000, 12500, GAIA_PLAYER_ID);
    const view = observed([market, cart], [], [post]);
    const ai = () => new StarterAIController('standard', registry);
    view.resources = { food: 300, wood: 1000, gold: 10, stone: 150 };
    const sale = ai().decide(view);
    expect(sale).toContainEqual(expect.objectContaining({ type: 'market_trade', action: 'sell', resource: 'wood' }));
    expect(sale).toContainEqual(expect.objectContaining({ type: 'trade', entityIds: [cart.id], targetMarketId: post.id }));
    const buy = ai().decide({ ...view, resources: { food: 10, wood: 350, gold: 1000, stone: 150 }, visibleResources: [] });
    expect(buy).toContainEqual(expect.objectContaining({ type: 'market_trade', action: 'buy', resource: 'food' }));
    expect(buy.some(c => c.type === 'trade')).toBe(false);
    const foundation = ai().decide({ ...view, ownEntities: [home, { ...market, constructionProgress: 0.5 }, cart] });
    expect(foundation.some(c => c.type === 'market_trade' || c.type === 'trade')).toBe(false);
  });

  it('runs a domestic route from the home market to the palace and deposits the first load of gold', () => {
    const sim = field([placement('market', 0, 8, 12), placement('caravanserai_palace', 0, 20, 12),
      placement('trade_cart', 0, 12, 12)], 'crescent_sultanate');
    const view = sim.getPlayerView(0);
    const remote = view.ownEntities.find(e => e.defId === 'caravanserai_palace')!;
    const cart = view.ownEntities.find(e => e.defId === 'trade_cart')!;
    const commands = new StarterAIController('standard', registry).decide(view);
    expect(commands.filter(c => c.type === 'trade')).toEqual([
      expect.objectContaining({ entityIds: [cart.id], targetMarketId: remote.id }),
    ]);
    sim.step(commands);
    const trader = sim.entities.get(cart.id)!;
    expect(trader).toMatchObject({ action: 'trading', tradeLeg: 'to_remote', tradeRemoteMarketId: remote.id });
    const stock = sim.players.get(0)!.resources, before = stock.gold;
    for (let i = 0; i < 350 && trader.tradeLeg !== 'to_home'; i++) sim.step();
    const load = trader.tradeGoldCarried ?? 0;
    expect(load).toBeGreaterThan(0);
    expect(stock.gold).toBe(before);
    for (let i = 0; i < 350 && trader.tradeLeg !== 'to_remote'; i++) sim.step();
    expect(stock.gold).toBe(before + load);
  });
});
