import {
  FogState, MILLI_TILE, TEAM_COLORS,
  type CampaignDirective, type EntityId, type EntityRenderState, type HistoricalLandmark, type MapDocument,
  type MapTemplateDef, type RenderSnapshot, type TerrainType,
} from '@empire/contracts';
import type { IsometricCameraRig } from './camera-rig.js';
import { getScenePalette, onScenePaletteChange, type ScenePalette } from './scene-palette.js';
import { culturalPalette } from './cultural-palette.js';

import { MinimapDamage } from './minimap-damage.js';
import { AtlasContours, paintAtlasViewport } from './minimap-cartography.js';
import { MinimapInk, chartNeutralMarkSize, chartNeutralInk, chartRadius, isChartLandmark, sameChartMark } from './minimap-ink.js';

const PIGMENTS: Record<TerrainType, [number, number, number]> = {
  grass: [142, 151, 99], meadow: [168, 173, 112], dirt: [171, 137, 96],
  sand: [207, 183, 137], rock: [140, 139, 126], snow: [211, 218, 209],
  shallow_water: [111, 161, 153], deep_water: [68, 115, 123],
};

const ATLAS_INK: typeof PIGMENTS = {
  grass: [107, 122, 105], meadow: [129, 144, 119], dirt: [145, 130, 111],
  sand: [176, 158, 124], rock: [126, 129, 117], snow: [202, 209, 202],
  shallow_water: [83, 124, 136], deep_water: [62, 102, 121],
};

/** Chart pigments shared by the in-game atlas and the lobby's map preview. */
export function chartPigments(biome?: MapTemplateDef['biome']): Record<TerrainType, readonly [number, number, number]> {
  const biomeChart = culturalPalette(biome)?.chart;
  if (!biomeChart) return ATLAS_INK;
  const pigments = {} as typeof ATLAS_INK;
  for (const terrain of Object.keys(ATLAS_INK) as TerrainType[]) {
    const [r, g, b] = ATLAS_INK[terrain];
    const [br, bg, bb] = biomeChart[terrain];
    const [dr, dg, db] = PIGMENTS[terrain];
    pigments[terrain] = [r + .42 * (br - dr), g + .42 * (bg - dg), b + .42 * (bb - db)];
  }
  return pigments;
}

const pulseDuration = { flare: 4000, order: 950, attack: 4500 } as const;
type PulseKind = keyof typeof pulseDuration;
const FAST_CHART_INTERVAL_MS = 100;
const CHART_CELL_SIZE = 8;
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

interface ChartMark {
  entity: EntityRenderState;
  x: number;
  y: number;
  radius: number;
  remembered: boolean;
}

interface ChartSite extends ChartMark {
  landmark: boolean;
  cells: number[];
}

const siteOrder = (a: ChartSite, b: ChartSite) =>
  Number(b.remembered) - Number(a.remembered) || a.entity.id - b.entity.id;

