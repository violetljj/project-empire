import { afterEach, expect, it, vi } from 'vitest';
import { FogState, GAIA_PLAYER_ID, TEAM_COLORS, type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import { MinimapRenderer } from '../src/render/minimap.js';
import type { IsometricCameraRig } from '../src/render/camera-rig.js';
import { setScenePalette } from '../src/render/scene-palette.js';

type Ink = { color: string; alpha: number };

// Keep the ordered marks when copying a canvas, just like the two opaque chart layers.
class ChartCanvas extends EventTarget {
  width = 64;
  height = 64;
  clientWidth = 64;
  clientHeight = 64;
  readonly ink: Ink[] = [];
  constructor(readonly draws: Ink[]) { super(); }
  readonly ctx = {
    canvas: this, fillStyle: '', globalAlpha: 1,
    fillRect: () => this.paint(), fill: () => this.paint(),
    drawImage: (source: ChartCanvas) => { this.ink.splice(0, this.ink.length, ...source.ink); },
    createImageData: (w: number, h: number) => ({ data: new Uint8ClampedArray(w * h * 4) }),
    putImageData() {}, setTransform() {}, translate() {}, beginPath() {}, moveTo() {}, lineTo() {},
    closePath() {}, stroke() {}, rect() {}, clip() {}, restore() {}, save() {},
  };
  getContext() { return this.ctx; }
  private paint() {
    const mark = { color: this.ctx.fillStyle, alpha: this.ctx.globalAlpha };
    this.ink.push(mark);
    this.draws.push(mark);
  }
}

afterEach(() => vi.unstubAllGlobals());

it('retains the ordered static prefix without repainting it for moving units; fog and team colors still invalidate it', () => {
  const draws: Ink[] = [], front = new ChartCanvas(draws), size = 8;
  vi.stubGlobal('document', { createElement: () => new ChartCanvas(draws) });
  vi.stubGlobal('window', { devicePixelRatio: 1 });
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} });
  const map = { width: size, height: size, terrain: [], elevation: [] } as unknown as MapDocument;
  const atlas = new MinimapRenderer(front as unknown as HTMLCanvasElement, map, () => {});
  const camera = { getVisibleWorldBounds: () => null } as unknown as IsometricCameraRig;
  const marker = (id: number, defId: string, kind: EntityRenderState['kind'], ownerId = GAIA_PLAYER_ID) =>
    ({ id, defId, kind, ownerId, x: id * 1000, y: 1000 }) as EntityRenderState;
  const gold = marker(1, 'gold_mine', 'resource'), unit = marker(2, 'archer', 'unit', 0);
  const stone = marker(3, 'stone_mine', 'resource'), site = marker(4, 'sacred_site', 'gaia');
  const fog = new Uint8Array(size * size).fill(FogState.VISIBLE);
  const render = (entities: EntityRenderState[], colorIndex = 0) => {
    draws.length = 0;
    atlas.render({ entities, fogGrid: fog.slice(), players: [{ playerId: 0, colorIndex }] } as RenderSnapshot, camera, {} as DOMRect);
  };
  const colors = () => front.ink.map(i => i.color);
  try {
    render([site, gold, unit, stone]);
    const before = colors();
    expect(before.indexOf('#f4cb66')).toBeLessThan(before.indexOf(TEAM_COLORS[0]!));
    expect(before.indexOf(TEAM_COLORS[0]!)).toBeLessThan(before.indexOf('#d7d5c2'));
    expect(before.at(-1)).toBe('#e8ae5c'); // The site still overpaints the later stone.
    render([site, gold, { ...unit, hp: 1 }, stone]);
    expect(draws).toHaveLength(0); // HP alone has no ink on the atlas.
    render([site, gold, { ...unit, x: unit.x + 100 }, stone]);
    expect(draws.map(i => i.color)).not.toContain('#f4cb66'); // Prefix served from the cached canvas.
    expect(colors()).toEqual(before);
    fog[size + 1] = FogState.EXPLORED;
    render([unit, site, stone], 2);
    expect(front.ink).toContainEqual({ color: '#f4cb66', alpha: 0.48 });
    expect(colors()).toContain(TEAM_COLORS[2]);
    fog[size + 1] = FogState.VISIBLE;
    render([unit, site, stone], 2);
    expect(colors()).not.toContain('#f4cb66'); // Resource depleted while out of sight.
    setScenePalette('obsidian');
    render([unit, site, stone], 2);
    expect(colors()).toContain('#0f0c0a'); // A theme switch reaches the cached unit outline.
  } finally {
    atlas.dispose();
    setScenePalette('indigo');
  }
});
