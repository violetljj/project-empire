import * as THREE from 'three';
import { bridgeTileBounds, type MapBridge, type MapDocument, type TerrainType } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import { isModelMesh } from '../assets/model-nodes.js';
import type { TerrainRig } from './terrain-builder.js';
import type { NaturalGround } from './natural-ground.js';
import type { FogSubject, SceneryFog } from './scenery-fog.js';
import type { RiverReflections } from './river-reflections.js';
import { buildRiverbankProps } from './riverbank-props.js';
import { SceneryInstances } from './scenery-instances.js';
import { groundPropPose, SceneryGrounding, type GroundPoseOptions } from './scenery-grounding.js';
import { isTreeResource, landmarksFor, scatterLandmarks, type Biome } from './cultural-scenery.js';

const flowers = 'prop_flowers_grass', rocks = 'prop_rock_cluster';
const wood = 'prop_bridge_wood', stone = 'prop_stone_arch_bridge', marker = 'prop_waystone_milestone';
const bridgeModels = { stone, wood, east_asia: 'prop_bamboo_bridge' };
const ruins = 'prop_ancient_ruins', outcrop = 'prop_cliff_outcrop', hedge = 'prop_hedgerow_bush';
const sides = [[1, 0], [-1, 0], [0, 1], [0, -1]] as const;
const wet = (kind: TerrainType | undefined) => kind === 'shallow_water' || kind === 'deep_water';
const grass = (kind: TerrainType | undefined) => kind === 'meadow' || kind === 'grass';
const hashAt = (x: number, z: number, seed: number) => Math.imul(x * 73856093 ^ z * 19349663 ^ seed, 0x27d4eb2d) >>> 0;

interface Prop {
  template: THREE.Group;
  size: THREE.Vector3;
  poses: THREE.Matrix4[];
}
type BridgeProfile = { bridgeDeckWidth: number; bridgeDeckLength: number; bridgeDeckBase: number; bridgeDeckRise: number };
interface Ford {
  tile: number;
  x: number;
  z: number;
  acrossX: boolean;
  span: number;
  landing: number;
  slope: number;
  road: number;
  hash: number;
}

export class MapScenery {
  private readonly group = new THREE.Group();
  private readonly batches: SceneryInstances[] = [];
  private readonly bank: ReturnType<typeof buildRiverbankProps>;
  private readonly grounding: SceneryGrounding;
  private readonly reflectors: FogSubject[] = [];
  private readonly bridgeResources: Array<THREE.BufferGeometry | THREE.Material> = [];
  private fogVersion = -1;

  constructor(scene: THREE.Scene, map: MapDocument, assets: Pick<AssetManager, 'createPropVisual' | 'getTexture'>, terrain: TerrainRig,
    private readonly fog: SceneryFog, private readonly reflections: RiverReflections, biome?: Biome, ground?: NaturalGround) {
    this.group.name = 'Map scenery';
    scene.add(this.group);
    this.grounding = new SceneryGrounding(terrain, map, biome, assets.getTexture('cliff_rock'));
    const props = new Map<string, Prop>();
    const culture = landmarksFor(biome);
    const ids = new Set([wood, stone, marker, ruins, outcrop, hedge, flowers, rocks]);
    for (const bridge of map.bridges ?? []) ids.add(bridgeModels[bridge.style]);
    if (culture) {
      ids.add(culture.main); ids.add(culture.beside);
      if (culture.bridge) ids.add(culture.bridge);
    }
    for (const id of ids) {
      const template = assets.createPropVisual(id);
      if (!template) continue;
      const size = new THREE.Box3().setFromObject(template).getSize(new THREE.Vector3());
      props.set(id, { template, size, poses: [] });
    }
    const occupied = scatter(map, terrain, props, biome);
    for (const bridge of map.bridges ?? []) {
      const model = props.get(bridgeModels[bridge.style])?.template;
      assembleBridge(bridge, model, terrain, props, this.bridgeResources);
    }
    this.bank = buildRiverbankProps(map, terrain, occupied);
    this.group.add(this.bank.group);
    for (const [id, { template, poses, size }] of props) {
      if (!poses.length) continue;
      this.batches.push(new SceneryInstances(this.group, id, template, poses, map.width, fog, id !== flowers, this.grounding));
      if (id === flowers) continue;
      // The water pass projects individual bank silhouettes. Only potential riverbank
      // sources need a lightweight proxy; none of these clones enter the beauty scene.
      for (const matrix of poses) {
        ground?.prop(id,matrix,size);
        const x = Math.floor(matrix.elements[12]!), z = Math.floor(matrix.elements[14]!);
        if (!nearWater(map, x, z)) continue;
        const proxy = new THREE.Group();
        proxy.matrix.copy(matrix);
        proxy.matrixAutoUpdate = false;
        proxy.add(template.clone());
        const subject = fog.track(proxy, z * map.width + x);
        this.reflectors.push(subject);
        reflections.track(subject);
      }
    }
  }