function orderedById(entities: readonly EntityRenderState[]): boolean {
  for (let i = 1; i < entities.length; i++) if (entities[i - 1]!.id >= entities[i]!.id) return false;
  return true;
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
  private readonly sites = new Map<EntityId, ChartSite>();
  private readonly units = new Map<EntityId, ChartMark>();
  private readonly landmarks = new Set<ChartSite>();
  private readonly remembered = new Set<ChartSite>();
  private readonly sitesByCell = new Map<number, Set<ChartSite>>();
  private readonly paintSites = new Set<ChartSite>();
  private readonly orderedSites: ChartSite[] = [];
  private readonly roster = new Set<EntityId>();
  private readonly ink = new MinimapInk();
  private readonly contours: AtlasContours;
  private readonly staticDamage = new MinimapDamage(CHART_CELL_SIZE);
  private readonly chartDamage = new MinimapDamage(CHART_CELL_SIZE);
  private readonly overlayDamage = new MinimapDamage(CHART_CELL_SIZE);
  private overlaySnapshot?: RenderSnapshot;
  private directive?: CampaignDirective;
  private readonly discoveredHistory: HistoricalLandmark[] = [];
  private fullRepaint = true;
  private pendingUnits = false;
  private nextChartPaint = 0;
  private readonly flares: { x: number; z: number; color: string; started: number; kind: PulseKind }[] = [];
  private readonly edicts: { x: number; z: number; started: number }[] = [];
  private readonly listeners = new AbortController();
  private readonly observer: ResizeObserver;
  private activePointer: number | null = null;
  private snapshot: RenderSnapshot | null = null;
  private snapshotOrdered = false;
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
    this.contours = new AtlasContours(map);
    this.terrain = canvasLayer(map.width, map.height);
    this.tileImage = this.terrain.createImageData(map.width, map.height);
    this.tilePixels = new Uint32Array(this.tileImage.data.buffer);
    this.lastFog = new Uint8Array(map.width * map.height).fill(255);
    this.inks = this.bakeInks(getScenePalette());
    this.unsubscribePalette = onScenePaletteChange((palette) => {
      this.inks = this.bakeInks(palette);
      this.lastFog.fill(255);
      this.fullRepaint = true;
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
      this.sitesByCell.clear();
      for (const site of this.sites.values()) { this.placeMark(site); this.indexSite(site); }
      for (const unit of this.units.values()) this.placeMark(unit);
      this.fullRepaint = true;
    };
    this.observer = new ResizeObserver(resize);
    this.observer.observe(canvas);
    resize();

    const navigate = (event: PointerEvent, order = false) => {
      // offsetX/Y are in the canvas's own (untransformed) box, so the HUD may rotate or skew the chart freely.
      const x = (event.offsetX - this.offsetX) / this.tileScale;
      const y = (event.offsetY - this.offsetY) / this.tileScale;
      if (order) {
        // Letterbox margins are outside the chart on rectangular maps.
        if (x >= 0 && y >= 0 && x < map.width && y < map.height) this.onOrder?.(x, y, event.shiftKey);
      } else this.onJumpTile(Math.max(0, Math.min(map.width, x)), Math.max(0, Math.min(map.height, y)));
    };
    const options = { signal: this.listeners.signal };
    for (const layer of [canvas, this.terrain.canvas, this.paper.canvas, this.backdrop.canvas, this.chart.canvas]) {
      layer.addEventListener('contextrestored', () => {
        if (layer === this.terrain.canvas) this.lastFog.fill(255);
        this.fullRepaint = true;
      }, options);
    }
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
    const pigments = chartPigments(this.biome);
    const [ur, ug, ub] = palette.minimap.unknown;
    const [mr, mg, mb] = palette.minimap.memoryLift;
    return [FogState.UNEXPLORED, FogState.EXPLORED, FogState.VISIBLE].map((state) => {
      const sheet = this.terrain.createImageData(map.width, map.height);
      for (let i = 0; i < this.lastFog.length; i++) {
        const x = i % map.width;
        const y = Math.floor(i / map.width);
        const grain = ((x * 13 + y * 7 + x * y * 3) % 9) * .28 - 1;
        const p = i * 4;
        if (state === FogState.UNEXPLORED) {
          const ink = grain + 2 * Math.cos(x * 0.13 + Math.sin(y * 0.15));
          sheet.data[p] = ur + ink;
          sheet.data[p + 1] = ug + ink;
          sheet.data[p + 2] = ub + ink;
        } else {
          const [r, g, b] = pigments[map.terrain[i] ?? 'grass'];
          const relief = grain + Math.min(21, ((map.elevation[i] ?? 0) - 1) * 3.2);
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

  private fogAt(entity: Pick<EntityRenderState, 'x' | 'y'>, fog: Uint8Array): number {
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
      // A newly discovered tile can expose both its adjacent contours and the filtered ink.
      if (!full) this.staticDamage.around(this.offsetX + (x + .5) * scale, this.offsetY + (y + .5) * scale, scale * 1.5 + 2);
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
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, w, h);
    ctx.clip();
    if (this.tileScale > 1.3) ctx.filter = 'blur(.7px)';
    ctx.drawImage(this.terrain.canvas, 0, 0, w, h);
    ctx.restore();
    this.contours.paint(ctx, this.lastFog, this.tileScale);
  }

  private placeMark(mark: ChartMark): void {
    mark.x = this.offsetX + mark.entity.x / MILLI_TILE * this.tileScale;
    mark.y = this.offsetY + mark.entity.y / MILLI_TILE * this.tileScale;
    mark.radius = chartRadius(mark.entity, this.tileScale);
  }

  private indexSite(site: ChartSite): void {
    site.cells.length = 0;
    if (site.landmark) return;
    this.staticDamage.around(site.x, site.y, site.radius, false, site.cells);
    for (const index of site.cells) {
      let sites = this.sitesByCell.get(index);
      if (!sites) this.sitesByCell.set(index, sites = new Set());
      sites.add(site);
    }
  }

  private dirtySite(site: ChartSite): void {
    (site.landmark ? this.chartDamage : this.staticDamage).around(site.x, site.y, site.radius);
  }

  private removeSite(site: ChartSite): void {
    this.dirtySite(site);
    for (const index of site.cells) {
      const bucket = this.sitesByCell.get(index)!;
      bucket.delete(site);
      if (!bucket.size) this.sitesByCell.delete(index);
    }
    this.landmarks.delete(site);
    this.remembered.delete(site);
    this.sites.delete(site.entity.id);
  }

  private rememberSite(site: ChartSite): void {
    if (site.remembered) return;
    site.remembered = true;
    this.remembered.add(site);
    this.dirtySite(site);
  }

  private removeUnit(id: EntityId): void {
    const mark = this.units.get(id);
    if (!mark) return;
    this.chartDamage.around(mark.x, mark.y, mark.radius);
    this.units.delete(id);
  }

  private hideMark(id: EntityId, fog: Uint8Array): void {
    this.removeUnit(id);
    const site = this.sites.get(id);
    if (!site) return;
    if (this.fogAt(site.entity, fog) === FogState.EXPLORED) this.rememberSite(site);
    else this.removeSite(site);
  }

  private syncMark(entity: EntityRenderState, fog: Uint8Array): void {
    const { id } = entity;
    if (this.fogAt(entity, fog) !== FogState.VISIBLE) {
      this.hideMark(id, fog);
      return;
    }
    const site = this.sites.get(id);
    if (isMobileMark(entity)) {
      if (site) this.removeSite(site);
      let mark = this.units.get(id);
      if (mark) {
        if (sameChartMark(mark.entity, entity)) return;
        this.chartDamage.around(mark.x, mark.y, mark.radius);
        mark.entity = entity;
      } else {
        this.units.set(id, mark = { entity, x: 0, y: 0, radius: 0, remembered: false });
      }
      this.placeMark(mark);
      this.chartDamage.around(mark.x, mark.y, mark.radius);
      return;
    }
    this.removeUnit(id);
    if (site && sameChartMark(site.entity, entity)) {
      if (site.remembered) {
        site.remembered = false;
        this.remembered.delete(site);
        this.dirtySite(site);
      }
      return;
    }
    if (site) this.removeSite(site);
    const mark: ChartSite = { entity, x: 0, y: 0, radius: 0, remembered: false, landmark: isChartLandmark(entity), cells: [] };
    this.placeMark(mark);
    this.sites.set(id, mark);
    if (mark.landmark) this.landmarks.add(mark);
    else this.indexSite(mark);
    this.dirtySite(mark);
  }

  private syncMarks(snapshot: RenderSnapshot, previous: RenderSnapshot | null, fogChanged: boolean): void {
    const { entities, fogGrid } = snapshot, before = previous?.entities;
    const ordered = orderedById(entities);
    const oldFog = fogChanged ? previous?.fogGrid : undefined;
    if (before && ordered && this.snapshotOrdered) {
      // Normal simulation snapshots follow ascending IDs. Align retained objects
      // in one pass even when a low-ID tree vanishes or a new unit arrives.
      let i = 0;
      for (const entity of entities) {
        while (i < before.length && before[i]!.id < entity.id) this.hideMark(before[i++]!.id, fogGrid);
        const old = before[i]?.id === entity.id ? before[i++] : undefined;
        if (entity !== old || (oldFog && this.fogAt(entity, oldFog) !== this.fogAt(entity, fogGrid))) this.syncMark(entity, fogGrid);
      }
      while (i < before.length) this.hideMark(before[i++]!.id, fogGrid);
    } else {
      this.syncUnorderedMarks(entities, fogGrid, before, oldFog);
    }
    this.snapshotOrdered = ordered;
    // Remembered sites can remain on the chart after they leave the snapshot.
    if (fogChanged) for (const site of this.remembered) {
      if (this.fogAt(site.entity, fogGrid) !== FogState.EXPLORED) this.removeSite(site);
    }
  }

  private syncUnorderedMarks(entities: readonly EntityRenderState[], fogGrid: Uint8Array,
    before: readonly EntityRenderState[] | undefined, oldFog?: Uint8Array): void {
    let rosterChanged = before?.length !== entities.length;
    for (let i = 0; i < entities.length; i++) {
      const entity = entities[i]!, old = before?.[i];
      if (entity === old && (!oldFog || this.fogAt(entity, oldFog) === this.fogAt(entity, fogGrid))) continue;
      if (entity.id !== old?.id) rosterChanged = true;
      this.syncMark(entity, fogGrid);
    }
    // The expanded snapshot reuses unchanged entities. Only build a membership
    // set when slots actually move, so ordinary packets never need a second walk.
    if (before && rosterChanged) {
      this.roster.clear();
      for (const entity of entities) this.roster.add(entity.id);
      for (const entity of before) if (!this.roster.has(entity.id)) this.hideMark(entity.id, fogGrid);
    }
  }

  private drawStatic(damage?: MinimapDamage): void {
    const ctx = this.backdrop, dpr = this.canvas.width / this.width;
    const ordered = this.orderedSites;
    if (damage) {
      damage.forEachCell(cell => {
        const sites = this.sitesByCell.get(cell);
        if (sites) for (const site of sites) this.paintSites.add(site);
      });
      for (const site of this.paintSites) ordered.push(site);
      this.paintSites.clear();
    } else {
      for (const site of this.sites.values()) if (!site.landmark) ordered.push(site);
    }
    ordered.sort(siteOrder);
    ctx.setTransform(dpr, 0, 0, this.canvas.height / this.height, 0, 0);
    let brush: string | undefined;
    for (const site of ordered) {
      const color = site.remembered ? undefined : chartNeutralInk(site.entity);
      if (color !== brush) {
        if (brush) ctx.fill();
        brush = color;
        if (brush) {
          ctx.globalAlpha = 1;
          ctx.fillStyle = brush;
          ctx.beginPath();
        }
      }
      if (brush) {
        const size = chartNeutralMarkSize(site.entity);
        ctx.rect(site.x - size / 2, site.y - size / 2, size, size);
        continue;
      }
      ctx.globalAlpha = site.remembered ? .48 : 1;
      this.ink.stamp(ctx, site.entity, site.x, site.y, this.tileScale, dpr);
    }
    if (brush) ctx.fill();
    ordered.length = 0;
    ctx.globalAlpha = 1;
  }

  private drawForeground(damage?: MinimapDamage): void {
    const ctx = this.chart, dpr = this.canvas.width / this.width;
    ctx.setTransform(dpr, 0, 0, this.canvas.height / this.height, 0, 0);
    for (const mark of this.units.values()) {
      if (!damage || damage.around(mark.x, mark.y, mark.radius, false))
        this.ink.paint(ctx, mark.entity, mark.x, mark.y, this.tileScale);
    }
    for (const site of this.landmarks) {
      if (damage && !damage.around(site.x, site.y, site.radius, false)) continue;
      ctx.globalAlpha = site.remembered ? .48 : 1;
      this.ink.stamp(ctx, site.entity, site.x, site.y, this.tileScale, dpr);
    }
    ctx.globalAlpha = 1;
  }

  private clearMarks(): void {
    this.sites.clear();
    this.units.clear();
    this.sitesByCell.clear();
    this.landmarks.clear();
    this.remembered.clear();
    this.roster.clear();
  }

  private updateChart(snapshot: RenderSnapshot, now: number): 'full' | 'dirty' | undefined {
    let previous = this.snapshot;
    if (snapshot === previous && !this.fullRepaint && !this.pendingUnits) return;
    let full = false, terrainChanged = false;
    if (snapshot !== previous || this.fullRepaint) {
      const differentView = previous && (snapshot.viewerPlayerId !== previous.viewerPlayerId || snapshot.tick < previous.tick);
      const colorsChanged = !previous || previous.players.length !== snapshot.players.length ||
        snapshot.players.some((p, i) => p.playerId !== previous!.players[i]!.playerId || p.colorIndex !== previous!.players[i]!.colorIndex);
      full = this.fullRepaint || colorsChanged || !!differentView;
      // At 4x the render loop can see several new snapshots between chart paints.
      // Leave them unprocessed and reconcile directly against the latest displayed data.
      if (!full && previous && snapshot.tick - previous.tick >= 4 && now < this.nextChartPaint) return;
      this.snapshot = snapshot;
      this.fullRepaint = false;
      if (differentView) { this.clearMarks(); previous = null; }
      if (full) {
        this.pendingUnits = false;
        this.ink.clear();
        this.ink.teams.clear();
        for (const p of snapshot.players) {
          const i = ((p.colorIndex % TEAM_COLORS.length) + TEAM_COLORS.length) % TEAM_COLORS.length;
          this.ink.teams.set(p.playerId, TEAM_COLORS[i]!);
        }
      }
      this.staticDamage.clear();
      if (!this.pendingUnits) this.chartDamage.clear();
      terrainChanged = this.updateTerrain(snapshot.fogGrid, full);
      this.syncMarks(snapshot, previous, terrainChanged);
      this.chartDamage.include(this.staticDamage);
    }
    if (!full && !this.staticDamage.any && now < this.nextChartPaint) {
      if (this.chartDamage.any) this.pendingUnits = true;
      return;
    }
    this.pendingUnits = false;
    if (!full && !this.chartDamage.any) return;
    this.nextChartPaint = now + FAST_CHART_INTERVAL_MS;

    const ctx = this.chart;
    if (full) {
      this.paintBackdrop();
      this.backdrop.setTransform(1, 0, 0, 1, 0, 0);
      this.backdrop.drawImage(this.paper.canvas, 0, 0);
      this.drawStatic();
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(this.backdrop.canvas, 0, 0);
      this.drawForeground();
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
      this.drawStatic(this.staticDamage);
      this.backdrop.restore();
    }

    this.chartDamage.copy(ctx, this.backdrop.canvas);
    ctx.save();
    this.chartDamage.clip(ctx);
    this.drawForeground(this.chartDamage);
    ctx.restore();
    return 'dirty';
  }

  private syncCampaignOverlay(snapshot: RenderSnapshot): boolean {
    if (snapshot === this.overlaySnapshot) return false;
    this.overlaySnapshot = snapshot;
    const order = snapshot.players.find(player => player.playerId === snapshot.viewerPlayerId)?.campaignDirective;
    let changed = order?.x !== this.directive?.x || order?.y !== this.directive?.y ||
      order?.radiusTiles !== this.directive?.radiusTiles;
    this.directive = order;
    let count = 0;
    for (const mark of snapshot.historicalLandmarks ?? []) {
      if (this.fogAt(mark, snapshot.fogGrid) === FogState.UNEXPLORED) continue;
      const old = this.discoveredHistory[count];
      if (old?.x !== mark.x || old.y !== mark.y) changed = true;
      this.discoveredHistory[count++] = mark;
    }
    if (count !== this.discoveredHistory.length) changed = true;
    this.discoveredHistory.length = count;
    return changed;
  }

  private drawCampaignOverlay(): void {
    const ctx = this.ctx;
    if (this.directive) {
      const x = this.directive.x / MILLI_TILE * this.tileScale, y = this.directive.y / MILLI_TILE * this.tileScale;
      const radius = this.directive.radiusTiles * this.tileScale;
      this.overlayDamage.around(this.offsetX + x, this.offsetY + y, Math.max(radius, 2) + 2);
      ctx.setLineDash([4, 3]);
      ctx.strokeStyle = 'rgba(182,227,218,.87)';
      ctx.lineWidth = 1.35;
      ctx.beginPath();
      ctx.arc(x, y, radius, 0, 2 * Math.PI);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = 'rgba(175,225,217,.81)';
      ctx.beginPath();
      ctx.arc(x, y, 2, 0, 2 * Math.PI);
      ctx.fill();
    }
    for (const mark of this.discoveredHistory) {
      const x = mark.x / MILLI_TILE * this.tileScale, y = mark.y / MILLI_TILE * this.tileScale;
      this.overlayDamage.around(this.offsetX + x, this.offsetY + y, 5);
      ctx.beginPath();
      ctx.moveTo(x, y - 3);
      ctx.lineTo(x + 1, y - 1); ctx.lineTo(x + 3, y); ctx.lineTo(x + 1, y + 1);
      ctx.lineTo(x, y + 3); ctx.lineTo(x - 1, y + 1); ctx.lineTo(x - 3, y); ctx.lineTo(x - 1, y - 1);
      ctx.closePath();
      ctx.lineJoin = 'round';
      ctx.lineWidth = 1.15;
      ctx.strokeStyle = 'rgba(75,57,32,.85)';
      ctx.stroke();
      ctx.fillStyle = 'rgba(245,221,161,.93)';
      ctx.fill();
    }
  }

  render(snapshot: RenderSnapshot, cameraRig: IsometricCameraRig, viewportRect: DOMRect): void {
    const now = performance.now();
    const corners = cameraRig.getVisibleWorldBounds(viewportRect);
    const change = this.updateChart(snapshot, now);
    const campaignChanged = this.syncCampaignOverlay(snapshot);
    if (!change && !campaignChanged && corners === this.lastCorners && !this.flares.length && !this.edicts.length) return;
    this.lastCorners = corners;
    const ctx = this.ctx;
    ctx.globalAlpha = 1;
    if (change === 'full') {
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(this.chart.canvas, 0, 0);
    } else {
      if (change === 'dirty') this.overlayDamage.include(this.chartDamage);
      this.overlayDamage.copy(ctx, this.chart.canvas);
    }
    this.overlayDamage.clear();
    ctx.setTransform(this.canvas.width / this.width, 0, 0, this.canvas.height / this.height, 0, 0);
    ctx.save();
    ctx.translate(this.offsetX, this.offsetY);
    ctx.beginPath();
    ctx.rect(0, 0, this.map.width * this.tileScale, this.map.height * this.tileScale);
    ctx.clip();
    this.drawCampaignOverlay();
    if (corners) {
      for (let i = 0; i < 4; i++) {
        const a = corners[i]!, b = corners[(i + 1) % 4]!;
        this.overlayDamage.line(this.offsetX + a.x * this.tileScale, this.offsetY + a.z * this.tileScale,
          this.offsetX + b.x * this.tileScale, this.offsetY + b.z * this.tileScale);
      }
      paintAtlasViewport(ctx, corners, this.tileScale, getScenePalette().minimap.frustumShadow);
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
    this.clearMarks();
    for (const layer of [this.chart, this.backdrop, this.paper, this.terrain]) layer.canvas.width = layer.canvas.height = 0;
    this.listeners.abort();
    this.observer.disconnect();
    this.unsubscribePalette();
  }
}
