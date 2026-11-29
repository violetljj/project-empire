import * as THREE from 'three';
import type { ResourceType } from '@empire/contracts';
import { isModelMesh } from '../assets/model-nodes.js';
import { buildProjectedGeometry } from './scenery-instances.js';

interface Page {
  geometry: THREE.BufferGeometry;
  material: THREE.Material | THREE.Material[];
  name: string;
  receiveShadow: boolean;
  parts: Set<Part>;
  active: Part[];
  mesh?: THREE.InstancedMesh;
}

interface Outfit {
  row: number;
  vertices: number;
}

interface Part {
  socket: THREE.Object3D;
  page: Page;
  local?: THREE.Matrix4;
  outfit?: Outfit;
  slot: number;
  written: THREE.Matrix4;
}

type Accessory = string | { type: ResourceType; bag: THREE.Object3D };

// Smallest tested weld cells that keep the authored textured packs within 400 triangles.
const packCell: Record<ResourceType, number> = { wood: .042, food: .056, gold: .046, stone: .013 };

function triangleCount(geometry: THREE.BufferGeometry): number {
  return (geometry.index?.count ?? geometry.getAttribute('position').count) / 3;
}

export class VillagerAccessoryBatch {
  private readonly pages: Page[] = [];
  private readonly sockets = new Map<THREE.Object3D, Part[]>();
  private readonly packPages = new Map<THREE.BufferGeometry, Page[]>();
  private readonly ownedGeometry = new Set<THREE.BufferGeometry>();
  private readonly outfits = new Map<string, Outfit>();
  private outfitPage?: Page;
  private atlas?: THREE.DataTexture;
  private readonly world = new THREE.Matrix4();

  constructor(private readonly scene: THREE.Scene) {}