  update(grid: Uint8Array, frustum: THREE.Frustum, fogRevision: number): void {
    for (const batch of this.batches) batch.update(grid, frustum);
    if (this.fogVersion === fogRevision) return;
    this.fogVersion = fogRevision;
    for (const subject of this.reflectors) this.fog.update(subject, grid);
    this.bank.updateFog(grid);
  }

  dispose(): void {
    for (const subject of this.reflectors) this.reflections.untrack(subject);
    for (const batch of this.batches) batch.dispose();
    for (const resource of this.bridgeResources) resource.dispose();
    this.grounding.dispose();
    this.bank.dispose();
    this.group.removeFromParent();
  }
}

function nearWater(map: MapDocument, x: number, z: number): boolean {
  for (let row = Math.max(0, z - 7); row <= Math.min(map.height - 1, z + 7); row++) {
    for (let col = Math.max(0, x - 7); col <= Math.min(map.width - 1, x + 7); col++) {
      if (wet(map.terrain[row * map.width + col])) return true;
    }
  }
  return false;
}

/** Keep the stone courses, posts and UV scale of a full bay. Cut only the two
 * outside ends, where the masonry meets the banks, using linear edge interpolation. */
function cutAtBank(geo: THREE.BufferGeometry, lo: number, hi: number, landings: number[]): THREE.BufferGeometry {
  geo.computeBoundingBox();
  if (!landings.length && geo.boundingBox!.min.x >= lo-.0001 && geo.boundingBox!.max.x <= hi+.0001) return geo;
  const attrs = Object.entries(geo.attributes), pos = geo.getAttribute('position');
  const streams = attrs.map(() => [] as number[]), result = new THREE.BufferGeometry();
  const edges = [lo,...landings,hi];
  const groups = geo.groups.length ? geo.groups : [{ start: 0, count: geo.index?.count ?? pos.count, materialIndex: 0 }];
  for (const group of groups) {
    const start = streams[0]!.length / attrs[0]![1].itemSize;
    for (let j = group.start; j < group.start+group.count; j += 3) {
      const ids = [0,1,2].map(k => geo.index?.getX(j+k) ?? j+k);
      const xs = ids.map(i => pos.getX(i));
      const leftmost = Math.min(...xs), rightmost = Math.max(...xs);
      if (rightmost < lo || leftmost > hi) continue;
      if (leftmost >= lo && rightmost <= hi && !landings.some(edge => leftmost < edge && rightmost > edge)) {
        for (const [n,[,attr]] of attrs.entries()) for (const id of ids) {
          for (let c=0; c<attr.itemSize; c++) streams[n]!.push(attr.getComponent(id,c));
        }
        continue;
      }
      const x = (v: THREE.Vector3) => v.x*xs[0]! + v.y*xs[1]! + v.z*xs[2]!;
      for (let band=1;band<edges.length;band++) {
        const left = edges[band-1]!, right = edges[band]!;
        if (rightmost <= left || leftmost >= right) continue;
        let polygon = [new THREE.Vector3(1,0,0), new THREE.Vector3(0,1,0), new THREE.Vector3(0,0,1)];
        for (const [edge, sign] of [[left,1],[right,-1]] as const) {
          const clipped: THREE.Vector3[] = [];
          for (let k = 0; k < polygon.length; k++) {
            const a = polygon[k]!, b = polygon[(k+1)%polygon.length]!;
            const da = sign*(x(a)-edge), db = sign*(x(b)-edge);
            if (da >= 0) clipped.push(a);
            if (da*db < 0) clipped.push(a.clone().lerp(b,da/(da-db)));
          }
          polygon = clipped;
        }
        for (let k=1; k+1<polygon.length; k++) for (const v of [polygon[0]!,polygon[k]!,polygon[k+1]!]) {
          for (const [n,[,attr]] of attrs.entries()) for (let c=0; c<attr.itemSize; c++) {
            streams[n]!.push(v.x*attr.getComponent(ids[0]!,c) + v.y*attr.getComponent(ids[1]!,c) + v.z*attr.getComponent(ids[2]!,c));
          }
        }
      }
    }
    if (geo.groups.length) result.addGroup(start, streams[0]!.length/attrs[0]![1].itemSize-start, group.materialIndex);
  }
  for (const [n,[key,attr]] of attrs.entries()) result.setAttribute(key, new THREE.Float32BufferAttribute(streams[n]!,attr.itemSize));
  geo.dispose();
  return result;
}

