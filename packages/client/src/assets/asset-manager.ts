import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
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

/**
 * Loads Blender 5.3.0-generated .glb assets via manifest.json,
 * dynamically applies player team colors to MAT_TEAM_COLOR slots,
 * and gracefully falls back to clean stylized procedural meshes for unmodeled entities.
 */
export class AssetManager {
  private manifest: AssetManifest | null = null;
  private readonly loader = new GLTFLoader();
  private readonly prototypeCache = new Map<string, THREE.Group>();
  private readonly teamMaterials = new Map<number, THREE.MeshStandardMaterial>();

  async init(): Promise<void> {
    try {
      const res = await fetch('/assets/manifest.json');
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      this.manifest = AssetManifestSchema.parse(json);

      await Promise.all(
        this.manifest.models.map(async (entry) => {
          try {
            const gltf = await this.loader.loadAsync(entry.url);
            const root = gltf.scene;
            root.traverse((obj) => {
              if (obj instanceof THREE.Mesh) {
                obj.castShadow = true;
                obj.receiveShadow = true;
              }
            });
            this.prototypeCache.set(entry.id, root);
          } catch (err) {
            console.warn(`[AssetManager] Failed loading ${entry.url}, using fallback:`, err);
          }
        }),
      );
    } catch (err) {
      console.warn('[AssetManager] Manifest load failed, running in pure fallback mode:', err);
    }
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
    // 1. Exact civ archStyle + age
    let match = this.manifest.models.find(
      (m) => m.logicalKey === defId && m.archStyle === archStyle && m.age === age,
    );
    if (match) return match;
    // 2. Same logicalKey + archStyle (any age)
    match = this.manifest.models.find((m) => m.logicalKey === defId && m.archStyle === archStyle);
    if (match) return match;
    // 3. Generic fallback in manifest
    return this.manifest.models.find((m) => m.logicalKey === defId);
  }

  createEntityVisual(entity: EntityRenderState, colorIndex: number): THREE.Group {
    const entry = this.resolveEntry(entity.defId, entity.archStyle, entity.age);
    const proto = entry ? this.prototypeCache.get(entry.id) : undefined;

    if (proto) {
      const clone = proto.clone(true);
      const teamMat = this.getTeamMaterial(colorIndex);
      clone.traverse((obj) => {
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
        clone.scale.setScalar(entry.scale);
      }
      return clone;
    }

    return this.createFallbackMesh(entity, colorIndex);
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
