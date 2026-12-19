import { readFile, stat } from 'node:fs/promises';
import { join } from 'node:path';

const isHash = x => typeof x === 'string' && /^(?:[a-f0-9]{40}|[a-f0-9]{64})$/i.test(x);
const nonnegative = x => typeof x === 'number' && Number.isFinite(x) && x >= 0 ? x : null;

// The current working tree is not necessarily the one that produced the executable.
// Neither UI promotes a successful observation into a green light for the checkout.
export function desktopSummary(report, scope, mtime) {
  const { summary, sessions, provenance: info = {} } = report;
  if (!summary || !Array.isArray(sessions) || !sessions.every(s => Array.isArray(s?.checks)) ||
      typeof report.passed !== 'boolean' || (report.scope ?? 'full') !== scope)
    throw new Error('报告结构或巡检范围不符');
  const rows = sessions.flatMap(s => s.checks);
  if (rows.some(r => typeof r?.scene !== 'string' || typeof r.passed !== 'boolean')) throw new Error('无有效巡检记录');
  const failures = rows.filter(r => r.passed !== true);
  const count = rows.length - failures.length;
  if (!rows.length || rows.length !== summary.total || count !== summary.passed ||
      (report.passed && failures.length)) throw new Error('巡检计数与明细不符');
  return {
    scope, passed: report.passed, count, total: rows.length,
    failedScenes: [...new Set(failures.map(r => r.scene))],
    recordedAt: typeof report.finishedAt === 'string' && Number.isFinite(Date.parse(report.finishedAt)) ? report.finishedAt : mtime,
    commit: isHash(info.commit) ? info.commit : null,
    dirty: typeof info.dirty === 'boolean' ? info.dirty : null,
    binary: isHash(report.binarySha256) ? report.binarySha256 : null,
    freshness: info.freshness ?? 'unknown',
    seconds: nonnegative(report.seconds), minFps: nonnegative(summary.minFps),
  };
}

export async function desktopReport(root, scope) {
  const file = 'tools/qa-desktop/out/' + (scope === 'full' ? 'report' : 'focused') + '.json';
  try {
    const path = join(root, file);
    const meta = await stat(path);
    if (!meta.isFile() || meta.size > 24 * 1024 * 1024) throw new Error('仅支持 24 MiB 内的 JSON 报告');
    const bytes = await readFile(path, 'utf8');
    const data = JSON.parse(bytes);
    return { file, data, summary: desktopSummary(data, scope, meta.mtime.toISOString()) };
  } catch (err) {
    if (err.code === 'ENOENT') return null;
    return { file, error: String(err.message) };
  }
}

export async function readDesktopStatus(root) {
  const summary = async scope => {
    const report = await desktopReport(root, scope);
    if (!report) return null;
    return report.error ? { file: report.file, error: report.error } : { file: report.file, ...report.summary };
  };
  const [full, focused] = await Promise.all([summary('full'), summary('focused')]);
  return { full, focused };
}

export function formatDesktopStatus(report) {
  if (!report) return '尚无报告';
  if (report.error) return '无法读取 · ' + report.error;
  const { binary, count, total, passed, recordedAt, minFps, failedScenes, freshness } = report;
  return [
    recordedAt, (passed ? '记录通过 ' : '记录未通过 ') + count + '/' + total,
    failedScenes.length ? '失败 ' + failedScenes.join(', ') : '',
    minFps !== null ? '最低 FPS ' + minFps.toFixed(1) : '',
    binary ? 'EXE ' + binary.slice(0, 10) : 'EXE 未知',
    freshness === 'stale' ? '源码更新于构建之后' : freshness === 'changed' ? '输入已变化' : '非当前版本证明',
    report.file,
  ].filter(Boolean).join(' · ');
}
