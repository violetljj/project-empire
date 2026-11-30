import { createHash } from 'node:crypto';
import { getBounds, type Accessor, type Document } from '@gltf-transform/core';

const BOUNDS_TOLERANCE = 1e-5; // 0.01 mm at the asset pipeline's 1 unit per meter scale.

function accessorDigest(accessor: Accessor | null): string | null {
  const data = accessor?.getArray();
  if (!data || !accessor) return null;
  return createHash('sha256')
    .update(`${accessor.getType()}|${accessor.getComponentType()}|${accessor.getNormalized()}|`)
    .update(Buffer.from(data.buffer, data.byteOffset, data.byteLength)).digest('hex');
}

export function boundsOf(doc: Document): number[][] {
  return doc.getRoot().listScenes().map(scene => {
    const { min, max } = getBounds(scene);
    return [...min, ...max];
  });
}

export function matchBounds(before: number[][], after: number[][]): boolean {
  return before.length === after.length && before.every((bounds, scene) =>
    bounds.every((v, axis) => {
      const written = after[scene]?.[axis];
      return written !== undefined && (v === written || Math.abs(v - written) <= BOUNDS_TOLERANCE);
    }));
}

// Both sides use dequantized accessors, so we compare the values seen by the renderer.
export function fingerprint(doc: Document) {
  const root = doc.getRoot();
  const nodes = root.listNodes();
  const materials = root.listMaterials();
  const meshes = root.listMeshes();
  const skins = root.listSkins();
  const textures = root.listTextures();
  const nodeIndex = (node: (typeof nodes)[number] | null) => node === null ? -1 : nodes.indexOf(node);
  const textureIndex = (texture: (typeof textures)[number] | null) => texture === null ? -1 : textures.indexOf(texture);
  return {
    extensions: root.listExtensionsUsed().map(extension => extension.extensionName).sort(),
    hierarchy: nodes.map(node => {
      const mesh = node.getMesh(), skin = node.getSkin();
      return [node.getName(), nodeIndex(node.getParentNode()), mesh ? meshes.indexOf(mesh) : -1, skin ? skins.indexOf(skin) : -1];
    }),
    scenes: root.listScenes().map(scene => [scene.getName(), scene.listChildren().map(nodeIndex)]),
    bones: skins.map(skin => [skin.getName(), nodeIndex(skin.getSkeleton()), skin.listJoints().map(nodeIndex),
      accessorDigest(skin.getInverseBindMatrices())]),
    animations: root.listAnimations().map(animation => {
      const samplers = animation.listSamplers();
      return [animation.getName(), samplers.map(sampler => [sampler.getInterpolation(),
        accessorDigest(sampler.getInput()), accessorDigest(sampler.getOutput())]),
      animation.listChannels().map(channel => {
        const sampler = channel.getSampler();
        return [nodeIndex(channel.getTargetNode()), channel.getTargetPath(), sampler ? samplers.indexOf(sampler) : -1];
      })];
    }),
    materials: materials.map(m => [m.getName(), m.getAlphaMode(), m.getAlphaCutoff(), m.getDoubleSided(),
      m.getBaseColorFactor(), m.getMetallicFactor(), m.getRoughnessFactor(), m.getEmissiveFactor(),
      textureIndex(m.getBaseColorTexture()), textureIndex(m.getNormalTexture()), textureIndex(m.getMetallicRoughnessTexture()),
      textureIndex(m.getOcclusionTexture()), textureIndex(m.getEmissiveTexture())]),
    textures: textures.map(texture => {
      const bytes = texture.getImage();
      return [texture.getMimeType(), bytes ? createHash('sha256').update(bytes).digest('hex') : null];
    }),
    primitives: meshes.map(mesh => mesh.listPrimitives().map(primitive => {
      const material = primitive.getMaterial();
      return [primitive.getMode(), material ? materials.indexOf(material) : -1, accessorDigest(primitive.getIndices()),
        primitive.listSemantics().sort().map(name => [name, accessorDigest(primitive.getAttribute(name))])];
    })),
  };
}
