import type { GamePreferences } from '../app/game-preferences.js';

export type GraphicsQuality = GamePreferences['graphicsQuality'];

export interface QualityProfile {
  /** Upper pixel-ratio cap (never supersamples above native DPR). */
  maxPixelRatio: number;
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
    shadowSize: 1536,
    shadowRadius: 2.3,
    shadowIntervalMs: 100,
    composer: true,
    msaa: false,
    ssao: false,
    bloom: false,
    grassScale: 0.42,
    motes: false,
    reflectionsIntervalSec: 0.25,
  },
  high: {
    maxPixelRatio: 1.25,
    shadowSize: 2560,
    shadowRadius: 3.1,
    shadowIntervalMs: 66,
    composer: true,
    msaa: true,
    ssao: true,
    bloom: true,
    grassScale: 1.0,
    motes: true,
    reflectionsIntervalSec: 1 / 8,
  },
  ultra: {
    maxPixelRatio: 2.0,
    shadowSize: 4096,
    shadowRadius: 3.2,
    shadowIntervalMs: 33,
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
  if (reliefTier === 1) {
    return {
      ...base,
      maxPixelRatio: Math.max(0.68, Math.round(base.maxPixelRatio * 0.86 * 100) / 100),
      shadowIntervalMs: base.shadowIntervalMs ? Math.round(base.shadowIntervalMs * 1.6) : 0,
      bloom: false,
      grassScale: Math.round(base.grassScale * 0.65 * 100) / 100,
      motes: false,
      reflectionsIntervalSec: base.reflectionsIntervalSec ? base.reflectionsIntervalSec * 1.8 : 0,
    };
  }
  return {
    ...base,
    maxPixelRatio: Math.max(0.62, Math.round(base.maxPixelRatio * 0.74 * 100) / 100),
    shadowIntervalMs: base.shadowIntervalMs ? Math.round(base.shadowIntervalMs * 2.3) : 0,
    msaa: false,
    ssao: false,
    bloom: false,
    grassScale: Math.round(base.grassScale * 0.32 * 100) / 100,
    motes: false,
    reflectionsIntervalSec: 0,
  };
}

/**
 * Hysteresis-guarded dynamic frame-time governor.
 * Smoothly relieves GPU load during sustained dips (< 29 FPS for 2.2s) and recovers
 * once headroom returns (> 54 FPS for 4.5s), eliminating embedded-browser stutter without flicker.
 */
export class PerfGovernor {
  private _tier: 0 | 1 | 2 = 0;
  private emaMs = 16.67;
  private warmupSec = 3.0;
  private slowSec = 0;
  private fastSec = 0;

  get tier(): 0 | 1 | 2 {
    return this._tier;
  }

  reset(): void {
    this._tier = 0;
    this.emaMs = 16.67;
    this.warmupSec = 3.0;
    this.slowSec = 0;
    this.fastSec = 0;
  }

  /** Feed real frame delta; returns true only when relief tier actually changes. */
  sample(dtSec: number, active: boolean): boolean {
    if (!active || dtSec <= 0 || dtSec > 0.14) return false;
    if (this.warmupSec > 0) {
      this.warmupSec -= dtSec;
      return false;
    }
    const ms = dtSec * 1000;
    this.emaMs = this.emaMs * 0.9 + ms * 0.1;

    if (this.emaMs > 34) {
      this.slowSec += dtSec;
      this.fastSec = 0;
      if (this.slowSec >= 2.2 && this._tier < 2) {
        this._tier = (this._tier + 1) as 0 | 1 | 2;
        this.slowSec = 0;
        this.warmupSec = 1.5;
        return true;
      }
    } else if (this.emaMs < 18.5) {
      this.fastSec += dtSec;
      this.slowSec = 0;
      if (this.fastSec >= 4.5 && this._tier > 0) {
        this._tier = (this._tier - 1) as 0 | 1 | 2;
        this.fastSec = 0;
        this.warmupSec = 2.0;
        return true;
      }
    } else {
      this.slowSec = Math.max(0, this.slowSec - dtSec * 0.5);
      this.fastSec = Math.max(0, this.fastSec - dtSec * 0.5);
    }
    return false;
  }
}
