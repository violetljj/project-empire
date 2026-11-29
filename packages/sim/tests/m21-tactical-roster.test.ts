import { describe, expect, it } from 'vitest';
import { AGE_ORDER, type AgeId, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, type SimEntity } from '../src/index.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const recruits = [
  ['pavise_warden', 'castle', 'barracks'],
  ['field_pioneer', 'castle', 'siege_workshop'],
  ['hospitaller_standard', 'castle', 'monastery'],
  ['carbine_dragoon', 'imperial', 'stable'],
] as const;

function field(civId = 'aegis_kingdom') {
  const width = 40;
  const engine = new SimEngine(registry, {
    seed: 197, map: {
      formatVersion: 1, id: 'm21_field', name: 'M21', templateId: 'open_plains', seed: 197,
      width, height: width, terrain: Array(width * width).fill('grass'), elevation: Array(width * width).fill(0),
      playerStarts: [], placements: [], triggers: [],
    },
    players: [civId, 'xuanyao_dynasty'].map((id, i) => ({
      playerId: i, civId: id, name: id, colorIndex: i, team: i, isAI: false,
    })),
  });
  for (const player of engine.players.values()) {
    engine.spawnEntityAtTile('town_center', player.playerId, player.playerId ? 35 : 2, 2, true);
    player.resources = { food: 5000, wood: 5000, gold: 5000, stone: 5000 };
  }
  return engine;
}

function advanceAge(sim: SimEngine, age: AgeId) {
  sim.step([{ type: 'debug_set_age', playerId: 0, age }]);
}

const train = (host: SimEntity, unitDefId: string): SimCommand =>
  ({ type: 'train', playerId: host.ownerId, buildingId: host.id, count: 1, unitDefId });
const attack = (unit: SimEntity, target: SimEntity): SimCommand =>
  ({ type: 'attack_target', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: target.id });
const research = (lab: SimEntity, techId: string): SimCommand =>
  ({ type: 'research', playerId: lab.ownerId, buildingId: lab.id, techId });

function finishResearch(sim: SimEngine, lab: SimEntity, techId: string) {
  const item = lab.productionQueue[0];
  expect(item).toMatchObject({ kind: 'tech', id: techId });
  // Skip only the uneventful research timer; the normal completion tick applies all effects.
  item!.progressTicks = item!.totalTicks - 1;
  sim.step();
  expect(sim.players.get(lab.ownerId)!.researchedTechIds.has(techId)).toBe(true);
}

