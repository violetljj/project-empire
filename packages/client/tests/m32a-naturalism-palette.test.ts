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
import { ReliefOutput, SsaoGradePass } from '../src/render/ssao-grade-pass.js';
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
    expect(scene.children.filter(o => o instanceof THREE.Light)).toHaveLength(3);
    expect(scene.children.filter(o => o instanceof THREE.Light && o.castShadow)).toEqual([sun]);
    // Low image-based specular (anti-plastic sheen), diffuse sky fill and a cool modelling fill.
    expect(scene.environmentIntensity).toBeGreaterThanOrEqual(.38);
    expect(scene.environmentIntensity).toBeLessThanOrEqual(.46);
    expect(sky.intensity).toBeGreaterThanOrEqual(baked ? .66 : .9);
    expect(sky.intensity).toBeLessThanOrEqual(baked ? .74 : 1.2);
    expect(sky.color.b).toBeGreaterThan(sky.color.r);
    expect(sky.groundColor.r).toBeGreaterThan(sky.groundColor.b);
    expect(rim.intensity).toBeGreaterThan(.28);
    expect(rim.intensity).toBeLessThan(.42);
    expect(rim.color.b).toBeGreaterThan(rim.color.r);
    expect(sun.shadow.intensity).toBeGreaterThanOrEqual(.73);
    expect(sun.shadow.intensity).toBeLessThanOrEqual(.79);
    expect(sun.intensity).toBeGreaterThanOrEqual(3.05);
    expect(sun.intensity).toBeLessThanOrEqual(3.15);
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

