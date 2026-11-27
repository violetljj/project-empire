import * as THREE from 'three';
import { TEAM_COLOR_MATERIAL_NAME, type EntityDef, type EntityRenderState } from '@empire/contracts';
import { isModelMesh } from '../assets/model-nodes.js';
import { isTreeResource } from './cultural-scenery.js';

// Independent samples let neighbours keep their appearance across era changes, fog and replays.
function sample(id: number, channel: number): number {
  let bits = id ^ Math.imul(channel + 1, 0x9e3779b9);
  bits = Math.imul(bits ^ (bits >>> 16), 0x21f0aaad);
  bits = Math.imul(bits ^ (bits >>> 15), 0x735a2d97);
  return ((bits ^ (bits >>> 15)) >>> 0) / 0x100000000;
}

type Pigment = readonly [red: number, green: number, blue: number];
// These exact material siblings differ only in their linear diffuse colour.
export const swatchBases = new WeakMap<THREE.Material, THREE.MeshStandardMaterial>();
// Linear multipliers retain the original painted albedo, grain and PBR response.
const leaves: Pigment[] = [[1.16,1.04,.79], [.90,1.06,.88], [.73,.88,.93], [.96,1,.98], [1.54,.85,.55]];
const blossoms: Pigment[] = [[1.07,1,.98],[1.05,.91,.90],[1,.94,1.06],[.99,1.06,1.02],[1.08,.89,.97]];
const stone: Pigment[] = [[1.10,1,.89], [.88,.95,1.07], [1,.99,.98]];
const grain: Pigment[] = [[.74,1.11,.70], [1.08,1.01,.85], [1.18,.86,.58]];
const masonry: Pigment[] = [[1.08,.99,.88], [.87,.94,1.02], [.98,.96,.93]];
const fleece: Pigment[] = [[1.02,1,.94], [1,.86,.65], [.14,.085,.06]];
const coats: Pigment[] = [[1.17,.84,.74], [1.02,1.04,.93], [.63,.67,.75]];
const moss: Pigment = [.79,.95,.71];

function isStandard(mat: THREE.Material): mat is THREE.MeshStandardMaterial {
  return 'isMeshStandardMaterial' in mat && mat.isMeshStandardMaterial === true;
}

// The outer group belongs to the pose systems (heading, recoil, fall). Keep authored
// variation one level below it so a snapshot or a chop never erases a tree's silhouette.
function turnResource(model: THREE.Group, id: number, tilt: number): void {
  const shape = new THREE.Group();
  shape.name = 'Resource silhouette';
  shape.add(...model.children);
  const azimuth = sample(id, 3) * Math.PI * 2;
  const lean = sample(id, 4) * tilt;
  shape.rotation.set(Math.cos(azimuth) * lean, sample(id, 2) * Math.PI * 2, Math.sin(azimuth) * lean, 'YXZ');
  model.add(shape);
}

type Mask = 'root' | 'pied' | 'horse';
const white: Pigment = [1,1,1], woolPatch: Pigment = [.77,.67,.52];

/** Battlefield-owned swatches. Fog and damage copy these immutable source materials on demand. */
export class EntityVariety {
  private readonly paints = new Map<THREE.MeshStandardMaterial, Map<string, THREE.MeshStandardMaterial>>();
  private readonly paintedMeshes = new Map<THREE.BufferGeometry, Map<string, THREE.BufferGeometry>>();
  private readonly coatMasks = new WeakMap<THREE.Matrix4[], Uint32Array>();

