import { describe, expect, it } from 'vitest';
import { summarizeChanges, summarizeVisual } from '../src/status.js';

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
});
