import { GAIA_PLAYER_ID, type EntityRenderState } from '@empire/contracts';
import { getScenePalette } from './scene-palette.js';

const RESOURCE_INK: Readonly<Record<string, readonly [ink: string, size: number]>> = {
  gold_mine: ['#f4cb66', 2.7], stone_mine: ['#d7d5c2', 2.5], berry_bush: ['#a2554c', 1.7],
  relic: ['#ffe2a4', 2.5], sheep: ['#eee2b7', 1.4], deer: ['#9e6a42', 1.4],
};
const MARKET = [[1, 0], [0, 1], [-1, 0]] as const;
const STAR = [[.32,-.32], [1,0], [.32,.32], [0,1], [-.32,.32], [-1,0], [-.32,-.32]] as const;
const CAPITAL = [[-.58,-1], [.58,-1], [1,-.58], [1,.58], [.58,1], [-.58,1], [-1,.58], [-1,-.58]] as const;
const FORT = [[0,-1], [1,-.4], [.8,.85], [-.8,.85], [-1,-.4]] as const;
const MILITARY = [[0,-1], [1,.65], [-1,.65]] as const;
const HOUSE = [[-1,-1], [.45,-1], [1,-.45], [1,1], [-1,1]] as const;
const WALLS = new Set(['palisade_wall', 'stone_wall', 'palisade_gate', 'stone_gate']);
const FORTS = new Set(['castle', 'stone_bastion', 'theodosian_bastion', 'khan_ger_fort', 'harbor_fort']);
const CAMPS = new Set(['barracks', 'archery_range', 'stable', 'war_camp', 'arsenal', 'siege_workshop', 'outpost', 'watch_tower', 'keep_tower']);

function wallVertical(e: EntityRenderState): boolean {
  return e.facingMilliDeg === 90_000 || e.facingMilliDeg === 270_000;
}

function wallSpan(e: EntityRenderState, scale: number): number {
  const tiles = wallVertical(e) ? e.footprintTilesY : e.footprintTilesX;
  return Math.max(1, (tiles ?? 1) * scale) + .25;
}

export function isChartLandmark(e: EntityRenderState): boolean {
  return e.defId === 'sacred_site' || e.defId === 'neutral_market';
}

export function sameChartMark(a: EntityRenderState | undefined, b: EntityRenderState): boolean {
  return !!a && a.id === b.id && a.x === b.x && a.y === b.y && a.defId === b.defId && a.kind === b.kind &&
    a.ownerId === b.ownerId && a.sacredOwnerId === b.sacredOwnerId && a.footprintTilesX === b.footprintTilesX &&
    (!WALLS.has(a.defId) || (wallVertical(a) === wallVertical(b) && a.footprintTilesY === b.footprintTilesY));
}

function markerSize(e: EntityRenderState, scale: number): number {
  if (e.kind !== 'building') return 2.2;
  const footprint = (e.footprintTilesX ?? 2) * scale;
  if (e.defId === 'town_center') return Math.max(6.2, Math.min(9.2, footprint * .68));
  if (FORTS.has(e.defId)) return Math.max(4.8, Math.min(7.3, footprint * .52));
  if (CAMPS.has(e.defId)) return Math.max(3.4, Math.min(5.4, footprint * .56));
  return Math.max(2.3, Math.min(4.4, footprint * .49));
}

export function chartRadius(e: EntityRenderState, scale: number): number {
  if (isChartLandmark(e)) return 9;
  if (e.ownerId === GAIA_PLAYER_ID) return Math.ceil(chartNeutralMarkSize(e) / 2 + .6);
  if (WALLS.has(e.defId)) return Math.ceil(Math.max(2.8, wallSpan(e, scale)) / 2 + .65);
  return Math.ceil(markerSize(e, scale) / 2 + 1.25);
}

export function chartNeutralInk(e: EntityRenderState): string | undefined {
  return e.ownerId === GAIA_PLAYER_ID ? RESOURCE_INK[e.defId]?.[0] ?? '#42624f' : undefined;
}

export function chartNeutralMarkSize(e: EntityRenderState): number {
  return RESOURCE_INK[e.defId]?.[1] ?? 1.15;
}

function fillShape(ctx: CanvasRenderingContext2D, x: number, y: number, radius: number,
  vertices: readonly [readonly [number, number], ...ReadonlyArray<readonly [number, number]>]): void {
  ctx.beginPath();
  ctx.moveTo(x + vertices[0][0] * radius, y + vertices[0][1] * radius);
  for (let i = 1; i < vertices.length; i++) {
    const [u, v] = vertices[i]!;
    ctx.lineTo(x + u * radius, y + v * radius);
  }
  ctx.closePath();
  ctx.fill();
}

/** A common glyph sheet for sites with identical ink; memory opacity is applied by the caller. */
export class MinimapInk {
  readonly teams = new Map<number, string>();
  private readonly stamps = new Map<string, HTMLCanvasElement>();