  apply(entity: EntityRenderState, model: THREE.Group, def?: EntityDef): void {
    const { defId: key, id } = entity;
    const width = sample(id, 0), height = sample(id, 1), colour = sample(id, 5);
    const shade = Math.floor(colour * 3);
    const tree = isTreeResource(key), bush = key === 'berry_bush';
    const mine = key === 'stone_mine' || key === 'gold_mine';
    const farm = key === 'farm', house = key === 'house', wall = key.endsWith('_wall');
    const animal = key === 'sheep' || key === 'deer';
    const mounted = def?.tags.includes('cavalry') ?? false;
    if (tree || bush) {
      const spread = .84 + .34 * width;
      model.scale.x *= spread; model.scale.z *= spread;
      model.scale.y *= .78 + .46 * height;
      turnResource(model, id, THREE.MathUtils.degToRad(tree ? 4.5 : 2.5));
    } else if (mine) {
      const typical = def?.resourceNode?.initialAmount ?? 800;
      const reserve = (entity.resourceInitial ?? typical) / typical;
      const richness = reserve / (1 + reserve);
      const spread = .84 + .36 * (.70 * width + .30 * richness);
      model.scale.x *= spread; model.scale.z *= spread;
      model.scale.y *= .76 + .48 * (.66 * height + .34 * richness);
      turnResource(model, id, 0);
    } else if (farm || house) {
      if ((entity.footprintTilesX ?? def?.footprint.tilesX) === (entity.footprintTilesY ?? def?.footprint.tilesY))
        model.rotateY(Math.floor(sample(id, 2) * 4) * Math.PI / 2);
    } else if (wall) {
      model.scale.y *= .97 + .06 * height;
    } else if (animal) {
      model.scale.multiplyScalar(.85 + .29 * height);
      if (key === 'deer') return;
    } else if (entity.kind === 'unit' && def?.tags.includes('military') && !def.tags.includes('siege')) {
      model.scale.y *= .95 + .10 * height;
      if (!mounted) return;
    } else return;

    const leaf = colour > .94 ? 4 : Math.floor(colour * 4 / .94);
    const wool = colour < .12 ? 2 : colour < .53 ? 1 : 0;
    model.traverse(mesh => {
      if (!isModelMesh(mesh)) return;
      // GLTFLoader splits primitives by material. A custom multi-slot mesh can share
      // vertices across face groups; keep its masks off the other slots.
      const single = !Array.isArray(mesh.material) || mesh.material.length === 1;
      const select = (mat: THREE.Material): THREE.Material => {
        if (!isStandard(mat) || mat.name === TEAM_COLOR_MATERIAL_NAME) return mat;
        const name = mat.name;
        if (key === 'sakura_tree' && /sakura|petal|blossom|canopy/i.test(name+' '+mesh.name))
          return this.swatch(mat, blossoms[leaf]!);
        if (key === 'bamboo_grove' && /bamboo|cane|culm/i.test(name+' '+mesh.name))
          return this.swatch(mat, leaves[shade]!);
        // Wheat cards have neutral transmitted light. Preserve it so fields do not seed the lamp bloom.
        if (farm && /wheat|awn|barley|oat|crop/i.test(name)) return this.swatch(mat, grain[shade]!);
        if (mat.emissive.r || mat.emissive.g || mat.emissive.b) return mat;
        if ((tree || bush) && /foliage|leaves|needles|fronds|^Timber$/i.test(name))
          return this.swatch(mat, leaves[leaf]!);
        if (single && tree && /^(?:Trunk|Bark)/i.test(mesh.name) && mat.vertexColors)
          this.bake(mesh, moss, 'root');
        if (mine && /granite|limestone|bedrock|marble|rock|stone|^Timber$/i.test(name)) return this.swatch(mat, stone[shade]!);
        if ((house || wall) && /^(?:PBR |Timber$|Roof tile$|Rough stone$)|thatch|plaster|masonry/i.test(name))
          return this.swatch(mat, masonry[shade]!);
        if (key === 'sheep' && /fleece|wool|staple/i.test(name)) {
          if (single && wool === 2 && mat.vertexColors) this.bake(mesh, fleece[wool]!, 'pied');
          else return this.swatch(mat, fleece[wool]!);
        }
        if (single && mounted && mesh instanceof THREE.SkinnedMesh && mat.vertexColors &&
            mesh.geometry.hasAttribute('skinIndex') && mesh.geometry.hasAttribute('skinWeight')) {
          const joints = this.horseBones(mesh.skeleton);
          if (joints.some(value => value !== 0)) this.bake(mesh, coats[shade]!, 'horse', joints);
        }
        return mat;
      };
      mesh.material = Array.isArray(mesh.material) ? mesh.material.map(select) : select(mesh.material);
    });
  }

