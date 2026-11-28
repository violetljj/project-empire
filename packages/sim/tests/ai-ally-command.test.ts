import { describe, expect, it } from 'vitest';
import type { MapEntityPlacement, SimCommand, Vec2i } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '../src/engine.js';
import { HierarchicalAIController } from '../src/ai/hierarchical-ai.js';
import { alliedArms, allyCoverBonus } from '../src/ai/ally-reports.js';

const rules = new ContentRegistry([BASE_CONTENT_PACK]);
const place = (defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement =>
  ({ defId, ownerId, tileX, tileY, facingMilliDeg: 0 });
const line = (defId: string, owner: number, x: number, y: number, count: number) =>
  Array.from({ length: count }, (_, i) => place(defId, owner, x + i % 4, y + Math.floor(i / 4)));

function match(extras: MapEntityPlacement[], teams = [0, 0, 1, 1]) {
  const width = 56, height = 40;
  const sim = new SimEngine(rules, { seed: 194, players: teams.map((team, playerId) =>
    ({ team, playerId, civId: 'aegis_kingdom', name: String(playerId), colorIndex: playerId, isAI: false })),
    map: { formatVersion: 1, id: 'joint_front', name: 'Joint front', seed: 194, templateId: 'open_plains',
      width, height, playerStarts: [], triggers: [], elevation: Array(width * height).fill(0),
      terrain: Array(width * height).fill('grass'), placements: [place('town_center', 0, 8, 10),
        place('town_center', 1, 8, 30), place('town_center', 2, 46, 15), place('town_center', 3, 46, 33), ...extras] } });
  for (const seat of sim.players.values()) {
    seat.age = 'feudal';
    seat.resources = { food: 0, wood: 0, gold: 0, stone: 0 };
  }
  return sim;
}

function verifyReplay(live: SimEngine, replay: SimEngine) {
  const batches = live.exportReplay().commandLog;
  let i = 0;
  for (let tick = 0; tick < live.tick; tick++) {
    const b = batches[i];
    if (b?.tick === replay.tick) { replay.step(b.commands); i++; } else replay.step();
  }
  expect(replay.computeStateHash()).toBe(live.computeStateHash());
}

const at = (cmd: SimCommand, p: Vec2i) => cmd.type === 'attack_move' && cmd.target.x === p.x && cmd.target.y === p.y;

describe('M21 allied field command in a four-seat match', () => {
  it('treats simultaneous release signals from both commanders as releases', () => {
    const live = match(line('spearman', 1, 12, 28, 8), [0, 0, 0, 1]);
    live.setAIController(1, new HierarchicalAIController('grandmaster', rules));
    const releases = [0, 2].map(playerId => {
      const { x, y } = live.getPlayerView(playerId).ownEntities.find(e => e.defId === 'town_center')!;
      return { type: 'map_flare', playerId, intent: 'attack', note: '自由进攻', target: { x, y } } as const;
    });
    live.step(releases);
    for (let i = 1; i < 140; i++) live.step();
    const orders = live.exportReplay().commandLog.flatMap(b => b.commands).filter(c => c.playerId === 1);
    expect(orders.some(c => c.type === 'map_flare' && c.note?.includes('收到协同进攻信号'))).toBe(false);
    expect(orders.some(c => releases.some(release => at(c, release.target)))).toBe(false);
  });
  it('stages both columns before marching on the same scouted core at the advertised H-hour', () => {
    const extras = [...line('militia', 0, 11, 12, 12), ...line('spearman', 1, 12, 28, 8),
      place('scout_cavalry', 0, 40, 16)];
    const live = match(extras), replay = match(extras);
    for (const seat of [0, 1]) live.setAIController(seat, new HierarchicalAIController('grandmaster', rules));
    for (let i = 0; i < 170; i++) live.step();
    const orders = live.exportReplay().commandLog.flatMap(b => b.commands.map(c => ({ tick: b.tick, c })));
    const invite = orders.map(o => o.c).find(c => c.type === 'map_flare' && c.note?.startsWith('集结总攻：'));
    expect(invite?.type).toBe('map_flare');
    if (invite?.type !== 'map_flare') return;
    const hour = Number(invite.note!.split('出发 ')[1]);
    for (const id of [0, 1]) {
      const actions = orders.filter(o => o.c.playerId === id && o.c.type === 'attack_move' && o.c.entityIds.length >= 4);
      expect(actions.some(o => o.tick < hour && !at(o.c, invite.target))).toBe(true);
      expect(actions.some(o => o.tick >= hour && o.tick <= hour + 10 && at(o.c, invite.target))).toBe(true);
    }
    expect(live.getPlayerView(2).alliedFlares).toEqual([]);
    verifyReplay(live, replay);
  });

  it('honours a human request for wood even when gold is more plentiful, and can identify a missing allied arm', () => {
    const extras = [...line('militia', 1, 13, 28, 4)];
    const live = match(extras), replay = match(extras);
    for (const sim of [live, replay]) sim.players.get(1)!.resources = { food: 50, wood: 700, gold: 2000, stone: 0 };
    live.setAIController(1, new HierarchicalAIController('hard', rules));
    live.step([{ type: 'map_flare', playerId: 0, intent: 'resources', note: '请求木材', target: { x: 8500, y: 10500 } },
      { type: 'map_flare', playerId: 0, intent: 'ping', note: '驻地军报：骑8 射0 步1 械0；短缺：无', target: { x: 8500, y: 10500 } }]);
    for (let i = 1; i < 60; i++) live.step();
    const gifts = live.exportReplay().commandLog.flatMap(b => b.commands).filter(c => c.type === 'tribute');
    expect(gifts).toEqual([{ type: 'tribute', playerId: 1, targetPlayerId: 0, resource: 'wood', amount: 200 }]);
    expect(live.players.get(0)!.resources.wood).toBe(140);
    const observed = alliedArms(live.getPlayerView(1));
    expect(allyCoverBonus(observed, rules.getEntity('archer'))).toBeGreaterThan(allyCoverBonus(observed, rules.getEntity('knight')));
    expect(alliedArms(live.getPlayerView(3))).toBeUndefined();
    verifyReplay(live, replay);
  });

  it('detects an attacked allied capital and sends a relief column and repair crew without a human flare', () => {
    const extras = [...line('militia', 2, 10, 12, 4), ...line('spearman', 1, 11, 26, 6),
      ...line('villager', 1, 7, 20, 3)];
    const live = match(extras), replay = match(extras);
    for (const sim of [live, replay]) {
      const tc = sim.getPlayerView(0).ownEntities[0]!;
      sim.entities.get(tc.id)!.hp -= 300;
      sim.players.get(1)!.resources.wood = 300;
    }
    for (const seat of [0, 1]) live.setAIController(seat, new HierarchicalAIController('hard', rules));
    for (let i = 0; i < 90; i++) live.step();
    const origin = live.getPlayerView(0).ownEntities[0]!;
    const orders = live.exportReplay().commandLog.flatMap(b => b.commands);
    expect(orders).toContainEqual(expect.objectContaining({ type: 'map_flare', playerId: 0, intent: 'defend', note: '据点受袭，请抢修 #' + origin.id }));
    expect(orders.some(c => c.playerId === 1 && at(c, origin))).toBe(true);
    expect(orders).toContainEqual(expect.objectContaining({ type: 'repair', playerId: 1, targetEntityId: origin.id }));
    verifyReplay(live, replay);
  });

  it('proactively feeds a blocked allied villager queue from a reported shortfall', () => {
    const live = match([place('villager', 0, 10, 12)]);
    live.players.get(1)!.resources.food = 1400;
    for (const seat of [0, 1]) live.setAIController(seat, new HierarchicalAIController('hard', rules));
    for (let i = 0; i < 75; i++) live.step();
    const orders = live.exportReplay().commandLog.flatMap(b => b.commands);
    expect(orders.some(c => c.type === 'map_flare' && c.playerId === 0 && c.intent === 'ping' && c.note?.endsWith('短缺：粮食'))).toBe(true);
    expect(orders.some(c => c.type === 'map_flare' && c.intent === 'resources')).toBe(false);
    expect(orders).toContainEqual(expect.objectContaining({ type: 'tribute', playerId: 1, targetPlayerId: 0, resource: 'food' }));
  });
});