  clear(): void { this.stamps.clear(); }

  paint(ctx: CanvasRenderingContext2D, e: EntityRenderState, x: number, y: number, scale: number): void {
    if (isChartLandmark(e)) {
      const sacred = e.defId === 'sacred_site';
      const r = Math.min(5.5, Math.max(3.6, scale * 1.55)) + (sacred ? 1.3 : 0);
      ctx.lineJoin = 'round';
      ctx.beginPath();
      ctx.moveTo(x, y - r);
      for (const [u, v] of sacred ? STAR : MARKET) ctx.lineTo(x + r * u, y + r * v);
      ctx.closePath();
      ctx.lineWidth = sacred ? 2.7 : 2;
      ctx.strokeStyle = '#563820';
      ctx.stroke();
      if (sacred) {
        ctx.lineWidth = 1.65;
        ctx.strokeStyle = '#fff9eb';
        ctx.stroke();
      }
      ctx.fillStyle = sacred ? this.teams.get(e.sacredOwnerId ?? GAIA_PLAYER_ID) ?? '#e8ae5c' : '#f7c66a';
      ctx.fill();
      if (!sacred) {
        ctx.fillStyle = '#fff2c4';
        ctx.fillRect(x - .9, y - .9, 1.8, 1.8);
      }
    } else if (e.ownerId === GAIA_PLAYER_ID) {
      ctx.fillStyle = chartNeutralInk(e)!;
      const size = chartNeutralMarkSize(e);
      ctx.fillRect(x - size / 2, y - size / 2, size, size);
    } else {
      this.paintPlayerMark(ctx, e, x, y, scale);
    }
  }

  private paintPlayerMark(ctx: CanvasRenderingContext2D, e: EntityRenderState, x: number, y: number, scale: number): void {
    const ink = this.teams.get(e.ownerId) ?? '#dad5b8';
    const outline = getScenePalette().minimap.outline;
    if (WALLS.has(e.defId)) {
      const vertical = wallVertical(e);
      const span = wallSpan(e, scale);
      const breadth = Math.min(1.5, Math.max(.85, scale * .39));
      // Side rails stop at the fill's ends, so tile joints never get a dark seam.
      ctx.fillStyle = outline;
      const edge = breadth + .7;
      const w = vertical ? edge : span;
      const h = vertical ? span : edge;
      ctx.fillRect(x - w / 2, y - h / 2, w, h);
      ctx.fillStyle = ink;
      const iw = vertical ? breadth : span;
      const ih = vertical ? span : breadth;
      ctx.fillRect(x - iw / 2, y - ih / 2, iw, ih);
      return;
    }
    const size = markerSize(e, scale);
    const r = size / 2;
    if (e.kind !== 'building') {
      ctx.fillStyle = outline;
      ctx.fillRect(x - r - .45, y - r - .45, size + .9, size + .9);
      ctx.fillStyle = ink;
      ctx.fillRect(x - r, y - r, size, size);
      return;
    }
    const capital = e.defId === 'town_center';
    const vertices = capital ? CAPITAL : FORTS.has(e.defId) ? FORT : CAMPS.has(e.defId) ? MILITARY : HOUSE;
    ctx.fillStyle = capital ? '#e5d6ae' : outline;
    fillShape(ctx, x, y, r + (capital ? .7 : .43), vertices);
    ctx.fillStyle = ink;
    fillShape(ctx, x, y, r, vertices);
    if (capital) {
      ctx.fillStyle = '#e5d6ae';
      ctx.fillRect(x - .72, y - .72, 1.44, 1.44);
    } else if (e.defId === 'farm') {
      ctx.fillStyle = '#bbba91';
      ctx.fillRect(x - r * .50, y, r, .55);
    }
  }

  stamp(ctx: CanvasRenderingContext2D, e: EntityRenderState, x: number, y: number, scale: number, dpr: number): void {
    const wall = WALLS.has(e.defId) ? '/' + Number(wallVertical(e)) + '/' + (e.footprintTilesY ?? 1) : '';
    const key = e.defId + '/' + e.kind + '/' + e.ownerId + '/' + (e.footprintTilesX ?? '') + '/' +
      (e.sacredOwnerId ?? '') + '/' + scale + '/' + dpr + wall;
    const radius = chartRadius(e, scale);
    let canvas = this.stamps.get(key);
    if (!canvas) {
      canvas = document.createElement('canvas');
      canvas.width = canvas.height = Math.ceil(radius * 2 * dpr);
      const stamp = canvas.getContext('2d')!;
      const zoom = canvas.width / (radius * 2);
      stamp.setTransform(zoom, 0, 0, zoom, 0, 0);
      this.paint(stamp, e, radius, radius, scale);
      this.stamps.set(key, canvas);
    }
    ctx.drawImage(canvas, x - radius, y - radius, radius * 2, radius * 2);
  }
}
