import { afterEach, describe, expect, it, vi } from 'vitest';
import { FogState, HeroicDossierSchema, type HeroicDossier, type MatchAnalytics,
  type RenderSnapshot } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine, type SimInitConfig } from '../../sim/src/index.js';
import { MatchAnalyticsTracker } from '../../sim/src/engine/match-analytics.js';
import { ChronicleDrawer } from '../src/ui/chronicle-drawer.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
function match(retainHistory = true) {
  const size = 64;
  const config: SimInitConfig = {
    seed: 28, retainHistory,
    map: { formatVersion: 1, id: 'm28', name: '试炼之地', templateId: 'open_plains', seed: 28,
      width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1),
      playerStarts: [{ playerIndex: 0, tileX: 5, tileY: 5 }, { playerIndex: 1, tileX: 55, tileY: 55 }],
      placements: [], triggers: [] },
    players: [0, 1].map(playerId => ({ playerId, team: playerId, name: String(playerId),
      colorIndex: playerId, civId: 'aegis_kingdom', isAI: false })),
  };
  return new SimEngine(registry, config);
}
const dossier = (engine: SimEngine, id: number) =>
  engine.getMatchAnalytics().heroicDossiers?.find(record => record.entityId === id);

describe('M28 observer dossiers', () => {
  it('decorates a real four-kill regiment and the first completed castle and preserves every paired tick hash through their fall', () => {
    const pair = [match(), match(false)];
    const actors = pair.map(engine => ({
      soldier: engine.spawnEntityAtTile('militia', 0, 20, 20, true),
      fort: engine.spawnEntityAtTile('castle', 0, 11, 9, true),
      second: engine.spawnEntityAtTile('castle', 0, 34, 10, true),
    }));
    const checked = pair[0]!, soldier = actors[0]!.soldier, fort = actors[0]!.fort;
    for (let n = 0; n < 4; n++) {
      pair.forEach((engine, i) => {
        const source = actors[i]!.soldier;
        const enemy = engine.spawnEntityAtTile('militia', 1, 21, 20, true);
        enemy.x = source.x + 450; enemy.y = source.y; enemy.hp = 1;
        source.attackCooldownTicks = 0;
        engine.step([{ type: 'attack_target', playerId: 0, entityIds: [source.id], targetEntityId: enemy.id }]);
      });
      expect(checked.computeStateHash()).toBe(pair[1]!.computeStateHash());
      if (n < 3) expect(dossier(checked, soldier.id)).toBeUndefined();
    }
    expect(soldier.killCount).toBe(4);
    const award = HeroicDossierSchema.parse(dossier(checked, soldier.id));
    expect(award).toMatchObject({ kind: 'regiment', ownerId: 0, kills: 4 });
    expect(award.deeds.length).toBeGreaterThan(0);
    expect(dossier(checked, fort.id)).toMatchObject({ kind: 'citadel', title: expect.stringContaining('首堡') });
    expect(dossier(checked, actors[0]!.second.id)).toBeUndefined();
    expect(checked.getRenderSnapshot(0).heroicDossiers?.some(d => d.entityId === soldier.id)).toBe(true);
    expect(checked.getRenderSnapshot(1).heroicDossiers?.some(d => d.entityId === soldier.id)).toBeFalsy();
    const fallenTick = checked.tick;
    for (const engine of pair) engine.step([{ type: 'debug_kill_entities', playerId: 0, entityIds: [soldier.id, fort.id] }]);
    expect(checked.computeStateHash()).toBe(pair[1]!.computeStateHash());
    for (const id of [soldier.id, fort.id]) {
      const fallen = dossier(checked, id)!;
      expect(fallen.fallenTick).toBe(fallenTick);
      expect(checked.getMatchAnalytics().chronicle?.some(e => (e.title + e.detail).includes(fallen.title) && e.tick === fallenTick)).toBe(true);
      expect(checked.getRenderSnapshot(0).heroicDossiers?.some(d => d.entityId === id)).toBeFalsy();
    }
  });

  it('attributes a five-kill defense to the firing fortress', () => {
    const engine = match();
    const first = engine.spawnEntityAtTile('castle', 0, 10, 11, true);
    const second = engine.spawnEntityAtTile('castle', 0, 35, 11, true);
    engine.step([]);
    for (let i = 0; i < 5; i++) {
      const e = engine.spawnEntityAtTile('militia', 1, 41, 13, true);
      e.hp = 1;
      e.stance = 'stand_ground';
      second.attackCooldownTicks = 0;
      engine.step([{ type: 'attack_target', playerId: 0, entityIds: [second.id], targetEntityId: e.id }]);
      for (let t = 0; t < 80 && e.action !== 'dead'; t++) engine.step([]);
      expect(e.action).toBe('dead');
    }
    expect(dossier(engine, second.id)).toMatchObject({ kind: 'citadel', kills: 5 });
    expect(dossier(engine, first.id)?.kills).toBe(0);
  });

  it('recognizes rank two, excludes villagers, and bounds the live and archive catalogues', () => {
    const engine = match();
    const worker = engine.spawnEntityAtTile('villager', 0, 15, 15, true);
    worker.veteranRank = 2; worker.killCount = 9;
    for (let i = 0; i < 30; i++) {
      const veteran = engine.spawnEntityAtTile('militia', i % 2, 18 + i % 6, 18 + Math.floor(i / 6), true);
      veteran.veteranRank = 2;
    }
    engine.step([]);
    expect(engine.getRenderSnapshot(-1).heroicDossiers).toHaveLength(16);
    const records = engine.getMatchAnalytics().heroicDossiers!;
    expect(records).toHaveLength(24);
    expect(records.some(d => d.entityId === worker.id)).toBe(false);
    expect(records.every(d => HeroicDossierSchema.safeParse(d).success)).toBe(true);
  });

  it('carries a named battlefield into the final deed and retains the six latest deeds', () => {
    const engine = match(), tracker = new MatchAnalyticsTracker(engine.players);
    const soldier = engine.spawnEntityAtTile('militia', 0, 20, 20, true);
    const victim = engine.spawnEntityAtTile('militia', 1, 21, 20, true);
    for (let n = 0; n < 10; n++) {
      victim.ownerId = n % 2;
      tracker.observeKill(engine, engine.players.get(1 - victim.ownerId)!, victim, engine.getDefForEntity(victim), true);
    }
    const battlefield = tracker.landmarks.find(site => site.kind === 'battlefield')!;
    for (let count = 5; count <= 45; count += 5) {
      engine.tick++;
      soldier.killCount = count;
      tracker.observeRegiments(engine);
    }
    tracker.observeTick(engine, [{ type: 'entity_died', tick: engine.tick, entityId: soldier.id,
      ownerId: soldier.ownerId, defId: soldier.defId, x: soldier.x, y: soldier.y }]);
    const record = tracker.report(engine).heroicDossiers!.find(d => d.entityId === soldier.id)!;
    expect(record.deeds).toHaveLength(6);
    expect(record.deeds.at(-1)?.detail).toContain(battlefield.name);
    expect(record.deeds[0]!.tick).toBeGreaterThan(record.foundedTick);
    expect(tracker.getVisibleDossiers(0, new Set([soldier.id]))).toEqual([]);
  });
});

