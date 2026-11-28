import {
  FogState, MILLI_TILE, TEAM_COLORS,
  type EntityRenderState, type MapDocument, type MapTemplateDef, type RenderSnapshot, type TerrainType,
} from '@empire/contracts';
import type { IsometricCameraRig } from './camera-rig.js';
import { getScenePalette, onScenePaletteChange, type ScenePalette } from './scene-palette.js';
import { culturalPalette } from './cultural-palette.js';

import { MinimapDamage } from './minimap-damage.js';
import { MinimapInk, chartRadius, isChartLandmark, sameChartMark } from './minimap-ink.js';

const PIGMENTS: Record<TerrainType, [number, number, number]> = {
  grass: [142, 151, 99], meadow: [168, 173, 112], dirt: [171, 137, 96],
  sand: [207, 183, 137], rock: [140, 139, 126], snow: [211, 218, 209],
  shallow_water: [111, 161, 153], deep_water: [68, 115, 123],
};

/** Chart pigments shared by the in-game atlas and the lobby's map preview. */
export function chartPigments(biome?: MapTemplateDef['biome']): Record<TerrainType, readonly [number, number, number]> {
  return culturalPalette(biome)?.chart ?? PIGMENTS;
}

const pulseDuration = { flare: 4000, order: 950, attack: 4500 } as const;
type PulseKind = keyof typeof pulseDuration;
const UNIT_INTERVAL_MS = 100;
const EDICT_MS = 2200;
const minimaps = new WeakMap<MapDocument, MinimapRenderer>();

/** Route the event on snapshot receipt, even if several snapshots arrive between frames. */
export function addMinimapFlare(map: MapDocument, wx: number, wz: number, color: string): void {
  minimaps.get(map)?.addFlare(wx, wz, color);
}

export function addMinimapEdict(map: MapDocument, wx: number, wz: number): void {
  minimaps.get(map)?.addEdict(wx, wz);
}

function canvasLayer(width: number, height: number): CanvasRenderingContext2D {
  const layer = document.createElement('canvas');
  layer.width = width;
  layer.height = height;
  return layer.getContext('2d', { alpha: false })!;
}

function isMobileMark(e: EntityRenderState): boolean {
  // The snapshot includes the rage flag (false for docile animals) for every wildlife entity.
  return e.kind === 'unit' || (e.wildlifeEnraged !== undefined && !e.resourceFelled);
}

