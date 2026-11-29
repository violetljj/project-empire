import { HistoricalLandmarkSchema, MILLI_TILE, SIM_TPS, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { SimEngine, type SimInitConfig } from '../../sim/src/index.js';
import { MatchAnalyticsTracker } from '../../sim/src/engine/match-analytics.js';
import { CampaignDirectiveBar, getCampaignDirectivePreview } from '../src/ui/campaign-directive-bar.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function match(retainHistory = true): SimEngine {
  const size = 64;
  const config: SimInitConfig = {
    seed: 26, retainHistory,
    map: {
      formatVersion: 1, id: 'm26', name: '战场地名', templateId: 'open_plains', seed: 26,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: [{ playerIndex: 0, tileX: 5, tileY: 5 }, { playerIndex: 1, tileX: 58, tileY: 58 }],
      placements: [], triggers: [],
    },
    players: [0, 1].map(playerId => ({
      playerId, team: playerId, colorIndex: playerId, civId: 'aegis_kingdom', name: String(playerId), isAI: false,
    })),
  };
  return new SimEngine(registry, config);
}

describe('M26 battlefield history', () => {
  it('names a fallen citadel on the real combat path, with identical replay names and observation-independent hashes', () => {
    const engines = [match(), match(), match(false)];
    for (const engine of engines) {
      const fort = engine.spawnEntityAtTile('castle', 1, 23, 19, true);
      const attacker = engine.spawnEntityAtTile('militia', 0, 22, 20, true);
      attacker.x = 22_800;
      fort.hp = 1;
      engine.step([{ type: 'attack_target', playerId: 0, entityIds: [attacker.id], targetEntityId: fort.id }]);
    }
    const [first, replay, headless] = engines.map(engine => engine.getMatchAnalytics().historicalLandmarks ?? []);
    expect(first).toHaveLength(1);
    expect(first![0]).toMatchObject({ kind: 'fallen_citadel', playerIds: [0, 1] });
    expect(HistoricalLandmarkSchema.parse(first![0]).name).toMatch(/[\u3400-\u9fff]+/);
    expect(replay).toEqual(first);
    expect(engines[0]!.getRenderSnapshot(0).historicalLandmarks).toEqual(first);
    expect(headless).toHaveLength(0);
    first![0]!.name = '修改报告副本';
    expect(engines[0]!.getMatchAnalytics().historicalLandmarks).toEqual(replay);
    for (let i = 0; i < 6; i++) {
      expect(new Set(engines.map(engine => engine.computeStateHash())).size).toBe(1);
      for (const engine of engines) engine.step([]);
    }
  });

  it('requires bilateral battle losses, separates frozen battles, and spaces and caps map labels', () => {
    const engine = match(), tracker = new MatchAnalyticsTracker(engine.players);
    const victim = engine.spawnEntityAtTile('militia', 1, 20, 20, true);
    const unit = engine.getDefForEntity(victim);
    function fight(x: number, count: number) {
      for (let i = 0; i < count; i++) {
        victim.ownerId = i % 2;
        victim.x = x * MILLI_TILE;
        tracker.observeKill(engine, engine.players.get(1 - victim.ownerId)!, victim, unit, true);
      }
    }
    fight(20, 9);
    expect(tracker.landmarks).toHaveLength(0);
    fight(20, 1);
    expect(tracker.landmarks.map(site => site.kind)).toEqual(['battlefield']);
    engine.tick += SIM_TPS * 45;
    engine.nav.waterFrozen = true;
    fight(25, 10);
    expect(tracker.landmarks.map(site => site.kind)).toEqual(['battlefield', 'winter_crossing']);
    const fort = engine.spawnEntityAtTile('castle', 1, 30, 30, true);
    for (const y of [6, 21, 36, 51]) {
      for (const x of [5, 20, 35, 50]) {
        fort.x = x * MILLI_TILE;
        fort.y = y * MILLI_TILE;
        tracker.observeKill(engine, engine.players.get(0)!, fort, engine.getDefForEntity(fort), true);
      }
    }
    expect(tracker.landmarks).toHaveLength(12);
    expect(new Set(tracker.landmarks.map(site => site.id)).size).toBe(12);
    expect(new Set(tracker.landmarks.map(site => site.name)).size).toBe(12);
  });

  it('marks a trade crossroad after repeated local looting of laden carts', () => {
    const engine = match(), tracker = new MatchAnalyticsTracker(engine.players);
    for (let i = 0; i < 4; i++) {
      const cart = engine.spawnEntityAtTile('trade_cart', 1, 25 + i, 28, true);
      cart.tradeGoldCarried = 80;
      tracker.beforeCombat(engine);
      cart.tradeGoldCarried = 0;
      tracker.observeKill(engine, engine.players.get(0)!, cart, engine.getDefForEntity(cart), true);
      expect(tracker.landmarks).toHaveLength(i < 2 ? 0 : 1);
    }
    expect(tracker.landmarks[0]).toMatchObject({ kind: 'trade_crossroad', playerIds: [0, 1] });
  });
});