  // The rider, tack, armour and mount share one atlas. Use the actual skin's horse
  // bones, then restrict the dye to brown vertex paint to protect painted steel.
  private horseBones(skeleton: THREE.Skeleton): Uint32Array {
    let mask = this.coatMasks.get(skeleton.boneInverses);
    if (!mask) {
      mask = new Uint32Array(Math.ceil(skeleton.bones.length / 32));
      for (const [index, bone] of skeleton.bones.entries()) {
        if (/^(Withers|HorseHead|Tail|(?:Front|Hind)[._]?[LR])/.test(bone.name)) {
          const word = index >>> 5;
          mask[word] = mask[word]! | (1 << (index & 31));
        }
      }
      this.coatMasks.set(skeleton.boneInverses, mask);
    }
    return mask;
  }

  // Paint in bind space once per geometry and shade; skinned poses use the stock PBR program.
  private bake(mesh: THREE.Mesh, ink: Pigment, mask: Mask, joints?: Uint32Array): void {
    const source = mesh.geometry, src = source.getAttribute('color'), pos = source.getAttribute('position');
    if (!src || !pos || (src.itemSize !== 3 && src.itemSize !== 4)) return;
    let variants = this.paintedMeshes.get(source);
    if (!variants) this.paintedMeshes.set(source, variants = new Map());
    const key = [mask, ink, joints].join('/');
    const prior = variants.get(key);
    if (prior) { mesh.geometry = prior; return; }

    const bones = source.getAttribute('skinIndex'), weights = source.getAttribute('skinWeight');
    const from = mask === 'horse' ? white : ink;
    const to = mask === 'horse' ? ink : mask === 'pied' ? woolPatch : white;
    const { smoothstep, lerp } = THREE.MathUtils;
    const colors = new THREE.BufferAttribute(new Float32Array(src.count * src.itemSize), src.itemSize);
    for (let i = 0; i < src.count; i++) {
      const r = src.getX(i), g = src.getY(i), b = src.getZ(i);
      let coverage: number;
      if (joints) {
        let horse = 0;
        for (let j = 0; j < 4; j++) {
          const bone = bones.getComponent(i, j);
          if (joints[bone >>> 5]! & (1 << (bone & 31))) horse += weights.getComponent(i, j);
        }
        coverage = horse * smoothstep(r - b, .004, .055) * smoothstep(r - g, 0, .029);
      } else {
        const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
        coverage = mask === 'pied'
          ? smoothstep(Math.sin(z * 17 + x * 9) + .57 * Math.sin(y * 24 - z * 5), .84, 1.26)
          : smoothstep(y, .01, .22 + .055 * Math.sin(x * 11 + z * 7));
      }
      colors.setXYZ(i,
        r * lerp(from[0], to[0], coverage),
        g * lerp(from[1], to[1], coverage),
        b * lerp(from[2], to[2], coverage));
      if (src.itemSize === 4) colors.setW(i, src.getW(i));
    }
    const view = new THREE.BufferGeometry();
    view.name = source.name;
    view.attributes = { ...source.attributes, color: colors };
    view.index = source.index;
    view.indirect = source.indirect;
    view.groups = source.groups;
    view.drawRange = source.drawRange;
    view.morphAttributes = source.morphAttributes;
    view.morphTargetsRelative = source.morphTargetsRelative;
    view.boundingBox = source.boundingBox;
    view.boundingSphere = source.boundingSphere;
    view.userData = source.userData;
    variants.set(key, view);
    mesh.geometry = view;
  }

  private swatch(source: THREE.MeshStandardMaterial, ink: Pigment) {
    let variants = this.paints.get(source);
    if (!variants) this.paints.set(source, variants = new Map());
    const key = ink.join(',');
    const known = variants.get(key);
    if (known) return known;
    const mat = source.clone(), tint = new THREE.Color(...ink);
    mat.onBeforeCompile = source.onBeforeCompile;
    mat.customProgramCacheKey = source.customProgramCacheKey;
    mat.color.multiply(tint);
    swatchBases.set(mat, source);
    variants.set(key, mat);
    return mat;
  }

  dispose(): void {
    // The world's last draw has finished. Disposing each view releases its colour
    // buffer and VAOs; Three removes shared buffers once in this renderer's cache.
    for (const variants of this.paintedMeshes.values()) for (const view of variants.values()) view.dispose();
    this.paintedMeshes.clear();
    for (const variants of this.paints.values()) for (const mat of variants.values()) mat.dispose();
    this.paints.clear();
  }
}
