import type { GamePreferences } from '../app/game-preferences.js';
import { FogState } from '@empire/contracts';
import { Matrix4 } from 'three';
import type { EntityVisualNode } from './entity-visual-node.js';
import type { IsometricCameraRig } from './camera-rig.js';
import { shouldShowCombatHealthBar } from './combat-health-overlay.js';

export type GraphicsQuality = GamePreferences['graphicsQuality'];

export interface QualityProfile {
  /** Upper pixel-ratio cap (never supersamples above native DPR). */
  maxPixelRatio: number;
  /** Fraction of the allocated beauty target used before compositing to the full viewport. */
  renderScale: number;
  /** Shadow map resolution (0 disables shadows completely). */
  shadowSize: number;
  /** Soft shadow filter penumbra radius in shadow texels. */
  shadowRadius: number;
  /** Minimum interval between dynamic shadow-map refreshes while camera is stationary. */
  shadowIntervalMs: number;
  /** Enable offscreen HDR EffectComposer + color grading pass. */
  composer: boolean;
  /** Enable offscreen MSAA on the HDR beauty target. */
  msaa: boolean;
  /** Enable half-res screen-space contact AO pass. */
  ssao: boolean;
  /** Enable selective bloom pass for gold seams, lamps, and fire. */
  bloom: boolean;
  /** Fraction of instanced meadow grass tufts rendered (0 disables grass draw completely). */
  grassScale: number;
  /** Enable sunlit floating dust motes. */
  motes: boolean;
  /** Seconds between river bank reflection captures (0 disables reflections). */
  reflectionsIntervalSec: number;
}

export const QUALITY_PROFILES: Record<GraphicsQuality, Readonly<QualityProfile>> = {
  low: {
    maxPixelRatio: 0.78,
    renderScale: 1,
    shadowSize: 0,
    shadowRadius: 0,
    shadowIntervalMs: 0,
    composer: false,
    msaa: false,
    ssao: false,
    bloom: false,
    grassScale: 0,
    motes: false,
    reflectionsIntervalSec: 0,
  },
  medium: {
    maxPixelRatio: 1.0,
    renderScale: 1,
    shadowSize: 1536,
    shadowRadius: 2.3,
    shadowIntervalMs: 160,
    composer: true,
    msaa: false,
    ssao: false,
    bloom: false,
    grassScale: 0.42,
    motes: false,
    reflectionsIntervalSec: 0.25,
  },
  high: {
    maxPixelRatio: 1.0,
    renderScale: 1,
    shadowSize: 2048,
    shadowRadius: 3.1,
    shadowIntervalMs: 120,
    composer: true,
    msaa: true,
    ssao: true,
    bloom: true,
    grassScale: 1.0,
    motes: true,
    reflectionsIntervalSec: 1 / 8,
  },
  ultra: {
    maxPixelRatio: 1.5,
    renderScale: 1,
    shadowSize: 3072,
    shadowRadius: 3.2,
    shadowIntervalMs: 66,
    composer: true,
    msaa: true,
    ssao: true,
    bloom: true,
    grassScale: 1.0,
    motes: true,
    reflectionsIntervalSec: 1 / 12,
  },
};

export function readWebGlRenderer(gl: WebGLRenderingContext | WebGL2RenderingContext): string {
  try {
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    const model = dbg && gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL);
    return String(model || gl.getParameter(gl.RENDERER) || '');
  } catch {
    return '';
  }
}

const softwareRenderer = /swiftshader|llvmpipe|softpipe|basic render driver|software|mesa offscreen/i;

export function shortGpuName(renderer: string): string {
  if (softwareRenderer.test(renderer)) return '软件渲染';
  if (/\bIntel\b/i.test(renderer)) {
    const model = renderer.match(/\b(?:Arc(?:\s+[AB]\d{3}M?)?|Iris(?:\s+Xe)?|UHD|HD)\b/i)?.[0];
    return model ? `Intel ${model}` : 'Intel';
  }
  return renderer.match(/\b(?:RTX|GTX)\s+[A-Z]?\d{3,4}(?:\s+Ti)?\b|\b(?:RX\s+\d{3,4}|Apple M\d+|Adreno\s+\d+|Mali-[A-Z]\d+)\b/i)?.[0] ??
    renderer.match(/\b(?:NVIDIA|AMD|Radeon|Apple|Qualcomm|Mali|Adreno|PowerVR)\b/i)?.[0] ?? 'GPU 未公开';
}

