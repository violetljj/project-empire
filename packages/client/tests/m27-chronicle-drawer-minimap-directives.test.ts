import { afterEach, expect, it, vi } from 'vitest';
import { FogState, type MapDocument, type MatchAnalytics, type PlayerHudState, type RenderSnapshot } from '@empire/contracts';
import { ChronicleDrawer } from '../src/ui/chronicle-drawer.js';
import { CampaignDirectiveBar } from '../src/ui/campaign-directive-bar.js';
import { MinimapRenderer } from '../src/render/minimap.js';
import type { IsometricCameraRig } from '../src/render/camera-rig.js';

class ElementStub extends EventTarget {
  children: ElementStub[] = [];
  dataset: Record<string, string> = {};
  id = '';
  hidden = false;
  textContent = '';
  constructor(readonly tag = 'div') { super(); }
  append(...items: (ElementStub | string)[]) {
    for (const item of items) {
      if (typeof item === 'string') this.textContent += item;
      else this.children.push(item);
    }
  }
  replaceChildren(...items: ElementStub[]) { this.children = items; }
  setAttribute() {}
  toggleAttribute() {}
  focus() {}
  click() { this.dispatchEvent(new Event('click')); }
  all(): ElementStub[] { return [this, ...this.children.flatMap(el => el.all())]; }
  as<T extends HTMLElement>(): T { return this as unknown as T; }
}

function dom() {
  const anchor = new ElementStub(), win = new EventTarget();
  vi.stubGlobal('window', win);
  vi.stubGlobal('document', { createElement: (tag: string) => new ElementStub(tag) });
  const id = (key: string) => anchor.all().find(el => el.id === key)!;
  const data = (key: string, value = '') => anchor.all().find(el => el.dataset[key] === value)!;
  return { anchor, win, id, data };
}

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

it('enlists a military deputy before issuing the order and preserves manual and full-control choices', () => {
  const { anchor, id, data } = dom();
  const world = new ElementStub(), send = vi.fn();
  const bar = new CampaignDirectiveBar(anchor.as(), world.as(), new ElementStub().as(), {
    send, pickWorld: () => ({ x: 2000, y: 3000 }), prepare: vi.fn(), notify: vi.fn(),
  });
  const place = () => {
    id('btn-campaign-directive').click();
    data('directiveKind', 'raid_economy').click();
    world.dispatchEvent(Object.assign(new Event('pointerdown'), { button: 0 }));
  };
  const player = { playerId: 2, autopilotEnabled: true, autopilotMode: 'economy', autopilotDifficulty: 'hard' } as PlayerHudState;
  bar.update(player, 48, 48, true);
  place();
  expect(send.mock.calls.map(([c]) => c.type)).toEqual(['set_player_autopilot', 'set_campaign_directive']);
  expect(send.mock.calls[0]![0]).toEqual({ type: 'set_player_autopilot', playerId: 2, enabled: true, mode: 'military', difficulty: 'hard' });
  send.mockClear();
  bar.update({ ...player, autopilotEnabled: false, autopilotDifficulty: undefined }, 48, 48, true);
  place();
  expect(send.mock.calls[0]![0].difficulty).toBe('grandmaster');
  send.mockClear();
  bar.update({ ...player, autopilotMode: 'full' }, 48, 48, true);
  place();
  expect(send.mock.calls.map(([c]) => c.type)).toEqual(['set_campaign_directive']);
  id('btn-campaign-directive').click();
  data('directiveStop').click();
  expect(send).toHaveBeenLastCalledWith({ type: 'set_player_autopilot', playerId: 2, enabled: false });
  bar.update({ ...player, autopilotEnabled: false }, 48, 48, true);
  send.mockClear();
  place();
  expect(send.mock.calls.map(([c]) => c.type)).toEqual(['set_campaign_directive']);
});

