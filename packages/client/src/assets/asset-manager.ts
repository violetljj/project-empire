import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import {
  AssetManifestSchema,
  TEAM_COLORS,
  TEAM_COLOR_MATERIAL_NAME,
  type AgeId,
  type ArchStyleId,
  type AssetManifest,
  type EntityRenderState,
  type ModelAssetEntry,
} from '@empire/contracts';

interface CachedModel {
  scene: THREE.Group;
  animations: THREE.AnimationClip[];
}

export interface CreatedEntityVisual {
  group: THREE.Group;
  animations: THREE.AnimationClip[];
}

/**
 * Loads Blender 5.3.0-generated .glb assets via manifest.json,
 * clones skinned/animated hierarchies safely with SkeletonUtils,
 * dynamically swaps MAT_TEAM_COLOR slots, and resolves 2D icons & seamless terrain textures.
 */
export class AssetManager {
  private manifest: AssetManifest | null = null;
  private readonly loader = new GLTFLoader();
  private readonly texLoader = new THREE.TextureLoader();
  private readonly prototypeCache = new Map<string, CachedModel>();
  private readonly textureCache = new Map<string, THREE.Texture>();
  private readonly teamMaterials = new Map<number, THREE.MeshStandardMaterial>();

  async init(): Promise<void> {
    try {
      const res = await fetch('/assets/manifest.json');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      this.manifest = AssetManifestSchema.parse(json);

      await Promise.all([
        ...this.manifest.models.map(async (entry) => {
          try {
            const gltf = await this.loader.loadAsync(entry.url);
            const root = gltf.scene;
            root.traverse((obj) => {
              if (obj instanceof THREE.Mesh) {
                obj.castShadow = true;
                obj.receiveShadow = true;
              }
            });
            this.prototypeCache.set(entry.id, {
              scene: root,
              animations: gltf.animations ?? [],
            });
          } catch (err) {
            console.warn(`[AssetManager] Failed loading ${entry.url}, using fallback:`, err);
          }
        }),
        ...Object.entries(this.manifest.textures).map(async ([key, url]) => {
          try {
            const tex = await this.texLoader.loadAsync(url);
            tex.wrapS = THREE.RepeatWrapping;
            tex.wrapT = THREE.RepeatWrapping;
            tex.colorSpace = THREE.SRGBColorSpace;
            tex.anisotropy = 4;
            this.textureCache.set(key, tex);
          } catch (err) {
            console.warn(`[AssetManager] Failed loading texture ${url}:`, err);
          }
        }),
      ]);
    } catch (err) {
      console.warn('[AssetManager] Manifest load failed, running in pure fallback mode:', err);
    }
  }

  getTexture(key: string): THREE.Texture | undefined {
    return this.textureCache.get(key);
  }

  hasModel(logicalKey: string): boolean {
    if (!this.manifest) return false;
    const entry = this.manifest.models.find((m) => m.logicalKey === logicalKey);
    return Boolean(entry && this.prototypeCache.has(entry.id));
  }

