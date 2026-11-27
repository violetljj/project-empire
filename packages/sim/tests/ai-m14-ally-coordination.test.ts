import { describe, expect, it } from 'vitest';
import type { AlliedFlareView, MapEntityPlacement, PlayerView, SimCommand, Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { SimEngine } from '../src/engine.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const brain = () => new HierarchicalAIController('standard', registry);
const target = { x: 83_500, y: 25_500 };
const ack = {
  attack: '收到协同进攻信号，正在集结出击！',
  defend: '已派援军赶往支援！',
  resources: '已调拨补给运往盟友国库！',
};
const at = (defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });
const troops = (count: number, owner = 0, x = 14, y = 13) =>
  Array.from({ length: count }, (_, i) => at('militia', owner, x + i % 4, y + Math.floor(i / 4)));

function field(extra: MapEntityPlacement[]) {
  const width = 96, height = 36;
  const sim = new SimEngine(registry, {
    seed: 134,
    players: [0, 0, 2].map((team, playerId) => ({
      playerId, team, civId: 'aegis_kingdom', colorIndex: playerId, name: String(playerId), isAI: false,
    })),
    map: { formatVersion: 1, id: 'allied_front', name: 'Joint front', seed: 134, templateId: 'open_plains',
      width, height, terrain: Array(width * height).fill('grass'), elevation: Array(width * height).fill(0),
      playerStarts: [], triggers: [],
      placements: [at('town_center', 0, 8, 13), at('town_center', 1, 81, 29), at('town_center', 2, 80, 8), ...extra] },
  });
  const player = sim.players.get(0)!;
  player.age = 'imperial';
  player.resources = { food: 0, wood: 0, gold: 0, stone: 0 };
  return sim;
}

const signal = (intent: AlliedFlareView['intent'], tick = 0, playerId = 1): AlliedFlareView =>
  ({ tick, playerId, intent, ...target });

// Exercise the controller's public input with the same filtered entities the engine gives it.
function view(sim: SimEngine, alliedFlares: AlliedFlareView[] = []) {
  return { ...sim.getPlayerView(0), alliedFlares, alliedPlayerIds: [1] };
}

function decideFor(ai: HierarchicalAIController, state: PlayerView, first = 0, last = first + 40) {
  const commands: SimCommand[] = [];
  for (let tick = first; tick <= last; tick++) {
    if (ai.shouldDecide(tick, state.playerId)) commands.push(...ai.decide({ ...state, tick }));
  }
  return commands;
}

const atPoint = (a: Vec2i, b: Vec2i) => a.x === b.x && a.y === b.y;
const flares = (cmds: SimCommand[]) => cmds.filter(c => c.type === 'map_flare');
const directed = (cmds: SimCommand[]) => cmds.filter(c =>
  (c.type === 'attack_move' || c.type === 'move') && atPoint(c.target, target));

