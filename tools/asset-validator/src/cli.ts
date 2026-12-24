import { execFile } from 'node:child_process';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs, promisify } from 'node:util';
import {
  ASSET_TRI_BUDGETS,
  AssetManifestSchema,
  TEAM_COLOR_MATERIAL_NAME,
  type ModelAssetEntry,
} from '@empire/contracts';
import { readGlbHeader } from './glb.js';
import { placements, type Node } from './placement.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '../../..');
const PUBLIC_DIR = path.resolve(REPO_ROOT, 'packages/client/public');
const DESKTOP_AUTHORING = path.resolve(REPO_ROOT, 'packages/assets-gen/blender/v2/authoring/desktop');
const CONCURRENCY = 16;

interface GltfJson {
  nodes?: Node[];
  meshes?: Array<{
    primitives?: Array<{
      attributes?: Record<string, number>;
      indices?: number;
      material?: number;
      mode?: number;
    }>;
  }>;
  accessors?: Array<{
    count?: number;
    min?: number[];
    max?: number[];
  }>;
  materials?: Array<{ name?: string }>;
  animations?: Array<{ name?: string }>;
}

export async function parseGlbJsonHeader(filePath: string): Promise<GltfJson> {
  const file = await fs.open(filePath, 'r');
  try {
    const { doc } = await readGlbHeader(file);
    return doc as GltfJson;
  } finally {
    await file.close();
  }
}

export async function inspectGlbHeader(filePath: string) {
  const gltf = await parseGlbJsonHeader(filePath);
  let triangles = 0;
  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;
  let teamAssigned = false;
  let hasVertexColor = false;
  let validUvs = true;

  // Animated actors use mesh bind space here. Their root can deliberately
  // float above the origin (e.g. a shoal at its authored waterline); the
  // VAT bounds check measures the clip itself. Buildings are rigid assemblies.
  const instances = placements(gltf.animations?.length ? undefined : gltf.nodes);
  for (const [meshId, mesh] of (gltf.meshes ?? []).entries()) {
    const copies = instances(meshId);
    for (const prim of mesh.primitives ?? []) {
      const attributes = Object.keys(prim.attributes ?? {});
      const uvs = attributes.filter(name => name.startsWith('TEXCOORD_')).sort();
      validUvs &&= uvs[0] === 'TEXCOORD_0' && uvs.length <= 2 && (uvs.length === 1 || uvs[1] === 'TEXCOORD_1');
      hasVertexColor ||= attributes.includes('COLOR_0');
      teamAssigned ||= prim.material !== undefined && gltf.materials?.[prim.material]?.name === TEAM_COLOR_MATERIAL_NAME;
      const mode = prim.mode ?? 4;
      if (mode === 4) {
        if (prim.indices !== undefined) {
          const acc = gltf.accessors?.[prim.indices];
          if (acc?.count) triangles += copies.length * Math.floor(acc.count / 3);
        } else if (prim.attributes?.POSITION !== undefined) {
          const acc = gltf.accessors?.[prim.attributes.POSITION];
          if (acc?.count) triangles += copies.length * Math.floor(acc.count / 3);
        }
      }
      if (prim.attributes?.POSITION !== undefined) {
        const posAcc = gltf.accessors?.[prim.attributes.POSITION];
        if (posAcc?.min && posAcc.max && posAcc.min.length >= 3 && posAcc.max.length >= 3) {
          for (const project of copies) {
            for (let i = 0; i < 8; i++) {
              const [x, y, z] = project([(i & 1 ? posAcc.max : posAcc.min)[0]!,
                (i & 2 ? posAcc.max : posAcc.min)[1]!, (i & 4 ? posAcc.max : posAcc.min)[2]!]);
              minX = Math.min(minX, x);
              minY = Math.min(minY, y);
              minZ = Math.min(minZ, z);
              maxX = Math.max(maxX, x);
              maxY = Math.max(maxY, y);
              maxZ = Math.max(maxZ, z);
            }
          }
        }
      }
    }
  }

  const materials = (gltf.materials ?? []).map((m) => m.name ?? '');
  const animations = (gltf.animations ?? []).map((a) => a.name ?? '');
  return {
    triangles,
    bounds: {
      sizeX: maxX - minX,
      sizeY: maxY - minY,
      sizeZ: maxZ - minZ,
      minY,
    },
    materials,
    animations,
    v2: { validUvs, hasVertexColor, teamAssigned, centerX: (minX + maxX) / 2, centerZ: (minZ + maxZ) / 2 },
  };
}

type ModelInspection = Awaited<ReturnType<typeof inspectGlbHeader>>;