/** North-up chart. The same tile transform drives painting and pointer navigation. */
export class MinimapRenderer {
  private readonly ctx: CanvasRenderingContext2D;
  private readonly terrain: CanvasRenderingContext2D;
  private readonly paper = canvasLayer(1, 1);
  private readonly backdrop = canvasLayer(1, 1);
  private readonly chart = canvasLayer(1, 1);
  private readonly tileImage: ImageData;
  private readonly tilePixels: Uint32Array;
  private inks: Uint32Array[];
  private readonly unsubscribePalette: () => void;
  private readonly lastFog: Uint8Array;
  private readonly seenSites = new Map<number, EntityRenderState>();
  private readonly markers: EntityRenderState[] = [];
  private memoryCount = 0;
  private readonly sites: EntityRenderState[] = [];
  private readonly units = new Map<number, { entity: EntityRenderState; rank: number }>();
  private readonly unitIds = new Set<number>();
  private readonly ink = new MinimapInk();
  private readonly staticDamage = new MinimapDamage();
  private readonly chartDamage = new MinimapDamage();
  private readonly overlayDamage = new MinimapDamage();
  private pendingUnits = false;
  private nextUnitPaint = 0;
  private readonly flares: { x: number; z: number; color: string; started: number; kind: PulseKind }[] = [];
  private readonly edicts: { x: number; z: number; started: number }[] = [];
  private readonly listeners = new AbortController();
  private readonly observer: ResizeObserver;
  private activePointer: number | null = null;
  private snapshot: RenderSnapshot | null = null;
  private lastCorners?: ReturnType<IsometricCameraRig['getVisibleWorldBounds']>;
  private width = 1;
  private height = 1;
  private tileScale = 1;
  private offsetX = 0;
  private offsetY = 0;

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly map: MapDocument,
    private readonly onJumpTile: (tx: number, ty: number) => void,
    private readonly onOrder?: (tx: number, ty: number, queued: boolean) => void,
    private readonly biome?: MapTemplateDef['biome'],
  ) {
    const ctx = canvas.getContext('2d', { alpha: false });
    if (!ctx) throw new Error('Failed to get minimap 2D context');
    this.ctx = ctx;
    this.terrain = canvasLayer(map.width, map.height);
    this.tileImage = this.terrain.createImageData(map.width, map.height);
    this.tilePixels = new Uint32Array(this.tileImage.data.buffer);
    this.lastFog = new Uint8Array(map.width * map.height).fill(255);
    this.inks = this.bakeInks(getScenePalette());
    this.unsubscribePalette = onScenePaletteChange((palette) => {
      this.inks = this.bakeInks(palette);
      this.lastFog.fill(255);
      this.snapshot = null;
    });

    const resize = () => {
      this.width = Math.max(1, canvas.clientWidth);
      this.height = Math.max(1, canvas.clientHeight);
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = this.chart.canvas.width = this.backdrop.canvas.width = this.paper.canvas.width = Math.round(this.width * dpr);
      canvas.height = this.chart.canvas.height = this.backdrop.canvas.height = this.paper.canvas.height = Math.round(this.height * dpr);
      this.staticDamage.resize(this.width, this.height);
      this.chartDamage.resize(this.width, this.height);
      this.overlayDamage.resize(this.width, this.height);
      this.tileScale = Math.min(this.width / map.width, this.height / map.height);
      this.offsetX = (this.width - map.width * this.tileScale) / 2;
      this.offsetY = (this.height - map.height * this.tileScale) / 2;
      this.snapshot = null;
    };
    this.observer = new ResizeObserver(resize);
    this.observer.observe(canvas);
    resize();

    const navigate = (event: PointerEvent, order = false) => {
      const bounds = canvas.getBoundingClientRect();
      const x = ((event.clientX - bounds.left) * this.width / bounds.width - this.offsetX) / this.tileScale;
      const y = ((event.clientY - bounds.top) * this.height / bounds.height - this.offsetY) / this.tileScale;
      if (order) {
        // Letterbox margins are outside the chart on rectangular maps.
        if (x >= 0 && y >= 0 && x < map.width && y < map.height) this.onOrder?.(x, y, event.shiftKey);
      } else this.onJumpTile(Math.max(0, Math.min(map.width, x)), Math.max(0, Math.min(map.height, y)));
    };
    const options = { signal: this.listeners.signal };
    canvas.addEventListener('contextmenu', event => event.preventDefault(), options);
    canvas.addEventListener('pointerdown', (event) => {
      if (event.button === 2) {
        event.preventDefault();
        navigate(event, true);
        return;
      }
      if (event.button !== 0 || this.activePointer !== null) return;
      this.activePointer = event.pointerId;
      canvas.setPointerCapture(event.pointerId);
      navigate(event);
    }, options);
    canvas.addEventListener('pointermove', (event) => {
      if (this.activePointer === event.pointerId) navigate(event);
    }, options);
    canvas.addEventListener('lostpointercapture', (event) => {
      if (this.activePointer === event.pointerId) this.activePointer = null;
    }, options);
    minimaps.set(map, this);
  }

  /**
   * Bake ink and height shading per fog state. Unknown paper uses coordinates
   * alone, so even its edge and grain cannot outline an undiscovered river or hill.
   */
  private bakeInks(palette: ScenePalette): Uint32Array[] {
    const { map } = this;
    const pigments = culturalPalette(this.biome)?.chart ?? PIGMENTS;
    const [ur, ug, ub] = palette.minimap.unknown;
    const [mr, mg, mb] = palette.minimap.memoryLift;
    return [FogState.UNEXPLORED, FogState.EXPLORED, FogState.VISIBLE].map((state) => {
      const sheet = this.terrain.createImageData(map.width, map.height);
      for (let i = 0; i < this.lastFog.length; i++) {
        const x = i % map.width;
        const y = Math.floor(i / map.width);
        const grain = ((x * 13 + y * 7 + x * y * 3) % 9) * 0.55 - 2;
        const p = i * 4;
        if (state === FogState.UNEXPLORED) {
          const ink = grain + 2 * Math.cos(x * 0.13 + Math.sin(y * 0.15));
          sheet.data[p] = ur + ink;
          sheet.data[p + 1] = ug + ink;
          sheet.data[p + 2] = ub + ink;
        } else {
          const [r, g, b] = pigments[map.terrain[i] ?? 'grass'];
          const relief = grain + ((map.elevation[i] ?? 0) - 1) * 4;
          const remembered = state === FogState.EXPLORED;
          sheet.data[p] = remembered ? (r + relief) * 0.42 + mr : r + relief;
          sheet.data[p + 1] = remembered ? (g + relief) * 0.42 + mg : g + relief;
          sheet.data[p + 2] = remembered ? (b + relief) * 0.42 + mb : b + relief;
        }
        sheet.data[p + 3] = 255;
      }
      return new Uint32Array(sheet.data.buffer);
    });
  }

  private fogAt(entity: EntityRenderState, fog: Uint8Array): number {
    const x = Math.floor(entity.x / MILLI_TILE);
    const y = Math.floor(entity.y / MILLI_TILE);
    if (x < 0 || y < 0 || x >= this.map.width || y >= this.map.height) return FogState.UNEXPLORED;
    return fog[y * this.map.width + x] ?? FogState.UNEXPLORED;
  }

  private updateTerrain(fogGrid: Uint8Array, full: boolean): boolean {
    let left = this.map.width, right = -1, top = this.map.height, bottom = -1;
    const scale = this.tileScale;
    for (let i = 0; i < this.lastFog.length; i++) {
      const state = fogGrid[i] ?? FogState.UNEXPLORED;
      if (state === this.lastFog[i]) continue;
      this.lastFog[i] = state;
      this.tilePixels[i] = this.inks[state]![i]!;
      const x = i % this.map.width, y = Math.floor(i / this.map.width);
      left = Math.min(left, x);
      right = Math.max(right, x);
      top = Math.min(top, y);
      bottom = Math.max(bottom, y);
      if (!full) this.staticDamage.around(this.offsetX + (x + .5) * scale, this.offsetY + (y + .5) * scale, scale / 2 + 1);
    }
    if (right < left) return false;
    this.terrain.putImageData(this.tileImage, 0, 0, left, top, right - left + 1, bottom - top + 1);
    return true;
  }

  private paintBackdrop(): void {
    const ctx = this.paper;
    const w = this.map.width * this.tileScale;
    const h = this.map.height * this.tileScale;
    ctx.setTransform(this.canvas.width / this.width, 0, 0, this.canvas.height / this.height, 0, 0);
    ctx.fillStyle = getScenePalette().minimap.paper;
    ctx.fillRect(0, 0, this.width, this.height);
    ctx.translate(this.offsetX, this.offsetY);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(this.terrain.canvas, 0, 0, w, h);

    // Survey grid and short registration marks give the dark ink a sense of scale.
    ctx.beginPath();
    for (let n = 1; n < 4; n++) {
      ctx.moveTo(w * n / 4, 0);
      ctx.lineTo(w * n / 4, h);
      ctx.moveTo(0, h * n / 4);
      ctx.lineTo(w, h * n / 4);
    }
    ctx.lineWidth = 0.6;
    ctx.strokeStyle = 'rgba(217,201,154,0.18)';
    ctx.stroke();
    ctx.fillStyle = 'rgba(228,213,166,0.46)';
    for (let x = 1; x < 4; x++) {
      for (let y = 1; y < 4; y++) {
        ctx.fillRect(w * x / 4 - 1.8, h * y / 4 - 0.4, 3.6, 0.8);
        ctx.fillRect(w * x / 4 - 0.4, h * y / 4 - 1.8, 0.8, 3.6);
      }
    }
  }

  private touches(damage: MinimapDamage, e: EntityRenderState, write = false): boolean {
    return damage.around(this.offsetX + e.x / MILLI_TILE * this.tileScale, this.offsetY + e.y / MILLI_TILE * this.tileScale,
      chartRadius(e, this.tileScale), write);
  }

  private drawMarkers(ctx: CanvasRenderingContext2D, mode: 'static' | 'full' | 'dirty',
    damage?: MinimapDamage, includeSites = true): void {
    const dpr = this.canvas.width / this.width;
    ctx.setTransform(dpr, 0, 0, this.canvas.height / this.height, 0, 0);
    ctx.translate(this.offsetX, this.offsetY);
    // Remembered sites precede all live markers. Sacred sites and markets always overpaint the army.
    for (const landmarks of [false, true]) {
      for (let i = 0; i < this.markers.length; i++) {
        const e = this.markers[i]!, unit = isMobileMark(e);
        if ((mode === 'static' && unit) || (!includeSites && !unit) || isChartLandmark(e) !== landmarks) continue;
        if (damage && !this.touches(damage, e)) continue;
        ctx.globalAlpha = i < this.memoryCount ? .48 : 1;
        const x = e.x / MILLI_TILE * this.tileScale, y = e.y / MILLI_TILE * this.tileScale;
        if (!unit && mode !== 'full') this.ink.stamp(ctx, e, x, y, this.tileScale, dpr);
        else this.ink.paint(ctx, e, x, y, this.tileScale);
      }
    }
    ctx.globalAlpha = 1;
  }

  private updateChart(snapshot: RenderSnapshot, now: number): 'full' | 'dirty' | undefined {
    const { entities, fogGrid } = snapshot;
    let full = false, terrainChanged = false;
    if (snapshot !== this.snapshot) {
      const previous = this.snapshot;
      const colorsChanged = !previous || previous.players.length !== snapshot.players.length ||
        snapshot.players.some((p, i) => p.playerId !== previous.players[i]!.playerId || p.colorIndex !== previous.players[i]!.colorIndex);
      if (colorsChanged) {
        this.ink.clear();
        this.ink.teams.clear();
        for (const p of snapshot.players) {
          const i = ((p.colorIndex % TEAM_COLORS.length) + TEAM_COLORS.length) % TEAM_COLORS.length;
          this.ink.teams.set(p.playerId, TEAM_COLORS[i]!);
        }
      }
      full = colorsChanged;
      this.staticDamage.clear();
      terrainChanged = this.updateTerrain(fogGrid, full);
      this.markers.length = 0;
      let count = 0;
      const collect = (e: EntityRenderState, remembered: boolean) => {
        this.markers.push(e);
        if (isMobileMark(e)) return;
        const old = this.sites[count];
        if (!full && (!sameChartMark(old, e) || remembered !== (count < this.memoryCount))) {
          if (old) this.touches(this.staticDamage, old, true);
          this.touches(this.staticDamage, e, true);
        }
        this.sites[count++] = e;
      };
      for (const [id, e] of this.seenSites) {
        if (this.fogAt(e, fogGrid) === FogState.EXPLORED) collect(e, true);
        else this.seenSites.delete(id);
      }
      const remembered = count;
      for (const e of entities) {
        if (this.fogAt(e, fogGrid) !== FogState.VISIBLE) continue;
        if (!isMobileMark(e)) this.seenSites.set(e.id, e);
        collect(e, false);
      }
      if (!full) for (let i = count; i < this.sites.length; i++) this.touches(this.staticDamage, this.sites[i]!, true);
      this.memoryCount = remembered;
      this.sites.length = count;
      this.pendingUnits = true;
      this.snapshot = snapshot;
    }

    if (!full && !this.staticDamage.any && (!this.pendingUnits || now < this.nextUnitPaint)) return;
    this.pendingUnits = false;
    this.chartDamage.clear();
    this.chartDamage.include(this.staticDamage);
    this.unitIds.clear();
    for (let i = this.memoryCount; i < this.markers.length; i++) {
      const e = this.markers[i]!;
      if (!isMobileMark(e)) continue;
      this.unitIds.add(e.id);
      const old = this.units.get(e.id);
      if (old && old.rank === i && sameChartMark(old.entity, e)) continue;
      if (old) this.touches(this.chartDamage, old.entity, true);
      this.touches(this.chartDamage, e, true);
      if (old) { old.entity = e; old.rank = i; }
      else this.units.set(e.id, { entity: e, rank: i });
    }
    for (const [id, old] of this.units) {
      if (this.unitIds.has(id)) continue;
      this.touches(this.chartDamage, old.entity, true);
      this.units.delete(id);
    }
    if (!full && !this.chartDamage.any) return;
    this.nextUnitPaint = now + UNIT_INTERVAL_MS;
    const ctx = this.chart;
    if (full) {
      this.paintBackdrop();
      for (const layer of [this.backdrop, ctx]) {
        layer.setTransform(1, 0, 0, 1, 0, 0);
        layer.drawImage(this.paper.canvas, 0, 0);
      }
      this.drawMarkers(this.backdrop, 'static');
      this.drawMarkers(ctx, 'full');
      return 'full';
    }

    if (this.staticDamage.any) {
      if (terrainChanged) {
        this.paper.save();
        this.staticDamage.clip(this.paper);
        this.paintBackdrop();
        this.paper.restore();
      }
      this.staticDamage.copy(this.backdrop, this.paper.canvas);
      this.backdrop.save();
      this.staticDamage.clip(this.backdrop);
      this.drawMarkers(this.backdrop, 'static', this.staticDamage);
      this.backdrop.restore();
      this.staticDamage.clear();
    }

    // Empty ground comes straight from the static plate. Where sites share dirty cells
    // with units, compose the cached glyphs in snapshot order, including foreground buildings.
    const sitesInDamage = this.sites.some(e => this.touches(this.chartDamage, e));
    this.chartDamage.copy(ctx, sitesInDamage ? this.paper.canvas : this.backdrop.canvas);
    ctx.save();
    this.chartDamage.clip(ctx);
    this.drawMarkers(ctx, 'dirty', this.chartDamage, sitesInDamage);
    ctx.restore();
    return 'dirty';
  }

  render(snapshot: RenderSnapshot, cameraRig: IsometricCameraRig, viewportRect: DOMRect): void {
    const now = performance.now();
    const corners = cameraRig.getVisibleWorldBounds(viewportRect);
    const change = this.updateChart(snapshot, now);
    if (!change && corners === this.lastCorners && !this.flares.length && !this.edicts.length) return;
    this.lastCorners = corners;
    const ctx = this.ctx;
    ctx.globalAlpha = 1;
    if (change === 'full') {
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(this.chart.canvas, 0, 0);
    } else {
      if (change === 'dirty') this.chartDamage.copy(ctx, this.chart.canvas);
      this.overlayDamage.copy(ctx, this.chart.canvas);
    }
    this.overlayDamage.clear();
    ctx.setTransform(this.canvas.width / this.width, 0, 0, this.canvas.height / this.height, 0, 0);
    ctx.save();
    ctx.translate(this.offsetX, this.offsetY);
    ctx.beginPath();
    ctx.rect(0, 0, this.map.width * this.tileScale, this.map.height * this.tileScale);
    ctx.clip();
    if (corners) {
      for (let i = 0; i < 4; i++) {
        const a = corners[i]!, b = corners[(i + 1) % 4]!;
        this.overlayDamage.line(this.offsetX + a.x * this.tileScale, this.offsetY + a.z * this.tileScale,
          this.offsetX + b.x * this.tileScale, this.offsetY + b.z * this.tileScale);
      }
      ctx.beginPath();
      ctx.moveTo(corners[0].x * this.tileScale, corners[0].z * this.tileScale);
      for (let i = 1; i < 4; i++) ctx.lineTo(corners[i]!.x * this.tileScale, corners[i]!.z * this.tileScale);
      ctx.closePath();
      ctx.lineJoin = 'round';
      ctx.lineWidth = 2.5;
      ctx.strokeStyle = getScenePalette().minimap.frustumShadow;
      ctx.stroke();
      ctx.lineWidth = 1.15;
      ctx.strokeStyle = '#f4dfaa';
      ctx.stroke();
    }
    if (this.flares.length) this.drawFlares(now);
    if (this.edicts.length) this.drawEdicts(now, snapshot.fogGrid);
    ctx.restore();
  }

  addFlare(worldX: number, worldZ: number, color = '#f6e05e'): void {
    const started = performance.now();
    // Multiple feedback callbacks for one point in the same frame share its ink.
    if (this.flares.some(f => started - f.started < 40 && f.x === worldX && f.z === worldZ && f.color === color)) return;
    this.flares.push({ x: worldX, z: worldZ, color, started, kind: 'flare' });
  }

  addOrder(x: number, z: number, attack: boolean): void {
    this.flares.push({ x, z, color: attack ? '#ff705f' : '#8dedb7', started: performance.now(), kind: 'order' });
  }

  addAttack(x: number, z: number): void {
    const started = performance.now();
    const nearby = this.flares.find(f => f.kind === 'attack' && Math.hypot(f.x - x, f.z - z) <= 4);
    if (nearby) Object.assign(nearby, { x, z, started });
    else this.flares.push({ x, z, color: '#ff585a', started, kind: 'attack' });
  }

  addEdict(x: number, z: number): void {
    const started = performance.now();
    if (this.edicts.some(e => e.x === x && e.z === z && started - e.started < EDICT_MS)) return;
    this.edicts.push({ x, z, started });
  }

  private drawEdicts(now: number, fog: Uint8Array): void {
    const ctx = this.ctx;
    for (let i = this.edicts.length - 1; i >= 0; i--) {
      const e = this.edicts[i]!;
      const age = (now - e.started) / EDICT_MS;
      if (age >= 1 || fog[Math.floor(e.z) * this.map.width + Math.floor(e.x)] !== FogState.VISIBLE) {
        this.edicts.splice(i, 1);
        continue;
      }
      const x = e.x * this.tileScale, y = e.z * this.tileScale;
      const radius = 6 + 14 * (1 - (1 - age) ** 2);
      this.overlayDamage.around(this.offsetX + x, this.offsetY + y, Math.max(11, radius + 3));
      ctx.globalAlpha = 1 - age * age;
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, 2 * Math.PI);
      ctx.lineWidth = 3.1; ctx.strokeStyle = '#72512c'; ctx.stroke();
      ctx.lineWidth = 1.55; ctx.strokeStyle = '#ffcf69'; ctx.stroke();
      ctx.beginPath();
      ctx.arc(x, y, radius - 2.4, 0, 2 * Math.PI);
      ctx.lineWidth = 0.8; ctx.strokeStyle = '#fff1bd'; ctx.stroke();
      // Keep the crown above the town's team-color marker.
      ctx.beginPath();
      ctx.moveTo(x - 4.4, y - 8); ctx.lineTo(x - 1.8, y - 6.5);
      ctx.lineTo(x, y - 9.7); ctx.lineTo(x + 1.8, y - 6.5); ctx.lineTo(x + 4.4, y - 8);
      ctx.lineTo(x + 3.3, y - 4.4); ctx.lineTo(x - 3.3, y - 4.4); ctx.closePath();
      ctx.lineJoin = 'round'; ctx.lineWidth = 1.5; ctx.strokeStyle = '#72512c'; ctx.stroke();
      ctx.fillStyle = '#ffe198'; ctx.fill();
    }
  }

  private drawFlares(now: number): void {
    const ctx = this.ctx;
    for (let i = this.flares.length - 1; i >= 0; i--) {
      const f = this.flares[i]!;
      const age = (now - f.started) / pulseDuration[f.kind];
      if (age >= 1) { this.flares.splice(i, 1); continue; }
      const pulse = (age * (f.kind === 'attack' ? 4 : f.kind === 'order' ? 1 : 3)) % 1;
      const x = f.x * this.tileScale;
      const y = f.z * this.tileScale;
      this.overlayDamage.around(this.offsetX + x, this.offsetY + y, 6 + 15 * pulse);
      ctx.globalAlpha = (1 - pulse) * (1 - age * age);
      ctx.beginPath();
      ctx.arc(x, y, 3 + 15 * pulse, 0, 2 * Math.PI);
      ctx.lineWidth = 3;
      ctx.strokeStyle = f.kind === 'attack' ? '#7f1f2c' : '#fff0be';
      ctx.stroke();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = f.color;
      ctx.stroke();
      ctx.globalAlpha = 1 - age * age;
      ctx.fillStyle = f.color;
      ctx.beginPath();
      ctx.arc(x, y, 2, 0, 2 * Math.PI);
      ctx.fill();
      ctx.lineWidth = 0.85;
      ctx.strokeStyle = '#fff0be';
      ctx.stroke();
    }
  }

  dispose(): void {
    if (minimaps.get(this.map) === this) minimaps.delete(this.map);
    this.flares.length = 0;
    this.edicts.length = 0;
    if (this.activePointer !== null && this.canvas.hasPointerCapture(this.activePointer)) {
      this.canvas.releasePointerCapture(this.activePointer);
    }
    this.ink.clear();
    this.units.clear();
    this.seenSites.clear();
    this.markers.length = this.sites.length = 0;
    for (const layer of [this.chart, this.backdrop, this.paper, this.terrain]) layer.canvas.width = layer.canvas.height = 0;
    this.listeners.abort();
    this.observer.disconnect();
    this.unsubscribePalette();
  }
}