function fallbackBridge(style: MapBridge['style'], owned: Array<THREE.BufferGeometry | THREE.Material>) {
  const group = new THREE.Group(), deck = new THREE.MeshStandardMaterial({ color: style === 'wood' ? 0x946f4c : 0x93938b });
  const trim = new THREE.MeshStandardMaterial({ color: style === 'east_asia' ? 0x914f38 : style === 'wood' ? 0x664d37 : 0x797b78 });
  owned.push(deck, trim);
  const box = (x: number,y: number,z: number,w: number,h: number,d: number,mat: THREE.Material) => {
    const geo = new THREE.BoxGeometry(w,h,d, Math.max(1,Math.ceil(w*3)),1,1);
    owned.push(geo);
    const mesh = new THREE.Mesh(geo,mat);
    mesh.castShadow = mesh.receiveShadow = true; mesh.position.set(x,y,z); group.add(mesh);
  };
  box(0,.38,0, 2,.16,1.2, deck);
  for (const z of [-.56,.56]) box(0,.69,z, 2,.12,.08,trim);
  for (const x of [-.94,.94]) for (const z of [-.56,.56]) box(x,.39,z, .11,.78,.1,trim);
  group.userData = { bridgeDeckWidth: 1.04, bridgeDeckLength: 2, bridgeDeckBase: .46, bridgeDeckRise: 0 };
  return group;
}