  prepareOutfits(pieces: Iterable<[string, THREE.BufferGeometry]>, cloth: THREE.MeshStandardMaterial): void {
    if (this.outfitPage) return;
    const wardrobe = [...pieces];
    const width = Math.max(...wardrobe.map(([, g]) => g.getAttribute('position').count));
    const height = wardrobe.length * 2;
    const texels = new Float32Array(width * height * 4);
    for (const [i, [name, geometry]] of wardrobe.entries()) {
      const positions = geometry.getAttribute('position'), colors = geometry.getAttribute('color');
      const row = i * 2;
      this.outfits.set(name, { row, vertices: positions.count });
      for (let v = 0; v < positions.count; v++) {
        const offset = (row * width + v) * 4;
        const colorOffset = offset + 4 * width;
        texels[offset] = positions.getX(v);
        texels[offset + 1] = positions.getY(v);
        texels[offset + 2] = positions.getZ(v);
        texels[colorOffset] = colors.getX(v);
        texels[colorOffset + 1] = colors.getY(v);
        texels[colorOffset + 2] = colors.getZ(v);
      }
    }
    const atlas = this.atlas = new THREE.DataTexture(texels, width, height, THREE.RGBAFormat, THREE.FloatType);
    atlas.name = 'Villager outfit positions and vertex colors';
    atlas.needsUpdate = true;
    const material = cloth.clone();
    material.customProgramCacheKey = () => 'villager-outfit-atlas';
    material.onBeforeCompile = shader => {
      shader.uniforms.outfitAtlas = { value: atlas };
      // The wardrobe is painted flat-shaded cloth. A row stores its real vertices
      // and colors. Zeroed padding forms degenerate triangles and never rasterizes.
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nuniform sampler2D outfitAtlas;\nattribute float outfitRow;')
        .replace('#include <color_vertex>', `ivec2 outfitVertex = ivec2(gl_VertexID, int(outfitRow));
          vColor = texelFetch(outfitAtlas, outfitVertex + ivec2(0, 1), 0).rgb;`)
        .replace('#include <begin_vertex>', 'vec3 transformed = texelFetch(outfitAtlas, outfitVertex, 0).xyz;');
    };
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(width * 3), 3));
    this.outfitPage = this.addPage(geometry, material, 'Villager role outfits', false);
  }

  track(socket: THREE.Object3D, accessory: Accessory): void {
    this.untrack(socket);
    const parts: Part[] = [];
    if (typeof accessory === 'string') {
      const outfit = this.outfits.get(accessory);
      if (outfit && this.outfitPage) parts.push(this.addPart(this.outfitPage, socket, undefined, outfit));
    } else {
      const { bag, type } = accessory;
      bag.updateMatrixWorld(true);
      bag.traverseVisible(source => {
        if (!isModelMesh(source)) return;
        const page = this.carryPage(source, type);
        parts.push(this.addPart(page, socket, source.matrixWorld.clone()));
      });
    }
    if (parts.length) this.sockets.set(socket, parts);
  }

  untrack(socket: THREE.Object3D): void {
    const parts = this.sockets.get(socket);
    if (!parts) return;
    for (const part of parts) part.page.parts.delete(part);
    this.sockets.delete(socket);
  }

  private addPart(page: Page, socket: THREE.Object3D, local?: THREE.Matrix4, outfit?: Outfit): Part {
    const part: Part = { page, socket, local, outfit, slot: -1, written: new THREE.Matrix4() };
    page.parts.add(part);
    return part;
  }

  private addPage(geometry: THREE.BufferGeometry, material: Page['material'], name: string, receiveShadow: boolean): Page {
    const page: Page = { geometry, material, name, receiveShadow, parts: new Set(), active: [] };
    this.pages.push(page);
    return page;
  }

  private carryPage(source: THREE.Mesh, type: ResourceType): Page {
    const original = source.geometry;
    let pages = this.packPages.get(original);
    if (!pages) this.packPages.set(original, pages = []);
    const existing = pages.find(page => page.material === source.material && page.receiveShadow === source.receiveShadow);
    if (existing) return existing;
    let geometry = pages[0]?.geometry;
    if (!geometry) {
      geometry = triangleCount(original) > 400 ? buildProjectedGeometry(original, packCell[type])?.geometry : undefined;
      if (geometry) this.ownedGeometry.add(geometry);
      else geometry = original;
    }
    const page = this.addPage(geometry, source.material, 'Villager carry ' + type, source.receiveShadow);
    pages.push(page);
    return page;
  }

  private visible(socket: THREE.Object3D): boolean {
    for (let node: THREE.Object3D | null = socket; node; node = node.parent) {
      if (!node.visible) return false;
      if (node === this.scene) return true;
    }
    return false;
  }

  private releaseMesh(page: Page): void {
    page.mesh?.removeFromParent();
    page.mesh?.dispose();
    page.mesh = undefined;
    if (page === this.outfitPage) page.geometry.dispose();
  }

  private grow(page: Page, size: number): THREE.InstancedMesh {
    if (page.mesh) this.releaseMesh(page);
    const capacity = THREE.MathUtils.ceilPowerOfTwo(size);
    if (page === this.outfitPage) {
      const rows = new THREE.InstancedBufferAttribute(new Float32Array(capacity), 1).setUsage(THREE.DynamicDrawUsage);
      page.geometry.setAttribute('outfitRow', rows.onUpload(() => rows.clearUpdateRanges()));
    }
    const mesh = page.mesh = new THREE.InstancedMesh(page.geometry, page.material, capacity);
    mesh.name = page.name;
    mesh.castShadow = mesh.frustumCulled = mesh.matrixAutoUpdate = mesh.matrixWorldAutoUpdate = false;
    mesh.receiveShadow = page.receiveShadow;
    const matrices = mesh.instanceMatrix;
    matrices.setUsage(THREE.DynamicDrawUsage).onUpload(() => matrices.clearUpdateRanges());
    this.scene.add(mesh);
    return mesh;
  }

  /** Submit the current sockets after the battlefield has propagated animated matrices. */
  frame(): void {
    for (const page of this.pages) {
      const active = page.active;
      active.length = 0;
      for (const part of page.parts) {
        if (this.visible(part.socket)) active.push(part);
        else part.slot = -1;
      }
      if (!active.length) {
        if (page.mesh) { page.mesh.count = 0; page.mesh.visible = false; }
        continue;
      }
      const resized = !page.mesh || page.mesh.instanceMatrix.count < active.length;
      const mesh = resized ? this.grow(page, active.length) : page.mesh!;
      const rows = page.geometry.getAttribute('outfitRow') as THREE.InstancedBufferAttribute | undefined;
      let matricesDirty = false, rowsDirty = false, vertices = 0;
      for (let slot = 0; slot < active.length; slot++) {
        const part = active[slot]!;
        const movedSlot = resized || part.slot !== slot;
        const matrix = part.local ? this.world.multiplyMatrices(part.socket.matrixWorld, part.local) : part.socket.matrixWorld;
        if (movedSlot || !part.written.equals(matrix)) {
          part.written.copy(matrix);
          mesh.setMatrixAt(slot, matrix);
          mesh.instanceMatrix.addUpdateRange(slot * 16, 16);
          matricesDirty = true;
        }
        if (part.outfit && rows) {
          vertices = Math.max(vertices, part.outfit.vertices);
          if (movedSlot || rows.getX(slot) !== part.outfit.row) {
            rows.setX(slot, part.outfit.row).addUpdateRange(slot, 1);
            rowsDirty = true;
          }
        }
        part.slot = slot;
      }
      if (matricesDirty) mesh.instanceMatrix.needsUpdate = true;
      if (rowsDirty && rows) rows.needsUpdate = true;
      if (rows) page.geometry.setDrawRange(0, vertices);
      mesh.count = active.length;
      mesh.visible = true;
    }
  }

  dispose(): void {
    for (const page of this.pages) this.releaseMesh(page);
    for (const geometry of this.ownedGeometry) geometry.dispose();
    (this.outfitPage?.material as THREE.Material | undefined)?.dispose();
    this.atlas?.dispose();
    this.atlas = this.outfitPage = undefined;
    this.pages.length = 0;
    this.packPages.clear();
    this.sockets.clear();
    this.outfits.clear();
    this.ownedGeometry.clear();
  }
}
