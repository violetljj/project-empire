import { GAIA_PLAYER_ID, type EntityRenderState } from '@empire/contracts';
import { getScenePalette } from './scene-palette.js';

const RESOURCE_INK: Record<string, string> = {
  gold_mine: '#f4cb66', stone_mine: '#d7d5c2', berry_bush: '#a2554c',
  relic: '#ffe2a4', sheep: '#eee2b7', deer: '#9e6a42',
};
const MARKET = [[1, 0], [0, 1], [-1, 0]] as const;
const STAR = [[.32,-.32], [1,0], [.32,.32], [0,1], [-.32,.32], [-1,0], [-.32,-.32]] as const;

export function isChartLandmark(e: EntityRenderState): boolean {
  return e.defId === 'sacred_site' || e.defId === 'neutral_market';
}

export function sameChartMark(a: EntityRenderState | undefined, b: EntityRenderState): boolean {
  return !!a && a.id === b.id && a.x === b.x && a.y === b.y && a.defId === b.defId && a.kind === b.kind &&
    a.ownerId === b.ownerId && a.sacredOwnerId === b.sacredOwnerId && a.footprintTilesX === b.footprintTilesX;
}

function markerSize(e: EntityRenderState, scale: number): number {
  return e.kind === 'building' ? Math.max(4.5, (e.footprintTilesX ?? 2) * scale * .75) : 2.8;
}

export function chartRadius(e: EntityRenderState, scale: number): number {
  if (isChartLandmark(e)) return 9;
  return e.ownerId === GAIA_PLAYER_ID ? 2 : Math.ceil(markerSize(e, scale) / 2 + 1);
}

export function chartNeutralInk(e: EntityRenderState): string | undefined {
  return e.ownerId === GAIA_PLAYER_ID ? RESOURCE_INK[e.defId] ?? '#385c49' : undefined;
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
      ctx.fillRect(x - 1.2, y - 1.2, 2.4, 2.4);
    } else {
      const size = markerSize(e, scale);
      ctx.fillStyle = e.kind === 'building' ? '#fbe9bc' : getScenePalette().minimap.outline;
      ctx.fillRect(x - size / 2 - .6, y - size / 2 - .6, size + 1.2, size + 1.2);
      ctx.fillStyle = this.teams.get(e.ownerId) ?? '#dad5b8';
      ctx.fillRect(x - size / 2, y - size / 2, size, size);
      if (e.defId === 'farm') {
        ctx.fillStyle = '#e5c58b';
        for (const row of [-.2, .2]) ctx.fillRect(x - size * .34, y + size * row - .3, size * .68, .6);
      }
    }
  }

  stamp(ctx: CanvasRenderingContext2D, e: EntityRenderState, x: number, y: number, scale: number, dpr: number): void {
    const key = e.defId + '/' + e.ownerId + '/' + (e.footprintTilesX ?? 2) + '/' + (e.sacredOwnerId ?? '');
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
