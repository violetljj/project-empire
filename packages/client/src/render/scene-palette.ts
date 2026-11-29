import * as THREE from 'three';

// Battlefield daylight is shared by both HUD themes and is the summer baseline for seasons.
export const daylightPalette = { sun: 0xffe3bc, sky: 0xb9c7d3, earth: 0x8b7863, rim: 0xbbc9d5 } as const;

/**
 * Runtime colour grade for the parts of the battlefield that frame the HUD:
 * backdrop wash, fog-of-war ink and the field-atlas paper. UI themes swap
 * palettes here; render modules subscribe so a switch applies without reload.
 * Presentation only — never read by the deterministic simulation.
 */
export interface ScenePalette {
  /** Radial backdrop wash: centre, mid, rim. */
  backdrop: readonly [string, string, string];
  /** Unknown-tile ink, cloud-low → cloud-high (output-space RGB 0..1). */
  fogInk: readonly [Vec3, Vec3];
  /** Remembered-but-unseen tint, dark → bright terrain. */
  fogDusk: readonly [Vec3, Vec3];
  minimap: {
    paper: string;
    unknown: Vec3Byte;
    memoryLift: Vec3Byte;
    outline: string;
    frustumShadow: string;
  };
}
type Vec3 = readonly [number, number, number];
type Vec3Byte = readonly [number, number, number];

export type ScenePaletteId = 'indigo' | 'obsidian';

export const SCENE_PALETTES: Record<ScenePaletteId, ScenePalette> = {
  indigo: {
    backdrop: ['#313e49', '#1d2834', '#0c111a'],
    fogInk: [[0.054, 0.071, 0.091], [0.114, 0.143, 0.169]],
    fogDusk: [[0.139, 0.163, 0.182], [0.446, 0.478, 0.503]],
    minimap: { paper: '#0b111e', unknown: [22, 29, 48], memoryLift: [22, 28, 46], outline: '#0b111e', frustumShadow: 'rgba(6,10,19,0.85)' },
  },
  obsidian: {
    backdrop: ['#3b3429', '#211d17', '#0d0b08'],
    fogInk: [[0.064, 0.058, 0.047], [0.132, 0.119, 0.097]],
    fogDusk: [[0.168, 0.153, 0.130], [0.494, 0.461, 0.408]],
    minimap: { paper: '#0f0c0a', unknown: [33, 27, 22], memoryLift: [32, 26, 20], outline: '#0f0c0a', frustumShadow: 'rgba(10,7,5,0.85)' },
  },
};

let current: ScenePalette = SCENE_PALETTES.indigo;
const listeners = new Set<(palette: ScenePalette) => void>();

/** Shared by every fog-aware material; mutating `.value` re-grades them all next frame. */
export const fogPaletteUniforms = {
  uFogInkA: { value: new THREE.Vector3(...current.fogInk[0]) },
  uFogInkB: { value: new THREE.Vector3(...current.fogInk[1]) },
  uFogDuskA: { value: new THREE.Vector3(...current.fogDusk[0]) },
  uFogDuskB: { value: new THREE.Vector3(...current.fogDusk[1]) },
  uFogTime: { value: 0 },
};

export function getScenePalette(): ScenePalette {
  return current;
}

export function setScenePalette(id: ScenePaletteId): void {
  current = SCENE_PALETTES[id];
  fogPaletteUniforms.uFogInkA.value.set(...current.fogInk[0]);
  fogPaletteUniforms.uFogInkB.value.set(...current.fogInk[1]);
  fogPaletteUniforms.uFogDuskA.value.set(...current.fogDusk[0]);
  fogPaletteUniforms.uFogDuskB.value.set(...current.fogDusk[1]);
  for (const listener of listeners) listener(current);
}

export function onScenePaletteChange(listener: (palette: ScenePalette) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
