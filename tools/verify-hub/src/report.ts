import { execFile } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { mkdir, rename, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { promisify, stripVTControlCharacters } from 'node:util';
import { failureSummary } from './feedback.js';
import type { Step } from './planner.js';

export interface Result {
  status: 'PASS' | 'FAIL' | 'SKIP';
  ms: number;
  waitMs?: number;
  tail: string;
}

// No shared "latest" pointer: concurrent runs must not overwrite each other's
// plan, simulations or outcome. Publish the complete report in one rename.
export function runFolder(startedAt: string) {
  const id = startedAt.replace(/[:.]/g, '-') + '-' + randomUUID().slice(0, 8);
  const folder = (process.env.EMPIRE_VERIFY_OUT || 'tmp/verify-hub') + '/' + id;
  return { startedAt, id, folder };
}

export async function revision(root: string, knownDirty?: boolean) {
  const git = async (...args: string[]) => (await promisify(execFile)('git', ['--no-optional-locks', ...args], {
    cwd: root, encoding: 'utf8', windowsHide: true, maxBuffer: 32 * 1024 * 1024,
  })).stdout;
  const [commit, dirty] = await Promise.all([git('rev-parse', 'HEAD'),
    knownDirty ?? git('status', '--porcelain=v1', '-z').then(Boolean)]);
  return { commit: commit.trim(), dirty };
}

export function outcome(steps: Step[], results: Result[], uncovered: string[], interrupted: boolean) {
  const passed = !interrupted && uncovered.length === 0 && steps.length > 0
    && results.length === steps.length && results.every(r => r.status === 'PASS');
  return {
    passed, interrupted, uncovered,
    steps: steps.map((step, i) => {
      const result: Result = results[i] ?? { status: 'SKIP', ms: 0, tail: '未收到结果' };
      const { status, ms, waitMs, tail } = result;
      const detail = stripVTControlCharacters(tail).split(/\r?\n/).map(line => line.trim())
        .filter(line => /^(?:\[fixed-rules\] \d+\/\d+ passed|共 \d+ tick|Test Files |Tests |Ran \d+ tests|[ℹ#] (?:tests|pass|fail|skipped) )/.test(line))
        .join(' · ');
      return { ...step, status, ms: Math.round(ms), waitMs: waitMs === undefined ? undefined : Math.round(waitMs),
        runMs: waitMs === undefined ? undefined : Math.round(ms) - Math.round(waitMs),
        detail: status === 'PASS' && detail ? detail : undefined,
        tail: status === 'PASS' ? undefined : failureSummary(tail) };
    }),
  };
}

export async function publish(run: ReturnType<typeof runFolder>, data: {
  mode: string; label: string; paths: string[]; elapsedMs: number; commit: string; dirty: boolean;
} & ReturnType<typeof outcome>) {
  const { folder, ...metadata } = run;
  await mkdir(folder, { recursive: true });
  const report = join(folder, 'report.json');
  const body = { schema: 1, ...metadata, finishedAt: new Date().toISOString(), ...data };
  await writeFile(report + '.tmp', JSON.stringify(body, null, 2) + '\n', 'utf8');
  await rename(report + '.tmp', report);
  return report;
}
