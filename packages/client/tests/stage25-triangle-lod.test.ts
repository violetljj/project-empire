import * as THREE from 'three';
import { expect, it } from 'vitest';
import type { EntityRenderState } from '@empire/contracts';
import { ContentRegistry } from '@empire/data';
import { AssetManager } from '../src/assets/asset-manager.js';
import { prepareCrowdSkinGeometry } from '../src/render/crowd-skin-geometry.js';
import { prepareEquipmentLod } from '../src/render/evolution-model.js';
import { EvolutionVisuals } from '../src/render/evolution-visuals.js';
import type { PostFx } from '../src/render/post-fx.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import type { VfxSystem } from '../src/render/vfx-system.js';
import { EntityGroup } from '../src/render/render-budget.js';
import { isStaticSunCaster, shadowCasterGeometry } from '../src/render/shadow-geometry.js';
import { installShadowProxy } from '../src/render/shadow-proxy.js';

const faces = (g: THREE.BufferGeometry) => (g.index?.count ?? g.getAttribute('position').count) / 3;

it('shares an articulated depth proxy with the instance batch while the barrel keeps its beauty mesh', () => {
  const rig = new THREE.Group(), gun = new THREE.Group();
  gun.name = 'Tube';
  const original = new THREE.SphereGeometry(1, 64, 32);
  const barrel = new THREE.Mesh(original, new THREE.MeshStandardMaterial());
  barrel.castShadow = true;
  rig.add(gun.add(barrel));
  const recoil = new THREE.NumberKeyframeTrack('Tube.rotation[x]', [0, 1], [0, .2]);
  installShadowProxy(rig, { category: 'cavalry_siege', logicalKey: 'field_gun' }, [new THREE.AnimationClip('fire', 1, [recoil])]);
  const depth = shadowCasterGeometry(barrel), page = new THREE.InstancedMesh(original, barrel.material, 2);
  page.name = 'Rigid model parts';
  try {
    expect(barrel.geometry).toBe(original);
    expect(barrel.castShadow).toBe(true);
    expect(isStaticSunCaster(barrel)).toBe(false);
    expect(shadowCasterGeometry(page)).toBe(depth);
    expect(faces(depth)).toBeGreaterThan(3);
    expect(faces(depth)).toBeLessThan(faces(original) / 4);
  } finally { page.dispose(); original.dispose(); barrel.material.dispose(); }
});

it('draws one moving wheel at both scales and restores the authored wheel on focus', () => {
  const root = new EntityGroup(), model = new THREE.Group(), axle = new THREE.Group();
  const wheel = new THREE.Mesh(new THREE.TorusGeometry(1, .15, 36, 92), new THREE.MeshStandardMaterial());
  root.add(model.add(axle.add(wheel)));
  prepareEquipmentLod(model);
  const lod = axle.children[1] as typeof wheel;
  try {
    expect(wheel.visible).toBe(true);
    expect(lod.visible).toBe(false);
    expect(lod.material).toBe(wheel.material);
    expect(faces(lod.geometry)).toBeLessThan(faces(wheel.geometry) * .6);
    root.farGeometryAllowed = root.poseThrottled = true;
    root.fullUnitDetail = false;
    expect([wheel.visible, lod.visible]).toEqual([false, true]);
    wheel.rotation.x = .8;
    axle.updateMatrixWorld(true);
    expect(lod.matrixWorld.elements).toEqual(wheel.matrixWorld.elements);
    wheel.visible = false;
    expect(lod.visible).toBe(false);
    wheel.visible = true;
    root.setPoseThrottled(false);
    expect([wheel.visible, lod.visible]).toEqual([true, false]);
    root.setPoseThrottled(true);
    root.retiring = true;
    expect([wheel.visible, lod.visible]).toEqual([true, false]);
  } finally { wheel.geometry.dispose(); wheel.material.dispose(); }
});

it('hides small fittings at overview while keeping the team mantle and reinstates every fitting on zoom-in', () => {
  const root = new EntityGroup(), model = new THREE.Group();
  root.add(model);
  const texture = new THREE.DataTexture(), fog = new SceneryFog(texture, 1, 1, { value: true });
  const assets = new AssetManager(), team = assets.getTeamMaterial(0);
  const kit = new EvolutionVisuals(new ContentRegistry([]), assets, fog, {} as PostFx, {} as VfxSystem);
  const actor: EntityRenderState = { id: 1, ownerId: 0, kind: 'unit', defId: 'archer', archStyle: 'generic', age: 'imperial',
    x: 0, y: 0, z: 0, facingMilliDeg: 0, action: 'idle', hp: 10, maxHp: 10 };
  const joint = { parent: model, matrix: new THREE.Matrix4().makeScale(.21, .21, .21) };
  try {
    const groups = kit.fit('ranged', 3, actor, team, new Map([['back', joint], ['head', joint], ['hand', joint]]), model);
    const fitted = groups.flatMap(g => g.children).filter((p): p is THREE.Mesh => p instanceof THREE.Mesh);
    expect(fitted.every(p => p.visible)).toBe(true);
    root.farGeometryAllowed = root.poseThrottled = true;
    root.fullUnitDetail = false;
    expect(fitted.some(p => !p.visible)).toBe(true);
    const colours = fitted.filter(p => p.material === team);
    expect(colours.length).toBeGreaterThan(0);
    expect(colours.every(p => p.visible)).toBe(true);
    root.fullUnitDetail = true;
    expect(fitted.every(p => p.visible)).toBe(true);
  } finally { kit.dispose(); fog.dispose(); texture.dispose(); team.dispose(); }
});

it('shares reduced crowd geometry across actors, retaining authored UVs, joint IDs and weights', async () => {
  const source = new THREE.SphereGeometry(1, 80, 60), position = source.getAttribute('position');
  const joints = new Uint8Array(position.count * 4), weights = new Float32Array(joints.length);
  for (let i = 0; i < position.count; i++) {
    joints[4*i] = position.getY(i) > 0 ? 1 : 0;
    weights[4*i] = 1;
  }
  source.setAttribute('skinIndex', new THREE.BufferAttribute(joints, 4));
  source.setAttribute('skinWeight', new THREE.BufferAttribute(weights, 4));
  const originalIndex = source.index, originalFaces = faces(source);
  try {
    const far = await prepareCrowdSkinGeometry(source);
    expect(await prepareCrowdSkinGeometry(source)).toBe(far);
    expect(faces(far)).toBeLessThanOrEqual(1600);
    expect(faces(far)).toBeGreaterThan(30);
    expect(far.getAttribute('uv').count).toBe(far.getAttribute('position').count);
    const bone = far.getAttribute('skinIndex'), weight = far.getAttribute('skinWeight');
    expect(new Set(Array.from({ length: bone.count }, (_, i) => bone.getX(i)))).toEqual(new Set([0, 1]));
    expect(Array.from({ length: weight.count }, (_, i) => weight.getX(i)).every(w => w === 1)).toBe(true);
    expect(source.index).toBe(originalIndex);
    expect(faces(source)).toBe(originalFaces);
  } finally { source.dispose(); }
});
