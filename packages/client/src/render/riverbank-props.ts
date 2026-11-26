import * as THREE from 'three';
import type { MapDocument } from '@empire/contracts';
import type { AssetManager } from '../assets/asset-manager.js';
import type { TerrainRig } from './terrain-builder.js';

function rushLeaves(): THREE.BufferGeometry {
  const verts: number[] = [], colors: number[] = [], indices: number[] = [];
  const straw = new THREE.Color('#bbc078');
  const olive = new THREE.Color('#727943');
  const base = new THREE.Color('#545c36');
  for (let i = 0; i < 16; i++) {
    const a = i * 2.40, dx = Math.cos(a), dz = Math.sin(a);
    const reach = 0.10 + (i % 5) * 0.032, h = 0.29 + ((i * 3) % 7) * 0.048;
    const x = dx * 0.12, z = dz * 0.12, width = 0.016 + (i % 3) * 0.006;
    const c = i % 4 === 0 ? straw : olive;
    const k = verts.length / 3;
    verts.push(x - dz * width, 0, z + dx * width, x + dz * width, 0, z - dx * width,
      x + dx * reach * 0.34 - dz * width, h * 0.70, z + dz * reach * 0.34 + dx * width,
      x + dx * reach * 0.34 + dz * width, h * 0.70, z + dz * reach * 0.34 - dx * width,
      x + dx * reach, h, z + dz * reach);
    for (const col of [base, base, c, c, straw]) colors.push(col.r, col.g, col.b);
    indices.push(k, k + 1, k + 2, k + 2, k + 1, k + 3, k + 2, k + 3, k + 4);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(verts, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
  g.setIndex(indices);
  g.computeVertexNormals();
  return g;
}

/** Spaced groups sit on the dry lip of the bank; crossings and starting resources stay clear. */
export function buildRiverbankProps(map: MapDocument, assets: AssetManager, terrain: TerrainRig, occupied: ReadonlySet<number>) {
  const spots: Array<{ x: number; z: number; rank: number }> = [];
  const offsets = [[1,0], [0,1], [-1,0], [0,-1]] as const;
  for (let z = 1; z < map.height - 1; z++) {
    for (let x = 1; x < map.width - 1; x++) {
      const index = z * map.width + x;
      const land = map.terrain[index];
      if (occupied.has(index) || !land || !['sand', 'grass', 'meadow', 'dirt'].includes(land)) continue;
      for (const [dx, dz] of offsets) {
        const wet = map.terrain[index + dx + dz * map.width];
        if (wet !== 'shallow_water' && wet !== 'deep_water') continue;
        const rank = Math.imul(x * 73856093 ^ z * 19349663 ^ map.seed, 0x27d4eb2d) >>> 0;
        spots.push({ x: x + 0.5 + dx * 0.35, z: z + 0.5 + dz * 0.35, rank });
        break;
      }
    }
  }
  const rush = rushLeaves();
  const material = new THREE.MeshStandardMaterial({ vertexColors: true, side: THREE.DoubleSide, roughness: 1 });
  const props: THREE.Group[] = [];
  for (const spot of spots.sort((a, b) => a.rank - b.rank)) {
    if (props.some((p) => Math.hypot(p.position.x - spot.x, p.position.z - spot.z) < 4.7)) continue;
    const { x, z, rank } = spot;
    const clump = new THREE.Group();
    clump.name = 'Riverbank';
    clump.position.set(x, terrain.getHeightAtWorld(x, z), z);
    clump.rotation.y = (rank % 360) * Math.PI / 180;
    const scale = 0.37 + ((rank >>> 8) % 17) / 100;
    if (rank % 3 !== 0) {
      const stones = assets.createPropVisual('prop_rock_cluster');
      if (stones) {
        stones.scale.set(scale, scale * 0.68, scale);
        clump.add(stones);
      }
    }
    if (rank % 3 !== 1 || !clump.children.length) {
      const leaves = new THREE.Mesh(rush, material);
      leaves.scale.setScalar(0.71 + ((rank >>> 15) % 36) / 100);
      leaves.position.x = clump.children.length ? 0.14 : 0;
      leaves.castShadow = leaves.receiveShadow = true;
      clump.add(leaves);
    }
    props.push(clump);
    if (props.length >= Math.ceil(Math.max(map.width, map.height) * 0.43)) break;
  }
  return { props, dispose() { rush.dispose(); material.dispose(); } };
}
