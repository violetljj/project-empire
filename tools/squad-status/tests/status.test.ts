import { execFile } from 'node:child_process';
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { auditLinks, replaceCatalog } from '../src/docs.js';
import { describe, expect, it } from 'vitest';
import { scanWorkspace, scanWorkspaceReport, summarizeChanges, summarizeVisual } from '../src/status.js';

async function inTemporaryWorkspace(run: (root: string) => Promise<void>) {
  const root = await mkdtemp(join(tmpdir(), 'empire-squad-status-'));
  try {
    await run(root);
  } finally {
    await rm(root, { recursive: true });
  }
}

describe('squad status', () => {
  it('assigns the local allocator patch to desktop integration', () => {
    const path = 'third_party/offset-allocator/src/lib.rs';
    const result = summarizeChanges(' M ' + path + '\0', true, 'codex');
    expect(result.groups.find(g => g.area === 'third_party/offset-allocator')?.paths).toEqual([path]);
    expect(result.outsideOwner).toEqual([{ path, owner: 'antigravity' }]);
  });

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
        { ok: false, requestedScenario: 'civ_parade', metrics: { fps: 0 }, failures: ['stopped drawing\nstack'] },
        { ok: false, metrics: null, failures: [] }],
      counts: { pageerror: 0, console: 0, webgl: 0, network: 0 }, errors: ['lost browser'],
    };
    const line = summarizeVisual(report);
    expect(line).toContain('红灯 · 通过 1/3 · 平均 FPS 30.0 · 报错 2');
    expect(line).toContain('civ_parade · stopped drawing');
    expect(line).not.toContain('stack');
    expect(() => summarizeVisual({ ...report, counts: {} })).toThrow('counts.pageerror');
  });

  it('counts desktop crates and flags paths owned by the other side', () => {
    const host = 'crates/empire-client/src/host/clock.rs';
    const render = 'crates/empire-render/src/lib.rs';
    const sim = 'crates/empire-sim/src/lib.rs';
    const status = [` M ${host}`, ` M ${render}`, `?? ${sim}`].join('\0');
    const codex = summarizeChanges(status, true);
    expect(codex.groups).toEqual(expect.arrayContaining([
      expect.objectContaining({ area: 'crates/empire-client', files: 1, paths: [host] }),
      expect.objectContaining({ area: 'crates/empire-sim', files: 1, paths: [sim] }),
    ]));
    expect(codex.outsideOwner).toEqual([{ path: render, owner: 'antigravity' }]);
    expect(summarizeChanges(status, false, 'antigravity').outsideOwner.map(row => row.path)).toEqual([host, sim]);
  });

  it('checks split modules and narrower exceptions on both sides', () => {
    const engineering = ['empire-input/src/lib.rs', 'empire-audio/src/lib.rs', 'empire-host/src/input.rs',
      'empire-contracts/src/generated/mod.rs', 'empire-client/src/platform/mod.rs', 'empire-client/assets/audio/sfx/x.ogg'];
    const presentation = ['empire-hud/src/lib.rs', 'empire-client-core/src/lib.rs', 'empire-contracts/src/lib.rs',
      'empire-client/src/main.rs', 'empire-client/assets/audio/music/cues.json'];
    const changes = [...engineering, ...presentation].map(f => ' M crates/' + f).join('\0');
    expect(summarizeChanges(changes).outsideOwner.map(r => r.path)).toEqual(presentation.map(f => 'crates/' + f));
    expect(summarizeChanges(changes, false, 'antigravity').outsideOwner.map(r => r.path))
      .toEqual(engineering.map(f => 'crates/' + f));
  });

  it('does not rewrite prose or ambiguous markers, and reports broken handbook references', () => {
    const before = '前\r\n<!-- auto:demo -->\r\n<!-- /auto:demo -->\r\n后';
    expect(replaceCatalog(before, 'demo', ['new'])).toBe(before.replace('-->\r\n<!--', '-->\r\nnew\r\n<!--'));
    expect(() => replaceCatalog(before + before, 'demo', [])).toThrow();
    const docs = new Map([['README.md', '# 首页\n[好](#首页) [坏](#消失) [文件](./missing-handbook.md)\npnpm wrong:name'],
      ['docs/tasks/archive/TASK-000.md', 'pnpm old:removed [入口](../../../README.md#首页) [坏](./missing-task.md)']]);
    expect(auditLinks(process.cwd(), docs, [])).toHaveLength(4);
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

  it('skips only designated asset and scratch roots, including their descendants', async () => {
    await inTemporaryWorkspace(async root => {
      const excluded = ['packages/client/public', 'packages/assets-gen/previews', 'packages/assets-gen/concepts',
        'packages/assets-gen/textures', 'tools/qa-visual/out', 'tools/sim-arena-rs/target',
        'tools/map-preview/target', 'tmp', '.codex'];
      const included = ['packages/client/src/public', 'packages/assets-gen/previews-old', 'tools/sample/out',
        'tools/sample/tmp', 'tools/sample/.codex'];
      for (const dir of [...excluded, ...included]) {
        const scratch = join(root, dir, 'cli-check-art');
        await mkdir(scratch, { recursive: true });
        await writeFile(join(scratch, 'large.ts'), '\n'.repeat(801));
      }
      const report = await scanWorkspaceReport(root);
      expect(report.temporaryDirs).toEqual(included.map(dir => dir + '/cli-check-art').sort());
      expect(report.largeFiles.map(file => file.path).sort()).toEqual(included.map(dir => dir + '/cli-check-art/large.ts').sort());
    });
  });

  it('separates inclusive 750–800 line hotspots from warnings across mixed line endings', async () => {
    await inTemporaryWorkspace(async root => {
      await mkdir(join(root, 'tools'));
      for (const lines of [749, 750, 800, 801]) {
        const breaks = '\r\n字\r字\n'.repeat(Math.floor((lines - 1) / 3));
        const tail = '\r\n'.repeat((lines - 1) % 3) + '末行';
        await writeFile(join(root, 'tools', lines + '.ts'), breaks + tail);
      }
      const report = await scanWorkspaceReport(root);
      expect(report.hotspots).toEqual([{ path: 'tools/800.ts', lines: 800 }, { path: 'tools/750.ts', lines: 750 }]);
      expect(report.largeFiles).toEqual([{ path: 'tools/801.ts', lines: 801 }]);
    });
  });

  it('writes a single JSON document with status summaries and optional file details', async () => {
    const root = fileURLToPath(new URL('../../../', import.meta.url));
    const { stdout } = await promisify(execFile)(process.execPath,
      ['--import', 'tsx', 'tools/squad-status/src/cli.ts', '--json', '--files'], { cwd: root });
    const report = JSON.parse(stdout);
    expect(report).toMatchObject({
      changes: { files: expect.any(Number), groups: expect.any(Array) },
      manifest: { models: expect.any(Number), textures: expect.any(Number), icons: expect.any(Number) },
      largeFiles: expect.any(Array), temporaryDirs: expect.any(Array), hotspots: expect.any(Array),
      elapsedMs: expect.any(Number),
    });
    expect(report).toHaveProperty('visual');
    for (const group of report.changes.groups) expect(group.paths).toHaveLength(group.files);
  }, 20_000);
});