function assembleBridge(bridge: MapBridge, source: THREE.Group | undefined, terrain: TerrainRig,
  props: Map<string, Prop>, owned: Array<THREE.BufferGeometry | THREE.Material>): void {
  // Production GLBs carry the walkable width and centerline equation in glTF extras.
  // Old cultural placeholders have arbitrary dimensions; use a calibrated low-detail bay until the GLB is available.
  let profile: BridgeProfile | undefined;
  source?.traverse(node => { if (typeof node.userData.bridgeDeckWidth === 'number') profile = node.userData as BridgeProfile; });
  if (!source || !profile) { source = fallbackBridge(bridge.style, owned); profile = source.userData as BridgeProfile; }
  const { bridgeDeckWidth: width, bridgeDeckLength: length, bridgeDeckBase: base, bridgeDeckRise: rise } = profile;
  const acrossX = bridge.startTileY === bridge.endTileY;
  const { minX, minY, maxX, maxY } = bridgeTileBounds(bridge);
  const first = acrossX ? minX : minY, last = (acrossX ? maxX : maxY) + 1;
  const transverse = acrossX ? (minY+maxY+1)/2 : (minX+maxX+1)/2;
  const scale = bridge.widthTiles / width, bayLength = length * scale;
  const count = Math.ceil((last-first)/bayLength);
  source.updateMatrixWorld(true);
  const size = new THREE.Box3().setFromObject(source).getSize(new THREE.Vector3());
  const slopes = new Map<number, THREE.Vector3>(), n = new THREE.Vector3();
  const underlay = bridge.style === 'wood' ? new THREE.MeshStandardMaterial({ color: 0x443326, roughness: 1 }) : undefined;
  if (underlay) owned.push(underlay);
  // Retain the actual outer abutments when the crossing is a fractional number
  // of bays. The two short bank pieces come from the land-facing ends of the GLB.
  const cap = count*bayLength-(last-first) > .05 ? Math.min(bayLength*.12,(last-first)*.18) : 0;
  const sections = Array.from({ length: count }, (_, i) => {
    const center = (first+last)/2 + (i+.5-count/2)*bayLength;
    return { center, from: Math.max(first+cap,center-bayLength/2), to: Math.min(last-cap,center+bayLength/2) };
  });
  if (cap) sections.push({center:first+bayLength/2,from:first,to:first+cap},
    {center:last-bayLength/2,from:last-cap,to:last});
  for (const [i,{center,from,to}] of sections.entries()) {
    if (to <= from) continue;
    const section = new THREE.Group(), offset = (from+to)/2;
    const cx = acrossX ? offset : transverse, cz = acrossX ? transverse : offset;
    const landings = [first+.5,last-.5].filter(q => q>from && q<to).map(q => q-center);
    source.traverse(part => {
      if (!isModelMesh(part)) return;
      let geo = part.geometry.clone().applyMatrix4(part.matrixWorld);
      if (size.z > size.x) geo.rotateY(Math.PI/2);
      geo.scale(scale, scale, scale);
      geo = cutAtBank(geo,from-center,to-center,landings);
      const p = geo.getAttribute('position'), normals = geo.getAttribute('normal');
      if (!p.count) { geo.dispose(); return; }
      for (let j=0; j<p.count; j++) {
        const along = p.getX(j), cross = p.getZ(j), t = THREE.MathUtils.clamp(.5+along/bayLength,0,1);
        const x = acrossX ? center+along : transverse-cross, z = acrossX ? transverse+cross : center+along;
        // The outer rail and pier caps can overhang a navigable lane. Sample the
        // edge of the road beneath them, never the riverbed on the neighboring tile.
        const wx = THREE.MathUtils.clamp(x,minX,maxX+.99999), wz = THREE.MathUtils.clamp(z,minY,maxY+.99999);
        const road = terrain.getHeightAtWorld(wx,wz);
        p.setXYZ(j,x-cx,road + p.getY(j) - scale*(base+4*t*(1-t)*rise),z-cz);
        if (normals) {
          // Transform the original sculpted normal by the inverse transpose of
          // the vertical bend; averaging split Draco vertices would facet the bevels.
          const key = Math.floor(wx*8)+4096*Math.floor(wz*8);
          let s = slopes.get(key);
          if (!s) { s = terrain.getNormalAtWorld(wx,wz); slopes.set(key,s); }
          const up = normals.getY(j), dx = acrossX ? s.x : s.z, dz = acrossX ? s.z : -s.x;
          const nx = normals.getX(j)+up*(dx/s.y+4*rise/length*(1-2*t)), nz = normals.getZ(j)+up*dz/s.y;
          n.set(acrossX ? nx : -nz, up, acrossX ? nz : nx).normalize();
          normals.setXYZ(j,n.x,n.y,n.z);
        }
      }
      geo.deleteAttribute('tangent'); geo.computeBoundingSphere(); geo.computeBoundingBox();
      owned.push(geo);
      const mesh = new THREE.Mesh(geo, part.material); mesh.castShadow = mesh.receiveShadow = true; section.add(mesh);
    });
    if (underlay) {
      // A dark subfloor closes the millimetre gaps between the authored oak
      // planks, without covering their bevels, wood grain or forged fasteners.
      const floor = new THREE.PlaneGeometry(to-from,bridge.widthTiles,Math.ceil((to-from)*8),bridge.widthTiles*2);
      floor.rotateX(-Math.PI/2);
      if (!acrossX) floor.rotateY(-Math.PI/2);
      const p = floor.getAttribute('position');
      for (let j=0;j<p.count;j++) {
        const x = THREE.MathUtils.clamp(cx+p.getX(j),minX,maxX+.99999), z = THREE.MathUtils.clamp(cz+p.getZ(j),minY,maxY+.99999);
        p.setY(j,terrain.getHeightAtWorld(x,z)-.018);
      }
      floor.computeVertexNormals(); owned.push(floor); section.add(new THREE.Mesh(floor,underlay));
    }
    const box = new THREE.Box3().setFromObject(section);
    props.set(`bridge/${bridge.id}/${i}`, { template: section, size: box.getSize(new THREE.Vector3()),
      poses: [new THREE.Matrix4().makeTranslation(cx,0,cz)] });
  }
}

