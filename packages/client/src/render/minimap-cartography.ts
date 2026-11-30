import { FogState, type MapDocument } from '@empire/contracts';
import type { IsometricCameraRig } from './camera-rig.js';

type Point = readonly [number, number];
type Contour = { cell: number; from: Point; to: Point };

const sampleCorners = [[0, 0], [1, 0], [1, 1], [0, 1]] as const;

/** Interpolate level crossings between neighbouring tile centres. */
function trace(values: ArrayLike<number>, width: number, height: number, level: number, water?: Uint8Array): Contour[] {
  const segments: Contour[] = [];
  for (let y = 0; y + 1 < height; y++) for (let x = 0; x + 1 < width; x++) {
    const cell = y * width + x;
    const tr = cell + 1, bl = cell + width, br = bl + 1;
    if (water && (water[cell] || water[tr] || water[bl] || water[br])) continue;
    const tlValue = values[cell] ?? 0, trValue = values[tr] ?? 0, brValue = values[br] ?? 0, blValue = values[bl] ?? 0;
    const side = tlValue >= level;
    if ((trValue >= level) === side && (brValue >= level) === side && (blValue >= level) === side) continue;
    const samples = [tlValue, trValue, brValue, blValue];
    const sides = samples.map(value => value >= level);
    const crossings: Point[] = [];
    for (let edge = 0; edge < 4; edge++) {
      const next = (edge + 1) % 4;
      if (sides[edge] === sides[next]) continue;
      const a = sampleCorners[edge]!, b = sampleCorners[next]!;
      const t = (level - samples[edge]!) / (samples[next]! - samples[edge]!);
      crossings.push([x + .5 + a[0] + (b[0] - a[0]) * t, y + .5 + a[1] + (b[1] - a[1]) * t]);
    }
    if (crossings.length === 2) segments.push({ cell, from: crossings[0]!, to: crossings[1]! });
    else if (crossings.length === 4) {
      const connectsFirst = (samples.reduce((sum, value) => sum + value, 0) >= level * 4) === sides[0];
      const [a, b, c, d] = crossings as [Point, Point, Point, Point];
      segments.push(...(connectsFirst ? [{ cell, from: a, to: b }, { cell, from: c, to: d }]
        : [{ cell, from: a, to: d }, { cell, from: b, to: c }]));
    }
  }
  return segments;
}

export class AtlasContours {
  private readonly shoreline: Contour[];
  private readonly heights: Contour[];
  private readonly width: number;

  constructor(map: MapDocument) {
    this.width = map.width;
    const water = Uint8Array.from(map.terrain, type => Number(type === 'shallow_water' || type === 'deep_water'));
    this.shoreline = trace(water, map.width, map.height, .5);
    this.heights = [1.5, 3.5].flatMap(level => trace(map.elevation, map.width, map.height, level, water));
  }

  paint(ctx: CanvasRenderingContext2D, fog: Uint8Array, scale: number): void {
    this.draw(ctx, this.heights, fog, scale, 'rgb(223 212 177 / .29)', .55);
    this.draw(ctx, this.shoreline, fog, scale, 'rgb(221 219 190 / .53)', .72);
  }

  private draw(ctx: CanvasRenderingContext2D, lines: Contour[], fog: Uint8Array, scale: number, ink: string, width: number): void {
    if (!lines.length) return;
    ctx.beginPath();
    const known = (cell: number) => (fog[cell] ?? FogState.UNEXPLORED) !== FogState.UNEXPLORED;
    for (const { cell, from, to } of lines) {
      // A contour segment is derived from four samples. Wait until all four are explored.
      if (!known(cell) || !known(cell + 1) || !known(cell + this.width) || !known(cell + this.width + 1)) continue;
      ctx.moveTo(from[0] * scale, from[1] * scale);
      ctx.lineTo(to[0] * scale, to[1] * scale);
    }
    ctx.lineCap = 'round';
    ctx.strokeStyle = ink;
    ctx.lineWidth = width;
    ctx.stroke();
  }
}

type ViewCorners = NonNullable<ReturnType<IsometricCameraRig['getVisibleWorldBounds']>>;

export function paintAtlasViewport(ctx: CanvasRenderingContext2D, corners: ViewCorners, scale: number, shadow: string): void {
  ctx.beginPath();
  ctx.moveTo(corners[0].x * scale, corners[0].z * scale);
  for (let i = 1; i < 4; i++) ctx.lineTo(corners[i]!.x * scale, corners[i]!.z * scale);
  ctx.closePath();
  ctx.lineWidth = .72;
  ctx.strokeStyle = 'rgb(243 237 226 / .46)';
  ctx.stroke();

  ctx.beginPath();
  const reach = 6 / scale;
  for (let i = 0; i < 4; i++) {
    const point = corners[i]!;
    const previous = corners[(i + 3) % 4]!, next = corners[(i + 1) % 4]!;
    const before = Math.min(.28, reach / Math.max(.001, Math.hypot(previous.x - point.x, previous.z - point.z)));
    const after = Math.min(.28, reach / Math.max(.001, Math.hypot(next.x - point.x, next.z - point.z)));
    ctx.moveTo((point.x + (previous.x - point.x) * before) * scale, (point.z + (previous.z - point.z) * before) * scale);
    ctx.lineTo(point.x * scale, point.z * scale);
    ctx.lineTo((point.x + (next.x - point.x) * after) * scale, (point.z + (next.z - point.z) * after) * scale);
  }
  ctx.lineCap = 'square';
  ctx.lineJoin = 'bevel';
  ctx.lineWidth = 2.2;
  ctx.strokeStyle = shadow;
  ctx.stroke();
  ctx.lineWidth = 1.05;
  ctx.strokeStyle = '#f3e9d4';
  ctx.stroke();
}
