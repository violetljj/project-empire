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
  readonly copies: number[][] = [];
  readonly uploads: number[][] = [];
  readonly strokes: number[][] = [];
  pixels?: Uint8ClampedArray;
  private path: number[] = [];
  constructor(readonly draws: Ink[]) { super(); }
  readonly ctx = {
    canvas: this, fillStyle: '', globalAlpha: 1,
    fillRect: () => this.paint(), fill: () => this.paint(),
    drawImage: (source: ChartCanvas, ...rect: number[]) => {
      this.copies.push(rect);
      if (source.width < this.width || source.height < this.height) {
        for (const mark of source.ink) this.ink.push({ color: mark.color, alpha: mark.alpha * this.ctx.globalAlpha });
      } else this.ink.splice(0, this.ink.length, ...source.ink);
    },
    createImageData: (w: number, h: number) => ({ data: new Uint8ClampedArray(w * h * 4) }),
    putImageData: (image: ImageData, ...rect: number[]) => {
      this.uploads.push(rect);
      this.pixels = image.data.slice();
    },
    setTransform() {}, translate() {},
    beginPath: () => { this.path = []; },
    moveTo: (x: number, y: number) => { this.path.push(x, y); },
    lineTo: (x: number, y: number) => { this.path.push(x, y); },
    stroke: () => { if (this.path.length > 0) this.strokes.push(this.path); },
    closePath() {}, rect() {}, clip() {}, restore() {}, save() {},
  };
  getContext() { return this.ctx; }
  private paint() {
    const mark = { color: this.ctx.fillStyle, alpha: this.ctx.globalAlpha };
    this.ink.push(mark);
    this.draws.push(mark);
  }
}

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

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
    expect(before.indexOf('#f4cb66')).toBeGreaterThanOrEqual(0);
    expect(before.indexOf('#d7d5c2')).toBeGreaterThanOrEqual(0);
    expect(before.indexOf('#f4cb66')).toBeLessThan(before.indexOf(TEAM_COLORS[0]!));
    expect(before.indexOf('#d7d5c2')).toBeLessThan(before.indexOf(TEAM_COLORS[0]!));
    expect(before.at(-1)).toBe('#e8ae5c'); // The landmark still overpaints mobile units.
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

it('paints no full chart on 57 moving snapshots and only patches changed fog tiles', () => {
  const draws: Ink[] = [], front = new ChartCanvas(draws), layers: ChartCanvas[] = [];
  const size = front.width;
  let now = 0;
  vi.spyOn(performance, 'now').mockImplementation(() => now);
  vi.stubGlobal('document', { createElement: () => {
    const layer = new ChartCanvas(draws);
    layers.push(layer);
    return layer;
  } });
  vi.stubGlobal('window', { devicePixelRatio: 1 });
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} });
  const map = { width: size, height: size, terrain: [], elevation: [] } as unknown as MapDocument;
  const atlas = new MinimapRenderer(front as unknown as HTMLCanvasElement, map, () => {});
  const camera = { getVisibleWorldBounds: () => null } as unknown as IsometricCameraRig;
  const fog = new Uint8Array(size * size).fill(FogState.VISIBLE);
  const actor = (id: number, defId: string, kind: EntityRenderState['kind'], x: number, y: number, ownerId = GAIA_PLAYER_ID) =>
    ({ id, defId, kind, ownerId, x: x * 1000, y: y * 1000 }) as EntityRenderState;
  const sheep = { ...actor(1, 'sheep', 'resource', 34, 32), wildlifeEnraged: false };
  const wolf = { ...actor(2, 'gray_wolf', 'gaia', 34, 20), wildlifeEnraged: true };
  const archer = actor(3, 'archer', 'unit', 34, 44, 0);
  const house = actor(4, 'house', 'building', 56, 56, 0);
  const site = actor(5, 'sacred_site', 'gaia', 58, 24);
  const render = (entities: EntityRenderState[]) =>
    atlas.render({ entities, fogGrid: fog.slice(), players: [{ playerId: 0, colorIndex: 0 }] } as RenderSnapshot, camera, {} as DOMRect);
  try {
    render([sheep, wolf, archer, house, site]);
    const [paper, backdrop, , terrain] = layers;
    front.copies.length = paper!.copies.length = backdrop!.copies.length = terrain!.uploads.length = 0;
    for (let step = 1; step <= 57; step++) {
      now += 50;
      const moving = { ...sheep, x: sheep.x + step * 100 };
      if (step > 28) fog[5 * size + 5] = step % 2 ? FogState.EXPLORED : FogState.VISIBLE;
      const unit = step > 28 ? { ...archer, x: archer.x + (step - 28) * 100 } : archer;
      render([moving, { ...wolf, x: wolf.x + step * 100 }, unit, house, site]);
      if (step === 28) {
        expect(paper!.copies).toHaveLength(0);
        expect(backdrop!.copies).toHaveLength(0);
        expect(terrain!.uploads).toHaveLength(0);
        expect(front.copies.length).toBeGreaterThan(0);
      }
    }
    expect(terrain!.uploads).toHaveLength(29);
    expect(terrain!.uploads.every(rect => rect.join() === '0,0,5,5,1,1')).toBe(true);
    expect(front.copies.every(rect => rect.length === 8 && rect[2]! * rect[3]! < size * size)).toBe(true);
  } finally { atlas.dispose(); }
});

it('draws an interpolated shore only after all four source tiles have been explored', () => {
  const size = 4;
  const fogGrid = Uint8Array.from({ length: size * size }, (_, i) => i % size < 2 ? FogState.VISIBLE : FogState.UNEXPLORED);
  const camera = { getVisibleWorldBounds: () => null } as unknown as IsometricCameraRig;
  vi.stubGlobal('window', { devicePixelRatio: 1 });
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} });
  const chart = (river: boolean) => {
    const layers: ChartCanvas[] = [];
    vi.stubGlobal('document', { createElement: () => {
      const canvas = new ChartCanvas([]);
      layers.push(canvas);
      return canvas;
    } });
    const terrain = Array.from({ length: size * size }, (_, i) => river && i % size >= 2 ? 'deep_water' : 'grass');
    const map = { width: size, height: size, terrain, elevation: terrain.map(() => 1) } as MapDocument;
    const atlas = new MinimapRenderer(new ChartCanvas([]) as unknown as HTMLCanvasElement, map, () => {});
    return {
      atlas, paper: layers[0]!, terrain: layers[3]!,
      paint: (tick: number) => atlas.render({ tick, viewerPlayerId: 0, entities: [], players: [],
        fogGrid: fogGrid.slice() } as RenderSnapshot, camera, {} as DOMRect),
    };
  };
  const river = chart(true), plain = chart(false);
  try {
    river.paint(0);
    plain.paint(0);
    // The filtered raster receives identical colours when the changed terrain is still hidden.
    expect(river.terrain.pixels).toEqual(plain.terrain.pixels);
    expect(river.paper.strokes).toEqual([]);

    fogGrid[2] = FogState.EXPLORED;
    river.paint(1);
    expect(river.paper.strokes).toEqual([]);

    fogGrid[size + 2] = FogState.VISIBLE;
    river.paint(2);
    expect(river.paper.strokes).toEqual([[32, 8, 32, 24]]);
    expect(river.terrain.uploads.at(-1)).toEqual([0, 0, 2, 1, 1, 1]);
  } finally {
    river.atlas.dispose();
    plain.atlas.dispose();
  }
});
