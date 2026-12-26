import { readFile, readdir } from 'node:fs/promises';
import { extname, join } from 'node:path';

const areas = ['contracts', 'data', 'sim/core', 'sim/ai', 'assets-gen', 'client', 'tools', 'docs', 'repo/other'] as const;
type Area = typeof areas[number] | `crates/${string}` | 'third_party/offset-allocator';
export type DesktopOwner = 'codex' | 'antigravity';

function areaOf(file: string): Area {
  const crate = /^crates\/([^/]+)\//.exec(file)?.[1];
  if (crate) return `crates/${crate}`;
  if (file.startsWith('third_party/offset-allocator/')) return 'third_party/offset-allocator';
  if (file.startsWith('packages/sim/src/ai/') || file === 'packages/sim/tests/ai.test.ts') return 'sim/ai';
  if (file.startsWith('packages/sim/')) return 'sim/core';
  for (const area of ['contracts', 'data', 'assets-gen', 'client'] as const) {
    if (file.startsWith(`packages/${area}/`)) return area;
  }
  if (file.startsWith('tools/')) return 'tools';
  if (file.startsWith('docs/')) return 'docs';
  return 'repo/other';
}

// Default integration owners; narrower paths below cross crate boundaries.
export const crateOwners: Record<string, DesktopOwner> = {
  'empire-sim': 'codex', 'empire-host': 'codex', 'empire-net': 'codex',
  'empire-input': 'codex', 'empire-audio': 'codex',
  'empire-contracts': 'antigravity', 'empire-client-core': 'antigravity',
  'empire-client': 'antigravity', 'empire-render': 'antigravity', 'empire-hud': 'antigravity',
};

