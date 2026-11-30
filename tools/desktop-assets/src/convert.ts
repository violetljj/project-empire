/**
 * Desktop asset conversion (docs/ARCHITECTURE.md §3.2).
 *
 * The browser GLBs are tuned for download size: Draco meshes, quantized attributes and WebP textures.
 * Bevy's glTF loader reads none of those, and on desktop the size does not matter. This writes a plain
 * copy of every model (decoded meshes, float attributes, PNG textures) into the client's asset folder.
 * The browser GLBs stay the single source until the Blender pipeline exports desktop GLBs directly.
 *
 *   pnpm --filter @empire/desktop-assets convert [--only villager,house_west_europe_feudal]
 */
import { readdir, mkdir, copyFile } from 'node:fs/promises';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';
import { getBounds, NodeIO, type Document } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { dequantize } from '@gltf-transform/functions';
import draco3d from 'draco3dgltf';
import sharp from 'sharp';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../../..');
const source = join(root, 'packages/client/public/assets');
const target = join(root, 'crates/empire-client/assets');

const WEB_ONLY = ['KHR_draco_mesh_compression', 'KHR_mesh_quantization', 'EXT_texture_webp'];

async function* glbs(dir: string): AsyncGenerator<string> {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) yield* glbs(path);
    else if (entry.name.endsWith('.glb')) yield path;
  }
}

async function desktopReady(doc: Document): Promise<void> {
  await doc.transform(dequantize());
  for (const texture of doc.getRoot().listTextures()) {
    if (texture.getMimeType() !== 'image/webp') continue;
    texture.setImage(new Uint8Array(await sharp(texture.getImage()!).png().toBuffer())).setMimeType('image/png');
    texture.setURI(texture.getURI().replace(/\.webp$/i, '.png'));
  }
  // Meshes were decoded on read; dropping the extensions writes them back plain.
  for (const ext of doc.getRoot().listExtensionsUsed()) if (WEB_ONLY.includes(ext.extensionName)) ext.dispose();
}

/**
 * What must survive the conversion: shape, skeleton, motion, materials, team colour slot, UVs and alpha.
 * Bounds are rounded to a millimetre because dequantizing re-expresses positions as floats.
 */
function fingerprint(doc: Document): Record<string, unknown> {
  const root = doc.getRoot();
  const round = (v: number[]) => v.map(n => Math.round(n * 1000) / 1000);
  const scene = root.getDefaultScene() ?? root.listScenes()[0];
  const bounds = scene ? getBounds(scene) : undefined;
  return {
    bounds: bounds && [round(bounds.min), round(bounds.max)],
    nodes: root.listNodes().map(n => `${n.getName()}<${n.getParentNode()?.getName() ?? ''}`),
    skins: root.listSkins().map(s => s.listJoints().length),
    animations: root.listAnimations().map(a => {
      const end = Math.max(0, ...a.listSamplers().map(s => s.getInput()?.getMax([])[0] ?? 0));
      return `${a.getName()}:${end.toFixed(3)}`;
    }),
    materials: root.listMaterials().map(m =>
      `${m.getName()}|${m.getAlphaMode()}|${m.getAlphaCutoff()}|${!!m.getBaseColorTexture()}|${!!m.getNormalTexture()}`),
    primitives: root.listMeshes().flatMap(mesh => mesh.listPrimitives().map(p =>
      `${p.getAttribute('POSITION')?.getCount()}|${p.listSemantics().filter(s => s !== 'POSITION').sort().join(',')}`)),
  };
}

function differences(before: Record<string, unknown>, after: Record<string, unknown>): string[] {
  return Object.keys(before).filter(key => JSON.stringify(before[key]) !== JSON.stringify(after[key]));
}

async function main(): Promise<void> {
  const { values } = parseArgs({ options: { only: { type: 'string' } } });
  const only = values.only ? new Set(values.only.split(',').map(id => id.trim())) : undefined;
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({ 'draco3d.decoder': await draco3d.createDecoderModule() });
  let converted = 0;
  const failures: string[] = [];
  for await (const file of glbs(join(source, 'models'))) {
    const id = file.replace(/^.*[\\/]/, '').replace(/\.glb$/, '');
    if (only && !only.has(id)) continue;
    const out = join(target, relative(source, file));
    try {
      const doc = await io.read(file);
      const before = fingerprint(doc);
      await desktopReady(doc);
      await mkdir(dirname(out), { recursive: true });
      await io.write(out, doc);
      const written = await io.read(out);
      const changed = differences(before, fingerprint(written));
      const leftover = written.getRoot().listExtensionsUsed().map(e => e.extensionName).filter(n => WEB_ONLY.includes(n));
      if (changed.length || leftover.length) throw new Error(`changed ${[...changed, ...leftover].join(', ')}`);
      converted++;
    } catch (error) {
      failures.push(`${relative(source, file)}: ${(error as Error).message}`);
    }
  }
  await copyFile(join(source, 'manifest.json'), join(target, 'manifest.json'));
  console.log(`desktop assets: ${converted} converted → ${relative(root, target)}`);
  if (failures.length) {
    console.error(failures.join('\n'));
    process.exitCode = 1;
  }
}

await main();
