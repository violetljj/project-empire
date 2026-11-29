import * as THREE from 'three';
import { afterEach, expect, it, vi } from 'vitest';
import { FogState, type EntityRenderState, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { BattleLighting } from '../src/render/battle-lighting.js';
import { LivingMotion } from '../src/render/living-motion.js';
import { EntityGroup } from '../src/render/render-budget.js';
import { SceneryFog } from '../src/render/scenery-fog.js';
import { ScenerySurface } from '../src/render/scenery-surface.js';
import { FieldRings } from '../src/render/atmosphere-fx.js';
import { FactionUnitRings } from '../src/render/faction-readability.js';
import { meadowMaterial } from '../src/render/meadow-material.js';
import { SelectionRings } from '../src/render/selection-rings.js';
import { buildTerrainRig } from '../src/render/terrain-builder.js';
import { turfPigments } from '../src/render/terrain-pigments.js';

afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

it.each([true, false])('balances sunlight and ambient fill with baked sky available = %s', baked => {
  const context = { createRadialGradient: () => ({ addColorStop() {} }), fillRect() {} };
  vi.stubGlobal('document', { createElement: () => ({ getContext: () => context }) });
  const bake = vi.spyOn(THREE.PMREMGenerator.prototype, 'fromScene')
    .mockImplementation(() => new THREE.WebGLRenderTarget(1, 1));
  const renderer = { compile() {}, capabilities: { maxTextureSize: 4096 }, shadowMap: { enabled: true },
    extensions: { has: () => baked } } as unknown as THREE.WebGLRenderer;
  const scene = new THREE.Scene(), lighting = new BattleLighting(scene, renderer);
  try {
    const sun = scene.children.find((o): o is THREE.DirectionalLight => o instanceof THREE.DirectionalLight && o.castShadow)!;
    const rim = scene.children.find((o): o is THREE.DirectionalLight => o instanceof THREE.DirectionalLight && !o.castShadow)!;
    const sky = scene.children.find((o): o is THREE.HemisphereLight => o instanceof THREE.HemisphereLight)!;
    expect(bake).toHaveBeenCalledTimes(baked ? 1 : 0);
    expect(Boolean(scene.environment)).toBe(baked);
    expect(scene.environmentIntensity).toBeCloseTo(.72);
    expect(sky.intensity).toBeCloseTo(baked ? .48 : .92);
    expect(sky.color.b).toBeGreaterThan(sky.color.r);
    expect(sky.groundColor.r).toBeGreaterThan(sky.groundColor.b);
    expect(rim.intensity).toBeCloseTo(.18);
    expect(sun.shadow.intensity).toBeCloseTo(.76);
    expect(sun.position.clone().normalize().y).toBeGreaterThan(.45);
    expect(sun.position.clone().normalize().y).toBeLessThan(.57);
    expect(sun.color.r).toBeGreaterThan(sun.color.b);

    const winterSun = new THREE.Color(0xe3edf5), winterSky = new THREE.Color(0x9eadc0);
    const intensities = [sun.intensity, sky.intensity, rim.intensity];
    lighting.tintDaylight(winterSun, winterSky);
    expect([sun.color, sky.color]).toEqual([winterSun, winterSky]);
    expect([sun.intensity, sky.intensity, rim.intensity]).toEqual(intensities);
  } finally { lighting.dispose(); }
});

const size = 32;
it('orients square houses along all four streets and preserves rectangular footprints and gate facing', () => {
  const entity: EntityRenderState = { id: 1, ownerId: 0, defId: 'house', kind: 'building', archStyle: 'generic',
    age: 'castle', x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 100, maxHp: 100, action: 'idle',
    footprintTilesX: 2, footprintTilesY: 2 };
  const model = new THREE.Group(), motion = new LivingMotion(entity, model, []);
  const root = new EntityGroup();
  root.add(new THREE.Group().add(model));
  root.updateMatrixWorld();
  for (const quarter of [1, 2, 3, 0]) {
    motion.sync({ ...entity, facingMilliDeg: 90000 * quarter }, 0, 0, 1);
    expect(model.rotation.y).toBeCloseTo(quarter * Math.PI / 2);
    expect(root.needsMatrixUpdate).toBe(true);
    root.updateMatrixWorld();
  }
  const rectangle = { ...entity, footprintTilesY: 3, facingMilliDeg: 90000 };
  motion.sync(rectangle, 0, 0, 1);
  expect(model.rotation.y).toBe(0);
  motion.sync({ ...rectangle, defId: 'stone_gate' }, 0, 0, 1);
  expect(model.rotation.y).toBeCloseTo(Math.PI / 2);
  motion.dispose();
});

it('shares finished amber panes, closes them during construction and keeps hulls and stone independent', () => {
  const texture = new THREE.DataTexture(), fog = new SceneryFog(texture, 1, 1, { value: false });
  const pane = new THREE.MeshStandardMaterial({ name: 'MAT_AMBER_WINDOW', emissive: new THREE.Color(.28, .1484, .0588) });
  const glass = new THREE.MeshStandardMaterial({ name: 'MAT_GLASS' });
  const stone = new THREE.MeshStandardMaterial({ name: 'PBR town_center' });
  const geometry = new THREE.BoxGeometry();
  const fixture = (kind: string) => {
    const model = new THREE.Group();
    model.userData.shaderWarmupKind = kind;
    for (const material of [pane, glass, stone]) model.add(new THREE.Mesh(geometry, material));
    const subject = fog.track(new THREE.Group().add(model), 0);
    const surface = new ScenerySurface(subject);
    fog.update(subject, Uint8Array.of(FogState.VISIBLE));
    return { subject, surface, slot: (i: number) => subject.parts[i]!.mesh.material as THREE.MeshStandardMaterial };
  };
  const house = fixture('building'), neighbor = fixture('building'), ship = fixture('unit');
  try {
    const warm = house.slot(0);
    expect(neighbor.slot(0)).toBe(warm);
    expect(warm.emissive.r).toBeGreaterThan(warm.emissive.g);
    expect(warm.emissive.g).toBeGreaterThan(warm.emissive.b);
    expect(warm.emissive.r * warm.emissiveIntensity).toBeGreaterThan(0);
    expect(warm.emissive.r * warm.emissiveIntensity).toBeLessThan(.28);
    expect(house.slot(1).emissiveIntensity * house.slot(1).emissive.r).toBeGreaterThan(0);
    expect(house.slot(1).emissiveIntensity * house.slot(1).emissive.r).toBeLessThan(.025);
    expect(house.slot(2)).toBe(ship.slot(2));
    expect(ship.slot(0).emissive).toEqual(pane.emissive);
    expect(ship.slot(0).customProgramCacheKey()).toBe(warm.customProgramCacheKey());
    house.surface.setClipPlane(new THREE.Plane(new THREE.Vector3(0, -1, 0)));
    const shader = { ...THREE.ShaderLib.standard, uniforms: {} } as THREE.WebGLProgramParametersWithUniforms;
    house.slot(0).onBeforeCompile(shader, {} as THREE.WebGLRenderer);
    expect(shader.uniforms.uClosedWindow?.value).toBe(1);
    expect(neighbor.slot(0)).toBe(warm);
    house.surface.setClipPlane(null);
    expect(house.slot(0)).toBe(warm);
    fog.update(house.subject, Uint8Array.of(FogState.EXPLORED));
    expect(house.slot(0).emissiveIntensity).toBe(0);
  } finally {
    for (const item of [house, neighbor, ship]) item.surface.dispose();
    fog.dispose(); geometry.dispose(); texture.dispose(); pane.dispose(); glass.dispose(); stone.dispose();
  }
});

function ground() {
  const map: MapDocument = { formatVersion: 1, id: 'olive-field', name: 'Olive field', templateId: 'open_plains', seed: 82,
    width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(0),
    placements: [], playerStarts: [], triggers: [] };
  return buildTerrainRig(map);
}

it('softens shared leaf slots in sight and memory without changing bark, cutouts or shader identity', () => {
  const vision = new THREE.DataTexture(), fog = new SceneryFog(vision, 1, 1, { value: false });
  const geometry = new THREE.BoxGeometry(), scene = new THREE.Scene();
  scene.environment = new THREE.Texture();
  const leaf = new THREE.MeshStandardMaterial({ name: 'Painted oak_tree foliage', roughness: .72, alphaTest: .5 });
  const needles = new THREE.MeshStandardMaterial({ name: 'Pine needles', roughness: .98, envMapIntensity: .32 });
  const bark = new THREE.MeshStandardMaterial({ name: 'PBR oak_tree', roughness: .76 });
  const root = new THREE.Group(), model = new THREE.Group();
  model.userData.shaderWarmupKind = 'resource';
  root.add(model.add(new THREE.Mesh(geometry, [leaf, needles, bark])));
  const subject = fog.track(model, 0);
  const slots = subject.parts[0]!.lit as THREE.MeshStandardMaterial[];
  const shared = slots[0]!, key = shared.customProgramCacheKey(), version = shared.version;
  const surface = new ScenerySurface(subject);
  scene.add(root);
  try {
    for (const state of [FogState.VISIBLE, FogState.EXPLORED]) {
      fog.update(subject, Uint8Array.of(state));
      const [canopy, pine, trunk] = subject.parts[0]!.mesh.material as THREE.MeshStandardMaterial[];
      expect(canopy!.roughness).toBe(.93);
      expect(canopy!.envMapIntensity).toBe(.45);
      expect(canopy!.envMap).toBe(scene.environment);
      expect(canopy!.alphaTest).toBe(.5);
      expect([pine!.roughness, pine!.envMapIntensity]).toEqual([.98, .32]);
      expect([trunk!.roughness, trunk!.envMapIntensity, trunk!.envMap]).toEqual([.76, 1, null]);
    }
    expect(slots[0]).toBe(shared);
    expect([shared.customProgramCacheKey(), shared.version]).toEqual([key, version]);
  } finally {
    surface.dispose(); fog.dispose(); vision.dispose(); scene.environment.dispose();
    geometry.dispose(); leaf.dispose(); needles.dispose(); bark.dispose();
  }
});

it('carries distinct dark moss and warm dry-grass pigments into both terrain quality paths and meadow blades', () => {
  const rig = ground(), blades = meadowMaterial(rig, { value: 0 }, size, size);
  const { moss, straw } = turfPigments;
  try {
    expect(moss[1]).toBeGreaterThan(moss[0]);
    expect(moss[0]).toBeGreaterThan(moss[2]);
    expect(straw[0]).toBeGreaterThan(straw[1]);
    expect(straw[0] - moss[0]).toBeGreaterThan(.055);
    expect(Math.max(...moss)).toBeLessThan(.22);
    expect(Math.max(...straw)).toBeLessThan(.30);
    for (const low of [false, true]) {
      rig.setLowDetail(low);
      const shader = { ...THREE.ShaderLib.standard, uniforms: {} } as THREE.WebGLProgramParametersWithUniforms;
      rig.terrainMesh.material.onBeforeCompile(shader, {} as THREE.WebGLRenderer);
      for (const swatch of [moss, straw]) {
        const literal = 'vec3(' + swatch.join(',') + ')';
        expect(shader.fragmentShader.replace(/\s/g, '')).toContain(literal);
        expect(blades.vertexShader.replace(/\s/g, '')).toContain(literal);
      }
    }
  } finally { blades.dispose(); rig.dispose(); }
});

it('uses one subdued town-centre annulus and keeps deliberate selection stronger than hover', () => {
  const rig = ground(), scene = new THREE.Scene();
  const fields = new FieldRings(scene, rig, new ContentRegistry([BASE_CONTENT_PACK]));
  const rings = new SelectionRings(rig.terrainMesh, size, size);
  try {
    fields.influence(1, 'town_center', 10, 10);
    fields.influence(1, 'town_center', 10, 10);
    expect(scene.children).toHaveLength(1);
    const field = scene.children[0] as THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>;
    const alpha = field.material.fragmentShader.match(/([.\d]+)\s*\*\s*core\s*\+\s*([.\d]+)\s*\*\s*halo/)!;
    expect(Number(alpha[1])).toBeGreaterThanOrEqual(.26);
    expect(Number(alpha[1])).toBeLessThanOrEqual(.34);
    expect(Number(alpha[2])).toBeGreaterThanOrEqual(.04);
    expect(Number(alpha[2])).toBeLessThanOrEqual(.08);
    const ink: THREE.Color = field.material.uniforms.ink!.value;
    expect(Math.max(ink.r, ink.g, ink.b)).toBeLessThan(.63);
    const color = new THREE.Color(0x4f8094);
    const selected = rings.create(.7, color, false).material as THREE.ShaderMaterial;
    const hover = rings.create(.7, color, true).material as THREE.ShaderMaterial;
    expect(selected.fragmentShader).toBe(hover.fragmentShader);
    expect([selected.uniforms.hover!.value, hover.uniforms.hover!.value]).toEqual([0, 1]);
    const stroke = selected.fragmentShader.match(/stroke\s*\*\s*mix\(\s*([.\d]+),\s*([.\d]+),\s*hover\)/)!;
    expect(Number(stroke[1])).toBeGreaterThan(Number(stroke[2]));
    expect(Number(stroke[1])).toBeLessThan(.90);
    expect(Number(stroke[2])).toBeGreaterThan(.65);
  } finally { rings.dispose(); fields.dispose(); rig.dispose(); }
});

it('keeps the ordinary team mark quiet and replaces it when the unit is selected', () => {
  const rig = ground(), scene = new THREE.Scene();
  const rings = new SelectionRings(rig.terrainMesh, size, size);
  const factions = new FactionUnitRings(scene, rings, rig.fogTexture);
  try {
    const selectionRing = rings.create(.7, new THREE.Color(0x4f8094), false);
    factions.track({ root: new THREE.Group(), entity: { hp: 10 }, fog: { state: FogState.VISIBLE },
      selectionRing, factionColorIndex: 1 }, .7);
    factions.frame(0);
    const batch = scene.children[0] as THREE.InstancedMesh<THREE.BufferGeometry, THREE.ShaderMaterial>;
    expect(batch.count).toBe(1);
    const ink = batch.material.fragmentShader.match(/([.\d]+)\s*\*\s*hem\s*\+\s*([.\d]+)\s*\*\s*core/)!;
    expect(Number(ink[1]) + Number(ink[2])).toBeGreaterThan(.4);
    expect(Number(ink[1]) + Number(ink[2])).toBeLessThan(.52);
    selectionRing.visible = true;
    factions.frame(0);
    expect(batch.visible).toBe(false);
  } finally { factions.dispose(); rings.dispose(); rig.dispose(); }
});
