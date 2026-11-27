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

const plain = inks({ grass: 0x6b7b44, meadow: 0x7c864b, dirt: 0x8f7553, rock: 0x777166,
  sand: 0xc2aa7c, shallow_water: 0xb3a984, deep_water: 0x739087, snow: 0xd8e1e8 }).ground;
const island = { ...plain, sand: new Color(0xe8d5ac), grass: new Color(0x738443),
  shallow_water: new Color(0xb4ceb5), deep_water: new Color(0x41748a) };
const crater = { ...plain, dirt: new Color(0xa3753b), rock: new Color(0x52453b),
  grass: new Color(0x777242), sand: new Color(0xad8658), shallow_water: new Color(0x8e7d62) };
const blackForest = { ...plain, grass: new Color(0x536645), meadow: new Color(0x798856),
  dirt: new Color(0x8b795b), rock: new Color(0x697066) };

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