class ElementStub extends EventTarget {
  id = '';
  textContent = '';
  innerHTML = '';
  dataset: Record<string, string> = {};
  children: ElementStub[] = [];
  hidden = false;
  closest() { return this; }
  setAttribute() {}
  removeAttribute() {}
  append(...nodes: (ElementStub | string)[]) {
    for (const node of nodes) {
      if (typeof node === 'string') this.textContent += node;
      else this.children.push(node);
    }
  }
  replaceChildren(...nodes: ElementStub[]) { this.children = nodes; }
  all(): ElementStub[] { return [this, ...this.children.flatMap(node => node.all())]; }
  text(): string { return this.textContent + this.children.map(node => node.text()).join(''); }
}

function dom() {
  const win = new EventTarget(), root = new ElementStub(), byId = new Map<string, ElementStub>();
  const get = (key: string) => {
    if (!byId.has(key)) byId.set(key, new ElementStub());
    return byId.get(key)!;
  };
  vi.stubGlobal('window', win);
  vi.stubGlobal('document', { createElement: () => new ElementStub(), getElementById: get,
    querySelector: get, querySelectorAll: () => [] });
  return { win, root, get };
}

vi.mock('../src/app/game-state.js', async () => {
  const { ContentRegistry, BASE_CONTENT_PACK } = await import('@empire/data');
  return { registry: new ContentRegistry([BASE_CONTENT_PACK]), game: { localPlayerId: 0 },
    assets: { getIconUrl: () => undefined }, sound: {} };
});
vi.mock('../src/app/command-panel.js', () => ({ activeCommandHotkeys: [], invalidateCommands: vi.fn() }));
vi.mock('../src/ui/event-ticker.js', () => ({ EventTicker: class {}, victoryObjective: {} }));