function contractErrors(entry: ModelAssetEntry, info: ModelInspection, ward: boolean): string[] {
  const errors: string[] = [];
  const verticalSlice = entry.url.startsWith('/assets/models/v2/');
  const limit = !verticalSlice ? ASSET_TRI_BUDGETS[entry.category].hardLimit
    : entry.category === 'building_landmark' ? 25_000
    : entry.category === 'building_standard' ? (entry.logicalKey === 'house' ? 8_000 : 14_000)
    : entry.category === 'resource' ? 4_500 : 6_000;
  if (info.triangles === 0) {
    errors.push('Model has 0 triangles');
  } else if (info.triangles > limit) {
    if (verticalSlice || ward) console.warn(`[art-review] ${entry.id}: ${info.triangles} triangles vs ${limit} reference`);
    else errors.push(`Triangles ${info.triangles} exceed hard limit ${limit} (${entry.category})`);
  }
  if (info.bounds.minY < -0.15 || info.bounds.minY > 0.12) {
    errors.push(`Pivot not grounded: minY=${info.bounds.minY.toFixed(3)} (expected near 0.0)`);
  }
  const [maxFootX, maxFootZ] = entry.footprintTiles;
  if (info.bounds.sizeX > maxFootX + 0.35 || info.bounds.sizeZ > maxFootZ + 0.35) {
    errors.push(`Footprint ${info.bounds.sizeX.toFixed(2)}x${info.bounds.sizeZ.toFixed(2)} exceeds tile envelope ${maxFootX}x${maxFootZ}`);
  }
  if (entry.expectsTeamColor && !info.materials.includes(TEAM_COLOR_MATERIAL_NAME)) {
    errors.push(`Missing required material slot "${TEAM_COLOR_MATERIAL_NAME}"`);
  }
  if (verticalSlice) {
    if (!info.v2.validUvs) errors.push('Expected one or two contiguous UV sets');
    if (entry.expectedAnimations.length && info.v2.hasVertexColor) errors.push('Animated v2 models require baked pigment');
    if ((entry.expectsTeamColor || entry.category.startsWith('building_')) && !info.v2.teamAssigned) {
      errors.push(`No primitive uses ${TEAM_COLOR_MATERIAL_NAME}`);
    }
    if (entry.category.startsWith('building_') && (
      Math.abs(info.bounds.sizeX - maxFootX) > .001 || Math.abs(info.bounds.sizeZ - maxFootZ) > .001 ||
      Math.abs(info.v2.centerX) > .001 || Math.abs(info.v2.centerZ) > .001
    )) errors.push('Building v2 must match exact, centered grid bounds');
  }
  for (const clip of entry.expectedAnimations) {
    if (!info.animations.includes(clip)) errors.push(`Missing expected animation clip "${clip}"`);
  }
  return errors;
}

function passLine(id: string, { triangles, bounds, materials }: ModelInspection): string {
  return `  PASS ${id}: ${triangles} tris | ` +
    `size=${bounds.sizeX.toFixed(2)}x${bounds.sizeY.toFixed(2)}x${bounds.sizeZ.toFixed(2)}m | ` +
    `minY=${bounds.minY.toFixed(3)} | teamColor=${materials.includes(TEAM_COLOR_MATERIAL_NAME) ? 'yes' : 'no'}`;
}

