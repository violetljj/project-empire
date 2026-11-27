import { TEAM_COLORS, type EntityRenderState } from '@empire/contracts';

const shieldWidth = 10, shieldHeight = 11, density = 3;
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

export function drawCombatHealthBar(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number,
  entity: EntityRenderState, construction: number | undefined, factionColorIndex: number | undefined): void {
  const ratio = construction ?? Math.max(0, Math.min(1, entity.hp / Math.max(1, entity.maxHp)));
  ctx.fillStyle = 'rgba(25, 33, 28, 0.94)';
  ctx.fillRect(x - 2, y - 1, w + 4, h + 2);
  ctx.fillStyle = construction !== undefined ? '#e5bc6c' : ratio < .28 ? '#df8065' : ratio < .55 ? '#dfbc65' : '#b5d29c';
  ctx.fillRect(x, y, Math.round(w * ratio), h);
  ctx.fillStyle = 'rgba(255, 244, 201, 0.42)';
  ctx.fillRect(x, y, Math.round(w * ratio), 1);
  if (entity.kind === 'building') {
    ctx.fillStyle = 'rgba(34, 42, 34, 0.58)';
    for (let j = 1; j < 4; j++) ctx.fillRect(x + Math.round(w * j / 4), y + 1, 1, h - 1);
  }
  ctx.fillStyle = '#beab7d';
  ctx.fillRect(x - 2, y, 1, h);
  ctx.fillRect(x + w + 1, y, 1, h);

  if (entity.kind === 'unit' && factionColorIndex !== undefined) {
    const sourceWidth = shieldWidth * density;
    ctx.drawImage(shieldAtlas(), factionColorIndex * sourceWidth, 0, sourceWidth, shieldHeight * density,
      x - shieldWidth - 3, y - 4, shieldWidth, shieldHeight);
  }
}
