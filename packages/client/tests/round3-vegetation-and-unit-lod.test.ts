import * as THREE from 'three';
import { FogState, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { afterEach, expect, it, vi } from 'vitest';
import { surfaceOrigins } from '../src/render/entity-death-fx.js';
import { EntityFrame } from '../src/render/entity-frame.js';
import type { EntityVisualNode } from '../src/render/entity-visual-node.js';
import { InstancedSkinBatches } from '../src/render/instanced-skin-batches.js';
import { NaturalGround } from '../src/render/natural-ground.js';
import { EntityGroup, RenderBudget } from '../src/render/render-budget.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { SceneryInstances } from '../src/render/scenery-instances.js';
import { SelectionRings } from '../src/render/selection-rings.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';

afterEach(() => vi.unstubAllGlobals());

function visibleBatches(root: THREE.Object3D): THREE.InstancedMesh[] {
  return root.children.filter((node): node is THREE.InstancedMesh => node instanceof THREE.InstancedMesh && node.visible);
}

function triangles(batches: THREE.InstancedMesh[]): number {
  return batches.reduce((sum, mesh) => sum + mesh.count * mesh.geometry.index!.count / 3, 0);
}

it('thins flower clusters at tactical zoom, keeps the stable subset and restores every authored near instance', () => {
  const parent = new THREE.Group(), geometry = new THREE.SphereGeometry(.18, 24, 16);
  const material = new THREE.MeshStandardMaterial(), template = new THREE.Group().add(new THREE.Mesh(geometry, material));
  const texture = new THREE.DataTexture(), fog = new SceneryFog(texture, 32, 2, { value: false });
  const poses = Array.from({ length: 24 }, (_, i) => new THREE.Matrix4().makeTranslation(i + .5, 0, 1.5));
  const batch = new SceneryInstances(parent, 'prop_flowers_grass', template, poses, 32, fog, false);
  const grid = new Uint8Array(64).fill(FogState.VISIBLE), frustum = new THREE.Frustum();
  try {
    batch.update(grid, frustum, 90);
    const original = triangles(visibleBatches(parent));
    expect(visibleBatches(parent).map(mesh => [mesh.count, mesh.geometry])).toEqual([[24, geometry]]);
    batch.update(grid, frustum, 42);
    const reduced = visibleBatches(parent);
    expect(reduced.reduce((sum, mesh) => sum + mesh.count, 0)).toBeLessThan(18);
    expect(triangles(reduced)).toBeLessThan(original * .25);
    const versions = reduced.map(mesh => mesh.instanceMatrix.version);
    batch.update(grid, frustum, 42);
    expect(visibleBatches(parent).map(mesh => mesh.instanceMatrix.version)).toEqual(versions);
    grid.fill(FogState.EXPLORED);
    batch.update(grid, frustum, 42);
    expect(visibleBatches(parent).every(mesh => mesh.userData.fogState === FogState.EXPLORED)).toBe(true);
    batch.update(grid, frustum, 90);
    expect(visibleBatches(parent).map(mesh => [mesh.count, mesh.geometry])).toEqual([[24, geometry]]);
  } finally {
    batch.dispose(); fog.dispose(); texture.dispose(); geometry.dispose(); material.dispose();
  }
});

it('keeps every visible soil bed while shortening flat and sloped terrain patches independently', () => {
  const width = 16, height = 16;
  const positions: number[] = [];
  for (let z = 0; z <= height; z++) for (let x = 0; x <= width; x++) {
    positions.push(x, x >= 8 && x === z ? .3 : 0, z);
  }
  const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  const terrain = new THREE.Mesh(geometry), fogTexture = new THREE.DataTexture(null, width, height);
  const rings = new SelectionRings(terrain, width, height), scene = new THREE.Scene();
  const ground = new NaturalGround(scene, { fogTexture, getHeightAtWorld: () => 0 } as unknown as TerrainRig, rings);
  const grid = new Uint8Array(width * height).fill(FogState.VISIBLE), frustum = new THREE.Frustum();
  ground.add(1, 'oak_tree', 3.5, 3.5, .8, .8);
  ground.add(2, 'stone_mine', 9.5, 9.5, 3, 3);
  try {
    ground.update(grid, frustum, true, 90);
    const original = triangles(visibleBatches(scene));
    expect(original).toBe(256);
    ground.update(grid, frustum, false, 42);
    const reduced = visibleBatches(scene);
    expect(reduced.map(mesh => mesh.count)).toEqual([1, 1]);
    expect(reduced[0]!.geometry.index!.count).toBe(6);
    expect(reduced[1]!.geometry.index!.count).toBe(216);
    expect(triangles(reduced)).toBeLessThan(original / 3);
    grid[9 * width + 9] = FogState.UNEXPLORED;
    ground.update(grid, frustum, true, 42);
    expect(triangles(visibleBatches(scene))).toBe(2);
    ground.update(grid, frustum, true, 90);
    expect(triangles(visibleBatches(scene))).toBe(128);
  } finally {
    ground.dispose(); rings.dispose(); fogTexture.dispose(); terrain.material.dispose(); geometry.dispose();
  }
});

it('batches full-cadence infantry at tactical zoom and immediately restores focused, wall and close-up skins', () => {
  vi.stubGlobal('document', { getElementById: () => null });
  const budget = new RenderBudget(), scene = new THREE.Scene(), skins = new InstancedSkinBatches(scene);
  const frame = new EntityFrame({} as TerrainRig, budget, {} as MapDocument);
  const nodes = new Map<number, EntityVisualNode>();
  const geometry = new THREE.BoxGeometry(), ink = new THREE.MeshStandardMaterial();
  geometry.clearGroups();
  for (let id = 0; id < 4; id++) {
    const entity = { id, kind: 'unit', action: 'attacking' } as EntityRenderState;
    const root = new EntityGroup(), model = new THREE.Group(), bone = new THREE.Bone();
    const skin = new THREE.SkinnedMesh(geometry, ink);
    skin.add(bone);
    skin.bind(new THREE.Skeleton([bone]), new THREE.Matrix4());
    skin.castShadow = true;
    root.position.set(id - 2, 0, -6);
    scene.add(root.add(model.add(skin)));
    const selectionRing = new THREE.Mesh(), hoverRing = new THREE.Mesh();
    selectionRing.visible = hoverRing.visible = false;
    const fog = { root: model, state: FogState.VISIBLE, tileIndex: 0,
      parts: [{ mesh: skin, lit: ink, castsShadow: true }] };
    const node = {
      root, model, entity, fog, inView: true, targetPos: root.position, modelHeight: 3.4, cullRadius: .6,
      motion: { animated: true, frame: vi.fn(() => false) }, surface: { frame() {} },
      contactShadow: {}, selectionRing, hoverRing,
    } as unknown as EntityVisualNode;
    nodes.set(id, node);
    skins.track(node, skin, ink);
  }
  const update = (height: number, cull: boolean, tier = 2) => {
    budget.update(new THREE.OrthographicCamera(-12, 12, height / 2, -height / 2, .1, 60), 0);
    frame.begin(1, 0, .016, .016, cull, undefined, tier);
    for (const node of frame.nodes(nodes)) frame.update(node);
    scene.updateMatrixWorld();
    skins.frame();
  };
  const masks = () => [...nodes.values()].map(node => node.model.children[0]!.layers.mask);
  const hit = ink.clone();
  try {
    update(20, true);
    expect(masks()).toEqual([0, 0, 0, 0]);
    expect(skins.getStats()).toMatchObject({ batchedInstances: 4, activePages: 1 });
    for (const node of nodes.values()) {
      expect(node.root.fullUnitDetail).toBe(true);
      expect(node.motion.frame).toHaveBeenLastCalledWith(expect.anything(), 0, .016, .016, undefined, true);
    }
    const struck = nodes.get(3)!.fog.parts[0]!.mesh;
    surfaceOrigins.set(hit, ink);
    hit.color.setRGB(.8, .7, .6);
    hit.emissive.setRGB(1, .5, .25);
    hit.emissiveIntensity = .25;
    struck.material = hit;
    update(20, false);
    expect(masks()).toEqual([0, 0, 0, 0]);
    const page = visibleBatches(scene)[0]!;
    const colors = page.instanceColor!;
    expect(colors.getX(3)).toBeCloseTo(.8);
    const shader = { ...THREE.ShaderLib.standard, uniforms: {} as Record<string, THREE.IUniform> };
    (page.material as THREE.MeshStandardMaterial).onBeforeCompile(shader, {} as THREE.WebGLRenderer);
    const palette = shader.uniforms.crowdBones!.value as THREE.DataTexture;
    expect(palette.image.data.slice(76, 79)).toEqual(Float32Array.of(.25, .125, .0625));
    nodes.get(3)!.concealed = true;
    hit.transparent = true;
    hit.depthWrite = false;
    hit.opacity = .62;
    update(20, false);
    expect(masks()).toEqual([0, 0, 0, 0]);
    expect(palette.image.data[79]).toBeCloseTo(.62);
    hit.clippingPlanes = [new THREE.Plane(new THREE.Vector3(0, 1, 0), 0)];
    update(20, false);
    expect(masks()).toEqual([0, 0, 0, 1]);
    struck.material = ink;
    nodes.get(0)!.selectionRing.visible = true;
    nodes.get(1)!.hoverRing.visible = true;
    update(20, false);
    expect(masks()).toEqual([1, 1, 0, 0]);
    nodes.get(1)!.hoverRing.visible = false;
    nodes.get(1)!.entity.mountedOnWallId = 22;
    update(20, false);
    expect(masks()).toEqual([1, 1, 0, 0]);
    update(20, true, 1);
    expect(masks()).toEqual([1, 1, 0, 0]);
    update(12, true);
    expect(masks()).toEqual([1, 1, 1, 1]);
    expect([...nodes.values()].every(node => node.fog.parts[0]!.mesh.castShadow || node.root.contactShadowOnly)).toBe(true);
  } finally {
    skins.dispose();
    for (const node of nodes.values()) (node.model.children[0] as THREE.SkinnedMesh).skeleton.dispose();
    geometry.dispose(); ink.dispose(); hit.dispose();
  }
});
