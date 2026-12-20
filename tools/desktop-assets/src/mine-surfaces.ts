import type { Document, Primitive, vec3, vec4 } from '@gltf-transform/core';
import type { Transform } from '@gltf-transform/extensions';

export const isMineModel = (file: string) => /^models\/v2\/v2_(?:rich_)?(?:gold|stone)_mine\.glb$/.test(file);

const dot = (a: vec3, b: vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const subtract = (a: vec3, b: vec3): vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const unit = ([x, y, z]: vec3): vec3 => {
  const length = Math.hypot(x, y, z) || 1;
  return [x / length, y / length, z / length];
};

/** Some corners on the older displaced rock facets still carry the normals of the original polygon. */
function alignRockNormals(primitive: Primitive) {
  const indices = primitive.getIndices()!, positions = primitive.getAttribute('POSITION')!;
  const normals = primitive.getAttribute('NORMAL')!, tangents = primitive.getAttribute('TANGENT')!;
  const adjacent = new Map<number, vec3>(), broken = new Set<number>();
  for (let i = 0; i < indices.getCount(); i += 3) {
    const triangle = [indices.getScalar(i), indices.getScalar(i + 1), indices.getScalar(i + 2)] as const;
    const a = positions.getElement<vec3>(triangle[0], [0, 0, 0]);
    const [ux, uy, uz] = subtract(positions.getElement(triangle[1], [0, 0, 0]), a);
    const [vx, vy, vz] = subtract(positions.getElement(triangle[2], [0, 0, 0]), a);
    const face = unit([uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx]);
    for (const vertex of triangle) {
      const sum = adjacent.get(vertex) ?? [0, 0, 0];
      adjacent.set(vertex, [sum[0] + face[0], sum[1] + face[1], sum[2] + face[2]]);
      if (dot(face, normals.getElement(vertex, [0, 0, 0])) < .25) broken.add(vertex);
    }
  }
  for (const vertex of broken) {
    const normal = unit(adjacent.get(vertex)!);
    const [x, y, z, w] = tangents.getElement<vec4>(vertex, [0, 0, 0, 0]);
    const projection = dot(normal, [x, y, z]);
    normals.setElement(vertex, normal);
    const tangent = unit([x - projection * normal[0], y - projection * normal[1], z - projection * normal[2]]);
    tangents.setElement(vertex, [...tangent, w]);
  }
}

/** The repeating rock textures use UV0. The geometry bake has its own untransformed UV1 atlas. */
export function prepareMineSurfaces(doc: Document) {
  const root = doc.getRoot();
  const rock = root.listMaterials().find(material => material.getBaseColorTexture() && material.getNormalTexture());
  if (!rock) return;
  const color = rock.getBaseColorTexture()!;
  const normal = rock.getNormalTexture()!;
  for (const metal of root.listMaterials()) {
    if (metal.getBaseColorTexture() || !metal.getMetallicFactor()) continue;
    // Exposed ore belongs to the same fractured surface. Retain its authored metal and color factors.
    metal.setBaseColorTexture(color).setNormalTexture(normal).setNormalScale(.4);
    metal.getBaseColorTextureInfo()!.copy(rock.getBaseColorTextureInfo()!);
    metal.getNormalTextureInfo()!.copy(rock.getNormalTextureInfo()!);
  }

  const extension = 'KHR_texture_transform';
  // Bevy uses the base-color transform for all channels, including occlusion. Bake it on UV0 only.
  for (const material of root.listMaterials()) {
    const transform = material.getBaseColorTextureInfo()?.getExtension<Transform>(extension);
    if (!transform) continue;
    const [sx, sy] = transform.getScale(), [dx, dy] = transform.getOffset();
    const angle = transform.getRotation(), cos = Math.cos(angle), sin = Math.sin(angle);
    for (const mesh of root.listMeshes()) {
      for (const primitive of mesh.listPrimitives()) {
        if (primitive.getMaterial() !== material) continue;
        alignRockNormals(primitive);
        const uv = primitive.getAttribute('TEXCOORD_0')!;
        const result = new Float32Array(uv.getCount() * 2);
        for (let i = 0; i < uv.getCount(); i++) {
          const [u, v] = uv.getElement(i, [0, 0]);
          result[2 * i] = dx + cos * sx * u! - sin * sy * v!;
          result[2 * i + 1] = dy + sin * sx * u! + cos * sy * v!;
        }
        primitive.setAttribute('TEXCOORD_0', uv.clone().setArray(result));
        if (uv.listParents().every(parent => parent === root)) uv.dispose();
      }
    }
    for (const slot of [material.getBaseColorTextureInfo(), material.getNormalTextureInfo(),
      material.getMetallicRoughnessTextureInfo()]) slot?.setExtension(extension, null);
  }
  root.listExtensionsUsed().find(ext => ext.extensionName === extension)?.dispose();
}
