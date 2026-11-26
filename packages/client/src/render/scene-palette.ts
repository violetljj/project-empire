import * as THREE from 'three';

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
    backdrop: ['#2a3654', '#18213a', '#080c17'],
    fogInk: [[0.058, 0.072, 0.118], [0.112, 0.134, 0.2]],
    fogDusk: [[0.12, 0.14, 0.205], [0.43, 0.45, 0.52]],
    minimap: { paper: '#0b111e', unknown: [22, 29, 48], memoryLift: [22, 28, 46], outline: '#0b111e', frustumShadow: 'rgba(6,10,19,0.85)' },
  },
  obsidian: {
    backdrop: ['#3a2e23', '#1c1611', '#080605'],
    fogInk: [[0.07, 0.058, 0.048], [0.135, 0.113, 0.092]],
    fogDusk: [[0.17, 0.142, 0.115], [0.5, 0.46, 0.4]],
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
