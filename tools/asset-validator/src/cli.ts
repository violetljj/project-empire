import { execFile } from 'node:child_process';
import fs, { type FileHandle } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs, promisify } from 'node:util';
import {
  ASSET_TRI_BUDGETS,
  AssetManifestSchema,
  TEAM_COLOR_MATERIAL_NAME,
  type ModelAssetEntry,
} from '@empire/contracts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '../../..');
const PUBLIC_DIR = path.resolve(REPO_ROOT, 'packages/client/public');
const MAX_JSON_BYTES = 64 * 1024 * 1024;
const CONCURRENCY = 16;

interface GltfJson {
  meshes?: Array<{
    primitives?: Array<{
      attributes?: Record<string, number>;
      indices?: number;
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

async function readExactly(file: FileHandle, length: number, position: number): Promise<Buffer> {
  const buffer = Buffer.allocUnsafe(length);
  for (let offset = 0; offset < length;) {
    const { bytesRead } = await file.read(buffer, offset, length - offset, position + offset);
    if (bytesRead === 0) throw new Error('Truncated GLB header or JSON chunk');
    offset += bytesRead;
  }
  return buffer;
}

export async function parseGlbJsonHeader(filePath: string): Promise<GltfJson> {
  const file = await fs.open(filePath, 'r');
  try {
    const [header, stat] = await Promise.all([readExactly(file, 20, 0), file.stat()]);
    if (header.readUInt32LE(0) !== 0x46546c67) throw new Error('Invalid GLB magic header (expected glTF)');
    const version = header.readUInt32LE(4);
    if (version !== 2) throw new Error(`Unsupported glTF version: ${version}`);
    if (header.readUInt32LE(16) !== 0x4e4f534a) throw new Error('First GLB chunk is not JSON');
    const totalLength = header.readUInt32LE(8);
    if (totalLength !== stat.size) throw new Error(`GLB declared length ${totalLength} differs from file size ${stat.size}`);
    const jsonLength = header.readUInt32LE(12);
    if (!jsonLength || jsonLength % 4 || jsonLength > MAX_JSON_BYTES || 20 + jsonLength > totalLength) {
      throw new Error(`Invalid GLB JSON chunk length: ${jsonLength}`);
    }
    const json = await readExactly(file, jsonLength, 20);
    return JSON.parse(json.toString('utf8')) as GltfJson;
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

  for (const mesh of gltf.meshes ?? []) {
    for (const prim of mesh.primitives ?? []) {
      const mode = prim.mode ?? 4;
      if (mode === 4) {
        if (prim.indices !== undefined) {
          const acc = gltf.accessors?.[prim.indices];
          if (acc?.count) triangles += Math.floor(acc.count / 3);
        } else if (prim.attributes?.POSITION !== undefined) {
          const acc = gltf.accessors?.[prim.attributes.POSITION];
          if (acc?.count) triangles += Math.floor(acc.count / 3);
        }
      }
      if (prim.attributes?.POSITION !== undefined) {
        const posAcc = gltf.accessors?.[prim.attributes.POSITION];
        if (posAcc?.min && posAcc.max && posAcc.min.length >= 3 && posAcc.max.length >= 3) {
          minX = Math.min(minX, posAcc.min[0]!);
          minY = Math.min(minY, posAcc.min[1]!);
          minZ = Math.min(minZ, posAcc.min[2]!);
          maxX = Math.max(maxX, posAcc.max[0]!);
          maxY = Math.max(maxY, posAcc.max[1]!);
          maxZ = Math.max(maxZ, posAcc.max[2]!);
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
  };
}

type ModelInspection = Awaited<ReturnType<typeof inspectGlbHeader>>;

function contractErrors(entry: ModelAssetEntry, info: ModelInspection): string[] {
  const errors: string[] = [];
  const budget = ASSET_TRI_BUDGETS[entry.category];
  if (info.triangles === 0) {
    errors.push('Model has 0 triangles');
  } else if (info.triangles > budget.hardLimit) {
    errors.push(`Triangles ${info.triangles} exceed hard limit ${budget.hardLimit} (${entry.category})`);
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

async function validateModels(models: ModelAssetEntry[], publicDir: string, quiet: boolean): Promise<number> {
  const results: Array<{ errors: string[]; pass?: string }> = [];
  let next = 0;
  async function worker() {
    while (next < models.length) {
      const index = next++;
      const entry = models[index]!;
      const file = path.join(publicDir, entry.url.replace(/^\//, ''));
      try {
        const info = await inspectGlbHeader(file);
        const errors = contractErrors(entry, info);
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

async function validateDesktopModels(models: ModelAssetEntry[]): Promise<void> {
  if (!models.length) return;
  const files = models.map(model => model.url.slice('/assets/'.length)).join(',');
  const args = ['--import', 'tsx', 'tools/desktop-assets/src/convert.ts', '--validate', '--files', files];
  const { stdout } = await promisify(execFile)(process.execPath, args, { cwd: REPO_ROOT, windowsHide: true });
  process.stdout.write(stdout);
}

export async function runValidator(argv: string[], publicDir = PUBLIC_DIR): Promise<number> {
  const start = performance.now();
  const elapsed = () => Math.round(performance.now() - start);
  const manifestPath = path.join(publicDir, 'assets', 'manifest.json');
  try {
    const { values } = parseArgs({ args: argv, options: {
      only: { type: 'string', multiple: true }, quiet: { type: 'boolean', short: 'q', default: false },
    } });
    const manifest = AssetManifestSchema.parse(JSON.parse(await fs.readFile(manifestPath, 'utf8')));
    let models = manifest.models;
    if (values.only) {
      const ids = new Set(values.only.flatMap(list => list.split(',').map(id => id.trim())));
      if (ids.has('')) throw new Error('--only expects a nonempty comma-separated list of asset IDs.');
      models = models.filter(model => ids.has(model.id));
      for (const model of models) ids.delete(model.id);
      if (ids.size) throw new Error(`Unknown asset IDs: ${[...ids].join(', ')}`);
    }
    if (!values.quiet) console.log(`[asset-validator] Validating ${models.length} GLB models against ASSET_PIPELINE contract...`);
    const failures = await validateModels(models, publicDir, values.quiet);
    if (failures) {
      console.error(`[asset-validator] FAILED: ${failures}/${models.length} asset(s) violated contract (${elapsed()} ms).`);
      return 1;
    }
    if (path.resolve(publicDir) === PUBLIC_DIR) await validateDesktopModels(models);
    console.log(`[asset-validator] ALL ASSETS PASSED CONTRACT CHECKS. ${models.length}/${models.length} (${elapsed()} ms).`);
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
