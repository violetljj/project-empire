import type { MapDocument, MapTemplateDef } from '@empire/contracts';
import type { TerrainRig } from './terrain-builder.js';
import { Vector3 } from 'three';

export type Biome = MapTemplateDef['biome'];

export function isTreeResource(id: string): boolean {
  return id.endsWith('_tree') || id === 'bamboo_grove';
}

interface Landmarks { main: string; beside: string; bridge?: string }
const bamboo = 'prop_bamboo_bridge', lantern = 'prop_stone_lantern';
const ruins = 'prop_ancient_ruins', boulder = 'prop_rock_cluster';
const landmarks: Partial<Record<Biome, Landmarks>> = {
  east_asia_jiangnan: { main: 'prop_chinese_archway', beside: lantern, bridge: bamboo },
  japanese_sakura: { main: 'prop_torii_gate', beside: lantern, bridge: bamboo },
  european_valley: { main: ruins, beside: boulder, bridge: 'prop_stone_arch_bridge' },
  desert_oasis: { main: 'prop_desert_obelisk', beside: ruins },
  nordic_fjord: { main: 'prop_nordic_runestone', beside: boulder },
};
export function landmarksFor(biome?: Biome): Landmarks | undefined { return biome && landmarks[biome]; }

type Place = (id: string, x: number, z: number, yaw: number, scale: number, sink: number) => void;

/** Prefer the approach to an actual shrine, ford or caravan stop. Seeded tile order breaks ties. */
export function scatterLandmarks(biome: Biome, map: MapDocument, terrain: TerrainRig, order: Uint32Array,
  occupied: Set<number>, trees: ReadonlySet<number>, available: ReadonlyMap<string, unknown>, place: Place): void {
  const art = landmarksFor(biome);
  if (!art || !available.has(art.main)) return;
  const { width, height } = map, normal = new Vector3();
  const marks = new Uint8Array(width * height);
  const wet = (i: number) => map.terrain[i] === 'shallow_water' || map.terrain[i] === 'deep_water';
  const orientRoad = (i: number) => Number(map.terrain[i+1] === 'dirt') + Number(map.terrain[i-1] === 'dirt') >
    Number(map.terrain[i+width] === 'dirt') + Number(map.terrain[i-width] === 'dirt') ? Math.PI/2 : 0;
  for (const p of map.placements) {
    const feature = biome === 'desert_oasis' ? p.defId === 'trade_waystation' || p.defId === 'neutral_market'
      : p.defId === 'sacred_site' || p.defId === 'relic';
    if (!feature) continue;
    for (let z = Math.max(0,p.tileY-6); z <= Math.min(height-1,p.tileY+6); z++) {
      for (let x = Math.max(0,p.tileX-6); x <= Math.min(width-1,p.tileX+6); x++) {
        if ((x-p.tileX)**2 + (z-p.tileY)**2 <= 36) marks[z*width+x] = 1;
      }
    }
  }
  const gates = art.beside === lantern;
  const maxSites = Math.min(14, Math.max(3, Math.round(width*height / 1800)));
  const built: number[] = [];
  const drySite = (i: number) => !occupied.has(i) && !wet(i) &&
    terrain.getNormalAtWorld(i%width+.5,Math.floor(i/width)+.5,normal).y > .93;
  // Sakura crowns and bamboo fans extend past their trunk tile. Leave a clearing
  // around a gateway so both its beam and the road underneath read from either side.
  const clearApproach = (i: number) => {
    for (let dz = -2; dz <= 2; dz++) for (let dx = -2; dx <= 2; dx++) {
      if (dx*dx + dz*dz <= 5 && trees.has(i + dx + dz*width)) return false;
    }
    return true;
  };
  for (const priority of [2,1]) for (const i of order) {
    const x = i%width, z = Math.floor(i/width);
    if (x < 3 || z < 3 || x >= width-3 || z >= height-3 || occupied.has(i) || wet(i)) continue;
    const h = map.elevation[i]!;
    let coast = false, ridge = false, road = map.terrain[i] === 'dirt';
    for (const d of [1,-1,width,-width]) {
      coast ||= wet(i+d) || wet(i+2*d);
      ridge ||= h > map.elevation[i+d]!;
      road ||= map.terrain[i+d] === 'dirt';
    }
    let score = 0;
    switch (biome) {
      case 'east_asia_jiangnan': case 'japanese_sakura':
        score = road && (marks[i] || coast || h >= 2) ? 2 : Number(road || marks[i]); break;
      case 'european_valley': score = ridge && (road || marks[i]) ? 2 : Number(ridge || road); break;
      case 'desert_oasis': score = marks[i] ? 2 : Number(coast); break;
      case 'nordic_fjord': score = coast && (ridge || map.terrain[i] === 'snow') ? 2 : Number(road || coast); break;
    }
    if (score !== priority || !drySite(i) || (gates && !clearApproach(i)) || built.some(site =>
      (x-site%width)**2 + (z-Math.floor(site/width))**2 < 15**2)) continue;
    const yaw = gates ? orientRoad(i) : (i%19)*.29;
    place(art.main, x+.5,z+.5,yaw, gates ? .92 : .87, .025);
    // Keep the gateway open. Side lanterns mark the processional avenue.
    const offset = gates && yaw === Math.PI/2 ? width*2 : 2;
    if (available.has(art.beside)) for (const side of [-1,1]) {
      const j = i+side*offset;
      if (!drySite(j) || map.terrain[j] === 'dirt') continue;
      place(art.beside, j%width+.5,Math.floor(j/width)+.5,yaw, gates ? .71 : .69, .035);
      if (!gates) break;
    }
    built.push(i);
    if (built.length >= maxSites) return;
  }
}
