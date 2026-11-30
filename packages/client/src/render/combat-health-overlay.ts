import { TEAM_COLORS, type EntityRenderState } from '@empire/contracts';
import type { GamePreferences } from '../app/game-preferences.js';

const shieldWidth = 10, shieldHeight = 11, density = 3;
const BUILDING_BAR_BELOW = .9;
let shields: HTMLCanvasElement | undefined;

/** Bake the eight enamel shields once. The rim stays legible against grass, stone and snow. */
function shieldAtlas(): HTMLCanvasElement {
  if (shields) return shields;
  const canvas = document.createElement('canvas');
  canvas.width = shieldWidth * density * TEAM_COLORS.length;
  canvas.height = shieldHeight * density;
  const ink = canvas.getContext('2d')!;
  ink.scale(density, density);
  ink.lineJoin = 'round';
  for (const color of TEAM_COLORS) {
    ink.beginPath();
    ink.moveTo(1.1, 1.4);
    ink.quadraticCurveTo(5, .3, 8.9, 1.4);
    ink.lineTo(8.6, 5.9);
    ink.quadraticCurveTo(8.3, 8.1, 5, 9.9);
    ink.quadraticCurveTo(1.7, 8.1, 1.4, 5.9);
    ink.closePath();
    ink.strokeStyle = '#17201c';
    ink.lineWidth = 1.9;
    ink.stroke();
    ink.fillStyle = color;
    ink.fill();
    ink.strokeStyle = '#e5d6a9';
    ink.lineWidth = .65;
    ink.stroke();
    ink.translate(shieldWidth, 0);
  }
  return shields = canvas;
}

export function shouldShowCombatHealthBar(entity: EntityRenderState, mode: GamePreferences['healthBars'], selected: boolean): boolean {
  if (mode === 'always') return true;
  if (mode === 'selected') return selected;
  if (entity.kind === 'building') {
    // A scratched wall run would otherwise hang a bar over every segment; buildings speak up
    // once they have lost a tenth of their strength, or while they are going up.
    return (entity.constructionProgress ?? 1) < 1 || entity.hp < entity.maxHp * BUILDING_BAR_BELOW || selected && entity.hp < entity.maxHp;
  }
  if (entity.hp < entity.maxHp) return true;
  // A full-health soldier stays clean even while fighting; the bar appears with the first wound.
  return selected;
}

// Each strip has a lit edge, a body and a shadow. Keep these in CSS pixels so the bezel
// stays crisp as the camera zooms and we never allocate a gradient per building per frame.
const steel = ['#e0e5d9', '#9daea7', '#647872'] as const;
const amber = ['#f8d9a1', '#ce9662', '#986441'] as const;
const red = ['#efaa96', '#ce7362', '#90443d'] as const;
const work = ['#ffe4a1', '#d4b369', '#92763f'] as const;

function drawBuildingGauge(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number,
  ratio: number, constructing: boolean): void {
  const [light, body, shade] = constructing ? work : ratio <= .28 ? red : ratio <= .55 ? amber : steel;
  const filled = Math.round(w * ratio);
  ctx.fillStyle = 'rgba(25, 24, 22, .72)';
  ctx.fillRect(x - 2, y + 1, w + 4, h + 2);
  ctx.fillStyle = '#242826';
  ctx.fillRect(x - 2, y - 1, w + 4, h + 2);
  ctx.fillStyle = '#665c48';
  ctx.fillRect(x, y + h, w, 1);
  ctx.fillStyle = body;
  ctx.fillRect(x, y, filled, h);
  ctx.fillStyle = light;
  ctx.fillRect(x, y, filled, 1);
  ctx.fillStyle = shade;
  ctx.fillRect(x, y + h - 1, filled, 1);
  ctx.fillStyle = 'rgba(239, 226, 194, .55)';
  for (let i = 1; i < 4; i++) ctx.fillRect(x + Math.round(i * w / 4), y + h - 1, 1, 1);
  ctx.fillStyle = '#b7a17b';
  ctx.fillRect(x - 2, y, 1, h);
  ctx.fillRect(x + w + 1, y, 1, h);
}

export function drawCombatHealthBar(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number,
  entity: EntityRenderState, construction: number | undefined, factionColorIndex: number | undefined): void {
  const ratio = construction ?? Math.max(0, Math.min(1, entity.hp / Math.max(1, entity.maxHp)));
  if (entity.kind === 'building') {
    drawBuildingGauge(ctx, x, y, w, h, ratio, construction !== undefined);
    return;
  }
  ctx.fillStyle = 'rgba(25, 33, 28, 0.94)';
  ctx.fillRect(x - 2, y - 1, w + 4, h + 2);
  ctx.fillStyle = ratio < .28 ? '#df8065' : ratio < .55 ? '#dfbc65' : '#b5d29c';
  ctx.fillRect(x, y, Math.round(w * ratio), h);
  ctx.fillStyle = 'rgba(255, 244, 201, 0.42)';
  ctx.fillRect(x, y, Math.round(w * ratio), 1);
  ctx.fillStyle = '#beab7d';
  ctx.fillRect(x - 2, y, 1, h);
  ctx.fillRect(x + w + 1, y, 1, h);

  if (entity.kind === 'unit' && factionColorIndex !== undefined) {
    const sourceWidth = shieldWidth * density;
    ctx.drawImage(shieldAtlas(), factionColorIndex * sourceWidth, 0, sourceWidth, shieldHeight * density,
      x - shieldWidth - 3, y - 4, shieldWidth, shieldHeight);
  }
}
