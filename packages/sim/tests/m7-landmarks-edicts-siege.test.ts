import { describe, expect, it } from 'vitest';
import { GAIA_PLAYER_ID, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, type SimEntity } from '../src/index.js';

// Compress wait times and prices while retaining the pack's actual grants, effects and weapons.
const pack = structuredClone(BASE_CONTENT_PACK);
for (const age of pack.ages) if (age.order > 1) age.advanceTicks = 3;
for (const civ of pack.civilizations) civ.startingResources = { food: 3000, wood: 500, gold: 1000, stone: 500 };
for (const ability of pack.abilities) {
  ability.durationTicks = 15;
  ability.cooldownTicks = 25;
}
pack.edicts.find(e => e.id === 'edict_golden_charter')!.prestigeCost = 12;
pack.edicts.find(e => e.id === 'edict_levy_arms')!.prestigeCost = 15;
const registry = new ContentRegistry([pack]);

function scenario(): SimEngine {
  const size = 48;
  return new SimEngine(registry, {
    seed: 39,
    map: {
      formatVersion: 1, id: 'm7_trial', name: 'M7', templateId: 'open_plains', seed: 39,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: [{ playerIndex: 0, tileX: 4, tileY: 4 }, { playerIndex: 1, tileX: 43, tileY: 43 }],
      placements: [], triggers: [],
    },
    players: [0, 1].map(id => ({
      playerId: id, team: id, name: String(id), colorIndex: id, civId: 'crescent_sultanate', isAI: false,
    })),
  });
}

function own(sim: SimEngine, defId: string, ownerId = 0): SimEntity[] {
  return [...sim.entities.values()].filter(e => e.ownerId === ownerId && e.defId === defId && e.action !== 'dead');
}

function spawn(sim: SimEngine, defId: string, player: number, x: number, y: number): SimEntity {
  const entity = sim.spawnEntityAtTile(defId, player, x, y, true);
  entity.stance = 'no_attack';
  return entity;
}

function step(sim: SimEngine, ticks: number): void {
  for (let i = 0; i < ticks; i++) sim.step();
}

function attack(unit: SimEntity, enemy: SimEntity): SimCommand {
  return { type: 'attack_target', playerId: unit.ownerId, entityIds: [unit.id], targetEntityId: enemy.id };
}

function march(unit: SimEntity, offset: number): SimCommand {
  return { type: 'move', playerId: unit.ownerId, entityIds: [unit.id], target: { x: unit.x + offset, y: unit.y } };
}