function scatter(map: MapDocument, terrain: TerrainRig, props: Map<string, Prop>, biome?: Biome): Set<number> {
  const { width, height, placements, elevation, seed } = map;
  const area = width * height;
  const occupied = new Set<number>();
  const plots = new THREE.Object3D(), normal = new THREE.Vector3();
  const trees = new Set<number>(), shrines: number[] = [];
  const inside = (x: number, z: number, pad = 0) => x >= pad && z >= pad && x < width - pad && z < height - pad;
  const reserve = (x: number, z: number, r: number, cells = occupied) => {
    for (let row = Math.max(0, z-r); row <= Math.min(height-1, z+r); row++) {
      for (let col = Math.max(0, x-r); col <= Math.min(width-1, x+r); col++) cells.add(row*width+col);
    }
  };
  for (const p of placements) {
    const index = p.tileY * width + p.tileX;
    occupied.add(index);
    if (isTreeResource(p.defId)) trees.add(index);
    if (p.defId === 'sacred_site' || p.defId === 'relic') {
      shrines.push(index);
      reserve(p.tileX, p.tileY, p.defId === 'sacred_site' ? 2 : 1);
    }
  }
  for (const start of map.playerStarts) reserve(start.tileX, start.tileY, 4);

  const place = (id: string, x: number, z: number, angle: number, scale = 1, sink = 0, onSlope = false, extra?: GroundPoseOptions): boolean => {
    const prop = props.get(id);
    if (!prop) return false;
    const isRock = id === outcrop || id === rocks;
    const isFlower = id === flowers;
    const pose = groundPropPose(map, terrain, prop.size, x, z, angle, scale, {
      // Bury the narrow lower undercut bevel of boulder meshes so their widest mass emerges solidly from the earth.
      sink: Math.max(sink, isRock ? 0.18 : isFlower ? 0.025 : 0.03),
      embed: isRock ? 0.14 : isFlower ? 0.02 : 0.04,
      minNormalY: isRock ? 0.89 : isFlower ? 0.90 : 0.88,
      maxRelief: isRock ? 0.34 * scale : isFlower ? 0.24 : 0.38,
      maxSinkFraction: isRock ? 0.48 : 0.36,
      conformSlope: onSlope ? (isRock ? 0.72 : 0.55) : isFlower ? 0.72 : 0.0,
      ...extra,
    });
    if (!pose) return false;
    prop.poses.push(pose);
    occupied.add(Math.floor(z) * width + Math.floor(x));
    return true;
  };

  const culture = landmarksFor(biome);
  const bridge = culture?.bridge ? props.get(culture.bridge) : undefined;
  if (map.bridges) {
    for (const crossing of map.bridges) {
      const { minX, minY, maxX, maxY } = bridgeTileBounds(crossing);
      for (let row = minY; row <= maxY; row++) for (let col = minX; col <= maxX; col++) occupied.add(row*width+col);
    }
  } else if (bridge || props.has(stone) || props.has(wood)) {
    const fords = findFords(map, terrain, biome);
    const limit = THREE.MathUtils.clamp(Math.round(Math.sqrt(area) / 17), 4, 12);
    const used: Ford[] = [];
    for (const ford of fords) {
      if (occupied.has(ford.tile) || used.some(p => Math.hypot(p.x-ford.x, p.z-ford.z) < 12)) continue;
      const prop = bridge ?? props.get(ford.road ? stone : wood) ?? props.get(wood) ?? props.get(stone)!;
      const longX = prop.size.x > prop.size.z;
      const span = Math.max(.2, longX ? prop.size.x : prop.size.z);
      // Wide RMS channels need several arches or timber spans on piers. Fit
      // the last abutments to the actual landings without stretching one arch across 18 tiles.
      const spans = Math.max(1, Math.round(ford.span / span));
      const length = ford.span / spans, stretch = length / span;
      plots.scale.set(longX ? stretch : 1, 1, longX ? 1 : stretch);
      const pitch = Math.atan(ford.slope), heading = longX === ford.acrossX ? 0 : Math.PI / 2;
      plots.rotation.set(ford.acrossX ? 0 : -pitch, heading, ford.acrossX ? pitch : 0, ford.acrossX ? 'ZYX' : 'XYZ');
      const water = terrain.getWaterHeightAtWorld(ford.x, ford.z);
      const deck = Math.max(water - .05 + Math.abs(ford.slope) * ford.span / 2, ford.landing - .24 * prop.size.y);
      for (let n = 0; n < spans; n++) {
        const d = (n + .5) * length - ford.span / 2;
        plots.position.set(ford.x + (ford.acrossX ? d : 0), deck + d * ford.slope, ford.z + (ford.acrossX ? 0 : d));
        plots.updateMatrix();
        prop.poses.push(plots.matrix.clone());
      }
      used.push(ford);
      const reach = Math.ceil(ford.span / 2);
      for (let d = -reach; d <= reach; d++) {
        reserve(Math.floor(ford.x) + (ford.acrossX ? d : 0), Math.floor(ford.z) + (ford.acrossX ? 0 : d), 1);
      }
      if (used.length >= limit) break;
    }
  }

  // The same seed picks the same spots everywhere. Visit in shuffled order so
  // a density limit never leaves the southern half of a large map bare.
  const ranks = Uint32Array.from({ length: area }, (_, i) => hashAt(i % width, Math.floor(i/width), seed));
  const order = Uint32Array.from({ length: area }, (_, i) => i);
  order.sort((a, b) => ranks[a]! - ranks[b]!);
  if (culture && biome) scatterLandmarks(biome,map,terrain,order,occupied,trees,props,place);
  if (!culture && props.has(ruins)) {
    let high = 1, plateau = -1;
    for (const i of order) {
      const x = i%width, z = Math.floor(i/width);
      if (!inside(x, z, 4) || Math.hypot((x-width/2)/width, (z-height/2)/height) > .21) continue;
      if (elevation[i]! <= high || occupied.has(i) || wet(map.terrain[i])) continue;
      high = elevation[i]!; plateau = i;
    }
    if (plateau >= 0 && shrines.every(i => Math.hypot(i%width-plateau%width, Math.floor(i/width)-Math.floor(plateau/width)) > 8)) shrines.push(plateau);
    for (const i of shrines) {
      const angle = ranks[i]! / 0x100000000 * Math.PI * 2;
      let placed = 0;
      for (let j = 0; j < 9 && placed < 2; j++) {
        const a = angle + j * 2.40, radius = 3.5 + .5 * (j%3);
        const x = Math.round(i%width + radius * Math.cos(a)), z = Math.round(Math.floor(i/width) + radius * Math.sin(a));
        const cell = z*width+x;
        if (!inside(x,z,2) || occupied.has(cell) || wet(map.terrain[cell]) || map.terrain[cell] === 'dirt') continue;
        if (terrain.getNormalAtWorld(x+.5,z+.5,normal).y < .91) continue;
        if (!place(ruins, x+.5, z+.5, a + .7, .82 + .17 * placed, .06)) continue;
        // Tuck overgrown shrubs & meadow grass around the column base so ruins feel reclaimed by nature.
        if (props.has(hedge) && grass(map.terrain[cell])) {
          const ba = a + 2.1 + placed * 1.3;
          place(hedge, x + .5 + Math.cos(ba) * .68, z + .5 + Math.sin(ba) * .68, ba, .58, .08, true, { requireGrass: true });
        }
        if (props.has(flowers) && grass(map.terrain[cell])) {
          for (let k = 0; k < 2; k++) {
            const fa = a + k * 2.5 + .4;
            place(flowers, x + .5 + Math.cos(fa) * .85, z + .5 + Math.sin(fa) * .85, fa, .85 + .18 * k, .025, true, { requireGrass: true });
          }
        }
        reserve(x,z,1); placed++;
      }
    }
  }

  const roadside = new Set<number>(), ridge = new Set<number>(), edge = new Set<number>();
  // Junctions precede straight road shoulders when competing for the same milestone.
  if (props.has(marker)) for (const junctions of [true, false]) for (const i of order) {
    if (map.terrain[i] !== 'dirt') continue;
    const x = i%width, z = Math.floor(i/width);
    if (!inside(x,z,2) || roadside.has(i)) continue;
    let branches = 0;
    for (const [dx,dz] of sides) if (map.terrain[i+dx*2+dz*2*width] === 'dirt') branches++;
    if ((branches >= 3) !== junctions) continue;
    for (const [dx,dz] of sides) {
      const cell = i+dx+dz*width, kind = map.terrain[cell];
      if (occupied.has(cell) || roadside.has(cell) || kind === 'dirt' || wet(kind)) continue;
      if (terrain.getNormalAtWorld(x+dx+.5,z+dz+.5,normal).y < .88) continue;
      place(marker, x+.5+dx*.84, z+.5+dz*.84, Math.atan2(-dx,-dz), .94, .018);
      reserve(x+dx,z+dz,7,roadside);
      break;
    }
  }

  const flowerLimit = Math.round(area / 29), rockLimit = Math.ceil(area / 90);
  for (const i of order) {
    const x = i%width, z = Math.floor(i/width), kind = map.terrain[i];
    if (!inside(x,z,2) || occupied.has(i) || wet(kind) || kind === 'dirt') continue;
    const hash = ranks[i]!, angle = ((hash >>> 4)%360) * Math.PI / 180;
    if (props.has(rocks) && !ridge.has(i)) {
      let drop = 0, maxDrop = 0, dx = 0, dz = 0;
      for (const [sx,sz] of sides) {
        const step = elevation[i]! - elevation[i+sx+sz*width]!;
        if (step > maxDrop) maxDrop = step;
        if (step <= drop || wet(map.terrain[i+sx+sz*width])) continue;
        drop = step; dx = sx; dz = sz;
      }
      // Compose low, deeply embedded multi-boulder scree formations at gentle terrace toes/shoulders —
      // keeping a full 1-tile dry buffer around riverbanks so heavy boulders never overhang shore slopes.
      if (drop === 1 && maxDrop === 1 && hash % 11 === 0) {
        const dryHalo = (cx: number, cz: number) => {
          if (!inside(cx, cz, 2)) return false;
          for (let oz = -1; oz <= 1; oz++) for (let ox = -1; ox <= 1; ox++) {
            if (wet(map.terrain[(cz + oz) * width + (cx + ox)])) return false;
          }
          return true;
        };
        const fx = x + dx, fz = z + dz, footCell = fz * width + fx;
        const footDry = dryHalo(fx, fz) && !occupied.has(footCell) && map.terrain[footCell] !== 'dirt';
        const shoulderDry = dryHalo(x, z);
        if (!footDry && !shoulderDry) continue;
        const anchorX = footDry ? fx + 0.5 + dx * 0.14 : x + 0.5 - dx * 0.24;
        const anchorZ = footDry ? fz + 0.5 + dz * 0.14 : z + 0.5 - dz * 0.24;
        const baseScale = 0.64 + ((hash >>> 13) % 18) / 100;
        const stretchA: readonly [number, number, number] = [
          0.95 + ((hash >>> 3) % 20) / 100,
          0.74 + ((hash >>> 7) % 18) / 100,
          0.92 + ((hash >>> 11) % 20) / 100,
        ];
        if (place(rocks, anchorX, anchorZ, angle, baseScale, 0.22, true, { forbidDirt: true, stretch: stretchA })) {
          const satellites = [
            { along: 0.42, cross: 0.08, s: 0.56, sink: 0.21, rot: 1.35 },
            { along: -0.40, cross: -0.06, s: 0.44, sink: 0.20, rot: 2.85 },
          ];
          for (const sat of satellites) {
            const sx = anchorX - dz * sat.along + dx * sat.cross;
            const sz = anchorZ + dx * sat.along + dz * sat.cross;
            if (inside(Math.floor(sx), Math.floor(sz), 2)) {
              place(rocks, sx, sz, angle + sat.rot, baseScale * sat.s, sat.sink, true, {
                forbidDirt: true,
                stretch: [1.06, 0.72, 0.94],
              });
            }
          }
          if (props.has(flowers) && grass(footDry ? map.terrain[footCell] : kind) && props.get(flowers)!.poses.length < flowerLimit) {
            place(flowers, anchorX + dz * 0.58, anchorZ - dx * 0.58, angle + 0.8, 0.88, 0.03, true, { requireGrass: true });
          }
          reserve(x, z, 4, ridge);
          continue;
        }
      }
    }
    if (props.has(hedge) && grass(kind) && !edge.has(i)) {
      let count = 0, towardX = 0, towardZ = 0;
      for (let dz = -2; dz <= 2; dz++) for (let dx = -2; dx <= 2; dx++) {
        if (!trees.has(i+dx+dz*width)) continue;
        count++; towardX += dx; towardZ += dz;
      }
      // Tuck undergrowth shrubs tightly against actual dense forest borders (not lone open-lawn bushes).
      if (count >= 3 && count < 12 && towardX*towardX+towardZ*towardZ > 4 && hash%3 === 0) {
        const along = Math.atan2(-towardX, -towardZ);
        const s0 = .64+((hash>>>9)%28)/100;
        const bushStretch: readonly [number, number, number] = [
          0.86 + ((hash >>> 5) % 30) / 100,
          0.82 + ((hash >>> 10) % 28) / 100,
          0.88 + ((hash >>> 14) % 28) / 100,
        ];
        if (place(hedge, x+.5, z+.5, along, s0, .09, true, { requireGrass: true, stretch: bushStretch })) {
          if (props.has(flowers) && props.get(flowers)!.poses.length < flowerLimit) {
            place(flowers, x + .5 - Math.cos(along) * .54, z + .5 - Math.sin(along) * .54, angle, .90, .03, true, { requireGrass: true });
          }
          reserve(x,z,3,edge);
          continue;
        }
      }
    }
    if (props.has(flowers) && grass(kind) && hash%37 === 0 && props.get(flowers)!.poses.length < flowerLimit) {
      // Natural meadow drifts of 2-3 clustered tufts instead of evenly spaced lone blades.
      const cx = x+.35+((hash>>>8)%30)/100, cz = z+.35+((hash>>>16)%30)/100;
      const cluster = 2 + ((hash >>> 20) & 1);
      for (let k = 0; k < cluster && props.get(flowers)!.poses.length < flowerLimit; k++) {
        const ca = angle + k * 2.15, dist = k === 0 ? 0 : .38 + .24 * k;
        const fx = cx + Math.cos(ca) * dist, fz = cz + Math.sin(ca) * dist;
        if (inside(Math.floor(fx), Math.floor(fz), 2) && grass(map.terrain[Math.floor(fz)*width+Math.floor(fx)])) {
          place(flowers, fx, fz, ca, .74 + ((hash >>> (22 + k)) % 36) / 100, .025, true, { requireGrass: true });
        }
      }
    } else if (props.has(rocks) && (kind === 'rock' || kind === 'snow') && hash%23 === 0 && props.get(rocks)!.poses.length < rockLimit) {
      const s0 = .74+((hash>>>24)%34)/100;
      const rockStretch: readonly [number, number, number] = [
        0.88 + ((hash >>> 4) % 28) / 100,
        0.80 + ((hash >>> 9) % 30) / 100,
        0.90 + ((hash >>> 15) % 24) / 100,
      ];
      if (place(rocks, x+.5, z+.5, angle, s0, .12, true, { forbidDirt: true, stretch: rockStretch })) {
        // Interlocking smaller half-buried boulder forms an authentic geological cluster.
        const rx = x + .5 + Math.cos(angle) * .54, rz = z + .5 + Math.sin(angle) * .54;
        if (inside(Math.floor(rx), Math.floor(rz), 2)) {
          place(rocks, rx, rz, angle + 1.8, s0 * .58, .16, true, { forbidDirt: true, stretch: [1.10, 0.76, 0.92] });
        }
      }
    }
  }
  return occupied;
}

