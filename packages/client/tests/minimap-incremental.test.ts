import { afterEach, expect, it, vi } from 'vitest';
import { FogState, GAIA_PLAYER_ID, type EntityRenderState, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import { MinimapRenderer } from '../src/render/minimap.js';
import { MinimapDamage } from '../src/render/minimap-damage.js';
import type { IsometricCameraRig } from '../src/render/camera-rig.js';

class ChartCanvas extends EventTarget {
  width = 192;
  height = 192;
  clientWidth = 192;
  clientHeight = 192;
  readonly copies: { source: ChartCanvas; rect: number[]; alpha: number }[] = [];
  readonly fills: number[][] = [];
  terrainUploads = 0;
  readonly ctx = {
    canvas: this, globalAlpha: 1,
    fillRect: (...rect: number[]) => this.fills.push(rect),
    drawImage: (source: ChartCanvas, ...rect: number[]) => this.copies.push({ source, rect, alpha: this.ctx.globalAlpha }),
    createImageData: (w: number, h: number) => ({ data: new Uint8ClampedArray(w * h * 4) }),
    putImageData: () => { this.terrainUploads++; },
    setTransform() {}, translate() {}, beginPath() {}, moveTo() {}, lineTo() {},
    closePath() {}, stroke() {}, fill() {}, rect() {}, clip() {}, restore() {}, save() {},
  };
  getContext() { return this.ctx; }
  reset() { this.copies.length = this.fills.length = this.terrainUploads = 0; }
}

const camera = { getVisibleWorldBounds: () => null } as unknown as IsometricCameraRig;
const marker = (id: number, kind: EntityRenderState['kind'], x: number, y: number, defId: string,
  ownerId = GAIA_PLAYER_ID) => ({ id, kind, x: x * 1000, y: y * 1000, defId, ownerId }) as EntityRenderState;

function chart() {
  const size = 96, layers: ChartCanvas[] = [], screen = new ChartCanvas();
  const fog = new Uint8Array(size * size).fill(FogState.VISIBLE);
  let clock = 0;
  vi.spyOn(performance, 'now').mockImplementation(() => clock);
  vi.stubGlobal('document', { createElement: () => {
    const layer = new ChartCanvas();
    layers.push(layer);
    return layer;
  } });
  vi.stubGlobal('window', { devicePixelRatio: 1 });
  vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} });
  const map = { width: size, height: size, terrain: [], elevation: [] } as unknown as MapDocument;
  const minimap = new MinimapRenderer(screen as unknown as HTMLCanvasElement, map, () => {});
  const [paper, backdrop, picture, terrain] = layers as [ChartCanvas, ChartCanvas, ChartCanvas, ChartCanvas];
  const players = [{ playerId: 0, colorIndex: 0 }];
  const paint = (entities: EntityRenderState[], tick = 0) => {
    minimap.render({ entities, fogGrid: fog.slice(), players, tick, viewerPlayerId: 0 } as RenderSnapshot, camera, {} as DOMRect);
  };
  return {
    minimap, paper, backdrop, picture, screen, terrain, fog, size, paint,
    at: (ms: number) => { clock = ms; },
    reset() { for (const layer of [screen, ...layers]) layer.reset(); },
  };
}

afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

it('repaints the entire minimap and its cached layers on context restoration', () => {
  const c = chart();
  try {
    c.paint([]);
    c.reset();
    c.screen.dispatchEvent(new Event('contextrestored'));
    c.terrain.dispatchEvent(new Event('contextrestored'));
    c.paint([]);
    expect(c.terrain.terrainUploads).toBe(1);
    expect(c.backdrop.copies).toContainEqual({ source: c.paper, rect: [0, 0], alpha: 1 });
    expect(c.screen.copies).toContainEqual({ source: c.picture, rect: [0, 0], alpha: 1 });
  } finally { c.minimap.dispose(); }
});

it('repairs only the first tree’s region on replacement and ignores a shifted stationary army', () => {
  const c = chart();
  const oldTree = marker(1, 'resource', 10, 10, 'oak_tree');
  const newHouse = marker(9000, 'building', 10, 10, 'house', 0);
  const forest = Array.from({ length: 4516 }, (_, i) => marker(i + 2, 'resource', 50 + i % 33, 50 + i % 33, 'oak_tree'));
  const army = Array.from({ length: 199 }, (_, i) => marker(i + 6000, 'unit', 52 + i % 30, 35 + i % 10, 'archer', 0));
  try {
    c.paint([oldTree, ...forest, ...army]);
    c.reset();
    c.at(150);
    c.paint([...forest, ...army, newHouse], 4);
    expect(c.backdrop.copies.filter(copy => copy.rect.length === 4)).toHaveLength(1);
    expect(c.picture.fills).toHaveLength(0);
    expect(c.screen.copies.length).toBeLessThan(5);
    c.reset();
    c.at(300);
    c.paint([marker(0, 'unit', 10, 10, 'archer', 0), ...forest, ...army, newHouse], 8);
    expect(c.backdrop.copies).toHaveLength(0);
    expect(c.picture.fills).toHaveLength(2);
    c.reset();
    c.at(450);
    c.paint([...army, ...forest, newHouse], 12);
    expect(c.backdrop.copies).toHaveLength(0);
    expect(c.picture.fills).toHaveLength(0);
    expect(c.screen.copies.length).toBeGreaterThan(0);
  } finally { c.minimap.dispose(); }
});

