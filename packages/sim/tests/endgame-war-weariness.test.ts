import { describe, expect, it } from 'vitest';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { GAIA_PLAYER_ID, SIM_TPS } from '@empire/contracts';
import { SimEngine } from '../src/index.js';
import { noteWarContact, recordWarLoss, stepWarWeariness } from '../src/systems/war-weariness.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function border() {
  const sim = new SimEngine(registry, {
    seed: 216, players: [0, 1].map(id => ({
      playerId: id, team: id, name: String(id), civId: 'aegis_kingdom', colorIndex: id, isAI: false,
    })),
    map: {
      formatVersion: 1, id: 'border', name: 'Border', templateId: 'open_plains', seed: 216,
      width: 32, height: 32, terrain: Array(32 ** 2).fill('grass'), elevation: Array(32 ** 2).fill(1),
      playerStarts: [], placements: [], triggers: [],
    },
  });
  sim.spawnEntityAtTile('town_center', 0, 2, 2, true);
  sim.spawnEntityAtTile('town_center', 1, 26, 26, true);
  return sim;
}

describe('war weariness and harvest tribute', () => {
  it('scores real military losses by population, buildings by class and caps at 100', () => {
    const sim = border(), loser = sim.players.get(1)!;
    const knight = sim.spawnEntityAtTile('knight', 0, 14, 14, true);
    const archer = sim.spawnEntityAtTile('archer', 1, 15, 14, true);
    archer.hp = 1;
    sim.step([{ type: 'attack_target', playerId: 0, entityIds: [knight.id], targetEntityId: archer.id }]);
    for (let i = 0; i < 40 && archer.hp > 0; i++) sim.step();
    expect(archer.hp).toBe(0);
    const pop = registry.getEntity('archer').populationCost;
    expect(loser.warWeariness).toBe(pop);
    recordWarLoss(loser, registry.getEntity('house'));
    expect(loser.warWeariness).toBe(pop + 4);
    recordWarLoss(loser, registry.getEntity('town_center'));
    expect(loser.warWeariness).toBe(pop + 24);
    loser.warWeariness = 95;
    recordWarLoss(loser, registry.getEntity('town_center'));
    expect(loser.warWeariness).toBe(100);
  });

  it('samples active fighting with a stronger enemy and recovers once per ten seconds of peace', () => {
    const sim = border(), strong = sim.players.get(0)!, weak = sim.players.get(1)!;
    strong.resources.gold += 5000;
    const period = SIM_TPS * 10;
    noteWarContact(weak, strong, 0);
    sim.tick = period - 2;
    stepWarWeariness(sim);
    expect(weak.warWeariness ?? 0).toBe(0);
    sim.tick++;
    stepWarWeariness(sim);
    expect(weak.warWeariness).toBe(1);
    expect(strong.warWeariness ?? 0).toBe(0);
    sim.tick += period;
    stepWarWeariness(sim);
    expect(weak.warWeariness).toBe(1);
    strong.diplomacy!.set(weak.playerId, 'neutral');
    weak.diplomacy!.set(strong.playerId, 'neutral');
    sim.tick += period;
    stepWarWeariness(sim);
    expect(weak.warWeariness).toBe(0);
  });

  it('protects a signatory from a siege shot already airborne when peace is signed', () => {
    const sim = border();
    const siege = sim.spawnEntityAtTile('mangonel', 0, 13, 16, true);
    const target = sim.spawnEntityAtTile('knight', 1, 19, 16, true);
    target.stance = 'no_attack';
    sim.step([
      { type: 'propose_terms', playerId: 0, targetPlayerId: 1, subjectId: 0, kind: 'peace' },
      { type: 'attack_target', playerId: 0, entityIds: [siege.id], targetEntityId: target.id },
    ]);
    for (let i = 0; i < 30 && !sim.projectiles.length; i++) sim.step();
    const shot = sim.projectiles.find(p => p.targetEntityId === target.id)!;
    expect(shot?.splashRadiusMilli).toBeGreaterThan(0);
    const hp = target.hp, offer = sim.getRenderSnapshot(1).players.find(p => p.playerId === 1)!.incomingOffers![0]!;
    sim.step([{ type: 'respond_terms', playerId: 1, offerId: offer.id, accept: true }]);
    for (let i = 0; i < shot.totalTicks; i++) sim.step();
    expect(sim.projectiles).not.toContain(shot);
    expect(target.hp).toBe(hp);
    expect(sim.players.get(1)!.lastWarContact).toBeUndefined();
  });

  it('reduces actual gathering work by 10% only above 60', () => {
    function woodWork(weariness: number) {
      const sim = border();
      sim.players.get(0)!.warWeariness = weariness;
      const worker = sim.spawnEntityAtTile('villager', 0, 14, 14, true);
      const oak = sim.spawnEntityAtTile('oak_tree', GAIA_PLAYER_ID, 15, 14, true);
      sim.step([{ type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: oak.id }]);
      for (let i = 1; i < 20; i++) sim.step();
      return worker.carryAmount * 1000 + worker.gatherAccumMilli;
    }
    const full = woodWork(0);
    expect(full).toBeGreaterThan(0);
    expect(woodWork(60)).toBe(full);
    expect(woodWork(61)).toBe(Math.floor(full * 0.9));
  });

  it('splits real deliveries 85:15, including single-unit loads and separate per-resource change', () => {
    const sim = border(), subject = sim.players.get(0)!, lord = sim.players.get(1)!;
    subject.overlordId = lord.playerId;
    const camp = sim.spawnEntityAtTile('town_center', 0, 12, 12, true);
    const worker = sim.spawnEntityAtTile('villager', 0, 11, 13, true);
    const beforeSubject = { ...subject.resources }, beforeLord = { ...lord.resources };
    for (let i = 0; i < 20; i++) {
      for (const type of ['wood', 'gold'] as const) {
        worker.carryAmount = 1;
        worker.carryType = type;
        sim.step([{ type: 'gather', playerId: 0, entityIds: [worker.id], resourceEntityId: camp.id }]);
        for (let t = 0; t < 60 && worker.carryAmount; t++) sim.step();
        expect(worker.carryAmount).toBe(0);
      }
      expect(lord.resources.wood - beforeLord.wood).toBe(Math.floor((i + 1) * 15 / 100));
      expect(lord.resources.gold - beforeLord.gold).toBe(Math.floor((i + 1) * 15 / 100));
    }
    expect(subject.resources.wood - beforeSubject.wood).toBe(17);
    expect(subject.resources.gold - beforeSubject.gold).toBe(17);
    expect(subject.vassalTaxRemainders).toEqual({ wood: 0, gold: 0 });
  });
});