describe('M21 tactical roster in the live simulation', () => {
  it.each(recruits)('gates %s by age before accepting its production order', (id, age, producer) => {
    const civ = BASE_CONTENT_PACK.civilizations.find(c => ![id, producer].some(key => c.disabledEntityIds.includes(key)))!;
    const sim = field(civ.id);
    const host = sim.spawnEntityAtTile(producer, 0, 8, 6, true);
    const order = train(host, id);
    advanceAge(sim, AGE_ORDER[AGE_ORDER.indexOf(age) - 1]!);
    const wallet = { ...sim.players.get(0)!.resources };
    sim.step([order]);
    expect(host.productionQueue).toEqual([]);
    expect(sim.players.get(0)!.resources).toEqual(wallet);
    advanceAge(sim, age);
    sim.step([order]);
    expect(host.productionQueue.map(item => item.id)).toEqual([id]);
  });

  it('keeps the horse-free Solaris roster even when a dragoon order originates at the archery range', () => {
    const sim = field('solaris_dominion');
    advanceAge(sim, 'imperial');
    const host = sim.spawnEntityAtTile('archery_range', 0, 8, 6, true);
    expect(registry.getEntity(host.defId).production?.trainableIds).toContain('carbine_dragoon');
    const wallet = { ...sim.players.get(0)!.resources };
    sim.step([train(host, 'carbine_dragoon')]);
    expect(host.productionQueue).toEqual([]);
    expect(sim.players.get(0)!.resources).toEqual(wallet);
    sim.step([train(host, 'archer')]);
    expect(host.productionQueue[0]?.id).toBe('archer');
  });

  it('constructs an outpost in the field and heals a wounded ally without a villager or a monk', () => {
    const sim = field();
    advanceAge(sim, 'castle');
    const pioneer = sim.spawnEntityAtTile('field_pioneer', 0, 12, 14, true);
    const standard = sim.spawnEntityAtTile('hospitaller_standard', 0, 13, 14, true);
    pioneer.hp -= 6;
    const build = (buildingDefId: string): SimCommand =>
      ({ type: 'build', playerId: 0, builderIds: [pioneer.id], buildingDefId, tileX: 11, tileY: 14 });
    const wallet = { ...sim.players.get(0)!.resources };
    sim.step([build('house')]);
    expect(sim.players.get(0)!.resources).toEqual(wallet);
    sim.step([build('outpost'), attack(standard, pioneer)]);
    const site = [...sim.entities.values()].find(e => e.defId === 'outpost');
    expect(site?.isComplete).toBe(false);
    for (let i = 0; i < site!.constructionWorkTotal && !site!.isComplete; i++) sim.step();
    expect(site!.isComplete).toBe(true);
    expect(pioneer.hp).toBe(pioneer.maxHp);
  });

  it('deals more damage with a carbine shot against a knight than against a light infantryman', () => {
    const sim = field();
    advanceAge(sim, 'imperial');
    const lanes = ['knight', 'militia'].map((id, lane) => {
      const y = 13 + lane * 15;
      const dragoon = sim.spawnEntityAtTile('carbine_dragoon', 0, 13, y, true);
      const target = sim.spawnEntityAtTile(id, 1, 16, y, true);
      target.stance = 'no_attack';
      return { dragoon, target };
    });
    sim.step(lanes.map(({ dragoon, target }) => attack(dragoon, target)));
    for (let i = 0; i < 32 && lanes.some(({ target }) => target.hp === target.maxHp); i++) sim.step();
    const [heavy, light] = lanes.map(({ target }) => target.maxHp - target.hp);
    expect(light!).toBeGreaterThan(0);
    expect(heavy!).toBeGreaterThan(light!);
  });

  it('reduces actual incoming handgun damage while the warden braces its shield', () => {
    const sim = field();
    advanceAge(sim, 'imperial');
    const [braced, plain] = [13, 28].map(y => sim.spawnEntityAtTile('pavise_warden', 0, 15, y, true));
    const volleys = [braced!, plain!].map((warden, i) => {
      warden.stance = 'no_attack';
      return attack(sim.spawnEntityAtTile('hand_cannoneer', 1, 18, i ? 28 : 13, true), warden);
    });
    sim.step([{ type: 'use_ability', playerId: 0, entityIds: [braced!.id], abilityId: 'plant_pavise' }, ...volleys]);
    for (let i = 0; i < 32 && plain!.hp === plain!.maxHp; i++) sim.step();
    expect(braced!.activeAbilityId).toBe('plant_pavise');
    expect(plain!.hp).toBeLessThan(plain!.maxHp);
    expect(braced!.hp).toBeGreaterThan(plain!.hp);
  });

  it('reserves the archery branch across two research queues and keeps its choice after completion', () => {
    const sim = field();
    advanceAge(sim, 'imperial');
    const siege = registry.getTech('m21_siege_arrows'), raiders = registry.getTech('m21_rider_barbs');
    const player = sim.players.get(0)!;
    for (const id of [...siege.requiresTechIds, ...raiders.requiresTechIds]) player.researchedTechIds.add(id);
    const lab = sim.spawnEntityAtTile(siege.researchedAtIds[0]!, 0, 10, 8, true);
    const second = sim.spawnEntityAtTile(raiders.researchedAtIds[0]!, 0, 20, 8, true);
    sim.step([research(lab, siege.id), research(second, raiders.id)]);
    expect(second.productionQueue).toEqual([]);
    finishResearch(sim, lab, siege.id);
    const before = { ...player.resources };
    sim.step([research(second, raiders.id)]);
    expect(second.productionQueue).toEqual([]);
    expect(player.resources).toEqual(before);
    expect(player.researchedTechIds.has(raiders.id)).toBe(false);
    expect(player.resolvedDefs.get('archer')!.combat!.weapons[0]!.damageByClass.building ?? 0)
      .toBeGreaterThan(registry.getEntity('archer').combat!.weapons[0]!.damageByClass.building ?? 0);
  });

  it('limits researched steppe spoils to wounded friendly cavalry near the destroyed building', () => {
    const sim = field('steppe_khanate');
    advanceAge(sim, 'imperial');
    const tech = registry.getTech('ut_kurultai_spoils');
    const lab = sim.spawnEntityAtTile('castle', 0, 3, 21, true);
    const player = sim.players.get(0)!;
    for (const id of tech.requiresTechIds) player.researchedTechIds.add(id);
    const house = sim.spawnEntityAtTile('house', 1, 24, 17, true);
    const bow = sim.spawnEntityAtTile('archer', 0, 22, 16, true);
    const local = sim.spawnEntityAtTile('scout_cavalry', 0, 22, 18, true);
    const distant = sim.spawnEntityAtTile('scout_cavalry', 0, 15, 23, true);
    const enemy = sim.spawnEntityAtTile('scout_cavalry', 1, 24, 21, true);
    for (const unit of [bow, local, distant, enemy]) {
      unit.stance = 'no_attack';
      unit.hp -= 30;
    }
    sim.step([research(lab, tech.id)]);
    finishResearch(sim, lab, tech.id);
    house.hp = 1;
    sim.step([attack(bow, house)]);
    for (let i = 0; i < 40 && house.hp > 0; i++) sim.step();
    expect(house.hp).toBeLessThanOrEqual(0);
    // M25 steppe_plunder (12) + ut_kurultai_spoils (24) heals 36 >= 30 missing HP for nearby cavalry only.
    expect(local.maxHp - local.hp).toBe(0);
    for (const untouched of [distant, bow, enemy]) expect(untouched.maxHp - untouched.hp).toBe(30);
  });

  it('pays Aegis investiture only for cavalry mustered in a chapter house district', () => {
    const sim = field();
    advanceAge(sim, 'imperial');
    const player = sim.players.get(0)!;
    const chapter = sim.spawnEntityAtTile('chapter_house', 0, 9, 10, true);
    const remote = sim.spawnEntityAtTile('stable', 0, 29, 29, true);
    const foreign = sim.spawnEntityAtTile('chapter_house', 1, 29, 11, true);
    sim.step([{ type: 'debug_set_age', playerId: 1, age: 'imperial' }]);
    const enemy = sim.players.get(1)!, wallet = { ...enemy.resources };
    sim.step([research(foreign, 'ut_estate_lances'), research(chapter, 'ut_estate_lances')]);
    expect(foreign.productionQueue).toEqual([]);
    expect(enemy.resources).toEqual(wallet);
    finishResearch(sim, chapter, 'ut_estate_lances');
    for (const [host, refund] of [[chapter, 16], [remote, 0]] as const) {
      sim.step([train(host, 'knight')]);
      const order = host.productionQueue[0];
      expect(order?.id).toBe('knight');
      const afterPayment = player.resources.gold;
      order!.progressTicks = order!.totalTicks - 1;
      sim.step();
      expect(player.resources.gold - afterPayment).toBe(refund);
    }
  });
});
