import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { desktopTerrainAuthoring, desktopTerrainFamilies } from '../src/desktop-models.ts';

const sharp = createRequire(new URL('../../../tools/desktop-assets/package.json', import.meta.url))('sharp');

function readProp(bytes) {
  const jsonSize = bytes.readUInt32LE(12);
  if (bytes.toString('ascii', 0, 4) !== 'glTF' || bytes.readUInt32LE(4) !== 2 ||
      bytes.readUInt32LE(8) !== bytes.length || bytes.toString('ascii', 16, 20) !== 'JSON' ||
      bytes.readUInt32LE(24 + jsonSize) !== 0x004e4942) throw new Error('Invalid terrain prop GLB');
  const doc = JSON.parse(bytes.toString('utf8', 20, 20 + jsonSize));
  const offset = 28 + jsonSize;
  const stream = (index, type, componentType, count) => {
    const accessor = doc.accessors[index];
    const view = doc.bufferViews[accessor?.bufferView];
    if (accessor?.type !== type || accessor?.componentType !== componentType || !view ||
        view.buffer !== 0 || view.byteStride || accessor.sparse || (count !== undefined && accessor.count !== count)) {
      throw new Error(`Expected a packed ${type} accessor for the terrain prop`);
    }
    return { count: accessor.count, start: offset + (view.byteOffset ?? 0) + (accessor.byteOffset ?? 0) };
  };
  return { doc, offset, stream };
}

async function inspectProp(id, family) {
  const bytes = await readFile(join(desktopTerrainAuthoring, id + '.glb'));
  const { doc, offset, stream } = readProp(bytes);
  const geom = doc.nodes.filter(node => node.mesh !== undefined);
  const prim = doc.meshes[0]?.primitives[0];
  const mat = doc.materials?.[0];
  const audit = doc.asset.extras?.empireTerrainProp;
  if (doc.meshes.length !== 1 || doc.meshes[0].primitives.length !== 1 ||
      geom.length !== 1 || geom[0].mesh !== 0 ||
      ['translation', 'rotation', 'scale', 'matrix', 'skin'].some(key => key in geom[0]) ||
      prim.material !== 0 || (prim.mode ?? 4) !== 4 || doc.animations?.length ||
      doc.materials.length !== 1 || mat.name !== 'MAT_TERRAIN_ATLAS' || mat.doubleSided !== false ||
      mat.pbrMetallicRoughness?.baseColorTexture?.index !== 0 ||
      mat.pbrMetallicRoughness?.metallicRoughnessTexture?.index !== 2 || mat.normalTexture?.index !== 1 ||
      mat.occlusionTexture?.index !== 2 || (mat.occlusionTexture.texCoord ?? 0) !== 0 ||
      !/^[a-f0-9]{64}$/u.test(audit?.sourceSha256)) {
    throw new Error('Expected one grounded, single-sided terrain mesh and a shared PBR atlas');
  }
  const attributes = prim.attributes;
  const semantics = ['POSITION', 'NORMAL', 'TANGENT', 'TEXCOORD_0', ...(family.wind ? ['TEXCOORD_1'] : [])];
  if (Object.keys(attributes).length !== semantics.length || semantics.some(key => !(key in attributes)) ||
      audit.wind !== (family.wind ? 'TEXCOORD_1.u' : null)) {
    throw new Error('Unexpected vertex attributes or absent terrain wind channel');
  }
  const position = stream(attributes.POSITION, 'VEC3', 5126);
  stream(attributes.NORMAL, 'VEC3', 5126, position.count);
  stream(attributes.TANGENT, 'VEC4', 5126, position.count);
  const uv = stream(attributes.TEXCOORD_0, 'VEC2', 5126, position.count);
  const wind = family.wind ? stream(attributes.TEXCOORD_1, 'VEC2', 5126, position.count) : undefined;
  const component = doc.accessors[prim.indices].componentType;
  if (![5123, 5125].includes(component)) throw new Error('Expected unsigned terrain indices');
  const triangle = stream(prim.indices, 'SCALAR', component);
  const triangles = triangle.count / 3;
  if (!Number.isInteger(triangles) || triangles <= 0 ||
      !Number.isInteger(audit.frontTriangles) || !Number.isInteger(audit.backTriangles) ||
      triangles !== audit.frontTriangles + audit.backTriangles) throw new Error(`Invalid face count ${triangles}`);
  const positions = [];
  let low = Infinity, minWeight = Infinity, maxWeight = -Infinity;
  for (let i = 0; i < position.count; i++) {
    const xyz = [0, 4, 8].map(axis => bytes.readFloatLE(position.start + 12*i + axis));
    if (!xyz.every(Number.isFinite)) throw new Error('Terrain prop has nonfinite coordinates');
    low = Math.min(low, xyz[1]);
    positions.push(xyz);
    const coords = [0, 4].map(axis => bytes.readFloatLE(uv.start + 8*i + axis));
    if (coords.some(value => !Number.isFinite(value) || value < 0 || value > 1)) throw new Error('Atlas UV outside [0, 1]');
    if (wind) {
      const u = bytes.readFloatLE(wind.start + 8*i);
      if (!Number.isFinite(u) || u < 0 || u > 1 || (xyz[1] <= .012 && u !== 0)) {
        throw new Error('TEXCOORD_1.u must start at zero at the stem roots and stay in [0, 1]');
      }
      minWeight = Math.min(minWeight, u);
      maxWeight = Math.max(maxWeight, u);
    }
  }
  if (Math.abs(low) > 1e-5 || (wind && (minWeight !== 0 || maxWeight !== 1))) {
    throw new Error('Missing grounded origin or the 0–1 wind endpoints');
  }
  if (triangles > family.triangleLimit) console.warn(`[art-review] ${id}: ${triangles} triangles vs ${family.triangleLimit} reference`);
  const indices = Array.from({ length: triangle.count }, (_, i) => component === 5123 ?
    bytes.readUInt16LE(triangle.start + 2*i) : bytes.readUInt32LE(triangle.start + 4*i));
  if (indices.some(index => index >= positions.length)) throw new Error('Terrain triangle has an invalid vertex index');
  if (doc.images.length !== 3 || doc.textures.length !== 3) throw new Error('Expected three co-sized embedded atlas maps');
  const images = doc.images.map((image, i) => {
    const view = doc.bufferViews[image.bufferView];
    const start = offset + (view.byteOffset ?? 0);
    if (doc.textures[i].source !== i || image.mimeType !== 'image/png' ||
        bytes.toString('hex', start, start+8) !== '89504e470d0a1a0a') throw new Error('Expected atlas PNG data');
    return bytes.subarray(start, start + view.byteLength);
  });
  if (images.some(png => !png.subarray(16, 24).equals(images[0].subarray(16, 24)))) {
    throw new Error('Terrain atlas maps do not share dimensions');
  }
  if (family.family === 'pebble_shore') {
    if (mat.alphaMode !== 'BLEND') throw new Error('Riverbank needs a continuous feathered alpha edge');
    const pixels = await sharp(images[0]).ensureAlpha().raw().toBuffer();
    let transition = 0;
    for (let i = 3; i < pixels.length; i += 4) if (pixels[i] > 0 && pixels[i] < 255) transition++;
    if (transition < 128) throw new Error('Riverbank atlas has no continuous fade');
  } else if (family.family === 'island_edge_shrub') {
    if (mat.alphaMode !== 'MASK' || mat.alphaCutoff !== .5) throw new Error('Shrub leaf atlas needs a fixed alpha cutout');
  } else if (mat.alphaMode && mat.alphaMode !== 'OPAQUE') throw new Error('Terrain solid unexpectedly uses alpha blending or masking');
  return { positions, indices, triangles };
}

