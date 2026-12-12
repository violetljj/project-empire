import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync } from 'node:child_process';
import { parseArgs } from 'node:util';
import type { AssetBudgetCategory as AssetCategory } from '../../../packages/contracts/src/assets.js';
import { browser, inventory, previews } from './inventory.js';

const REPO_ROOT = fileURLToPath(new URL('../../../', import.meta.url));

/** Target soft MiB budget per GLB asset category (post-WebP + Draco). */
const CATEGORY_MB_BUDGET: Record<AssetCategory, number> = {
  resource: 1.5,
  infantry: 2.5,
  cavalry_siege: 3.5,
  hero_elite: 4.0,
  building_standard: 4.5,
  building_landmark: 6.5,
  building_monument: 9.0,
};

function mb(bytes: number): string {
  return `${(bytes / 1048576).toFixed(2)} MiB`;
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

function countGitTracked() {
  try {
    return execFileSync('git', ['ls-files', '-z', '--', ...previews], { cwd: REPO_ROOT, encoding: 'utf8' })
      .split('\0').filter(Boolean).length;
  } catch (error) {
    console.error('[assets:audit] 无法读取 Git 索引，跟踪数未知。', error);
    return null;
  }
}

function main() {
  const argv = process.argv.slice(2);
  const { values } = parseArgs({ args: argv[0] === '--' ? argv.slice(1) : argv, options: {
    json: { type: 'boolean' }, 'clean-caches': { type: 'boolean' },
  } });
  if (values['clean-caches']) {
    console.error('[assets:audit] 审计已改为只读，--clean-caches 不再执行。未删除任何 QA 输出。');
    process.exitCode = 2;
    return;
  }
  const { buckets: bucketStats, browser: web, desktop, models, conceptsPngCount } = inventory(REPO_ROOT);

  // These compression targets apply only to shipped browser models, not desktop sources.
  const glbAudits: GlbAudit[] = [];
  const hashOwners = new Map<string, { bytes: number; count: number }>();
  for (const [rel, entry] of models) {
    const info = auditGlb(entry.id, entry.category, path.join(REPO_ROOT, browser, rel), rel);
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

  const trackedPreviews = countGitTracked();
  const { orphans, ...browserStats } = web;
  const report = {
    scope: 'Non-overlapping checkout buckets, logical bytes (MB fields in MiB). Not a shipping or deletion list.',
    browser: browserStats, desktop, orphans,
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
    hygiene: { trackedPreviews, conceptsPngCount },
  };

  if (values.json) {
    console.log(JSON.stringify(report, null, 2));
    return;
  }

  console.log('\n=== 资产审计 · 当前工作树按文件逻辑大小分组，子组不重复计入父组，不等于安装包或可回收空间 ===');
  for (const b of bucketStats) {
    console.log(`  ${b.label.padEnd(34)} ${String(b.count).padStart(5)} files  ${mb(b.bytes).padStart(12)}`);
  }
  console.log(`  合计：${mb(bucketStats.reduce((s, b) => s + b.bytes, 0))}`);
  console.log(`\n浏览器主清单 ${web.main} · 桌面 V2 源清单 ${web.vertical} · 直读/LOD ${web.direct.length} · 审片 ${web.reviews.length}`);
  console.log(`  主清单 GLB ${glbAudits.length} 个：${mb(totalGlbBytes)}（贴图 ${mb(totalImgBytes)} · 几何 ${mb(totalGeoBytes)} · 其他 ${mb(otherBytes)}）`);
  console.log(`  WebP ${report.models.webpModels} · PNG ${pngModels.length} · Draco/Meshopt ${compressedGeoModels.length} · 重复内嵌贴图 ${mb(duplicateImgBytes)}`);
  console.log(`桌面创作源 ${desktop.authored} 个 GLB · 本地部署 ${desktop.deployed} 个 GLB` +
    (desktop.missingLocal === null ? '（未生成，跳过部署对照）' : ''));
  console.log(`审片目录 Git 跟踪 ${trackedPreviews ?? '未知'} 个文件 · concepts PNG ${conceptsPngCount} 张`);

  const checks = {
    '清单/直读缺文件': web.missing, '清单模型 ID 重复': web.duplicateIds, '清单模型 URL 重复': web.duplicateUrls,
    '未登记模型': orphans.models, '未登记图标': orphans.icons, '未登记贴图': orphans.textures,
    '桌面源缺文件': desktop.missingSources, '桌面源未登记': desktop.unregistered, '桌面模型 ID 重复': desktop.duplicateIds,
    '动画源 VAT 缺文件': desktop.missingSourceVat, '本地 VAT 缺文件': desktop.missingLocalVat,
    '本地贴图映射缺文件': desktop.missingTextureFiles, '本地模型缺贴图映射': desktop.unmapped,
    '桌面本地缺模型': desktop.missingLocal, '桌面本地无登记来源': desktop.localOnly,
  };
  console.log('\n登记核对（未登记不代表可删除；--json 查看明细）：');
  for (const [name, files] of Object.entries(checks)) {
    if (files?.length) console.log(`  ${name} ${files.length}：${files.slice(0, 3).join('、')}${files.length > 3 ? '…' : ''}`);
  }
  if (!Object.values(checks).some(files => files?.length)) console.log('  未发现异常。');

  if (overBudget.length > 0) {
    console.log(`\n超体积预算模型 (${overBudget.length} 个，显示前 10):`);
    for (const a of overBudget.slice(0, 10)) {
      console.log(`  ⚠ ${a.id.padEnd(36)} ${mb(a.bytes).padStart(8)} / ${CATEGORY_MB_BUDGET[a.category]} MiB  (贴图 ${mb(a.imgBytes)}, 几何 ${mb(a.geoBytes)})`);
    }
  }
}

main();