/** Inspect WebGL GPU renderer and basic device specs to pick a smooth first-launch preset. */
export function detectHardwareQuality(gl: WebGLRenderingContext | WebGL2RenderingContext, rendererStr = readWebGlRenderer(gl)): GraphicsQuality {
  if (softwareRenderer.test(rendererStr)) return 'low';
  const clearlyDiscrete = /\b(rtx|gtx|rx\s*[4-9]\d{2,3}|arc\s*[ab]\d|radeon\s+pro|quadro|titan|apple\s+m[1-9])\b/i.test(rendererStr);
  if (clearlyDiscrete) return 'high';

  const integratedOrMobile = /\b(intel.*(hd|uhd|iris|graphics)|radeon\(tm\)\s+graphics|vega\s*[368]|mali-|adreno|powervr)\b/i.test(rendererStr);
  const cores = typeof navigator !== 'undefined' ? (navigator.hardwareConcurrency || 8) : 8;
  const mem = typeof navigator !== 'undefined'
    ? ((navigator as Navigator & { deviceMemory?: number }).deviceMemory ?? 8)
    : 8;

  if (integratedOrMobile || cores <= 4 || mem <= 4) return 'medium';
  return 'high';
}

/** Combine user-selected preset with dynamic relief tier (0 = full, 1 = mild, 2 = strong). */
export function resolveQualityProfile(quality: GraphicsQuality, reliefTier: 0 | 1 | 2): QualityProfile {
  const base = QUALITY_PROFILES[quality];
  if (reliefTier === 0) return { ...base };
  const strong = reliefTier === 2;
  return {
    ...base,
    // Keep native renderScale=1 across relief tiers so transient spikes never visibly blur the viewport.
    renderScale: 1,
    shadowIntervalMs: base.shadowSize && strong ? Math.max(350, base.shadowIntervalMs * 2.8) : Math.round(base.shadowIntervalMs * 1.8),
    ssao: false,
    bloom: false,
    grassScale: base.grassScale * (strong ? 0.2 : 0.55),
    motes: false,
    reflectionsIntervalSec: strong ? 0 : base.reflectionsIntervalSec * 1.8,
  };
}

/** Observe only presented gameplay frames. Relief and recovery advance one tier at a time. */
export class PerfGovernor {
  readonly readability = new BattleReadability();
  private _tier: 0 | 1 | 2 = 0;
  private emaMs = 0;
  private spikeRate = 0;
  private settleSec = 0;
  private slowSec = 0;
  private fastSec = 0;
  private windowFrames = 0;
  private worstFrameMs = 0;
  private slowTailWindows = 0;

  get tier(): 0 | 1 | 2 {
    return this._tier;
  }

  reset(): void {
    this._tier = 0;
    this.emaMs = 0;
    this.spikeRate = 0;
    this.settleSec = 0;
    this.slowSec = 0;
    this.fastSec = 0;
    this.windowFrames = this.worstFrameMs = this.slowTailWindows = 0;
  }

  /** Feed real frame delta; returns true only when relief tier actually changes. */
  sample(dtSec: number, active: boolean, visibleUnits = 0): boolean {
    if (!active || !(dtSec > 0) || !Number.isFinite(dtSec)) return false;
    const dt = dtSec;
    const ms = dt * 1000;
    const spike = ms > 40;
    // For exactly 100 presented frames the slowest one is the 1% low. Require two
    // consecutive weak windows so an isolated upload cannot trigger relief later.
    this.worstFrameMs = Math.max(this.worstFrameMs, ms);
    if (++this.windowFrames === 100) {
      this.slowTailWindows = this.worstFrameMs >= 50 ? this.slowTailWindows + 1 : 0;
      this.windowFrames = this.worstFrameMs = 0;
    }
    if (this.emaMs === 0) this.emaMs = ms;
    this.emaMs += (ms - this.emaMs) * 0.1;
    // A frame-counted EMA estimates the proportion of spikes even if long and short frames alternate.
    this.spikeRate += (Number(spike) - this.spikeRate) / 24;
    const underPressure = ms > 25 || (this.emaMs > 25 && this.spikeRate > 0.1) || this.spikeRate > 0.18 ||
      this.slowTailWindows >= 2 || (this._tier === 0 && visibleUnits > 240);
    this.slowSec = underPressure ? this.slowSec + Math.min(dt, .1) : 0;
    const canRecover = this._tier === 2 || visibleUnits < 216;
    this.fastSec = canRecover && !spike && this.slowTailWindows < 2 && this.emaMs < 1000 / 58 ? this.fastSec + dt : 0;
    this.settleSec = Math.max(0, this.settleSec - dt);

    if (this._tier < 2 && this.settleSec === 0 && (ms >= 200 || this.slowSec >= 0.4)) {
      this._tier = this._tier === 0 ? 1 : 2;
      this.settleSec = 0.75;
    } else if (this._tier > 0 && this.fastSec >= 8) {
      this._tier = this._tier === 2 ? 1 : 0;
    } else {
      return false;
    }
    // Judge the new tier on its own frames. A single burst must not pay for two relief steps.
    this.windowFrames = this.worstFrameMs = this.slowTailWindows = 0;
    this.slowSec = 0;
    this.fastSec = 0;
    return true;
  }
}

