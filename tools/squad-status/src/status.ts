import { readFile, readdir } from 'node:fs/promises';
import { extname, join } from 'node:path';

const areas = ['contracts', 'data', 'sim/core', 'sim/ai', 'assets-gen', 'client', 'tools', 'docs', 'repo/other'] as const;
type Area = typeof areas[number];

function areaOf(file: string): Area {
  if (file.startsWith('packages/sim/src/ai/') || file === 'packages/sim/tests/ai.test.ts') return 'sim/ai';
  if (file.startsWith('packages/sim/')) return 'sim/core';
  for (const area of ['contracts', 'data', 'assets-gen', 'client'] as const) {
    if (file.startsWith(`packages/${area}/`)) return area;
  }
  if (file.startsWith('tools/')) return 'tools';
  if (file.startsWith('docs/')) return 'docs';
  return 'repo/other';
}

export function summarizeChanges(porcelain: string) {
  const groups = areas.map(area => ({ area, files: 0, staged: 0, unstaged: 0, untracked: 0, conflicted: 0 }));
  const byArea = new Map(groups.map(group => [group.area, group]));
  const entries = porcelain.split('\0');
  let files = 0;
  for (let i = 0; i < entries.length; i++) {
    const entry = entries[i];
    if (!entry) continue;
    const xy = entry.slice(0, 2);
    // With -z, rename/copy entries put the destination first, then a bare source pathname.
    if (/[RC]/.test(xy)) i++;
    const group = byArea.get(areaOf(entry.slice(3)))!;
    files++;
    group.files++;
    if (xy === '??') group.untracked++;
    else if (xy.includes('U') || xy === 'AA' || xy === 'DD') group.conflicted++;
    else {
      if (xy[0] !== ' ') group.staged++;
      if (xy[1] !== ' ') group.unstaged++;
    }
  }
  return { files, groups };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function summarizeManifest(value: unknown) {
  if (!isRecord(value) || !Array.isArray(value.models) || !isRecord(value.textures) || !isRecord(value.icons)) {
    throw new Error('资产清单缺少 models 数组、textures 或 icons 字典');
  }
  return `模型 ${value.models.length} · 贴图 ${Object.keys(value.textures).length} · 图标 ${Object.keys(value.icons).length}`;
}

export function summarizeVisual(value: unknown) {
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
  for (const check of value.checks) {
    if (!isRecord(check) || !Array.isArray(check.failures)) throw new Error('视觉报告含无效的场景记录');
    if (check.ok === true) passed++;
    assertions += check.failures.length;
    const fps = isRecord(check.metrics) ? check.metrics.fps : null;
    if (typeof fps === 'number' && Number.isFinite(fps) && fps >= 0) {
      fpsSum += fps;
      samples++;
    }
  }
  const errors = diagnostics.reduce((total, count) => total + count, 0) + assertions + value.errors.length;
  const ok = value.ok && errors === 0 && passed > 0 && passed === value.checks.length;
  const fps = samples ? (fpsSum / samples).toFixed(1) : '无采样';
  return `${value.startedAt} · ${ok ? '绿灯' : '红灯'} · 通过 ${passed}/${value.checks.length} · 平均 FPS ${fps} · 报错 ${errors}`
    + `（页面/Console/WebGL/网络 ${diagnostics.join('/')}，断言 ${assertions}，工具 ${value.errors.length}）`;
}

const skippedDirs = new Set(['.git', 'node_modules', '.pnpm-store', 'dist', 'dist-types', '__pycache__']);
const sourceExtensions = new Set(['.ts', '.tsx', '.py', '.css', '.mjs']);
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

export async function scanWorkspace(root: string): Promise<string> {
  const largeFiles: Array<{ path: string; lines: number }> = [];
  const temporaryDirs: string[] = [];
  const directories = [''];
  while (directories.length) {
    const dir = directories.pop()!;
    const entries = await ifPresent(readdir(join(root, dir), { withFileTypes: true }));
    const scanSources = /^(?:packages|tools)(?:\/|$)/.test(dir);
    for (const entry of entries ?? []) {
      const path = dir ? dir + '/' + entry.name : entry.name;
      if (entry.isDirectory() && !skippedDirs.has(entry.name)) {
        if (temporaryDirName.test(entry.name)) temporaryDirs.push(path);
        directories.push(path);
      } else if (entry.isFile() && scanSources && sourceExtensions.has(extname(entry.name).toLowerCase())) {
        const code = await ifPresent(readFile(join(root, path), 'utf8'));
        if (!code) continue;
        const breaks = code.match(/\r\n|[\r\n]/g)?.length ?? 0;
        const lines = breaks + (/[\r\n]$/.test(code) ? 0 : 1);
        if (lines > 800) largeFiles.push({ path, lines });
      }
    }
  }
  largeFiles.sort((a, b) => b.lines - a.lines || a.path.localeCompare(b.path));
  return [
    '大文件告警: ' + largeFiles.length,
    ...largeFiles.map(file => '  ' + file.lines + ' 行 · ' + file.path),
    '临时目录告警: ' + temporaryDirs.length,
    ...temporaryDirs.sort().map(dir => '  ' + dir + '/'),
  ].join('\n');
}
