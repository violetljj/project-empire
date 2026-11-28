import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execSync } from 'node:child_process';

type AssetCategory =
  | 'resource'
  | 'infantry'
  | 'cavalry_siege'
  | 'hero_elite'
  | 'building_standard'
  | 'building_landmark'
  | 'building_monument';

interface AssetManifest {
  models: Array<{ id: string; url: string; category: AssetCategory }>;
  textures: Record<string, string>;
  icons: Record<string, string>;
}

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '../../..');
const PUBLIC_ASSETS = path.join(REPO_ROOT, 'packages/client/public/assets');
const MANIFEST_PATH = path.join(PUBLIC_ASSETS, 'manifest.json');

/** Target soft MB budget per GLB asset category (post-WebP + Draco). */
const CATEGORY_MB_BUDGET: Record<AssetCategory, number> = {
  resource: 1.5,
  infantry: 2.5,
  cavalry_siege: 3.5,
  hero_elite: 4.0,
  building_standard: 4.5,
  building_landmark: 6.5,
  building_monument: 9.0,
};

interface FileStat {
  absPath: string;
  relPath: string;
  bytes: number;
}

function walkFiles(dir: string, base = dir, out: FileStat[] = []): FileStat[] {
  if (!fs.existsSync(dir)) return out;
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const absPath = path.join(dir, entry.name);
    if (entry.isDirectory()) walkFiles(absPath, base, out);
    else out.push({ absPath, relPath: path.relative(base, absPath).replace(/\\/g, '/'), bytes: fs.statSync(absPath).size });
  }
  return out;
}

function mb(bytes: number): string {
  return `${(bytes / 1048576).toFixed(2)} MB`;
}

interface GlbAudit {
  id: string;
  category: AssetCategory;
  relPath: string;
  bytes: number;
  imgBytes: number;
  geoBytes: number;
  pngCount: number;
  webpCount: number;
  compressedGeometry: boolean;
  imageHashes: Array<{ hash: string; bytes: number }>;
}

interface StorageRange { buffer: number; byteOffset?: number; byteLength: number }
interface GlbDocument {
  images?: Array<{ mimeType?: string; bufferView?: number }>;
  bufferViews?: Array<StorageRange & { extensions?: { EXT_meshopt_compression?: StorageRange } }>;
  accessors?: Array<{ bufferView?: number; sparse?: { indices: { bufferView: number }; values: { bufferView: number } } }>;
  meshes?: Array<{ primitives: Array<{
    attributes: Record<string, number>; indices?: number; targets?: Record<string, number>[];
    extensions?: { KHR_draco_mesh_compression?: { bufferView: number; attributes: Record<string, number> } };
  }> }>;
}

/** Count physical mesh bytes once, including shared/interleaved views and any embedded codec fallback. */
function geometryStorage(gltf: GlbDocument) {
  const views = gltf.bufferViews ?? [];
  const meshViews = new Set<number>();
  const primitives = (gltf.meshes ?? []).flatMap(mesh => mesh.primitives);
  let compressedCount = 0;
  for (const prim of primitives) {
    const draco = prim.extensions?.KHR_draco_mesh_compression;
    if (draco) meshViews.add(draco.bufferView);
    const position = prim.attributes.POSITION;
    const posView = position !== undefined ? gltf.accessors?.[position]?.bufferView : undefined;
    if ((draco?.attributes.POSITION !== undefined && views[draco.bufferView]?.byteLength) ||
        (posView !== undefined && views[posView]?.extensions?.EXT_meshopt_compression)) compressedCount++;
    const attributes = [...Object.values(prim.attributes), ...(prim.targets ?? []).flatMap(t => Object.values(t))];
    if (prim.indices !== undefined) attributes.push(prim.indices);
    for (const index of attributes) {
      const acc = gltf.accessors?.[index];
      if (acc?.bufferView !== undefined) meshViews.add(acc.bufferView);
      if (acc?.sparse) {
        meshViews.add(acc.sparse.indices.bufferView);
        meshViews.add(acc.sparse.values.bufferView);
      }
    }
  }
  const ranges: StorageRange[] = [];
  for (const index of meshViews) {
    const view = views[index];
    if (!view) continue;
    if (view.buffer === 0) ranges.push(view);
    const codec = view.extensions?.EXT_meshopt_compression;
    if (codec?.buffer === 0) ranges.push(codec);
  }
  ranges.sort((a, b) => (a.byteOffset ?? 0) - (b.byteOffset ?? 0));
  let end = 0, geoBytes = 0;
  for (const view of ranges) {
    const start = view.byteOffset ?? 0;
    const nextEnd = start + view.byteLength;
    geoBytes += Math.max(0, nextEnd - Math.max(start, end));
    end = Math.max(end, nextEnd);
  }
  return { geoBytes, compressedGeometry: primitives.length > 0 && compressedCount === primitives.length };
}