function findFords(map: MapDocument, terrain: TerrainRig, biome?: Biome): Ford[] {
  const { width, height, seed } = map, sites: Ford[] = [];
  // Rhine fords traverse a channel almost one fifth of the map's width.
  const widest = biome === 'european_valley' ? Math.ceil(width * .22) + 2
    : Math.max(6, Math.ceil(Math.min(width, height) / 12) + 2);
  for (let z = 2; z < height-2; z++) for (let x = 2; x < width-2; x++) {
    const tile = z*width+x;
    if (map.terrain[tile] !== 'shallow_water') continue;
    for (const acrossX of [true, false]) {
      const dx = acrossX ? 1 : 0, dz = 1-dx, axis = dx+dz*width, cross = dz+dx*width;
      if (!wet(map.terrain[tile-cross]) || !wet(map.terrain[tile+cross])) continue;
      const bank = (sign: number) => {
        for (let d = 1; d <= Math.ceil(widest / 2) + 1; d++) {
          const col = x + dx*d*sign, row = z + dz*d*sign;
          if (col < 1 || col >= width-1 || row < 1 || row >= height-1) break;
          const land = map.terrain[row*width+col];
          if (!wet(land)) return d;
          if (land === 'deep_water') break;
        }
        return 0;
      };
      const left = bank(-1), right = bank(1);
      if (!left || !right || Math.abs(left-right) > 1 || left+right > widest) continue;
      const h1 = terrain.getHeightAtWorld(x+.5-dx*left,z+.5-dz*left);
      const h2 = terrain.getHeightAtWorld(x+.5+dx*right,z+.5+dz*right);
      if (Math.abs(h1-h2) > .65) continue;
      let road = 0;
      for (const d of [-left,right]) {
        const i = tile + d*axis;
        if (map.terrain[i] === 'dirt') road += 2;
        else if (map.terrain[i-cross] === 'dirt' || map.terrain[i+cross] === 'dirt') road++;
      }
      const middle = .5*(right-left);
      sites.push({ tile, x:x+.5+dx*middle, z:z+.5+dz*middle, acrossX, span:left+right-.24,
        landing: (h1+h2)/2, slope:(h2-h1)/(left+right), road, hash:hashAt(x,z,seed) });
    }
  }
  return sites.sort((a,b) => b.road - a.road || a.span - b.span || a.hash - b.hash);
}
