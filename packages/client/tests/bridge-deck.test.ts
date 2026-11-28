import * as THREE from 'three';
import { expect, it, vi } from 'vitest';
import { FogState, type MapBridge, type MapDocument } from '@empire/contracts';
import { MapScenery } from '../src/render/map-scenery.js';
import { RiverReflections } from '../src/render/river-reflections.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { SeasonVisuals } from '../src/render/season-visuals.js';
import { IsometricCameraRig } from '../src/render/camera-rig.js';
import type { BattleLighting } from '../src/render/battle-lighting.js';
import { buildTerrainRig } from '../src/render/terrain-builder.js';

const bridge: MapBridge = { id: 'canal', style: 'stone', startTileX: 11, startTileY: 15,
  endTileX: 20, endTileY: 15, widthTiles: 2, deckHeightOffset: .58 };

function river(crossing: MapBridge): MapDocument {
  const acrossX = crossing.startTileY === crossing.endTileY;
  const terrain = Array.from({ length: 32*32 }, (_, i) => {
    const across = acrossX ? i%32 : Math.floor(i/32);
    return across >= 12 && across <= 19 ? 'deep_water' : 'dirt';
  });
  return { formatVersion: 1, id: 'river', name: 'River', templateId: 'open_plains', seed: 3,
    width: 32, height: 32, terrain, elevation: terrain.map(t => t === 'dirt' ? 1 : 0),
    bridges: [crossing], placements: [], triggers: [], playerStarts: [] };
}

it('raises both lanes to the crown, joins both banks and keeps the bed and water below the road', () => {
  const map = river(bridge), terrain = buildTerrainRig(map), plain = buildTerrainRig({ ...map, bridges: undefined });
  try {
    for (const z of [15.1,16.9]) {
      const a = plain.getHeightAtWorld(11.5,z), b = plain.getHeightAtWorld(20.5,z);
      expect(terrain.getHeightAtWorld(11.5,z)).toBe(a);
      expect(terrain.getHeightAtWorld(20.5,z)).toBe(b);
      expect(terrain.getHeightAtWorld(16,z)).toBeCloseTo((a+b)/2+bridge.deckHeightOffset,7);
      expect(terrain.getWaterHeightAtWorld(16,z)).toBe(plain.getWaterHeightAtWorld(16,z));
      expect(terrain.getNormalAtWorld(14,z).x).toBeLessThan(0);
    }
    expect(terrain.getHeightAtWorld(16,17.01)).toBe(plain.getHeightAtWorld(16,17.01));
  } finally { terrain.dispose(); plain.dispose(); }
});

it.each(['authored', 'plank gap', 'missing'] as const)('fits actual visible %s bays to a north–south crossing', mode => {
  const wood = mode === 'plank gap';
  const map = river({ ...bridge, style: wood ? 'wood' : 'stone', startTileX: 15,endTileX: 15,startTileY: 20,endTileY: 11 });
  const rig = buildTerrainRig(map), scene = new THREE.Scene();
  const fog = new SceneryFog(rig.fogTexture,32,32,rig.fullyVisible), reflections = new RiverReflections(map,rig);
  const model = new THREE.Group(), material = new THREE.MeshStandardMaterial(), boards: THREE.BufferGeometry[] = [];
  model.userData = { bridgeDeckLength: 2, bridgeDeckWidth: 1, bridgeDeckBase: .2, bridgeDeckRise: .1 };
  for (const x of wood ? [-.55,.55] : [0]) {
    const raw = new THREE.BoxGeometry(wood ? .9 : 2,.1,1,16,1,1).translate(x,0,0), p = raw.getAttribute('position');
    for (let i=0;i<p.count;i++) p.setY(i,p.getY(i)+.15+.1*(1-p.getX(i)**2));
    boards.push(raw); model.add(new THREE.Mesh(raw,material));
  }
  const scenery = new MapScenery(scene,map,{ getTexture: () => undefined,
    createPropVisual: id => mode !== 'missing' && id === (wood ? 'prop_bridge_wood' : 'prop_stone_arch_bridge') ? model : null
  },rig,fog,reflections);
  try {
    const grid = new Uint8Array(32*32).fill(FogState.VISIBLE);
    scenery.update(grid,new THREE.Frustum(),1); scene.updateMatrixWorld(true);
    const bays: THREE.Object3D[] = [];
    scene.traverse(o => { if (o.name.startsWith('bridge/canal/') && o.visible) bays.push(o); });
    const ray = new THREE.Raycaster(), origin = new THREE.Vector3(), down = new THREE.Vector3(0,-1,0);
    for (const z of [11.55,13.9,15.95,17.75,20.45]) {
      ray.set(origin.set(16,5,z),down);
      const hit = ray.intersectObjects(bays,false)[0];
      expect(hit, `deck missing at ${z}`).toBeDefined();
      expect(Math.abs(hit!.point.y-rig.getHeightAtWorld(16,z))).toBeLessThan(.035);
    }
    ray.set(origin.set(16,5,10.5),down);
    expect(ray.intersectObjects(bays,false)).toHaveLength(0);
  } finally { scenery.dispose(); reflections.dispose(); fog.dispose(); rig.dispose(); boards.forEach(b => b.dispose()); material.dispose(); }
});

it('keeps both bridge lanes clear of winter grounding while the neighboring ford freezes', () => {
  const map = river(bridge);
  const ford = 14*map.width+16, firstLane = ford+map.width, secondLane = firstLane+map.width;
  for (const tile of [ford,firstLane,secondLane]) map.terrain[tile] = 'shallow_water';
  const rig = buildTerrainRig(map);
  const seasons = new SeasonVisuals(new THREE.Scene(), { tintDaylight() {} } as BattleLighting,rig,map);
  vi.stubGlobal('devicePixelRatio',1);
  try {
    seasons.sync({ season: 'winter', seasonProgress: 0, waterFrozen: true });
    seasons.frame(2,new IsometricCameraRig(32,32,1024,768));
    expect(seasons.iceCover).toBe(1);
    expect(seasons.isIceTile(ford)).toBe(true);
    expect(seasons.isIceTile(firstLane)).toBe(false);
    expect(seasons.isIceTile(secondLane)).toBe(false);
  } finally { seasons.dispose(); rig.dispose(); vi.unstubAllGlobals(); }
});