function auditGlb(id: string, category: AssetCategory, absPath: string, relPath: string): GlbAudit {
  const buf = fs.readFileSync(absPath);
  const jsonLen = buf.readUInt32LE(12);
  const gltf = JSON.parse(buf.subarray(20, 20 + jsonLen).toString('utf8')) as GlbDocument;
  const binHeaderOffset = 20 + jsonLen;
  const binStart = binHeaderOffset + 8;
  let imgBytes = 0;
  let pngCount = 0;
  let webpCount = 0;
  const imageHashes: Array<{ hash: string; bytes: number }> = [];

  for (const img of gltf.images ?? []) {
    if (img.mimeType === 'image/png') pngCount++;
    else if (img.mimeType === 'image/webp') webpCount++;
    if (img.bufferView !== undefined) {
      const bv = gltf.bufferViews?.[img.bufferView];
      if (bv) {
        imgBytes += bv.byteLength;
        const start = binStart + (bv.byteOffset ?? 0);
        if (start >= 0 && start + bv.byteLength <= buf.length) {
          const hash = crypto.createHash('sha1').update(buf.subarray(start, start + bv.byteLength)).digest('hex');
          imageHashes.push({ hash, bytes: bv.byteLength });
        }
      }
    }
  }

  return {
    id,
    category,
    relPath,
    bytes: buf.length,
    imgBytes,
    ...geometryStorage(gltf),
    pngCount,
    webpCount,
    imageHashes,
  };
}

