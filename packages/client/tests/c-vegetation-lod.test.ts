import * as THREE from 'three';
import { FogState, type MapDocument } from '@empire/contracts';
import { afterEach, expect, it, vi } from 'vitest';
import { acceptsSceneryLod, buildProjectedGeometry, SceneryInstances, sceneryPixelsPerTile } from '../src/render/scenery-instances.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { createTuftGeometry } from '../src/render/meadow-grass.js';
import { MeadowDrawList } from '../src/render/meadow-draw-list.js';
import { buildRiverbankProps } from '../src/render/riverbank-props.js';

function view(height: number, pitch = .65, x = 8, z = 8): THREE.Frustum {
  const camera = new THREE.OrthographicCamera(-height * .8, height * .8, height / 2, -height / 2, .1, 250);
  camera.position.set(x, Math.sin(pitch) * 60, z + Math.cos(pitch) * 60);
  camera.lookAt(x, 0, z);
  camera.updateMatrixWorld();
  return new THREE.Frustum().setFromProjectionMatrix(camera.projectionMatrix.clone().multiply(camera.matrixWorldInverse));
}

afterEach(() => vi.unstubAllGlobals());

it('gets a stable orthographic pixel scale through translation and orbit, with an error hysteresis band', () => {
  expect(sceneryPixelsPerTile(view(24), 800)).toBeCloseTo(800 / 24);
  expect(sceneryPixelsPerTile(view(24, .98, 120, 32), 800)).toBeCloseTo(800 / 24);
  expect(sceneryPixelsPerTile(view(12), 800)).toBeCloseTo(800 / 12);
  expect(sceneryPixelsPerTile(new THREE.Frustum(), 800)).toBe(Infinity);
  expect(acceptsSceneryLod(.02, 46)).toBe(false);
  expect(acceptsSceneryLod(.02, 46, true)).toBe(true);
  expect(acceptsSceneryLod(.02, 51, true)).toBe(false);
});

it('reduces small geometry while preserving UV and the conservative world-space displacement bound', () => {
  const source = new THREE.SphereGeometry(.05, 24, 16);
  const uv = source.getAttribute('uv');
  const packed = new THREE.Float16BufferAttribute(new Uint16Array(uv.count * 2), 2);
  for (let i = 0; i < uv.count; i++) packed.setXY(i, uv.getX(i), uv.getY(i));
  source.setAttribute('uv', packed);
  const originalIndex = source.index!.count;
  const lod = buildProjectedGeometry(source, .02)!;
  expect(lod.geometry.index!.count).toBeLessThan(originalIndex * .5);
  expect(lod.geometry.getAttribute('uv').count).toBe(lod.geometry.getAttribute('position').count);
  expect(lod.geometry.getAttribute('uv').getY(0)).toBe(1);
  expect(lod.geometry.getAttribute('normal').count).toBe(lod.geometry.getAttribute('position').count);
  expect(lod.error).toBeGreaterThan(0);
  expect(lod.error).toBeLessThanOrEqual(Math.sqrt(3) * .02);
  expect(source.index!.count).toBe(originalIndex);
  lod.geometry.dispose();
  source.dispose();
});

it('changes the vegetation batch by projection while preserving fog buckets and the original culling volume', () => {
  const parent = new THREE.Group(), template = new THREE.Group();
  const geometry = new THREE.SphereGeometry(.05, 24, 16), material = new THREE.MeshStandardMaterial();
  const mesh = new THREE.Mesh(geometry, material);
  mesh.castShadow = true;
  template.add(mesh);
  const pose = (x: number) => new THREE.Matrix4().makeTranslation(x, 0, 8);
  const texture = new THREE.DataTexture(), fog = new SceneryFog(texture, 64, 64, { value: false });
  const batch = new SceneryInstances(parent, 'prop_hedgerow_bush', template, [pose(7), pose(8), pose(9), pose(61)], 64, fog, true);
  const grid = new Uint8Array(4096);
  grid[8 * 64 + 7] = FogState.VISIBLE;
  grid[8 * 64 + 8] = FogState.EXPLORED;
  grid[8 * 64 + 61] = FogState.VISIBLE;
  const shown = () => parent.children.filter((o): o is THREE.InstancedMesh => o.visible && o instanceof THREE.InstancedMesh);
  try {
    batch.update(grid, view(9), 800 / 9);
    expect(shown().map(o => o.count)).toEqual([1, 1]);
    expect(shown().every(o => o.geometry === geometry)).toBe(true);
    const materials = shown().map(o => o.material);
    batch.update(grid, view(24), 800 / 24);
    expect(shown().map(o => o.count)).toEqual([1, 1]);
    expect(shown().every(o => o.geometry.index!.count < geometry.index!.count)).toBe(true);
    expect(shown().map(o => o.castShadow)).toEqual([true, false]);
    expect(shown().map(o => o.material)).toEqual(materials);
    const reduced = shown()[0]!.geometry;
    batch.update(grid, view(24), 800 / 24);
    expect(shown()[0]!.geometry).toBe(reduced);
    grid[8 * 64 + 7] = FogState.UNEXPLORED;
    batch.update(grid, view(24), 800 / 24);
    expect(shown().map(o => o.userData.fogState)).toEqual([FogState.EXPLORED]);
  } finally {
    batch.dispose(); fog.dispose(); material.dispose(); geometry.dispose(); texture.dispose();
  }
});