function profileEdges(prop, direction) {
  const { positions, indices } = prop;
  const seam = direction === 'north' ? ([,, z]) => Math.abs(z + .5) < 1e-6 :
    ([x]) => Math.abs(x - (direction === 'west' ? -.5 : .5)) < 1e-6;
  const planar = direction === 'north' ? ([x, y]) => [-x, y] : ([, y, z]) => [-z, y];
  const edges = new Set();
  for (let i = 0; i < indices.length; i += 3) {
    const vertices = indices.slice(i, i+3).map(index => positions[index]).filter(seam);
    if (vertices.length !== 2) continue;
    const edge = vertices.map(vertex => planar(vertex).map(value => Math.round(value * 1e6)).join(',')).sort();
    if (edge[0] !== edge[1]) edges.add(edge.join('/'));
  }
  return [...edges].sort();
}

async function cliffSeams(family, cache) {
  const built = await Promise.all(['straight', 'outer_corner', 'end'].map(kind => {
    const id = `v2_layered_cliff_${kind}`;
    return cache.get(id) ?? inspectProp(id, family);
  }));
  const [straight, corner, end] = built;
  const edges = profileEdges(straight, 'west');
  const match = [profileEdges(straight, 'east'), profileEdges(corner, 'west'),
    profileEdges(corner, 'north'), profileEdges(end, 'west')];
  if (edges.length < 16 || match.some(profile => profile.join('|') !== edges.join('|'))) {
    throw new Error('Cliff seams do not share the same boundary after a 90° turn');
  }
  return edges.length;
}

export async function validateTerrainProps(ids, quiet) {
  let complete = 0, failures = 0;
  const cache = new Map();
  for (const family of desktopTerrainFamilies) {
    const selected = family.variants.map(variant => 'v2_' + variant).filter(id => !ids.size || ids.has(id));
    for (const id of selected) {
      try {
        const prop = await inspectProp(id, family);
        cache.set(id, prop);
        complete++;
        if (!quiet) console.log(`[terrain-props] ${id}: ${prop.triangles}/${family.triangleLimit} triangles`);
      } catch (error) { console.error(`[terrain-props] ${id}: ${error.message}`); failures++; }
    }
    if (family.family === 'layered_cliff' && selected.length) {
      try { console.log(`[terrain-props] Cliff seams: ${await cliffSeams(family, cache)} matching section edges at every port`); }
      catch (error) { console.error(`[terrain-props] ${error.message}`); failures++; }
    }
  }
  console.log(`[terrain-props] ${complete} models passed, ${failures} validation failures`);
  return Number(failures > 0);
}