  createPropVisual(logicalKey: string): THREE.Group | null {
    if (!this.manifest) return null;
    const entry = this.manifest.models.find((m) => m.logicalKey === logicalKey);
    const proto = entry ? this.prototypeCache.get(entry.id) : undefined;
    if (!proto) return null;
    const clone = SkeletonUtils.clone(proto.scene) as THREE.Group;
    clone.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
      }
    });
    return clone;
  }

  getIconUrl(defId: string, archStyle: ArchStyleId = 'west_europe', age: AgeId = 'dark'): string | undefined {
    if (!this.manifest) return undefined;
    const entry = this.resolveEntry(defId, archStyle, age);
    if (entry && this.manifest.icons[entry.id]) {
      return this.manifest.icons[entry.id];
    }
    if (this.manifest.icons[defId]) {
      return this.manifest.icons[defId];
    }
    return undefined;
  }

  getTeamMaterial(colorIndex: number): THREE.MeshStandardMaterial {
    const idx = ((colorIndex % TEAM_COLORS.length) + TEAM_COLORS.length) % TEAM_COLORS.length;
    let mat = this.teamMaterials.get(idx);
    if (!mat) {
      mat = new THREE.MeshStandardMaterial({
        color: new THREE.Color(TEAM_COLORS[idx] ?? '#2b6cb0'),
        roughness: 0.58,
        metalness: 0.08,
        flatShading: true,
      });
      this.teamMaterials.set(idx, mat);
    }
    return mat;
  }

  private resolveEntry(defId: string, archStyle: ArchStyleId, age: AgeId): ModelAssetEntry | undefined {
    if (!this.manifest) return undefined;
    let match = this.manifest.models.find(
      (m) => m.logicalKey === defId && m.archStyle === archStyle && m.age === age,
    );
    if (match) return match;
    match = this.manifest.models.find((m) => m.logicalKey === defId && m.archStyle === archStyle);
    if (match) return match;
    match = this.manifest.models.find(
      (m) => m.logicalKey === defId && m.archStyle === 'west_europe' && m.age === age,
    );
    if (match) return match;
    return this.manifest.models.find((m) => m.logicalKey === defId);
  }

  createEntityVisual(entity: EntityRenderState, colorIndex: number): CreatedEntityVisual {
    const entry = this.resolveEntry(entity.defId, entity.archStyle, entity.age);
    const proto = entry ? this.prototypeCache.get(entry.id) : undefined;

    if (proto) {
      const clonedRoot = SkeletonUtils.clone(proto.scene) as THREE.Group;
      const teamMat = this.getTeamMaterial(colorIndex);
      clonedRoot.traverse((obj) => {
        if (obj instanceof THREE.Mesh) {
          if (Array.isArray(obj.material)) {
            obj.material = obj.material.map((m) =>
              m.name === TEAM_COLOR_MATERIAL_NAME ? teamMat : m,
            );
          } else if (obj.material && obj.material.name === TEAM_COLOR_MATERIAL_NAME) {
            obj.material = teamMat;
          }
          obj.castShadow = true;
          obj.receiveShadow = true;
        }
      });
      if (entry && entry.scale !== 1) {
        clonedRoot.scale.setScalar(entry.scale);
      }
      return {
        group: clonedRoot,
        animations: proto.animations,
      };
    }

    return {
      group: this.createFallbackMesh(entity, colorIndex),
      animations: [],
    };
  }

  private createFallbackMesh(entity: EntityRenderState, colorIndex: number): THREE.Group {
    const group = new THREE.Group();
    const teamMat = this.getTeamMaterial(colorIndex);
    const stoneMat = new THREE.MeshStandardMaterial({ color: 0x9b9284, roughness: 0.88, flatShading: true });
    const woodMat = new THREE.MeshStandardMaterial({ color: 0x6b4423, roughness: 0.85, flatShading: true });
    const roofMat = new THREE.MeshStandardMaterial({ color: 0xa44a2a, roughness: 0.75, flatShading: true });

    if (entity.kind === 'building') {
      const w = (entity.footprintTilesX ?? 2) * 0.88;
      const d = (entity.footprintTilesY ?? 2) * 0.88;
      const h = entity.defId === 'watch_tower' ? 2.6 : entity.defId === 'barracks' ? 1.4 : 1.05;

      const base = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), stoneMat);
      base.position.y = h / 2;
      base.castShadow = true;
      base.receiveShadow = true;
      group.add(base);

      const roof = new THREE.Mesh(new THREE.ConeGeometry(Math.max(w, d) * 0.72, 0.85, 4), roofMat);
      roof.position.y = h + 0.42;
      roof.rotation.y = Math.PI / 4;
      roof.castShadow = true;
      group.add(roof);

      const banner = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.55, 0.42), teamMat);
      banner.position.set(w * 0.35, h * 0.65, d * 0.52);
      group.add(banner);
    } else if (entity.kind === 'unit') {
      const body = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.2, 0.55, 7), teamMat);
      body.position.y = 0.28;
      body.castShadow = true;
      group.add(body);

      const head = new THREE.Mesh(
        new THREE.IcosahedronGeometry(0.13, 0),
        new THREE.MeshStandardMaterial({ color: 0xe6bfa0, roughness: 0.7, flatShading: true }),
      );
      head.position.y = 0.66;
      head.castShadow = true;
      group.add(head);
    } else {
      const rock = new THREE.Mesh(new THREE.DodecahedronGeometry(0.42, 0), woodMat);
      rock.position.y = 0.35;
      rock.castShadow = true;
      group.add(rock);
    }

    return group;
  }
}
