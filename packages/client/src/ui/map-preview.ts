import { TEAM_COLORS, type MapTemplateDef } from '@empire/contracts';
import { generateStarterMap } from '@empire/sim';
import { chartPigments } from '../render/minimap.js';

export interface MapPreviewRequest {
  templateId: string;
  biome: MapTemplateDef['biome'];
  seed: number;
  size: number;
  playerCount: number;
}

const SITE_INK: [RegExp, string][] = [
  [/gold/, '#f4cb66'], [/stone/, '#e2dfcc'], [/berry/, '#b0564c'], [/relic/, '#fff1c2'],
];
const WOOD = /tree|pine|palm|bamboo|sakura|birch|oak|cypress|maple|willow|forest|woods/;
const cache = new Map<string, HTMLCanvasElement>();

/**
 * Paint the real RMS layout (the same generator the battle worker runs) as a small chart:
 * terrain with relief, forests, mines and the start slots in seat colours.
 */
function paint({ templateId, biome, seed, size, playerCount }: MapPreviewRequest): HTMLCanvasElement {
  const key = `${templateId}|${seed}|${size}|${playerCount}`;
  const hit = cache.get(key);
  if (hit) return hit;
  const map = generateStarterMap({ templateId, seed, width: size, height: size, playerCount });
  const pigments = chartPigments(biome);
  const scale = Math.max(2, Math.ceil(256 / size));
  const sheet = document.createElement('canvas');
  sheet.width = map.width * scale;
  sheet.height = map.height * scale;
  const ctx = sheet.getContext('2d')!;
  const tiles = ctx.createImageData(map.width, map.height);
  for (let i = 0; i < map.width * map.height; i++) {
    const [r, g, b] = pigments[map.terrain[i] ?? 'grass'];
    const x = i % map.width, y = Math.floor(i / map.width);
    const relief = ((x * 13 + y * 7 + x * y * 3) % 9) * 0.5 - 2 + ((map.elevation[i] ?? 1) - 1) * 6;
    tiles.data.set([r + relief, g + relief, b + relief, 255], i * 4);
  }
  const tileLayer = document.createElement('canvas');
  tileLayer.width = map.width;
  tileLayer.height = map.height;
  tileLayer.getContext('2d')!.putImageData(tiles, 0, 0);
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(tileLayer, 0, 0, sheet.width, sheet.height);

  for (const site of map.placements) {
    const cx = (site.tileX + .5) * scale, cy = (site.tileY + .5) * scale;
    if (WOOD.test(site.defId)) {
      ctx.fillStyle = 'rgba(32, 58, 34, .78)';
      ctx.fillRect(cx - scale * .55, cy - scale * .55, scale * 1.1, scale * 1.1);
      continue;
    }
    const ink = SITE_INK.find(([pattern]) => pattern.test(site.defId))?.[1];
    if (!ink) continue;
    ctx.fillStyle = ink;
    ctx.beginPath();
    ctx.arc(cx, cy, Math.max(1.6, scale * .7), 0, Math.PI * 2);
    ctx.fill();
  }
  for (const start of map.playerStarts) {
    const cx = (start.tileX + .5) * scale, cy = (start.tileY + .5) * scale;
    const r = Math.max(5, scale * 3.2);
    ctx.lineWidth = Math.max(1.5, scale * .6);
    ctx.strokeStyle = '#1b1408';
    ctx.fillStyle = TEAM_COLORS[start.playerIndex % TEAM_COLORS.length]!;
    ctx.beginPath();
    ctx.moveTo(cx, cy - r); ctx.lineTo(cx + r, cy); ctx.lineTo(cx, cy + r); ctx.lineTo(cx - r, cy); ctx.closePath();
    ctx.fill();
    ctx.stroke();
  }
  if (cache.size > 24) cache.delete(cache.keys().next().value!);
  cache.set(key, sheet);
  return sheet;
}

/** Debounced, idle-time preview so dragging through seeds or sizes never stalls the lobby. */
export class MapPreview {
  private timer = 0;
  private token = 0;

  constructor(private readonly canvas: HTMLCanvasElement) {}

  request(next: MapPreviewRequest): void {
    const token = ++this.token;
    window.clearTimeout(this.timer);
    this.canvas.dataset.state = 'loading';
    this.timer = window.setTimeout(() => {
      if (token !== this.token) return;
      try {
        const sheet = paint(next);
        const ctx = this.canvas.getContext('2d')!;
        this.canvas.width = sheet.width;
        this.canvas.height = sheet.height;
        ctx.drawImage(sheet, 0, 0);
        this.canvas.dataset.state = 'ready';
        this.canvas.title = `${next.size} × ${next.size} · 种子 ${next.seed} · ${next.playerCount} 个出生点`;
      } catch {
        // A malformed seed or layout just keeps the biome card; the launch path reports real errors.
        this.canvas.dataset.state = 'error';
      }
    }, 140);
  }

  dispose(): void {
    window.clearTimeout(this.timer);
    this.token++;
  }
}