const hero: HeroicDossier = { entityId: 12, ownerId: 0, title: '玄曜百战锐卒', kind: 'regiment', kills: 6,
  foundedTick: 30, battles: 2, deeds: ['初阵', '河口接敌', '守关', '渡江'].map((title, tick) => ({ tick, title, detail: title })) };
afterEach(() => vi.unstubAllGlobals());

it('renders the selected hero’s latest three deeds and clears stale deputy explanations', async () => {
  const { get } = dom();
  const { renderSelectionDetails } = await import('../src/app/selection-panel.js');
  const { renderDeputyIntent } = await import('../src/app/hud-controller.js');
  const engine = match(), unit = engine.spawnEntityAtTile('militia', 0, 8, 10, true);
  const snapshot = engine.getRenderSnapshot(0) as Parameters<typeof renderSelectionDetails>[2];
  const shown = snapshot.entities.find(e => e.id === unit.id)!;
  const owner = snapshot.players.find(p => p.playerId === 0)!;
  snapshot.heroicDossiers = [{ ...hero, entityId: unit.id }];
  const markup = (el: HTMLElement, html: string) => { el.innerHTML = html; };
  renderSelectionDetails([shown], owner, snapshot, markup);
  const scroll = get('sel-inspector').innerHTML;
  for (const name of [hero.title, '历战 2 场', '斩敌 6', '渡江', '守关', '河口接敌']) expect(scroll).toContain(name);
  expect(scroll).not.toContain('初阵');
  snapshot.heroicDossiers = [];
  renderSelectionDetails([shown], owner, snapshot, markup);
  expect(get('sel-inspector').innerHTML).not.toContain(hero.title);

  const label = get('deputy') as unknown as HTMLElement;
  renderDeputyIntent(label, { ...owner, strategicIntent: {
    goal: 'imperial_push', headline: '副官正率军扼守北关', rationale: '关口可守', fallback: '撤往内城', sinceTick: 22,
  } });
  expect(label.textContent).toBe('副官正率军扼守北关');
  expect(label.dataset.tip).toContain('关口可守');
  expect(label.dataset.tip).toContain('撤往内城');
  renderDeputyIntent(label, owner);
  expect(label.dataset.tip).toBeUndefined();
});

it('lists live honours and own fallen heroes without exposing hidden enemy dossiers in the drawer', () => {
  const { root, win } = dom(), drawer = new ChronicleDrawer(root as unknown as HTMLElement, vi.fn());
  const find = (id: string) => root.all().find(node => node.id === id)!;
  const ownFallen = { ...hero, entityId: 15, title: '北关首堡', kind: 'citadel' as const, fallenTick: 42 };
  const seen = { ...hero, entityId: 17, ownerId: 1, title: '边塞铁卫' };
  const secret = { ...seen, entityId: 18, title: '隐谷骑军' };
  const snapshot = { tick: 52, viewerPlayerId: 0, mapWidth: 1, mapHeight: 1, fogGrid: Uint8Array.of(FogState.VISIBLE),
    heroicDossiers: [seen, hero] } as RenderSnapshot;
  drawer.update(snapshot);
  find('btn-chronicle-drawer').dispatchEvent(new Event('click'));
  const analytics: MatchAnalytics = { finalTick: 52, sampleIntervalTicks: 600, players: [],
    heroicDossiers: [hero, ownFallen, seen, secret] };
  win.dispatchEvent(new CustomEvent('empire:analytics', { detail: analytics }));
  const list = find('chronicle-drawer-heroes');
  expect(list.text()).toContain(hero.title);
  expect(list.text()).toContain('边塞铁卫');
  expect(list.text()).toContain('北关首堡');
  expect(list.text()).toContain('陷落');
  expect(list.text()).not.toContain('隐谷骑军');
  drawer.update({ ...snapshot, tick: 53, heroicDossiers: [hero] });
  expect(list.text()).not.toContain('边塞铁卫');
});