describe('M7 age branches, edicts and siege tactics', () => {
  it('keeps a chosen economic branch through later ages and grants fallback troops for a disabled knight', () => {
    const sim = scenario();
    const tc = own(sim, 'town_center')[0]!;
    const p = sim.players.get(0)!;
    const worker = own(sim, 'villager')[0]!;
    const before = own(sim, 'villager').length;
    const wood = p.resources.wood;
    const woodRate = () => sim.getDefForEntity(worker).gatherer!.gatherPerTickMilli.wood!;
    // The charter is applied and rounded before the agrarian policy's timber penalty.
    const baseRate = registry.getEntity('villager').gatherer!.gatherPerTickMilli.wood!;
    const charterRate = Math.round(Math.round(baseRate * 1.1) * .8);
    const promote = (targetAge: 'feudal' | 'castle', branchId?: string): Extract<SimCommand, { type: 'advance_age' }> => ({
      type: 'advance_age', playerId: 0, buildingId: tc.id, targetAge, branchId,
    });
    sim.step([promote('feudal', 'feudal_eco_charter')]);
    expect(tc.productionQueue[0]?.branchId).toBe('feudal_eco_charter');
    step(sim, 2);
    expect(p.chosenAgeBranches?.feudal).toBe('feudal_eco_charter');
    expect([p.resources.wood - wood, own(sim, 'villager').length - before, p.prestige]).toEqual([150, 2, 15]);
    expect(woodRate()).toBe(charterRate);

    const scout = own(sim, 'scout_cavalry')[0]!;
    const hp = scout.maxHp;
    scout.hp -= 5;
    sim.step([promote('castle', 'castle_citadel_order')]);
    step(sim, 2);
    expect(scout.maxHp).toBe(Math.round(hp * 1.1));
    expect(scout.hp).toBe(scout.maxHp - 5);
    expect(own(sim, 'shield_swordsman')).toHaveLength(2);
    expect(own(sim, 'knight')).toHaveLength(0);
    expect(woodRate()).toBe(charterRate);
    expect(sim.getRenderSnapshot(0).players[0]?.chosenAgeBranches).toEqual({
      feudal: 'feudal_eco_charter', castle: 'castle_citadel_order',
    });
    const secondTC = own(sim, 'town_center', 1)[0]!;
    sim.step([{ ...promote('feudal', 'unknown'), playerId: 1, buildingId: secondTC.id }]);
    step(sim, 2);
    expect(sim.players.get(1)!.chosenAgeBranches?.feudal).toBe('feudal_eco_charter');
  });

  it('earns prestige from play and pays a charter once, doubling actual sacred-site income', () => {
    const sim = scenario();
    const p = sim.players.get(0)!;
    const site = spawn(sim, 'sacred_site', GAIA_PLAYER_ID, 18, 30);
    spawn(sim, 'monk', 0, 18, 31);
    const decree: SimCommand = { type: 'enact_edict', playerId: 0, edictId: 'edict_golden_charter' };
    sim.step([decree]);
    expect(p.activeEdictId).toBeUndefined();
    step(sim, 59);
    expect(p.prestige).toBe(1);
    const attacker = spawn(sim, 'militia', 0, 17, 12);
    const victim = spawn(sim, 'militia', 1, 18, 12);
    victim.x = attacker.x + 650;
    victim.hp = 1;
    sim.step([attack(attacker, victim)]);
    expect(p.prestige).toBe(4);
    const fort = spawn(sim, 'house', 1, 24, 13);
    const ram = spawn(sim, 'battering_ram', 0, 23, 14);
    fort.hp = 1;
    sim.step([attack(ram, fort)]);
    expect(p.prestige).toBe(12);
    step(sim, 100 - sim.tick);
    expect([site.sacredOwnerId, p.prestige]).toEqual([0, 22]);
    const gold = p.resources.gold, food = p.resources.food;
    sim.step([decree, decree]);
    const view = sim.getPlayerView(0);
    expect([view.prestige, view.activeEdictId]).toEqual([10, decree.edictId]);
    expect(view.edictCooldownTicks).toBeGreaterThan(0);
    const snapshot = sim.getRenderSnapshot(0);
    expect(snapshot.players[0]?.activeEdict).toMatchObject({ id: decree.edictId, label: '盛世商路诏' });
    expect(snapshot.events.filter(e => e.type === 'edict_enacted')).toHaveLength(1);
    expect([p.resources.food - food, p.resources.gold - gold]).toEqual([0, 0]);
    const yards = [spawn(sim, 'barracks', 0, 18, 22), spawn(sim, 'barracks', 1, 38, 33)];
    sim.step(yards.map(yard => ({ type: 'train', playerId: yard.ownerId, buildingId: yard.id, unitDefId: 'militia', count: 1 })));
    const afterTrainingPayment = p.resources.gold;
    step(sim, 120 - sim.tick);
    expect(p.resources.gold - afterTrainingPayment).toBe(4); // A sacred site normally pays 2 gold here.
    const [charterTraining, normalTraining] = yards.map(yard => yard.productionQueue[0]!.progressTicks);
    expect(normalTraining).toBe(19);
    expect(charterTraining).toBe(14);
  });

  it('applies shield armor, instant cavalry momentum and volley reload on activation, then respects cooldown', () => {
    const sim = scenario();
    const shield = spawn(sim, 'militia', 0, 19, 14), plain = spawn(sim, 'militia', 0, 19, 25);
    const melee = [14, 25].map(y => {
      const unit = spawn(sim, 'militia', 1, 20, y);
      unit.x = shield.x + 650;
      return unit;
    });
    const bows = [14, 25].map(y => spawn(sim, 'archer', 1, 23, y));
    const horses = [34, 38].map(y => spawn(sim, 'scout_cavalry', 0, 12, y));
    const origins = horses.map(h => h.x);
    const other = spawn(sim, 'spearman', 0, 27, 20);
    const wall: SimCommand = { type: 'use_ability', playerId: 0, abilityId: 'shield_wall',
      entityIds: [shield.id, other.id, shield.id, horses[1]!.id, melee[0]!.id] };
    sim.step([wall, { type: 'use_ability', playerId: 0, abilityId: 'forced_march', entityIds: [horses[0]!.id] },
      { type: 'use_ability', playerId: 1, abilityId: 'volley_salvo', entityIds: [bows[0]!.id] },
      attack(melee[0]!, shield), attack(melee[1]!, plain), attack(bows[0]!, shield), attack(bows[1]!, plain),
      ...horses.map(h => march(h, 9000))]);
    expect(shield.hp - plain.hp).toBe(3);
    expect(horses[0]!.chargeReady).toBe(true);
    const baseReload = sim.getDefForEntity(bows[0]!).combat!.weapons[0]!.reloadTicks;
    expect([bows[0]!.attackCooldownTicks, bows[1]!.attackCooldownTicks]).toEqual([
      Math.round(baseReload * 0.7),
      baseReload,
    ]);
    const snapshot = sim.getRenderSnapshot(0);
    expect(snapshot.entities.find(e => e.id === shield.id)?.activeAbility).toMatchObject({ id: 'shield_wall', label: '盾墙结阵' });
    expect(snapshot.events.filter(e => e.type === 'ability_activated' && e.abilityId === 'shield_wall')).toHaveLength(1);
    expect(other.activeAbilityId).toBe('shield_wall');
    expect(horses[1]!.activeAbilityId).toBeUndefined();
    step(sim, 10);
    expect(shield.hp - plain.hp).toBe(7);
    expect(horses[0]!.x - origins[0]!).toBeGreaterThan((horses[1]!.x - origins[1]!) * 1.2);
    step(sim, 4);
    expect(shield.activeAbilityId).toBeUndefined();
    sim.step([wall]);
    expect(shield.activeAbilityId).toBeUndefined();
    step(sim, 9);
    sim.step([wall]);
    expect(shield.activeAbilityId).toBe('shield_wall');
  });

  it('boards four infantry, moves the ram 40% faster, adds 80 siege damage and unloads at the new position', () => {
    const sim = scenario();
    const full = spawn(sim, 'battering_ram', 0, 12, 17), empty = spawn(sim, 'battering_ram', 0, 12, 28);
    const crew = [[11, 17], [13, 17], [12, 16], [12, 18]].map(([x, y]) => spawn(sim, 'militia', 0, x!, y!));
    sim.step([{ type: 'garrison', playerId: 0, buildingId: full.id, entityIds: crew.map(u => u.id) }]);
    for (let i = 0; i < 25 && full.garrisonedIds.length !== 4; i++) sim.step();
    expect(full.garrisonedIds).toHaveLength(4);
    const x = full.x, baseline = empty.x;
    sim.step([march(full, 14000), march(empty, 14000)]);
    step(sim, 63);
    const distance = full.x - x, control = empty.x - baseline;
    expect(control).toBeGreaterThan(3500);
    expect(Math.abs(distance - control * 1.4)).toBeLessThanOrEqual(64);
    const strike = (r: SimEntity) => spawn(sim, 'house', 1, Math.floor(r.x / 1000) + 1, Math.floor(r.y / 1000) - 1);
    const first = strike(full), second = strike(empty);
    sim.step([attack(full, first), attack(empty, second)]);
    for (let i = 0; i < 30 && (first.hp === first.maxHp || second.hp === second.maxHp); i++) sim.step();
    expect(second.maxHp - second.hp).toBeGreaterThan(0);
    expect((first.maxHp - first.hp) - (second.maxHp - second.hp)).toBe(80);
    sim.step([{ type: 'ungarrison', playerId: 0, buildingId: full.id }]);
    expect(full.garrisonedIds).toHaveLength(0);
    for (const u of crew) {
      expect(u.garrisonedInId).toBeUndefined();
      expect((u.x - full.x) ** 2 + (u.y - full.y) ** 2).toBeLessThanOrEqual(3000 ** 2);
    }
    expect(new Set(crew.map(u => u.x + ',' + u.y)).size).toBe(4);
  });

  it('kills a mangonel with an anti-siege bolt, spares a full-health militia and fires cannonballs at ground', () => {
    const sim = scenario();
    const machines = [14, 23].map(y => spawn(sim, 'springald', 0, 13, y));
    const siege = spawn(sim, 'mangonel', 1, 19, 14), soldier = spawn(sim, 'militia', 1, 19, 23);
    siege.facingMilliDeg = soldier.facingMilliDeg = 180000;
    const cannon = spawn(sim, 'bombard_cannon', 0, 13, 32);
    sim.step([attack(machines[0]!, siege), attack(machines[1]!, soldier), { type: 'attack_ground', playerId: 0,
      entityIds: [cannon.id], target: { x: cannon.x + 6000, y: cannon.y } }]);
    expect(sim.getRenderSnapshot(0).projectiles.map(p => p.kind).sort()).toEqual(['bolt', 'bolt', 'cannonball']);
    step(sim, 12);
    expect(siege.action).toBe('dead');
    expect(soldier.hp).toBeGreaterThan(0);
    expect(soldier.hp).toBeLessThan(soldier.maxHp);
  });

  it('replays branches, an edict, a shield activation, a ram crew and a live cannonball frame by frame', () => {
    const sim = scenario(), hashes: number[] = [];
    const tc = own(sim, 'town_center')[0]!;
    const record = (commands: SimCommand[] = []) => { sim.step(commands); hashes.push(sim.computeStateHash()); };
    const debugSpawn = (defId: string, tileX: number): SimCommand => ({
      type: 'debug_spawn_entity', playerId: 0, ownerId: 0, defId, tileX, tileY: 18,
    });
    record([{ type: 'advance_age', playerId: 0, buildingId: tc.id, targetAge: 'feudal', branchId: 'feudal_eco_charter' },
      debugSpawn('militia', 15), debugSpawn('battering_ram', 16), debugSpawn('bombard_cannon', 28)]);
    const infantry = own(sim, 'militia')[0]!, ram = own(sim, 'battering_ram')[0]!, cannon = own(sim, 'bombard_cannon')[0]!;
    record([{ type: 'use_ability', playerId: 0, entityIds: [infantry.id], abilityId: 'shield_wall' },
      { type: 'garrison', playerId: 0, entityIds: [infantry.id], buildingId: ram.id },
      { type: 'attack_ground', playerId: 0, entityIds: [cannon.id], target: { x: cannon.x + 6500, y: cannon.y } }]);
    expect(sim.projectiles.some(p => p.kind === 'cannonball')).toBe(true);
    expect(infantry.activeAbilityId).toBe('shield_wall');
    record();
    record([{ type: 'enact_edict', playerId: 0, edictId: 'edict_levy_arms' }]);
    expect(own(sim, 'militia')).toHaveLength(4);
    while (sim.tick < 105) record();
    expect(ram.garrisonedIds).toContain(infantry.id);
    const replay = scenario();
    const { commandLog, checksums } = sim.exportReplay();
    for (const hash of hashes) {
      replay.step(commandLog.find(bundle => bundle.tick === replay.tick)?.commands);
      expect(replay.computeStateHash()).toBe(hash);
    }
    expect(replay.exportReplay().checksums).toEqual(checksums);
  });
});