it('grades the beauty buffer in the existing two high-quality draws or one relief draw', () => {
  const camera = new THREE.OrthographicCamera(), focus = new THREE.Vector3(), fog = new THREE.DataTexture();
  const hdr = new THREE.WebGLRenderTarget(2, 2), destination = new THREE.WebGLRenderTarget(2, 2);
  const visible = { value: true };
  const high = new SsaoGradePass(camera, focus, fog, { value: null }, visible);
  const relief = new ReliefOutput(camera, focus, fog, visible);
  const draws: THREE.ShaderMaterial[] = [];
  const renderer = { autoClear: true, setRenderTarget() {},
    render(mesh: THREE.Mesh<THREE.BufferGeometry, THREE.ShaderMaterial>) { draws.push(mesh.material); },
  } as unknown as THREE.WebGLRenderer;
  try {
    high.render(renderer, destination, hdr);
    expect(draws.map(m => m.name)).toEqual(['Contact AO', 'Battlefield grade']);
    expect(draws[0]!.uniforms.beauty).toBeUndefined();
    expect(draws[0]!.fragmentShader).not.toMatch(/(?:texture2D|texelFetch)\(beauty/);
    const grade = draws[1]!;
    expect(grade.toneMapped).toBe(true);
    expect(grade.uniforms.beauty!.value).toBe(hdr.texture);
    expect(grade.uniforms.hasHalo!.value).toBe(false);
    draws.length = 0;
    relief.render(renderer, destination, hdr);
    expect(draws).toEqual([relief.material]);
    expect(relief.material.fragmentShader).toBe(grade.fragmentShader);
  } finally { high.dispose(); relief.dispose(); hdr.dispose(); destination.dispose(); fog.dispose(); }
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

it('softens shared leaves and bark in sight and memory while preserving cutouts and shader identity', () => {
  const vision = new THREE.DataTexture(), fog = new SceneryFog(vision, 1, 1, { value: false });
  const geometry = new THREE.BoxGeometry(), scene = new THREE.Scene();
  scene.environment = new THREE.Texture();
  const leaf = new THREE.MeshStandardMaterial({ name: 'Painted oak_tree foliage', roughness: .72, alphaTest: .5 });
  const needles = new THREE.MeshStandardMaterial({ name: 'Pine needles', roughness: .98, envMapIntensity: .32 });
  const bark = new THREE.MeshStandardMaterial({ name: 'PBR oak_tree', roughness: .76 });
  const berryLeaf = new THREE.MeshStandardMaterial({ name: 'Painted berry_bush foliage', alphaTest: .5 });
  const fruit = new THREE.MeshStandardMaterial({ name: 'PBR berry_bush' });
  const root = new THREE.Group(), model = new THREE.Group();
  model.userData.shaderWarmupKind = 'resource';
  root.add(model.add(new THREE.Mesh(geometry, [leaf, needles, bark, berryLeaf, fruit])));
  const subject = fog.track(model, 0);
  const slots = subject.parts[0]!.lit as THREE.MeshStandardMaterial[];
  const shared = slots[0]!, key = shared.customProgramCacheKey(), version = shared.version;
  const surface = new ScenerySurface(subject);
  scene.add(root);
  try {
    for (const state of [FogState.VISIBLE, FogState.EXPLORED]) {
      fog.update(subject, Uint8Array.of(state));
      const [canopy, pine, trunk, berry, cluster] = subject.parts[0]!.mesh.material as THREE.MeshStandardMaterial[];
      expect(canopy!.roughness).toBe(.93);
      expect(canopy!.envMapIntensity).toBe(.45);
      expect(canopy!.envMap).toBe(scene.environment);
      expect(canopy!.alphaTest).toBe(.5);
      expect([pine!.roughness, pine!.envMapIntensity]).toEqual([.98, .32]);
      expect(trunk!.roughness).toBeGreaterThanOrEqual(.85);
      expect(berry!.alphaTest).toBe(.5);
      expect(cluster!.envMap).toBeNull();
      expect(new Set([canopy!, berry!, cluster!].map(material => material.customProgramCacheKey())).size).toBe(3);
      for (const material of [canopy!, berry!, cluster!]) {
        const shader = { ...THREE.ShaderLib.standard, uniforms: {} } as THREE.WebGLProgramParametersWithUniforms;
        material.onBeforeCompile(shader, {} as THREE.WebGLRenderer);
        expect(shader.fragmentShader).toContain('#include <alphatest_fragment>');
        expect(shader.fragmentShader).toContain('gl_FragColor.rgb = fieldFog');
        expect(shader.fragmentShader.includes('leafMidtone')).toBe(material !== cluster);
        expect(shader.fragmentShader.includes('#define RE_Direct RE_Direct_Foliage')).toBe(material !== cluster);
        expect(shader.fragmentShader.includes('vec3(.92, 1., .93)')).toBe(material === berry);
      }
    }
    expect(slots[0]).toBe(shared);
    expect([shared.customProgramCacheKey(), shared.version]).toEqual([key, version]);
  } finally {
    surface.dispose(); fog.dispose(); vision.dispose(); scene.environment.dispose();
    geometry.dispose(); leaf.dispose(); needles.dispose(); bark.dispose(); berryLeaf.dispose(); fruit.dispose();
  }
});

it('applies substrate floors after packed ORM sampling and preserves authored texture channels', () => {
  const vision = new THREE.DataTexture(), fog = new SceneryFog(vision, 1, 1, { value: false });
  const geometry = new THREE.BoxGeometry(), base = new THREE.Texture(), orm = new THREE.Texture(), normal = new THREE.Texture();
  base.colorSpace = THREE.SRGBColorSpace;
  // Shipped buildings and knights use a single atlas for multiple physical materials.
  const cases = [
    // Material, roughness floor, maximum additional mip bias at strategic zoom.
    ['PBR stone_wall', .88, .75], ['PBR palisade_wall', .85, .75],
    ['PBR house_west_europe_castle', .90, .75], ['PBR town_center_west_europe_dark', .90, .75],
    ['PBR market_west_europe_feudal', .90, .75], ['MAT_TEAM_COLOR', .90, 0],
    ['Painted oak_tree foliage', .93, 0], ['Painted pine_tree foliage', .93, 0], ['PBR knight', .90, 0],
    ['PBR Iron-bound oak trestle', .85, .75], ['PBR Harvest wheat and willow basket', .90, .75],
    ['PBR Wheat awns', .90, .15],
  ] as const;
  const source = cases.map(([name]) => new THREE.MeshStandardMaterial({ name, map: base, normalMap: normal,
    roughness: .7, roughnessMap: orm, metalness: 1, metalnessMap: orm, normalScale: new THREE.Vector2(1, -1),
    alphaTest: name === 'PBR Wheat awns' ? .5 : 0 }));
  const subject = fog.track(new THREE.Group().add(new THREE.Mesh(geometry, source)), 0);
  const surface = new ScenerySurface(subject);
  try {
    expect(subject.parts).toHaveLength(1);
    for (const state of [FogState.VISIBLE, FogState.EXPLORED]) {
      fog.update(subject, Uint8Array.of(state));
      const calibrated = subject.parts[0]!.mesh.material as THREE.MeshStandardMaterial[];
      for (const [i, [, floor, mipBias]] of cases.entries()) {
        const slot = calibrated[i]!;
        expect(slot.map).toBe(base);
        expect(slot.roughnessMap).toBe(orm);
        expect(slot.metalnessMap).toBe(orm);
        expect(slot.normalMap).toBe(normal);
        expect(slot.map!.colorSpace).toBe(THREE.SRGBColorSpace);
        expect(slot.roughnessMap!.colorSpace).toBe(THREE.NoColorSpace);
        expect(slot.normalMap!.colorSpace).toBe(THREE.NoColorSpace);
        expect(slot.normalScale.x).toBeGreaterThan(0);
        expect(slot.normalScale.x).toBeLessThan(1);
        expect(slot.normalScale.y).toBeCloseTo(-slot.normalScale.x);
        const shader = { ...THREE.ShaderLib.standard, uniforms: {} } as THREE.WebGLProgramParametersWithUniforms;
        slot.onBeforeCompile(shader, {} as THREE.WebGLRenderer);
        expect(shader.uniforms.uFieldRoughnessFloor?.value, slot.name).toBeGreaterThanOrEqual(floor);
        expect(shader.uniforms.uSceneryMipBias?.value, slot.name).toBe(mipBias);
        if (mipBias > 0) {
          expect(slot.normalScale.x, slot.name).toBeLessThanOrEqual(.4);
          expect(shader.vertexShader).toContain('projectionMatrix[1][1]');
        }
        const metalSample = shader.fragmentShader.indexOf('#include <metalnessmap_fragment>');
        expect(metalSample).toBeGreaterThan(-1);
        expect(shader.fragmentShader.slice(metalSample)).toContain('uFieldRoughnessFloor');
      }
      expect(new Set(calibrated.filter((_, i) => i !== 6 && i !== 7).map(slot => slot.customProgramCacheKey())).size).toBe(1);
    }
  } finally {
    surface.dispose(); fog.dispose(); geometry.dispose();
    for (const item of [...source, base, orm, normal, vision]) item.dispose();
  }
});

it('retains a restrained forged reflection for steel beside matte leather with scalar PBR', () => {
  const texture = new THREE.DataTexture(), fog = new SceneryFog(texture, 1, 1, { value: true });
  const geometry = new THREE.BoxGeometry();
  const iron = new THREE.MeshStandardMaterial({ name: 'Forged steel', metalness: .92, roughness: .29 });
  const leather = new THREE.MeshStandardMaterial({ name: 'Dark leather', metalness: 0, roughness: .29 });
  const subject = fog.track(new THREE.Group().add(new THREE.Mesh(geometry, [iron, leather])), 0);
  try {
    fog.update(subject, Uint8Array.of(FogState.VISIBLE));
    const [metal, hide] = subject.parts[0]!.mesh.material as THREE.MeshStandardMaterial[];
    expect(metal!.metalness).toBe(iron.metalness);
    expect(metal!.roughness).toBeGreaterThan(.35);
    expect(metal!.roughness).toBeLessThan(.6);
    expect(hide!.roughness).toBeGreaterThanOrEqual(.85);
    expect(metal!.customProgramCacheKey()).toBe(hide!.customProgramCacheKey());
  } finally { fog.dispose(); texture.dispose(); geometry.dispose(); iron.dispose(); leather.dispose(); }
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

it('bakes coherent patches across several tiles of open grass', () => {
  const rig = ground();
  try {
    const mask = rig.terrainMesh.geometry.getAttribute('aFieldPatch');
    expect(mask.count).toBe((size + 1) ** 2);
    expect(mask.normalized).toBe(true);
    for (const channel of [0, 1]) {
      let adjacent = 0, fourTiles = 0;
      for (let z = 0; z <= size; z++) for (let x = 0; x <= size - 4; x++) {
        const i = z * (size + 1) + x;
        const pigment = mask.getComponent(i, channel);
        adjacent += Math.abs(pigment - mask.getComponent(i + 1, channel));
        fourTiles += Math.abs(pigment - mask.getComponent(i + 4, channel));
      }
      expect(fourTiles / ((size + 1) * (size - 3))).toBeGreaterThan(.08);
      expect(fourTiles).toBeGreaterThan(adjacent * 1.35);
    }
  } finally { rig.dispose(); }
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
