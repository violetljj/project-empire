import type { GamePreferences } from '../app/game-preferences.js';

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

/** Inspect WebGL GPU renderer and basic device specs to pick a smooth first-launch preset. */
export function detectHardwareQuality(gl: WebGLRenderingContext | WebGL2RenderingContext): GraphicsQuality {
  let rendererStr = '';
  try {
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    if (dbg) {
      rendererStr = String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) ?? '');
    } else {
      rendererStr = String(gl.getParameter(gl.RENDERER) ?? '');
    }
  } catch {
    rendererStr = '';
  }

  if (/swiftshader|llvmpipe|softpipe|basic render driver|software|mesa offscreen/i.test(rendererStr)) {
    return 'low';
  }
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
    // DPR, MSAA, shadow size and composer topology belong to the manual preset.
    renderScale: base.composer ? (strong ? 0.74 : 0.86) : 1,
    shadowIntervalMs: Math.round(base.shadowIntervalMs * (strong ? 2.8 : 1.8)),
    ssao: false,
    bloom: false,
    grassScale: base.grassScale * (strong ? 0.2 : 0.55),
    motes: false,
    reflectionsIntervalSec: base.reflectionsIntervalSec * (strong ? 4 : 1.8),
  };
}

/** Observe only presented gameplay frames. Relief and recovery advance one tier at a time. */
export class PerfGovernor {
  private _tier: 0 | 1 | 2 = 0;
  private emaMs = 0;
  private spikeRate = 0;
  private consecutiveSpikes = 0;
  private settleSec = 0;
  private slowSec = 0;
  private fastSec = 0;

  get tier(): 0 | 1 | 2 {
    return this._tier;
  }

  reset(): void {
    this._tier = 0;
    this.emaMs = 0;
    this.spikeRate = 0;
    this.consecutiveSpikes = 0;
    this.settleSec = 0;
    this.slowSec = 0;
    this.fastSec = 0;
  }

  /** Feed real frame delta; returns true only when relief tier actually changes. */
  sample(dtSec: number, active: boolean): boolean {
    if (!active || !(dtSec > 0)) return false;
    const dt = Math.min(dtSec, 0.12);
    const ms = dt * 1000;
    const spike = ms > 40;
    if (this.emaMs === 0) this.emaMs = ms;
    this.emaMs += (ms - this.emaMs) * 0.1;
    // A frame-counted EMA estimates the proportion of spikes even if long and short frames alternate.
    this.spikeRate += (Number(spike) - this.spikeRate) / 24;
    this.consecutiveSpikes = spike ? this.consecutiveSpikes + 1 : 0;
    const underPressure = ms > 25 || this.emaMs > 25 || this.spikeRate > 0.18;
    this.slowSec = underPressure ? this.slowSec + dt : 0;
    this.fastSec = !spike && this.emaMs < 1000 / 58 ? this.fastSec + dt : 0;
    this.settleSec = Math.max(0, this.settleSec - dt);

    if (this._tier < 2 && this.settleSec === 0 && (this.slowSec >= 1.5 || this.consecutiveSpikes >= 3)) {
      this._tier = this._tier === 0 ? 1 : 2;
      this.settleSec = 0.75;
    } else if (this._tier > 0 && this.fastSec >= 8) {
      this._tier = this._tier === 2 ? 1 : 0;
    } else {
      return false;
    }
    this.consecutiveSpikes = 0;
    this.slowSec = 0;
    this.fastSec = 0;
    return true;
  }
}