class TestElement extends EventTarget {
  readonly children: TestElement[] = [];
  readonly dataset: Record<string, string> = {};
  readonly attributes = new Map<string, string>();
  readonly clientWidth = 160;
  readonly clientHeight = 160;
  id = '';
  textContent = '';
  hidden = false;
  disabled = false;
  append(...elements: TestElement[]) { this.children.push(...elements); }
  setAttribute(key: string, value: string) { this.attributes.set(key, value); }
  toggleAttribute(key: string, active: boolean) {
    if (active) this.attributes.set(key, '');
    else this.attributes.delete(key);
  }
  getBoundingClientRect() { return { left: 10, top: 20, width: 320, height: 320 }; }
  click() { this.dispatchEvent(new Event('click')); }
  focus() {}
  pointer(type: string, button = 0, clientX = 170, clientY = 180) {
    this.dispatchEvent(Object.assign(new Event(type, { cancelable: true }), { button, clientX, clientY }));
  }
}

function barFixture() {
  const win = new EventTarget(), anchor = new TestElement(), world = new TestElement(), minimap = new TestElement();
  vi.stubGlobal('document', { createElement: () => new TestElement() });
  vi.stubGlobal('window', win);
  const engine = match();
  const player = engine.getRenderSnapshot(0).players.find(entry => entry.playerId === 0)!;
  const send = vi.fn((command: SimCommand) => engine.step([command])), notify = vi.fn();
  const bar = new CampaignDirectiveBar(anchor as unknown as HTMLElement, world as unknown as HTMLCanvasElement,
    minimap as unknown as HTMLCanvasElement, {
      send, pickWorld: () => ({ x: 15_500, y: 27_800 }), prepare: vi.fn(), notify,
    });
  bar.update(player, 64, 64, true);
  const toggle = anchor.children.find(el => el.id === 'btn-campaign-directive')!;
  const panel = anchor.children.find(el => el.id === 'campaign-directive-bar')!;
  const kind = (value: string) => panel.children.find(el => el.dataset.directiveKind === value)!;
  const option = (key: string) => panel.children.find(el => key in el.dataset)!;
  return { bar, win, world, minimap, engine, player, send, notify, toggle, panel, kind, option };
}

afterEach(() => vi.unstubAllGlobals());

describe('M26 campaign orders', () => {
  it('previews, submits and revokes the same world target through the simulation command path', () => {
    const ui = barFixture();
    expect(ui.panel.hidden).toBe(true);
    ui.toggle.click();
    expect(ui.panel.children.filter(button => button.dataset.directiveKind)).toHaveLength(4);
    ui.kind('raid_economy').click();
    ui.world.pointer('pointermove');
    ui.option('directiveAvoid').click();
    ui.option('directiveRetreat').click();
    const directive = { kind: 'raid_economy', x: 15_500, y: 27_800, radiusTiles: 10, retreatLossPct: 50, avoidCastles: false };
    expect(getCampaignDirectivePreview()).toEqual(directive);
    ui.world.pointer('pointerdown');
    expect(ui.send).toHaveBeenCalledWith({ type: 'set_campaign_directive', playerId: 0, directive });
    expect(getCampaignDirectivePreview()).toBeNull();
    const issued = ui.engine.getRenderSnapshot(0).players.find(p => p.playerId === 0)!;
    expect(issued.campaignDirective).toMatchObject(directive);
    expect(ui.notify).toHaveBeenLastCalledWith(expect.stringContaining('F6'));
    ui.bar.update(issued, 64, 64, true);
    ui.toggle.click();
    ui.option('directiveRevoke').click();
    expect(ui.send).toHaveBeenLastCalledWith({ type: 'set_campaign_directive', playerId: 0, directive: null });
    expect(ui.engine.getRenderSnapshot(0).players[0]?.campaignDirective).toBeUndefined();
  });

  it('cancels with Esc and right click, then accepts a scaled rectangular minimap target', () => {
    const ui = barFixture();
    ui.bar.update(ui.player, 64, 32, true);
    ui.toggle.click();
    ui.kind('seize_hold').click();
    ui.win.dispatchEvent(Object.assign(new Event('keydown', { cancelable: true }), { key: 'Escape' }));
    ui.world.pointer('pointerdown');
    ui.toggle.click();
    ui.kind('feint_pressure').click();
    ui.world.pointer('pointerdown', 2);
    ui.world.pointer('pointerdown');
    expect(ui.send).not.toHaveBeenCalled();
    ui.kind('defend_zone').click();
    ui.option('directiveDeputy').click();
    ui.minimap.pointer('pointerdown', 0, 170, 22);
    expect(ui.send).not.toHaveBeenCalled();
    ui.minimap.pointer('pointerdown');
    expect(ui.send).toHaveBeenCalledExactlyOnceWith({ type: 'set_campaign_directive', playerId: 0,
      directive: { kind: 'defend_zone', x: 32_000, y: 16_000, radiusTiles: 10, retreatLossPct: 35, avoidCastles: true } });
    ui.bar.update(ui.player, 64, 32, false);
    expect(ui.toggle.hidden).toBe(true);
  });
});
