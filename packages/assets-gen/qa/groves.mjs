// A drop to the inner-forest LOD must not swap the tree's species, its
// seasonal palette, or its position on the ground. Inspect both files even
// when only one member of the pair was selected for publication.
import { createRequire } from 'node:module';
import { blackwoodTrees as blackwood, desktopGroves } from '../src/desktop-models.ts';

const { NodeIO } = createRequire(new URL('../../../tools/desktop-assets/package.json', import.meta.url))('@gltf-transform/core');
const io = new NodeIO();

async function inspect(entry) {
  const root = (await io.read(entry.source)).getRoot();
  const parts = root.listMeshes()[0]?.listPrimitives() ?? [];
  const stem = parts.find(part => part.getMaterial()?.getAlphaMode() === 'OPAQUE');
  const spray = parts.find(part => part.getMaterial()?.getAlphaMode() === 'MASK');
  const leaves = spray?.getMaterial();
  const prefix = entry.species.split('_')[0];
  const slot = prefix[0].toUpperCase() + prefix.slice(1) + ' alpha-cut foliage';
  if (root.listMeshes().length !== 1 || root.listNodes().length !== 1 || parts.length !== 2 ||
      !stem?.getAttribute('COLOR_0') || !spray?.getAttribute('TEXCOORD_0') || leaves?.getName() !== slot ||
      !leaves.getDoubleSided() || Math.abs(leaves.getAlphaCutoff() - .52) > 1e-6) {
    throw new Error('Expected one pigmented stem and a double-sided cutout named ' + slot);
  }
  const atlas = leaves.getBaseColorTexture();
  const wood = stem.getMaterial();
  const bark = wood.getBaseColorTexture();
  const normal = wood.getNormalTexture();
  const orm = wood.getMetallicRoughnessTexture();
  if (!normal?.getImage() || !orm?.getImage() || !wood.getOcclusionTexture()?.getImage()) {
    throw new Error('Missing bark relief or occlusion / roughness');
  }
  const grain = stem.getAttribute('TEXCOORD_0');
  if (!bark?.getImage() || bark === atlas || !grain || grain.getCount() !== stem.getAttribute('POSITION')?.getCount() ||
      !grain.getArray().every(Number.isFinite) || stem.getAttribute('TEXCOORD_1')) {
    throw new Error('Stem requires a separate bark texture and one finite UV set; UV1 is reserved for grass sway');
  }
  const size = atlas?.getSize();
  if (!size || Math.min(...size) <= 0 || atlas.getMimeType() !== 'image/png' || !atlas.getImage()) {
    throw new Error('Missing or invalid foliage PNG');
  }
  if (Math.max(...size) > 1024) console.warn(`[art-review] ${entry.id}: ${size.join('×')} foliage vs 1024 reference`);
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  let triangles = 0;
  for (const part of parts) {
    const vertices = part.getAttribute('POSITION'), normals = part.getAttribute('NORMAL');
    const indices = part.getIndices()?.getArray();
    if (part.getMode() !== 4 || !indices?.length || indices.length % 3 || !vertices || !normals ||
        normals.getCount() !== vertices.getCount() || indices.some(i => i >= vertices.getCount())) {
      throw new Error('Invalid canopy index or normal stream');
    }
    // Crossing from oak to palm should not require a new bare, tangentless
    // colour pipeline when the camera reaches the far riverbank.
    const tangent = part.getAttribute('TANGENT');
    if (tangent?.getCount() !== vertices.getCount() || tangent.getType() !== 'VEC4' ||
        !tangent.getArray().every(Number.isFinite) || !normals.getArray().every(Number.isFinite)) {
      throw new Error('Missing canopy tangent frame');
    }
    triangles += indices.length / 3;
    const p = vertices.getArray();
    if (part === stem) {
      let crossing = 0;
      for (let i = 0; i < indices.length; i += 3) {
        const a = p[indices[i] * 3 + 1], b = p[indices[i + 1] * 3 + 1], c = p[indices[i + 2] * 3 + 1];
        if (Math.min(a, b, c) < 0 && Math.max(a, b, c) >= 0) crossing++;
      }
      if (crossing < 10) throw new Error('Stem has no continuous ground contact');
    }
    for (let i = 0; i < p.length; i++) {
      if (!Number.isFinite(p[i])) throw new Error('Non-finite canopy');
      lo[i % 3] = Math.min(lo[i % 3], p[i]);
      hi[i % 3] = Math.max(hi[i % 3], p[i]);
    }
  }
  const legacy = blackwood.includes(entry);
  const budget = entry.id.endsWith('_lod1') ? (legacy ? 900 : 1050) : (legacy ? 4500 : 4300);
  // A lifted collar is still a valid glTF but exposes a perfectly flat cap.
  if (triangles > budget) console.warn(`[art-review] ${entry.id}: ${triangles} triangles vs ${budget} reference`);
  if (lo[1] > -.02 || lo[1] < -.15 || hi[1] < 2.) {
    throw new Error(`Invalid stand: ${triangles}/${budget} triangles, height ${lo[1]}..${hi[1]}`);
  }
  const maps = [atlas, bark, normal, orm].map(image => Buffer.from(image.getImage()));
  return { triangles, bounds: [...lo, ...hi], maps };
}

export async function validateGroves(ids, quiet) {
  const models = new Map([...desktopGroves, ...blackwood].map(model => [model.id, model]));
  const sheets = new Map();
  let passed = 0, failures = 0;
  for (const [id, entry] of models) {
    const lod = id + '_lod1';
    if (id.endsWith('_lod1') || (ids.size && !ids.has(id) && !ids.has(lod))) continue;
    try {
      const full = await inspect(entry);
      const inner = await inspect(models.get(lod));
      const sheet = sheets.get(entry.species) ?? full;
      if ([full, inner].some(tree => sheet.maps.some((image, i) => !image.equals(tree.maps[i])))) {
        throw new Error('Foliage or bark differs between poses or levels');
      }
      sheets.set(entry.species, sheet);
      if (inner.triangles >= full.triangles || inner.bounds.some((x, i) => Math.abs(x - full.bounds[i]) > .15)) {
        throw new Error('Interior mesh did not reduce cost or changed the crown envelope');
      }
      if (!quiet) console.log(`[groves] ${id}: ${full.triangles} edge / ${inner.triangles} interior`);
      passed += 2;
    } catch (error) { console.error(`[groves] ${id}: ${error.message}`); failures++; }
  }
  if (passed || failures) console.log(`[groves] ${passed} models passed, ${failures} pair failures`);
  return Number(failures > 0);
}
