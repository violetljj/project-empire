import { Color } from 'three';
import type { MapTemplateDef, TerrainType } from '@empire/contracts';

type Biome = MapTemplateDef['biome'];
type Ground = Record<TerrainType, Color>;
type Chart = Record<TerrainType, readonly [number, number, number]>;

// The atlas keeps these sRGB inks. Three converts the same swatches to linear
// pigment for the terrain lighting, so the chart and the field agree on shores.
function inks(swatches: Record<TerrainType, number>) {
  const ground = {} as Ground, chart = {} as Chart;
  for (const terrain of Object.keys(swatches) as TerrainType[]) {
    const hex = swatches[terrain];
    ground[terrain] = new Color(hex);
    chart[terrain] = [hex >> 16, (hex >> 8) & 255, hex & 255];
  }
  return { ground, chart };
}

const plain = inks({ grass: 0x7d8c47, meadow: 0x8f984e, dirt: 0x9c7b50, rock: 0x7d7669,
  sand: 0xc7ad7c, shallow_water: 0xb9ae85, deep_water: 0x7a978d, snow: 0xdbe4ea }).ground;
const island = { ...plain, sand: new Color(0xf1ddb2), grass: new Color(0x859546),
  shallow_water: new Color(0xbdd6bc), deep_water: new Color(0x447b92) };
const crater = { ...plain, dirt: new Color(0xb07c39), rock: new Color(0x514339),
  grass: new Color(0x837c43), sand: new Color(0xb78c58), shallow_water: new Color(0x938063) };
const blackForest = { ...plain, grass: new Color(0x596e49), meadow: new Color(0x87965e),
  dirt: new Color(0x978361), rock: new Color(0x6d7469) };

const cultures: Partial<Record<Biome, ReturnType<typeof inks>>> = {
  east_asia_jiangnan: inks({
    grass: 0x7caa8e, meadow: 0xadc291, dirt: 0xa4967a, rock: 0x81948e,
    sand: 0xc9c6a9, snow: 0xdde6df, shallow_water: 0x88bf96, deep_water: 0x317e59,
  }),
  japanese_sakura: inks({
    grass: 0x759459, meadow: 0xb3a594, dirt: 0xa88d79, rock: 0x9a969a,
    sand: 0xd6c6b7, snow: 0xeee8e9, shallow_water: 0xa3c7bd, deep_water: 0x558a99,
  }),
  european_valley: inks({
    grass: 0x4b855c, meadow: 0x90a867, dirt: 0x9b866b, rock: 0xa4a9aa,
    sand: 0xcbc0a4, snow: 0xdde5ee, shallow_water: 0x75aab9, deep_water: 0x305e8a,
  }),
  desert_oasis: inks({
    grass: 0x87974e, meadow: 0xa3af63, dirt: 0xb97b43, rock: 0xaa7050,
    sand: 0xe7bc76, snow: 0xe8dfcf, shallow_water: 0x79ccbc, deep_water: 0x268e84,
  }),
  nordic_fjord: inks({
    grass: 0x617f72, meadow: 0x88a18e, dirt: 0x92877d, rock: 0x79878c,
    sand: 0xbbb9a7, snow: 0xdce8f4, shallow_water: 0x83aab8, deep_water: 0x28496e,
  }),
};

export function culturalPalette(biome?: Biome) {
  return biome === undefined ? undefined : cultures[biome];
}

export function groundPigments(templateId: string, biome?: Biome): Ground {
  return culturalPalette(biome)?.ground ?? (biome === 'archipelago' ? island :
    biome === 'mineral_crater' ? crater : templateId === 'black_forest_maze' ? blackForest : plain);
}

// Light and dark ends are in linear space; a shallow bed reflects more light
// than the deep channel. Existing maps retain their original water pigments.
export function waterPigments(biome?: Biome) {
  const local = culturalPalette(biome)?.ground;
  if (local) {
    const shallow = local.shallow_water, deep = local.deep_water;
    return [shallow.clone().multiplyScalar(.67), shallow.clone().multiplyScalar(1.35),
      deep.clone().multiplyScalar(.70), deep.clone().multiplyScalar(1.32)];
  }
  if (biome === 'archipelago')
    return [new Color(.12,.41,.38), new Color(.54,.67,.48), new Color(.012,.086,.205), new Color(.026,.174,.252)];
  if (biome === 'mineral_crater')
    return [new Color(.11,.13,.095), new Color(.37,.29,.18), new Color(.043,.077,.083), new Color(.073,.123,.119)];
  return [new Color(.107,.223,.153), new Color(.35,.407,.241), new Color(.017,.115,.140), new Color(.029,.173,.176)];
}