function desktopOwner(path: string): DesktopOwner | undefined {
  if (path.startsWith('third_party/offset-allocator/')) return 'antigravity';
  if (path.startsWith('crates/empire-contracts/src/generated/')
    || /^crates\/empire-client\/src\/(?:host|platform)\//.test(path)) return 'codex';
  if (path.startsWith('crates/empire-client/assets/')) {
    return /^crates\/empire-client\/assets\/audio\/(?:music|ambience)\//.test(path) ? 'antigravity' : 'codex';
  }
  const name = /^crates\/([^/]+)\//.exec(path)?.[1];
  return name ? crateOwners[name] : undefined;
}

export function summarizeChanges(porcelain: string, includePaths = false, owner: DesktopOwner = 'codex') {
  const groupFor = (area: Area) => ({
    area, files: 0, staged: 0, unstaged: 0, untracked: 0, conflicted: 0,
    paths: includePaths ? [] as string[] : undefined,
  });
  const byArea = new Map(areas.map(area => [area as Area, groupFor(area)]));
  const outsideOwner: { path: string; owner: DesktopOwner }[] = [];
  const entries = porcelain.split('\0');
  let files = 0;
  for (let i = 0; i < entries.length; i++) {
    const entry = entries[i];
    if (!entry) continue;
    const xy = entry.slice(0, 2);
    // With -z, rename/copy entries put the destination first, then a bare source pathname.
    if (/[RC]/.test(xy)) i++;
    const path = entry.slice(3);
    const area = areaOf(path);
    let group = byArea.get(area);
    if (!group) {
      group = groupFor(area);
      byArea.set(area, group);
    }
    const expected = desktopOwner(path);
    if (expected && expected !== owner) outsideOwner.push({ path, owner: expected });
    group.paths?.push(path);
    files++;
    group.files++;
    if (xy === '??') group.untracked++;
    else if (xy.includes('U') || xy === 'AA' || xy === 'DD') group.conflicted++;
    else {
      if (xy[0] !== ' ') group.staged++;
      if (xy[1] !== ' ') group.unstaged++;
    }
  }
  return { files, groups: [...byArea.values()], outsideOwner };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function manifestCounts(value: unknown) {
  if (!isRecord(value) || !Array.isArray(value.models) || !isRecord(value.textures) || !isRecord(value.icons)) {
    throw new Error('资产清单缺少 models 数组、textures 或 icons 字典');
  }
  return { models: value.models.length, textures: Object.keys(value.textures).length, icons: Object.keys(value.icons).length };
}

export function summarizeManifest(value: unknown) {
  const { models, textures, icons } = manifestCounts(value);
  return `模型 ${models} · 贴图 ${textures} · 图标 ${icons}`;
}

export function visualCounts(value: unknown) {
  if (!isRecord(value) || typeof value.startedAt !== 'string' || typeof value.ok !== 'boolean'
    || !Array.isArray(value.checks) || !isRecord(value.counts) || !Array.isArray(value.errors)) {
    throw new Error('视觉报告缺少 startedAt、ok、checks、counts 或 errors');
  }
  const counts = value.counts;
  const diagnostics = ['pageerror', 'console', 'webgl', 'network'].map(kind => {
    const count = counts[kind];
    if (typeof count !== 'number' || !Number.isSafeInteger(count) || count < 0) throw new Error(`视觉报告 counts.${kind} 无效`);
    return count;
  });
  let passed = 0, samples = 0, fpsSum = 0, assertions = 0;
  let firstFailure: string | undefined;
  for (const check of value.checks) {
    if (!isRecord(check) || !Array.isArray(check.failures)) throw new Error('视觉报告含无效的场景记录');
    if (check.ok === true) passed++;
    assertions += check.failures.length;
    const failure = check.failures[0];
    if (!firstFailure && typeof failure === 'string') {
      const label = check.requestedScenario ?? check.name;
      const prefix = typeof label === 'string' ? label + ' · ' : '';
      // Don't send a full browser stack or terminal control sequences to the status line.
      firstFailure = (prefix + failure).split(/[\n\r]/, 1)[0]!.replace(/\p{Cc}/gu, ' ').slice(0, 180);
    }
    const fps = isRecord(check.metrics) ? check.metrics.fps : null;
    if (typeof fps === 'number' && Number.isFinite(fps) && fps >= 0) {
      fpsSum += fps;
      samples++;
    }
  }
  const errors = diagnostics.reduce((total, count) => total + count, 0) + assertions + value.errors.length;
  const ok = value.ok && errors === 0 && passed > 0 && passed === value.checks.length;
  return { startedAt: value.startedAt, ok, passed, total: value.checks.length, averageFps: samples ? fpsSum / samples : null,
    errors, counts: { pageerror: diagnostics[0]!, console: diagnostics[1]!, webgl: diagnostics[2]!, network: diagnostics[3]! },
    assertions, toolErrors: value.errors.length, firstFailure };
}

export function formatVisual(report: ReturnType<typeof visualCounts>) {
  const fps = report.averageFps?.toFixed(1) ?? '无采样';
  return `${report.startedAt} · ${report.ok ? '绿灯' : '红灯'} · 通过 ${report.passed}/${report.total} · 平均 FPS ${fps} · 报错 ${report.errors}`
    + `（页面/Console/WebGL/网络 ${Object.values(report.counts).join('/')}，断言 ${report.assertions}，工具 ${report.toolErrors}）`
    + (report.firstFailure ? '\n  首条断言失败 · ' + report.firstFailure : '');
}

export const summarizeVisual = (value: unknown) => formatVisual(visualCounts(value));

const skippedDirs = new Set(['.git', 'node_modules', '.pnpm-store', 'dist', 'dist-types', '__pycache__']);
const skippedPaths = new Set([
  'packages/client/public', 'packages/assets-gen/previews', 'packages/assets-gen/concepts',
  'packages/assets-gen/textures', 'tools/qa-visual/out', 'tmp', '.codex',
  'target', 'empire-native/target', 'tools/sim-arena-rs/target', 'tools/map-preview/target',
  'crates/empire-client/assets',
]);
const sourceExtensions = new Set(['.ts', '.tsx', '.py', '.css', '.mjs', '.rs']);
const temporaryDirName = /^(?:\.task.*-benchmark|cli-check-.*|emit-smoke-.*)$/;

// Concurrent builds and tests can remove an entry between enumeration and reading.
async function ifPresent<T>(read: Promise<T>): Promise<T | undefined> {
  try {
    return await read;
  } catch (error) {
    if (error instanceof Error && 'code' in error && error.code === 'ENOENT') return undefined;
    throw error;
  }
}

async function forEachConcurrent(paths: string[], visit: (path: string) => Promise<void>) {
  const pending = paths.values();
  await Promise.all(Array.from({ length: Math.min(32, paths.length) }, async () => {
    for (const path of pending) await visit(path);
  }));
}

function physicalLines(bytes: Buffer): number {
  let lines = 0;
  for (let i = 0; i < bytes.length; i++) {
    if (bytes[i] === 10 || (bytes[i] === 13 && bytes[i + 1] !== 10)) lines++;
  }
  const last = bytes.at(-1);
  return lines + Number(last !== undefined && last !== 13 && last !== 10);
}

interface SourceFile { path: string; lines: number }

export async function scanWorkspaceReport(root: string) {
  const largeFiles: SourceFile[] = [];
  const hotspots: SourceFile[] = [];
  const temporaryDirs: string[] = [];
  const sources: string[] = [];
  let directories = [''];
  while (directories.length) {
    const next: string[] = [];
    await forEachConcurrent(directories, async dir => {
      const entries = await ifPresent(readdir(join(root, dir), { withFileTypes: true }));
      const scanSources = /^(?:packages|tools|crates)(?:\/|$)/.test(dir);
      for (const entry of entries ?? []) {
        const path = dir ? dir + '/' + entry.name : entry.name;
        if (entry.isDirectory() && !skippedDirs.has(entry.name) && !skippedPaths.has(path)) {
          if (temporaryDirName.test(entry.name)) temporaryDirs.push(path);
          next.push(path);
        } else if (entry.isFile() && scanSources && sourceExtensions.has(extname(entry.name).toLowerCase())) {
          sources.push(path);
        }
      }
    });
    directories = next;
  }
  await forEachConcurrent(sources, async path => {
    const bytes = await ifPresent(readFile(join(root, path)));
    if (!bytes) return;
    const lines = physicalLines(bytes);
    if (lines > 800) largeFiles.push({ path, lines });
    else if (lines >= 750) hotspots.push({ path, lines });
  });
  const bySize = (a: SourceFile, b: SourceFile) => b.lines - a.lines || a.path.localeCompare(b.path);
  return { largeFiles: largeFiles.sort(bySize), temporaryDirs: temporaryDirs.sort(), hotspots: hotspots.sort(bySize) };
}

export function formatWorkspace({ largeFiles, temporaryDirs }: Awaited<ReturnType<typeof scanWorkspaceReport>>) {
  return [
    '大文件告警: ' + largeFiles.length,
    ...largeFiles.map(file => '  ' + file.lines + ' 行 · ' + file.path),
    '临时目录告警: ' + temporaryDirs.length,
    ...temporaryDirs.map(dir => '  ' + dir + '/'),
  ].join('\n');
}

export async function scanWorkspace(root: string): Promise<string> {
  return formatWorkspace(await scanWorkspaceReport(root));
}