it('uses only the completed static backdrop for motion and paints overlapping landmarks in front', () => {
  const c = chart();
  const army = marker(1, 'unit', 30, 28, 'archer', 0);
  const house = marker(2, 'building', 32, 28, 'house', 0);
  const site = marker(3, 'gaia', 33, 28, 'sacred_site');
  const market = marker(4, 'gaia', 80, 80, 'neutral_market');
  try {
    c.paint([army, house, site, market]);
    c.reset();
    c.at(120);
    c.paint([{ ...army, x: 33_000 }, house, site, market], 4);
    expect(c.paper.copies).toHaveLength(0);
    expect(c.backdrop.copies).toHaveLength(0);
    expect(c.picture.copies.filter(copy => copy.rect.length === 8).every(copy => copy.source === c.backdrop)).toBe(true);
    expect(c.picture.copies.filter(copy => copy.rect.length === 4)).toHaveLength(1);
    expect(c.picture.fills).toHaveLength(2);
  } finally { c.minimap.dispose(); }
});

it('skips unpainted 4x snapshots before reading their entity arrays and paints the newest sample', () => {
  const c = chart();
  const unit = marker(1, 'unit', 10, 10, 'archer', 0);
  const reads = vi.fn();
  try {
    c.paint([unit]);
    c.reset();
    c.at(50);
    for (const tick of [4, 8, 12]) {
      const snapshot = {
        tick, viewerPlayerId: 0, fogGrid: c.fog, players: [{ playerId: 0, colorIndex: 0 }],
        get entities() { reads(); return [{ ...unit, x: tick * 1000 }]; },
      } as RenderSnapshot;
      c.minimap.render(snapshot, camera, {} as DOMRect);
    }
    expect(reads).not.toHaveBeenCalled();
    expect(c.picture.copies).toHaveLength(0);
    c.at(101);
    c.paint([{ ...unit, x: 30_000 }], 16);
    expect(c.picture.fills).toHaveLength(2);
    const [left, , width] = c.picture.fills.at(-1)!;
    expect(left! + width! / 2).toBeCloseTo(60);
  } finally { c.minimap.dispose(); }
});

it('remembers a discovered site until fog reveals the empty tile and drops moving fauna from memory', () => {
  const c = chart();
  const house = marker(1, 'building', 25, 22, 'house', 0);
  const sheep = { ...marker(2, 'resource', 25, 22, 'sheep'), wildlifeEnraged: false };
  try {
    c.paint([house, sheep]);
    c.reset();
    c.at(150);
    c.fog[22 * c.size + 25] = FogState.EXPLORED;
    c.paint([], 4);
    expect(c.backdrop.copies.filter(copy => copy.rect.length === 4).map(copy => copy.alpha)).toEqual([.48]);
    expect(c.picture.fills).toHaveLength(0);
    c.reset();
    c.at(300);
    c.fog[22 * c.size + 25] = FogState.VISIBLE;
    c.paint([], 8);
    expect(c.backdrop.copies.filter(copy => copy.rect.length === 4)).toHaveLength(0);
    expect(c.backdrop.copies.some(copy => copy.source === c.paper && copy.rect.length === 8)).toBe(true);
  } finally { c.minimap.dispose(); }
});

it('copies merged dirty columns once using exact device-pixel bounds', () => {
  const damage = new MinimapDamage(), overlay = new MinimapDamage();
  const front = new ChartCanvas(), source = new ChartCanvas();
  front.width = source.width = 72;
  front.height = source.height = 72;
  damage.resize(36, 36);
  overlay.resize(36, 36);
  damage.around(6, 6, 0);
  damage.around(6, 18, 0);
  overlay.around(6, 18, 0);
  overlay.around(6, 30, 0);
  damage.include(overlay);
  damage.copy(front.ctx as unknown as CanvasRenderingContext2D, source as unknown as HTMLCanvasElement);
  expect(front.copies.map(copy => copy.rect)).toEqual([[0, 0, 24, 72, 0, 0, 24, 72]]);
});