const mark = (name: string, x: number, y: number) => ({
  id: name, kind: 'battlefield' as const, tick: 120, x, y, name, playerIds: [0, 1],
});
it('requests live analytics, filters the chronicle, and jumps to explored battle and landmark coordinates', () => {
  const { anchor, win, id, data } = dom(), jump = vi.fn(), request = vi.fn();
  win.addEventListener('empire:request-analytics', request);
  const drawer = new ChronicleDrawer(anchor.as(), jump);
  const fog = new Uint8Array(100);
  fog[32] = FogState.EXPLORED;
  drawer.update({ tick: 60, mapWidth: 10, mapHeight: 10, viewerPlayerId: 0, fogGrid: fog } as RenderSnapshot);
  id('btn-chronicle-drawer').click();
  expect(request).toHaveBeenCalledOnce();
  const analytics: MatchAnalytics = { finalTick: 60, sampleIntervalTicks: 600, players: [],
    chronicle: [
      { kind: 'age', tick: 25, title: '晋升封建时代', playerIds: [1], detail: '' },
      { kind: 'diplomacy', tick: 27, title: '缔结同盟', playerIds: [0, 1], detail: '' },
      { kind: 'battle', tick: 30, title: '河畔会战', playerIds: [0, 1], detail: '', x: 2500, y: 3500 },
    ], historicalLandmarks: [mark('旧垒', 2000, 3750), mark('隐谷', 4200, 7500)] };
  win.dispatchEvent(new CustomEvent('empire:analytics', { detail: analytics }));
  const names = () => id('chronicle-drawer-events').children.map(li => li.children[0]!.textContent);
  expect(names()).toEqual(['河畔会战', '缔结同盟', '晋升封建时代']);
  for (const [filter, title] of [['age', '晋升封建时代'], ['diplomacy', '缔结同盟'], ['battle', '河畔会战']] as const) {
    data('chronicleFilter', filter).click();
    expect(names()).toEqual([title]);
  }
  id('chronicle-drawer-events').all().find(el => el.tag === 'button')!.click();
  expect(jump).toHaveBeenLastCalledWith(2.5, 3.5);
  const sites = id('chronicle-drawer-landmarks').all().filter(el => el.tag === 'button');
  expect(sites.map(el => el.textContent)).toEqual(['旧垒']);
  sites[0]!.click();
  expect(jump).toHaveBeenLastCalledWith(2, 3.75);
});

class CanvasStub extends EventTarget {
  width = 192; height = 192; clientWidth = 192; clientHeight = 192;
  ctx = {
    canvas: this, drawImage: vi.fn(), moveTo: vi.fn(), arc: vi.fn(), setLineDash: vi.fn(),
    createImageData: (w: number, h: number) => ({ data: new Uint8ClampedArray(w * h * 4) }),
    setTransform() {}, putImageData() {}, fillRect() {}, save() {}, restore() {}, translate() {},
    beginPath() {}, clip() {}, rect() {}, closePath() {}, fill() {}, stroke() {}, lineTo() {},
  };
  getContext() { return this.ctx; }
}

it('paints only the viewed seat and explored landmarks, then repairs the former overlay on a stationary map', () => {
  const screen = new CanvasStub(), ctx = screen.ctx;
  vi.stubGlobal('window', { devicePixelRatio: 1 });
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} });
  vi.stubGlobal('document', { createElement: () => new CanvasStub() });
  const map = { width: 96, height: 96, terrain: [], elevation: [] } as unknown as MapDocument;
  const renderer = new MinimapRenderer(screen as unknown as HTMLCanvasElement, map, () => {});
  try {
    const camera = { getVisibleWorldBounds: () => null } as unknown as IsometricCameraRig;
    const site = mark('渡口', 15_000, 21_000), hidden = mark('古原', 34_000, 56_000);
    const fogGrid = new Uint8Array(96 * 96);
    fogGrid[21 * 96 + 15] = FogState.EXPLORED;
    const snapshot = { tick: 100, viewerPlayerId: 1, fogGrid, entities: [], historicalLandmarks: [site, hidden],
      players: [0, 1].map(playerId => ({ playerId, colorIndex: playerId, campaignDirective: {
        x: (playerId + 1) * 10_000, y: 20_000, radiusTiles: 5,
      } })) } as unknown as RenderSnapshot;
    renderer.render(snapshot, camera, {} as DOMRect);
    expect(ctx.setLineDash).toHaveBeenCalledWith([4, 3]);
    expect(ctx.arc).toHaveBeenCalledWith(40, 40, 10, 0, 2 * Math.PI);
    expect(ctx.arc).not.toHaveBeenCalledWith(20, 40, 10, 0, 2 * Math.PI);
    expect(ctx.moveTo).toHaveBeenCalledWith(30, 39);
    expect(ctx.moveTo).not.toHaveBeenCalledWith(68, 109);
    ctx.drawImage.mockClear(); ctx.arc.mockClear(); ctx.moveTo.mockClear();
    renderer.render({ ...snapshot, players: snapshot.players.map(p => ({ ...p, campaignDirective: undefined })),
      historicalLandmarks: [], tick: 101 }, camera, {} as DOMRect);
    const repairs = ctx.drawImage.mock.calls.filter(call => call.length === 9);
    const repaired = (x: number, y: number) => repairs.some(([, left, top, w, h]) =>
      left <= x && x < left + w && top <= y && y < top + h);
    expect(repaired(50, 40)).toBe(true);
    expect(repaired(30, 42)).toBe(true);
    expect(ctx.arc).not.toHaveBeenCalled();
    expect(ctx.moveTo).not.toHaveBeenCalled();
  } finally { renderer.dispose(); }
});
