import * as THREE from 'three';
import { afterEach, expect, it, vi } from 'vitest';
import { FogState, type MapDocument } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { BattleLighting } from '../src/render/battle-lighting.js';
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
    expect(scene.environmentIntensity).toBeGreaterThanOrEqual(.52);
    expect(scene.environmentIntensity).toBeLessThanOrEqual(.60);
    expect(sky.intensity).toBeGreaterThanOrEqual(baked ? .32 : .74);
    expect(sky.intensity).toBeLessThanOrEqual(baked ? .40 : .95);
    expect(rim.intensity).toBeGreaterThanOrEqual(.10);
    expect(rim.intensity).toBeLessThanOrEqual(.18);
    expect(sun.shadow.intensity).toBeGreaterThanOrEqual(.88);
    expect(sun.shadow.intensity).toBeLessThanOrEqual(.94);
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
function ground() {
  const map: MapDocument = { formatVersion: 1, id: 'olive-field', name: 'Olive field', templateId: 'open_plains', seed: 82,
    width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(0),
    placements: [], playerStarts: [], triggers: [] };
  return buildTerrainRig(map);
}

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
