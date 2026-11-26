import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  ASSET_TRI_BUDGETS,
  AssetManifestSchema,
  TEAM_COLOR_MATERIAL_NAME,
} from '@empire/contracts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '../../..');
const PUBLIC_DIR = path.resolve(REPO_ROOT, 'packages/client/public');
const MANIFEST_PATH = path.join(PUBLIC_DIR, 'assets/manifest.json');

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

function parseGlbJson(filePath: string): GltfJson {
  const buf = fs.readFileSync(filePath);
  if (buf.length < 20) throw new Error('File too small to be a valid GLB');
  const magic = buf.readUInt32LE(0);
  if (magic !== 0x46546c67) throw new Error('Invalid GLB magic header (expected glTF)');
  const version = buf.readUInt32LE(4);
  if (version !== 2) throw new Error(`Unsupported glTF version: ${version}`);

  const jsonChunkLen = buf.readUInt32LE(12);
  const jsonChunkType = buf.readUInt32LE(16);
  if (jsonChunkType !== 0x4e4f534a) throw new Error('First GLB chunk is not JSON');
  const jsonStr = buf.subarray(20, 20 + jsonChunkLen).toString('utf8');
  return JSON.parse(jsonStr) as GltfJson;
}

function inspectGlb(filePath: string) {
  const gltf = parseGlbJson(filePath);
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

function main() {
  if (!fs.existsSync(MANIFEST_PATH)) {
    console.error(`[asset-validator] Missing manifest at ${MANIFEST_PATH}. Run "pnpm assets:build" first.`);
    process.exit(1);
  }

  const manifest = AssetManifestSchema.parse(JSON.parse(fs.readFileSync(MANIFEST_PATH, 'utf8')));
  let failures = 0;

  console.log(`[asset-validator] Validating ${manifest.models.length} GLB models against ASSET_PIPELINE contract...`);
  for (const entry of manifest.models) {
    const absPath = path.join(PUBLIC_DIR, entry.url.replace(/^\//, ''));
    const errors: string[] = [];

    if (!fs.existsSync(absPath)) {
      errors.push(`Missing file: ${absPath}`);
    } else {
      const info = inspectGlb(absPath);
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
        errors.push(
          `Footprint ${info.bounds.sizeX.toFixed(2)}x${info.bounds.sizeZ.toFixed(2)} exceeds tile envelope ${maxFootX}x${maxFootZ}`,
        );
      }

      if (entry.expectsTeamColor && !info.materials.includes(TEAM_COLOR_MATERIAL_NAME)) {
        errors.push(`Missing required material slot "${TEAM_COLOR_MATERIAL_NAME}"`);
      }

      for (const reqAnim of entry.expectedAnimations) {
        if (!info.animations.includes(reqAnim)) {
          errors.push(`Missing expected animation clip "${reqAnim}"`);
        }
      }

      if (errors.length === 0) {
        console.log(
          `  PASS ${entry.id}: ${info.triangles} tris | ` +
            `size=${info.bounds.sizeX.toFixed(2)}x${info.bounds.sizeY.toFixed(2)}x${info.bounds.sizeZ.toFixed(2)}m | ` +
            `minY=${info.bounds.minY.toFixed(3)} | ` +
            `teamColor=${info.materials.includes(TEAM_COLOR_MATERIAL_NAME) ? 'yes' : 'no'}`,
        );
      }
    }

    if (errors.length > 0) {
      failures++;
      console.error(`  FAIL ${entry.id}:`);
      for (const e of errors) console.error(`    - ${e}`);
    }
  }

  if (failures > 0) {
    console.error(`[asset-validator] FAILED: ${failures} asset(s) violated contract.`);
    process.exit(1);
  }
  console.log('[asset-validator] ALL ASSETS PASSED CONTRACT CHECKS.');
}

main();
