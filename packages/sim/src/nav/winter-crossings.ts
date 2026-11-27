import { PassabilityDomain, type TerrainType } from '@empire/contracts';

export function terrainPassability(terrain: TerrainType | undefined): number {
  if (terrain === 'deep_water') return PassabilityDomain.WATER;
  if (terrain === 'shallow_water') return PassabilityDomain.SHALLOW;
  return PassabilityDomain.LAND;
}

export function isBridgeProp(defId: string): boolean {
  return defId === 'prop_bridge_wood' || defId === 'prop_bridge_stone';
}

/** Freeze shallows everywhere and deep tiles only in a water run <=3 tiles between banks. */
export function winterCrossings(
  terrain: readonly TerrainType[], width: number, height: number,
): { mask: Uint8Array; tiles: number[] } {
  const mask = new Uint8Array(width * height);
  const water = (tile: number) => terrain[tile] === 'deep_water' || terrain[tile] === 'shallow_water';
  for (let i = 0; i < mask.length; i++) if (terrain[i] === 'shallow_water') mask[i] = 1;
  const scan = (origin: number, length: number, stride: number): void => {
    for (let i = 0; i < length;) {
      if (!water(origin + i * stride)) { i++; continue; }
      const start = i++;
      while (i < length && water(origin + i * stride)) i++;
      if (start === 0 || i === length || i - start > 3) continue;
      for (let j = start; j < i; j++) mask[origin + j * stride] = 1;
    }
  };
  for (let y = 0; y < height; y++) scan(y * width, width, 1);
  for (let x = 0; x < width; x++) scan(x, height, width);
  const tiles: number[] = [];
  for (let i = 0; i < mask.length; i++) if (mask[i]) tiles.push(i);
  return { mask, tiles };
}