describe('M14 allied coordination through the live controller', () => {
  it('follows a real allied flare through the simulation, acknowledges once and ignores the enemy flare', () => {
    const sim = field(troops(4));
    const soldiers = sim.getPlayerView(0).ownEntities.filter(e => e.defId === 'militia').map(e => e.id);
    sim.step([
      { type: 'map_flare', playerId: 2, intent: 'defend', target: { x: 3000, y: 4000 } },
      { type: 'map_flare', playerId: 1, intent: 'attack', target },
    ]);
    expect(sim.getPlayerView(0).alliedFlares?.map(f => [f.playerId, f.intent])).toEqual([[1, 'attack']]);
    sim.setAIController(0, brain());
    while (sim.tick <= 120) sim.step();
    const cmds = sim.exportReplay().commandLog.flatMap(b => b.commands).filter(c => c.playerId === 0);
    const march = directed(cmds).find(c => c.type === 'attack_move');
    expect(march).toBeDefined();
    expect(march!.entityIds.length).toBeGreaterThan(0);
    expect(march!.entityIds.every(id => soldiers.includes(id))).toBe(true);
    expect(flares(cmds)).toEqual([{ type: 'map_flare', playerId: 0, intent: 'ping', note: ack.attack, target }]);
    expect(sim.getPlayerView(1).alliedFlares).toContainEqual(expect.objectContaining({ playerId: 0, note: ack.attack }));
    expect(sim.getPlayerView(2).alliedFlares ?? []).toEqual([]);
    expect(directed(decideFor(brain(), view(field(troops(3)), [signal('attack')])))).toEqual([]);
  });

  it('preserves the next age cost when the only stocked resource is about to fund Castle', () => {
    const sim = field([at('market', 0, 14, 19)]);
    const state = { ...view(sim, [signal('resources')]), age: 'feudal' as const,
      resources: { ...registry.ages.get('castle')!.advanceCost } };
    const cmds = decideFor(brain(), state);
    expect(cmds.filter(c => c.type === 'tribute')).toEqual([]);
    expect(flares(cmds)).toEqual([]);
  });

  it('dispatches idle reinforcements more than 48 tiles away on an allied distress call', () => {
    const state = view(field(troops(4)), [signal('defend')]);
    const distant = state.ownEntities.filter(e => e.defId === 'militia');
    expect(distant.every(e => (e.x - target.x) ** 2 + (e.y - target.y) ** 2 > 48_000 ** 2)).toBe(true);
    const cmds = decideFor(brain(), state, 0, 90);
    const rescue = directed(cmds).find(c => c.type === 'move' || c.type === 'attack_move');
    expect(rescue?.entityIds.some(id => distant.some(unit => unit.id === id))).toBe(true);
    expect(flares(cmds)).toEqual([{ type: 'map_flare', playerId: 0, intent: 'ping', note: ack.defend, target }]);
  });

  it('settles 200 of the largest surplus from a market, acknowledges, and rate-limits fresh requests', () => {
    const sim = field([at('market', 0, 14, 19)]);
    const p = sim.players.get(0)!;
    p.resources = { food: 700, wood: 650, gold: 1800, stone: 0 };
    const ally = sim.players.get(1)!;
    const before = ally.resources.gold;
    const ai = brain();
    const first = decideFor(ai, view(sim, [signal('resources')]), 0, 40);
    const gift = first.filter(c => c.type === 'tribute');
    expect(gift).toEqual([{ type: 'tribute', playerId: 0, targetPlayerId: 1, resource: 'gold', amount: 200 }]);
    expect(flares(first)).toEqual([{ type: 'map_flare', playerId: 0, intent: 'ping', note: ack.resources, target }]);
    sim.step(gift);
    expect(p.resources.gold).toBe(1600);
    expect(ally.resources.gold).toBeGreaterThan(before);

    const tooSoon = decideFor(ai, view(sim, [signal('resources', 850)]), 850, 899);
    expect(tooSoon.some(c => c.type === 'tribute' || c.type === 'map_flare')).toBe(false);
    const reopened = decideFor(ai, view(sim, [signal('resources', 950)]), 950, 990);
    expect(reopened.filter(c => c.type === 'tribute')).toHaveLength(1);
  });

  it('ignores enemies, its own signals, stale orders and acknowledgement pings', () => {
    const sim = field([...troops(4), at('market', 0, 14, 19)]);
    sim.players.get(0)!.resources.gold = 1800;
    const state = view(sim, [
      signal('attack', 1200, 2), signal('defend', 1200, 2), signal('resources', 1200, 2),
      signal('attack', 1200, 0), signal('resources', 1200, 0), signal('ping', 1200),
      signal('attack', 599), signal('defend', 699), signal('resources', 599),
    ]);
    const cmds = decideFor(brain(), state, 1200, 1260);
    expect(directed(cmds)).toEqual([]);
    expect(flares(cmds)).toEqual([]);
    expect(cmds.filter(c => c.type === 'tribute')).toEqual([]);
  });

  it('holds attack requests during a treaty, and sends home distress before committing its army away', () => {
    const peace = { ...view(field(troops(8)), [signal('attack')]), treatyRemainingTicks: 1000 };
    const peaceful = decideFor(brain(), peace);
    expect(directed(peaceful)).toEqual([]);
    expect(flares(peaceful)).toEqual([]);

    const underAttack = view(field([...troops(8), ...troops(4, 2, 10, 11)]), [signal('attack')]);
    expect(underAttack.visibleEnemies.filter(e => e.defId === 'militia')).toHaveLength(4);
    const ai = brain();
    const distress = decideFor(ai, underAttack, 0, 90);
    expect(directed(distress)).toEqual([]);
    expect(flares(distress)).toHaveLength(1);
    const tc = underAttack.ownEntities.find(e => e.defId === 'town_center')!;
    expect(flares(distress)[0]).toMatchObject({
      intent: 'defend', target: { x: tc.x, y: tc.y }, note: expect.stringMatching(/[\u4e00-\u9fff]/u),
    });
    expect(flares(decideFor(ai, underAttack, 1110, 1199))).toEqual([]);
    const alone = { ...underAttack, alliedFlares: [], alliedPlayerIds: [] };
    expect(flares(decideFor(brain(), alone))).toEqual([]);
  });

  it('announces a real assault on a scouted enemy capital, even before a silent ally sends any signal', () => {
    const state = view(field([...troops(26, 0, 15, 12), at('scout_cavalry', 0, 74, 9)]));
    const enemyTc = state.visibleEnemies.find(e => e.defId === 'town_center')!;
    expect(enemyTc).toBeDefined();
    const cmds = decideFor(brain(), state, 0, 90);
    const wave = cmds.find(c => c.type === 'attack_move' && c.entityIds.length >= 8 && atPoint(c.target, enemyTc));
    expect(wave).toBeDefined();
    const report = flares(cmds).filter(c => c.intent === 'attack');
    expect(report).toHaveLength(1);
    expect(report[0]).toMatchObject({
      target: { x: enemyTc.x, y: enemyTc.y }, note: expect.stringMatching(/[\u4e00-\u9fff]/u),
    });
  });
});