// Sample whole foreground frames. Only the open F9 drawer asks for a sorted copy.
const frameTimes = new Float64Array(256), sortedTimes = new Float64Array(frameTimes.length);
let frameCount = 0, cursor = 0, calls = 0, tris = 0, lastSnapshotMs = 0;

export function resetFrameDiagnostics(): void {
  frameCount = cursor = calls = tris = lastSnapshotMs = 0;
}

export function recordSnapshotDuration(ms: number): void { lastSnapshotMs = ms; }

export function recordPresentedFrame(ms: number, drawCalls: number, triangles: number): void {
  if (!(ms > 0) || !Number.isFinite(ms)) return;
  frameTimes[cursor] = ms;
  cursor = (cursor + 1) % frameTimes.length;
  frameCount = Math.min(frameCount + 1, frameTimes.length);
  calls = drawCalls;
  tris = triangles;
}

export function readPresentedWorkload() {
  return { drawCalls: calls, triangles: tris };
}

export function readFrameDiagnostics() {
  const times = sortedTimes.subarray(0, frameCount);
  times.set(frameTimes.subarray(0, frameCount));
  times.sort();
  const tailStart = frameCount - Math.ceil(frameCount * .01);
  let sum = 0, tail = 0;
  for (let i = 0; i < frameCount; i++) {
    sum += times[i]!;
    if (i >= tailStart) tail += times[i]!;
  }
  return { fps: sum ? 1000 * frameCount / sum : 0, lowFps: tail ? 1000 * (frameCount - tailStart) / tail : 0,
    spikeMs: times[frameCount - 1] ?? 0, drawCalls: calls, triangles: tris, snapshotMs: lastSnapshotMs };
}

/** For crowded smart-mode overlays, keep the most injured unit in each screen cell. */
export class BattleReadability {
  private readonly cells = new Map<number, EntityVisualNode>();
  private readonly result: EntityVisualNode[] = [];
  private readonly screen = { x: 0, y: 0 };
  private readonly clip = new Matrix4();
  private particles = Infinity;
  private dense = false;

  begin(visibleUnits: number): void {
    this.dense = visibleUnits >= 80;
    this.particles = this.dense ? 6 : Infinity;
  }

  emit(): boolean { return this.particles-- > 0; }

  overlays(nodes: Iterable<EntityVisualNode>, selected: ReadonlySet<number>, hovered: number | null,
    mode: GamePreferences['healthBars'], camera: IsometricCameraRig, rect: DOMRect): Iterable<EntityVisualNode> {
    if (!this.dense || mode !== 'smart') return nodes;
    this.cells.clear();
    this.result.length = 0;
    const cols = Math.ceil(rect.width / 30) + 2;
    // The orthographic projection has w=1. Project all smart bars with the
    // same two rows instead of two full Vector3 transforms per combatant.
    const view = camera.camera;
    const clip = view?.isOrthographicCamera ?
      this.clip.multiplyMatrices(view.projectionMatrix, view.matrixWorldInverse).elements : null;
    for (const node of nodes) {
      const e = node.entity;
      if (!node.root.visible || node.fog.state !== FogState.VISIBLE || e.kind === 'resource') continue;
      if (e.kind !== 'unit' || selected.has(e.id) || e.id === hovered || e.veteranRank || e.garrisonCount) {
        this.result.push(node);
        continue;
      }
      if (!shouldShowCombatHealthBar(e, mode, false)) continue;
      const position = node.root.position;
      let col: number, row: number;
      if (clip) {
        const { x, y, z } = position;
        col = Math.floor((1 + clip[0]*x + clip[4]*y + clip[8]*z + clip[12]) * rect.width / 60);
        row = Math.floor((1 - clip[1]*x - clip[5]*y - clip[9]*z - clip[13]) * rect.height / 26);
      } else {
        const p = camera.projectWorldToScreen(position, rect, this.screen);
        col = Math.floor((p.x - rect.left) / 30);
        row = Math.floor((p.y - rect.top) / 13);
      }
      const cell = col + cols * row;
      const prior = this.cells.get(cell)?.entity;
      if (!prior || e.hp * prior.maxHp < prior.hp * e.maxHp ||
          e.hp * prior.maxHp === prior.hp * e.maxHp && e.id < prior.id) this.cells.set(cell, node);
    }
    for (const node of this.cells.values()) this.result.push(node);
    return this.result;
  }
}