it('compacts each meadow tuft with its tips, fog, trample streams and single draw intact', () => {
  vi.stubGlobal('window', { innerHeight: 800 });
  const full = createTuftGeometry(), compact = createTuftGeometry(true);
  expect(full.index!.count / 3).toBe(15);
  expect(compact.index!.count / 3).toBe(10);
  const tips = (geometry: THREE.BufferGeometry) => {
    const positions = geometry.getAttribute('position'), tip = geometry.getAttribute('aTip'), found: number[][] = [];
    for (let i = 0; i < positions.count; i++) if (tip.getX(i) === 1) {
      found.push([positions.getX(i), positions.getY(i), positions.getZ(i)]);
    }
    return found;
  };
  expect(tips(compact)).toEqual(tips(full));
  full.setAttribute('aTint', new THREE.InstancedBufferAttribute(new Float32Array(8).fill(1), 4));
  const material = new THREE.MeshBasicMaterial(), mesh = new THREE.InstancedMesh(full, material, 2);
  mesh.setMatrixAt(0, new THREE.Matrix4().makeTranslation(8, 0, 8));
  mesh.setMatrixAt(1, new THREE.Matrix4().makeTranslation(9, 0, 8));
  const height = new THREE.InstancedBufferAttribute(Float32Array.of(1, 1), 1);
  const shade = new THREE.InstancedBufferAttribute(Float32Array.of(.2, .5), 1);
  const meadow = new MeadowDrawList(mesh, 16, height, shade, compact);
  const grid = new Uint8Array(256).fill(FogState.VISIBLE);
  try {
    meadow.update(view(9), true, grid, 1);
    expect(mesh.count).toBe(2);
    expect(mesh.geometry).toBe(full);
    const stream = mesh.geometry.getAttribute('bladeHeight');
    meadow.update(view(24), true, grid, 1);
    expect(mesh.geometry).toBe(compact);
    expect(mesh.geometry.getAttribute('bladeHeight')).toBe(stream);
    expect(mesh.count).toBe(2);
    grid[8 * 16 + 8] = FogState.UNEXPLORED;
    meadow.update(view(24), false, grid, 2);
    expect(mesh.count).toBe(1);
    height.setX(1, .02);
    height.needsUpdate = true;
    meadow.update(view(24), false, grid, 2);
    expect(mesh.count).toBe(0);
  } finally { meadow.dispose(); mesh.dispose(); full.dispose(); material.dispose(); }
});

it('switches shoreline tessellation without dropping explored roots at the same fog revision', () => {
  const width = 16;
  const map = { seed: 211, width, height: width,
    terrain: Array.from({ length: width ** 2 }, (_, i) => i % width >= 8 ? 'shallow_water' : 'grass') } as MapDocument;
  const fogTexture = new THREE.DataTexture();
  const waterMesh = new THREE.Mesh(new THREE.BufferGeometry(), new THREE.ShaderMaterial());
  const terrain: Parameters<typeof buildRiverbankProps>[1] = {
    fogTexture, waterMesh, getWaterHeightAtWorld: () => .4, getHeightAtWorld: () => .4,
    getNormalAtWorld: (_x: number, _y: number, out = new THREE.Vector3()) => out.set(0, 1, 0) };
  const bank = buildRiverbankProps(map, terrain, new Set());
  const visible = () => bank.group.children.filter((o): o is THREE.InstancedMesh => o.visible && o instanceof THREE.InstancedMesh);
  const totals = () => visible().reduce((s, m) => [s[0]! + m.count, s[1]! + m.count * m.geometry.index!.count / 3], [0, 0]);
  const grid = new Uint8Array(width ** 2).fill(FogState.VISIBLE);
  try {
    bank.updateFog(grid, 90);
    const near = totals();
    expect(near[0]).toBeGreaterThan(0);
    bank.updateFog(grid, 28);
    const far = totals();
    expect(far[0]).toBe(near[0]);
    expect(far[1]).toBeLessThan(near[1]!);
    grid.fill(FogState.UNEXPLORED);
    fogTexture.needsUpdate = true;
    bank.updateFog(grid, 28);
    expect(totals()).toEqual([0, 0]);
  } finally {
    bank.dispose(); fogTexture.dispose(); waterMesh.geometry.dispose(); waterMesh.material.dispose();
  }
});