async function validateModels(
  models: ModelAssetEntry[],
  fileFor: (entry: ModelAssetEntry) => string,
  quiet: boolean,
  ward: boolean,
): Promise<number> {
  const results: Array<{ errors: string[]; pass?: string }> = [];
  let next = 0;
  async function worker() {
    while (next < models.length) {
      const index = next++;
      const entry = models[index]!;
      const file = fileFor(entry);
      try {
        const info = await inspectGlbHeader(file);
        const errors = contractErrors(entry, info, ward);
        results[index] = { errors, pass: !quiet && !errors.length ? passLine(entry.id, info) : undefined };
      } catch (err) {
        const message = (err as NodeJS.ErrnoException).code === 'ENOENT' ? `Missing file: ${file}` : errorMessage(err);
        results[index] = { errors: [message] };
      }
    }
  }
  await Promise.all(Array.from({ length: Math.min(CONCURRENCY, models.length) }, worker));
  let failures = 0;
  for (const [index, result] of results.entries()) {
    if (result.errors.length) {
      failures++;
      console.error(`  FAIL ${models[index]!.id}:`);
      for (const error of result.errors) console.error(`    - ${error}`);
    } else if (result.pass) {
      console.log(result.pass);
    }
  }
  return failures;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

async function validateDesktopModels(files: string[]): Promise<void> {
  // The full eight-culture catalogue outgrew CreateProcess's command line.
  // Bound the UTF-16 payload, not the number of files. Validate every batch
  // serially so a missing desktop cache cannot cause simultaneous VAT writes.
  async function check(list: string) {
    const args = ['--import', 'tsx', 'tools/desktop-assets/src/convert.ts', '--validate', '--files', list];
    try {
      const { stdout, stderr } = await promisify(execFile)(process.execPath, args, { cwd: REPO_ROOT, windowsHide: true });
      process.stdout.write(stdout);
      if (stderr) process.stderr.write(stderr);
    } catch (error) {
      // execFile prepends the entire catalogue to errors, burying the failing IDs.
      if (error instanceof Error && 'stderr' in error && typeof error.stderr === 'string' && error.stderr.trim()) {
        throw new Error(`Desktop model check:\n${error.stderr.trim()}`, { cause: error });
      }
      throw error;
    }
  }
  let batch = '';
  for (const file of files) {
    if (batch && batch.length + file.length + 1 > 24_000) {
      await check(batch);
      batch = '';
    }
    batch = batch ? batch + ',' + file : file;
  }
  if (batch) await check(batch);
}

// The review session reads all three manifests on every request. Only reuse the
// parsed catalogue when their contents are identical, never a previous verdict.
function parseCatalogue(legacy: string, v2: string | undefined, animals: string) {
  const models = AssetManifestSchema.parse(JSON.parse(legacy)).models;
  if (v2 !== undefined) models.push(...AssetManifestSchema.parse(JSON.parse(v2)).models);
  const desktopModels = AssetManifestSchema.shape.models.parse(JSON.parse(animals));
  const desktopIds = new Set(desktopModels.map(model => model.id));
  models.push(...desktopModels);
  return { legacy, v2, animals, models, desktopIds };
}
let catalogue: ReturnType<typeof parseCatalogue> | undefined;

export async function runValidator(
  argv: string[],
  publicDir = PUBLIC_DIR,
  extraDesktopModels: readonly { id: string; file: string }[] = [],
  checkDesktop: (files: string[]) => Promise<void> = validateDesktopModels,
): Promise<number> {
  const start = performance.now();
  const elapsed = () => Math.round(performance.now() - start);
  const manifestPath = path.join(publicDir, 'assets', 'manifest.json');
  try {
    const { values } = parseArgs({ args: argv, options: {
      only: { type: 'string', multiple: true }, quiet: { type: 'boolean', short: 'q', default: false },
    } });
    const v2Path = path.join(publicDir, 'assets', 'models', 'v2', 'manifest.json');
    const defaultAssets = path.resolve(publicDir) === PUBLIC_DIR;
    const [legacy, v2, animals] = await Promise.all([
      fs.readFile(manifestPath, 'utf8'),
      fs.readFile(v2Path, 'utf8').catch(error => {
        if ((error as NodeJS.ErrnoException).code === 'ENOENT') return undefined;
        throw error;
      }),
      defaultAssets ? fs.readFile(path.join(DESKTOP_AUTHORING, 'animals.json'), 'utf8') : '[]',
    ]);
    if (catalogue?.legacy !== legacy || catalogue.v2 !== v2 || catalogue.animals !== animals) {
      catalogue = parseCatalogue(legacy, v2, animals);
    }
    const { desktopIds } = catalogue;
    let models = catalogue.models;
    let additionalModels = defaultAssets ? extraDesktopModels : [];
    if (values.only) {
      const ids = new Set(values.only.flatMap(list => list.split(',').map(id => id.trim())));
      if (ids.has('')) throw new Error('--only expects a nonempty comma-separated list of asset IDs.');
      models = models.filter(model => ids.has(model.id));
      for (const model of models) ids.delete(model.id);
      additionalModels = additionalModels.filter(entry => ids.delete(entry.id));
      if (ids.size) throw new Error(`Unknown asset IDs: ${[...ids].join(', ')}`);
    }
    if (!values.quiet) console.log(`[asset-validator] Validating ${models.length} GLB models against ASSET_PIPELINE contract...`);
    const failures = await validateModels(models, entry => desktopIds.has(entry.id)
      ? path.join(DESKTOP_AUTHORING, path.basename(entry.url))
      : path.join(publicDir, entry.url.replace(/^\//, '')), values.quiet,
      path.resolve(publicDir) === path.resolve(DESKTOP_AUTHORING, '../ward'));
    if (failures) {
      console.error(`[asset-validator] FAILED: ${failures}/${models.length} asset(s) violated contract (${elapsed()} ms).`);
      return 1;
    }
    if (defaultAssets) {
      const files = new Set([...models.map(model => model.url.slice('/assets/'.length)), ...additionalModels.map(entry => entry.file)]);
      if (files.size) await checkDesktop([...files]);
    }
    const count = models.length + additionalModels.length;
    console.log(`[asset-validator] ${values.only ? 'SELECTED' : 'ALL'} ASSETS PASSED CONTRACT CHECKS. ${count}/${count} (${elapsed()} ms).`);
    return 0;
  } catch (error) {
    const message = (error as NodeJS.ErrnoException).code === 'ENOENT'
      ? `Missing manifest at ${manifestPath}. Run "pnpm assets:build" first.` : errorMessage(error);
    console.error(`[asset-validator] FAILED: ${message} (${elapsed()} ms).`);
    return 1;
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === __filename) {
  process.exitCode = await runValidator(process.argv.slice(2));
}
