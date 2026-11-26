import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { scanWorkspace, summarizeChanges, summarizeVisual } from '../src/status.js';

async function inTemporaryWorkspace(run: (root: string) => Promise<void>) {
  const root = await mkdtemp(join(tmpdir(), 'empire-squad-status-'));
  try {
    await run(root);
  } finally {
    await rm(root, { recursive: true });
  }
}

describe('squad status', () => {
  it('counts rename destinations once and preserves whitespace in NUL-delimited Git paths', () => {
    const status = ['RM packages/sim/src/ai/new name.ts', 'docs/原名\n->.md', '?? docs/A B.md',
      'UU packages/sim/src/engine.ts', ' M packages/sim/tests/ai.test.ts', 'A  package.json', ''].join('\0');
    const { files, groups } = summarizeChanges(status);
    expect(files).toBe(5);
    expect(groups.find(g => g.area === 'sim/ai')).toMatchObject({ files: 2, staged: 1, unstaged: 2 });
    expect(groups.find(g => g.area === 'docs')).toMatchObject({ files: 1, untracked: 1 });
    expect(groups.find(g => g.area === 'sim/core')).toMatchObject({ files: 1, conflicted: 1 });
    expect(summarizeChanges('').files).toBe(0);
  });

  it('distinguishes missing FPS samples from real zero FPS and includes failures outside the console', () => {
    const report = {
      startedAt: '2026-11-27T01:23:45Z', ok: false,
      checks: [{ ok: true, metrics: { fps: 60 }, failures: [] },
        { ok: false, metrics: { fps: 0 }, failures: ['stopped drawing'] },
        { ok: false, metrics: null, failures: [] }],
      counts: { pageerror: 0, console: 0, webgl: 0, network: 0 }, errors: ['lost browser'],
    };
    const line = summarizeVisual(report);
    expect(line).toContain('红灯 · 通过 1/3 · 平均 FPS 30.0 · 报错 2');
    expect(() => summarizeVisual({ ...report, counts: {} })).toThrow('counts.pageerror');
  });

  it('counts physical lines in packages and tools, with a strict 800-line threshold', async () => {
    await inTemporaryWorkspace(async root => {
      const files = {
        'packages/a/limit.ts': 'x\r\n'.repeat(800),
        'packages/a/empty.ts': '',
        'packages/a/over.ts': 'x\n'.repeat(801),
        'packages/a/mixed.tsx': 'x\r\n'.repeat(800) + 'final',
        'tools/a/blender.py': 'x\r'.repeat(802),
        'tools/a/menu.css': '\n'.repeat(803),
        'tools/a/probes.mjs': 'x\n'.repeat(803) + 'final',
        'tools/a/output.json': '\n'.repeat(900),
        'docs/demo.ts': '\n'.repeat(900),
        'tools/a/dist/probes.mjs': '\n'.repeat(900),
        'packages/a/node_modules/vendor/lib.ts': '\n'.repeat(900),
        'packages/a/__pycache__/cached.py': '\n'.repeat(900),
      };
      for (const [path, contents] of Object.entries(files)) {
        const file = join(root, path);
        await mkdir(dirname(file), { recursive: true });
        await writeFile(file, contents);
      }
      expect((await scanWorkspace(root)).split('\n')).toEqual([
        '大文件告警: 5',
        '  804 行 · tools/a/probes.mjs',
        '  803 行 · tools/a/menu.css',
        '  802 行 · tools/a/blender.py',
        '  801 行 · packages/a/mixed.tsx',
        '  801 行 · packages/a/over.ts',
        '临时目录告警: 0',
      ]);
    });
  });

  it('finds ignored scratch directories across the worktree and skips dependency and build trees', async () => {
    await inTemporaryWorkspace(async root => {
      expect(await scanWorkspace(root)).toBe('大文件告警: 0\n临时目录告警: 0');
      for (const path of ['.task017-benchmark', 'packages/data/deep/cli-check-seed4',
        'tools/replay-doctor/tests/emit-smoke-run', 'node_modules/cli-check-vendor',
        'tools/sample/dist/emit-smoke-build', 'packages/sample/__pycache__/cli-check-cache',
        'docs/cli-checker', 'tools/.task017-benchmark.md']) {
        await mkdir(join(root, path), { recursive: true });
      }
      await writeFile(join(root, 'cli-check-file'), '');
      expect((await scanWorkspace(root)).split('\n')).toEqual([
        '大文件告警: 0', '临时目录告警: 3',
        '  .task017-benchmark/', '  packages/data/deep/cli-check-seed4/', '  tools/replay-doctor/tests/emit-smoke-run/',
      ]);
    });
  });
});
