import * as THREE from 'three';

// Battlefield daylight is shared by both HUD themes and is the summer baseline for seasons.
export const daylightPalette = { sun: 0xffe2bc, sky: 0xced6dc, earth: 0xa18d75, rim: 0xa9bcd8 } as const;

/**
 * Runtime colour grade for the parts of the battlefield that frame the HUD:
 * backdrop wash, fog-of-war ink and the field-atlas paper. UI themes swap
 * palettes here; render modules subscribe so a switch applies without reload.
 * Presentation only — never read by the deterministic simulation.
 */
export interface ScenePalette {
  /** Radial backdrop wash: centre, mid, rim. */
  backdrop: readonly [string, string, string];
  /** Cloud-sea ink shared by unknown tiles and the off-map sea: valley → billow body (output-space RGB 0..1). */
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
    backdrop: ['#868d93', '#6c7379', '#4b5157'],
    fogInk: [[0.265, 0.298, 0.335], [0.495, 0.500, 0.498]],
    fogDusk: [[0.139, 0.163, 0.182], [0.446, 0.478, 0.503]],
    minimap: { paper: '#0b111e', unknown: [22, 29, 48], memoryLift: [22, 28, 46], outline: '#0b111e', frustumShadow: 'rgba(6,10,19,0.85)' },
  },
  obsidian: {
    backdrop: ['#8c8780', '#726d66', '#4f4b46'],
    fogInk: [[0.290, 0.280, 0.262], [0.515, 0.500, 0.468]],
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
