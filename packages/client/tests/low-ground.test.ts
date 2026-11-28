import { expect, it } from 'vitest';
import * as THREE from 'three';
import type { MapDocument } from '@empire/contracts';
import type { AssetManager } from '../src/assets/asset-manager.js';
import { buildTerrainRig } from '../src/render/terrain-builder.js';

it('restores the original terrain shader and filtering on a live switch back from low detail', () => {
  const map: MapDocument = {
    id: 'terrain-detail', name: 'Terrain detail', templateId: 'terrain-detail', seed: 1, width: 2, height: 2,
    terrain: ['grass', 'snow', 'rock', 'shallow_water'], elevation: [0, 1, 2, 0], playerStarts: [], placements: [],
  };
  const texture = new THREE.Texture();
  const terrain = buildTerrainRig(map, { getTexture: () => texture } as unknown as AssetManager, null, 16);
  const material = terrain.terrainMesh.material;
  const fragment = () => {
    const shader = { vertexShader: THREE.ShaderLib.standard.vertexShader,
      fragmentShader: THREE.ShaderLib.standard.fragmentShader, uniforms: {} } as THREE.WebGLProgramParametersWithUniforms;
    material.onBeforeCompile(shader, {} as THREE.WebGLRenderer);
    expect(shader.uniforms.uFogTex!.value).toBe(terrain.fogTexture);
    return shader.fragmentShader;
  };
  try {
    const full = fragment();
    expect(texture.anisotropy).toBe(16);
    terrain.setLowDetail(true);
    expect(fragment()).not.toBe(full);
    expect(texture.anisotropy).toBe(2);
    const version = material.version;
    terrain.setLowDetail(true);
    expect(material.version).toBe(version);
    terrain.setLowDetail(false);
    expect(fragment()).toBe(full);
    expect(texture.anisotropy).toBe(16);
  } finally {
    texture.dispose();
    terrain.dispose();
  }
});
