import { describe, expect, it } from 'vitest';
import { formatDesktopStatus, readDesktopStatus } from '../../dev-dashboard/desktop.mjs';

describe('desktop QA in squad:status', () => {
  it('treats missing full and focused reports as absent, not as a pass', async () => {
    expect(await readDesktopStatus('tools/squad-status/tests')).toEqual({ full: null, focused: null });
    expect(formatDesktopStatus(null)).toContain('尚无报告');
    expect(formatDesktopStatus({ file: 'report.json', error: 'bad JSON' })).toContain('无法读取');
  });

  it('keeps failed scenes, zero FPS, stale build and a path to the evidence', () => {
    const status = formatDesktopStatus({
      scope: 'full', file: 'out/report.json', recordedAt: '2026-04-01T08:00:00Z',
      binary: 'a'.repeat(64), count: 8, total: 10, passed: false, minFps: 0,
      seconds: 90, failedScenes: ['battle'], freshness: 'stale', commit: null, dirty: null,
    });
    for (const text of ['未通过 8/10', '失败 battle', '最低 FPS 0.0', 'aaaaaaaaaa',
      '源码更新于构建之后', 'out/report.json']) expect(status).toContain(text);
  });
});
