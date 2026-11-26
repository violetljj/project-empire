import * as THREE from 'three';
import { FogState } from '@empire/contracts';
import { FOG_GLSL } from './terrain-builder.js';
import { fogPaletteUniforms } from './scene-palette.js';

interface FogMaterials {
  lit: THREE.Material | THREE.Material[];
  remembered: THREE.Material | THREE.Material[];
}

export interface FogSubject {
  root: THREE.Object3D;
  tileIndex: number;
  state: number;
  parts: Array<FogMaterials & { mesh: THREE.Mesh }>;
}

/** Model fragments and terrain use the same map-space visibility texture, including overhanging geometry. */
export class SceneryFog {
  private readonly variants = new Map<THREE.Material, { lit: THREE.Material; remembered: THREE.Material }>();
  private readonly tileSize: THREE.Vector2;

  constructor(private readonly texture: THREE.DataTexture, width: number, height: number) {
    this.tileSize = new THREE.Vector2(1 / width, 1 / height);
  }

  track(root: THREE.Object3D, tileIndex: number): FogSubject {
    const parts: FogSubject['parts'] = [];
    root.traverse((mesh) => {
      if (!(mesh instanceof THREE.Mesh)) return;
      const source = mesh.material;
      const lit = Array.isArray(source)
        ? source.map((m) => this.forMaterial(m).lit)
        : this.forMaterial(source).lit;
      const remembered = Array.isArray(source)
        ? source.map((m) => this.forMaterial(m).remembered)
        : this.forMaterial(source).remembered;
      parts.push({ mesh, lit, remembered });
      mesh.material = lit;
    });
    root.visible = false;
    return { root, tileIndex, state: FogState.UNEXPLORED, parts };
  }

  update(subject: FogSubject, grid: Uint8Array): void {
    const state = grid[subject.tileIndex] ?? FogState.UNEXPLORED;
    if (subject.state === state) return;
    subject.state = state;
    subject.root.visible = state !== FogState.UNEXPLORED;
    if (!subject.root.visible) return;
    for (const p of subject.parts) {
      p.mesh.material = state === FogState.VISIBLE ? p.lit : p.remembered;
    }
  }

  dispose(): void {
    for (const { lit, remembered } of this.variants.values()) {
      lit.dispose();
      remembered.dispose();
    }
    this.variants.clear();
  }

  private forMaterial(source: THREE.Material) {
    let pair = this.variants.get(source);
    if (!pair) {
      pair = { lit: this.createVariant(source, false), remembered: this.createVariant(source, true) };
      this.variants.set(source, pair);
    }
    return pair;
  }

  private createVariant(source: THREE.Material, remembered: boolean): THREE.Material {
    const material = source.clone();
    material.customProgramCacheKey = () => 'empire-scenery-fog';
    material.onBeforeCompile = (shader) => {
      shader.uniforms.uFogTex = { value: this.texture };
      shader.uniforms.uTileSize = { value: this.tileSize };
      shader.uniforms.uVisibilityLimit = { value: remembered ? 0 : 1 };
      Object.assign(shader.uniforms, fogPaletteUniforms);
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec2 vGround;')
        .replace('#include <project_vertex>', `#include <project_vertex>
          vGround = (modelMatrix * vec4(transformed, 1.0)).xz;`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>\n${FOG_GLSL}\nuniform float uVisibilityLimit;`)
        .replace('#include <fog_fragment>', `#include <fog_fragment>
          if (texture2D(uFogTex, (floor(vGround) + 0.5) * uTileSize).g < 0.1) discard;
          gl_FragColor.rgb = fieldFog(gl_FragColor.rgb, vGround, uVisibilityLimit);`);
    };
    return material;
  }
}