function countGitTracked(relDir: string): number {
  try {
    const out = execSync(`git ls-files ${relDir}`, { cwd: REPO_ROOT, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
    return out ? out.split(/\r?\n/).length : 0;
  } catch {
    return 0;
  }
}

function cleanStaleCaches(): void {
  const qaOut = path.join(REPO_ROOT, 'tools/qa-visual/out');
  let freed = 0;
  let removedDirs = 0;
  if (fs.existsSync(qaOut)) {
    for (const entry of fs.readdirSync(qaOut, { withFileTypes: true })) {
      if (!entry.isDirectory()) continue;
      const dirPath = path.join(qaOut, entry.name);
      for (const f of walkFiles(dirPath)) freed += f.bytes;
      fs.rmSync(dirPath, { recursive: true, force: true });
      removedDirs++;
    }
  }
  console.log(`[assets:audit] Cleaned ${removedDirs} stale QA subdirectories (${mb(freed)} freed).`);
}

function main() {
  const args = new Set(process.argv.slice(2));
  if (args.has('--clean-caches')) cleanStaleCaches();
  const jsonOut = args.has('--json');

  const manifest = JSON.parse(fs.readFileSync(MANIFEST_PATH, 'utf8')) as AssetManifest;

  const buckets = [
    ['public/assets/models', 'packages/client/public/assets/models'],
    ['public/assets/textures', 'packages/client/public/assets/textures'],
    ['public/assets/icons', 'packages/client/public/assets/icons'],
    ['public/assets/ui', 'packages/client/public/assets/ui'],
    ['public/assets/audio', 'packages/client/public/assets/audio'],
    ['assets-gen/concepts', 'packages/assets-gen/concepts'],
    ['assets-gen/previews', 'packages/assets-gen/previews'],
    ['assets-gen/textures', 'packages/assets-gen/textures'],
    ['tools/qa-visual/out', 'tools/qa-visual/out'],
  ] as const;

  const bucketStats = buckets.map(([label, rel]) => {
    const files = walkFiles(path.join(REPO_ROOT, rel));
    const bytes = files.reduce((s, f) => s + f.bytes, 0);
    return { label, rel, count: files.length, bytes };
  });

  // Orphan checks against manifest.json
  const manifestModelUrls = new Set(manifest.models.map(m => m.url.replace(/^\/assets\/models\//, '')));
  const diskModels = walkFiles(path.join(PUBLIC_ASSETS, 'models')).filter(f => f.relPath.endsWith('.glb'));
  const orphanModels = diskModels.filter(f => !manifestModelUrls.has(f.relPath)).map(f => f.relPath);

  const manifestIconUrls = new Set(Object.values(manifest.icons).map(u => u.replace(/^\/assets\/icons\//, '')));
  const diskIcons = walkFiles(path.join(PUBLIC_ASSETS, 'icons'));
  const orphanIcons = diskIcons.filter(f => !manifestIconUrls.has(f.relPath)).map(f => f.relPath);

  const manifestTexUrls = new Set(Object.values(manifest.textures).map(u => u.replace(/^\/assets\/textures\//, '')));
  const diskTex = walkFiles(path.join(PUBLIC_ASSETS, 'textures'));
  const orphanTextures = diskTex.filter(f => !manifestTexUrls.has(f.relPath)).map(f => f.relPath);

  // Per-GLB anatomy & duplicate embedded texture scan
  const glbAudits: GlbAudit[] = [];
  const hashOwners = new Map<string, { bytes: number; count: number }>();
  for (const entry of manifest.models) {
    const rel = entry.url.replace(/^\/assets\/models\//, '');
    const abs = path.join(PUBLIC_ASSETS, 'models', rel);
    if (!fs.existsSync(abs)) continue;
    const info = auditGlb(entry.id, entry.category, abs, rel);
    glbAudits.push(info);
    for (const h of info.imageHashes) {
      const slot = hashOwners.get(h.hash);
      if (slot) slot.count++;
      else hashOwners.set(h.hash, { bytes: h.bytes, count: 1 });
    }
  }

  const totalGlbBytes = glbAudits.reduce((s, a) => s + a.bytes, 0);
  const totalImgBytes = glbAudits.reduce((s, a) => s + a.imgBytes, 0);
  const totalGeoBytes = glbAudits.reduce((s, a) => s + a.geoBytes, 0);
  const pngModels = glbAudits.filter(a => a.pngCount > 0);
  const otherBytes = totalGlbBytes - totalImgBytes - totalGeoBytes;
  const compressedGeoModels = glbAudits.filter(a => a.compressedGeometry);
  const overBudget = glbAudits
    .filter(a => a.bytes / 1048576 > CATEGORY_MB_BUDGET[a.category])
    .sort((a, b) => b.bytes - a.bytes);
  let duplicateImgBytes = 0;
  for (const { bytes, count } of hashOwners.values()) {
    if (count > 1) duplicateImgBytes += bytes * (count - 1);
  }

  const trackedPreviews = countGitTracked('packages/assets-gen/previews');
  const conceptsPngCount = walkFiles(path.join(REPO_ROOT, 'packages/assets-gen/concepts')).filter(f => f.relPath.endsWith('.png')).length;

  const report = {
    buckets: bucketStats.map(b => ({ ...b, mb: +(b.bytes / 1048576).toFixed(2) })),
    models: {
      count: glbAudits.length,
      totalMB: +(totalGlbBytes / 1048576).toFixed(2),
      imgMB: +(totalImgBytes / 1048576).toFixed(2),
      geoMB: +(totalGeoBytes / 1048576).toFixed(2),
      otherMB: +(otherBytes / 1048576).toFixed(2),
      pngModels: pngModels.length,
      webpModels: glbAudits.filter(a => a.webpCount > 0).length,
      compressedGeoModels: compressedGeoModels.length,
      duplicateEmbeddedImgMB: +(duplicateImgBytes / 1048576).toFixed(2),
      overBudgetCount: overBudget.length,
      topOverBudget: overBudget.slice(0, 10).map(a => ({
        id: a.id,
        category: a.category,
        mb: +(a.bytes / 1048576).toFixed(2),
        budgetMB: CATEGORY_MB_BUDGET[a.category],
        imgMB: +(a.imgBytes / 1048576).toFixed(2),
        geoMB: +(a.geoBytes / 1048576).toFixed(2),
      })),
    },
    orphans: { models: orphanModels, icons: orphanIcons, textures: orphanTextures },
    hygiene: { trackedPreviews, conceptsPngCount },
  };

  if (jsonOut) {
    console.log(JSON.stringify(report, null, 2));
    return;
  }

  console.log('\n=== 《代号：帝国》资产治理体检 (assets:audit) ===');
  for (const b of bucketStats) {
    if (b.count === 0) continue;
    console.log(`  ${b.label.padEnd(26)} ${String(b.count).padStart(5)} files   ${mb(b.bytes).padStart(10)}`);
  }
  const grandTotal = bucketStats.reduce((s, b) => s + b.bytes, 0);
  console.log(`  ${'TOTAL'.padEnd(26)}               ${mb(grandTotal).padStart(10)}\n`);

  console.log(`GLB 结构体检 (${glbAudits.length} 模型):`);
  console.log(`  • 总体积: ${mb(totalGlbBytes)}  (贴图 ${mb(totalImgBytes)} · 几何 ${mb(totalGeoBytes)} · 动画/元数据等 ${mb(otherBytes)})`);
  console.log(`  • 贴图格式: WebP ${report.models.webpModels} 个 / 未压缩 PNG ${pngModels.length} 个`);
  console.log(`  • 几何压缩: Draco/Meshopt ${compressedGeoModels.length}/${glbAudits.length} 个`);
  console.log(`  • 跨模型重复内嵌贴图: ${mb(duplicateImgBytes)}`);
  console.log(`  • 孤儿文件: 模型 ${orphanModels.length} / 图标 ${orphanIcons.length} / 地表 ${orphanTextures.length}`);
  console.log(`  • 仓库卫生: Git 误跟踪 previews ${trackedPreviews} 个 · 未压缩 concepts PNG ${conceptsPngCount} 张`);

  if (overBudget.length > 0) {
    console.log(`\n超体积预算模型 (${overBudget.length} 个，显示前 10):`);
    for (const a of overBudget.slice(0, 10)) {
      console.log(`  ⚠ ${a.id.padEnd(36)} ${mb(a.bytes).padStart(8)} / ${CATEGORY_MB_BUDGET[a.category]} MB  (贴图 ${mb(a.imgBytes)}, 几何 ${mb(a.geoBytes)})`);
    }
  }
}

main();
