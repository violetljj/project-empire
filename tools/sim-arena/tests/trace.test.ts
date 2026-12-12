import { closeSync, mkdtempSync, openSync, readFileSync, readdirSync, rmdirSync, unlinkSync, writeSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { expect, it } from 'vitest';
import { compareBaseline } from '../src/compare.js';
import { runMatch } from '../src/match.js';
import { options } from '../src/options.js';
import { buildReport, buildTimings, timingPath, writeReport } from '../src/report.js';
import { extractFixture, extractSample } from '../src/trace.js';

it('preserves every telemetry field and reads one indexed block without trusting another fixture', () => {
  const tmp = mkdtempSync(join(tmpdir(), 'empire-trace-'));
  try {
    const file = join(tmp, 'result.json.gz'), companion = timingPath(file);
    const config = options(['--ticks', '321', '--sample-every', '2', '--matches', '2', '--compact',
      '--json', file.slice(0, -3), '--fast'])!;
    expect(config.json).toBe(file);
    const raw = config.jobs.map(job => runMatch(job));
    const matches = config.jobs.map(job => runMatch({ ...job, samplePolicy: 'compact' }));
    const compact = buildReport(matches, config), complete = buildReport(raw, config);
    const timings = buildTimings(matches, 1, 1);
    writeReport(file, compact, timings);
    expect(matches[0]!.telemetry.packed!.length).toBeGreaterThan(1);
    expect(JSON.parse(gunzipSync(readFileSync(file)).toString('utf8'))).toEqual(JSON.parse(JSON.stringify(complete)));
    expect(compareBaseline(file, complete, timings)).toContain('2 matched fixtures');
    const selected = complete.matches[1]!;
    expect(extractFixture(file, companion, 1)).toEqual(selected);
    for (const tick of [0, 2, 270, 321]) {
      expect(extractSample(file, companion, 1, tick).sample).toEqual(selected.telemetry.samples.find(s => s.tick === tick));
    }
    expect(() => extractSample(file, companion, 1, 11)).toThrow('No recorded sample');
    expect(() => extractFixture(file, companion, 2)).toThrow('outside compact report');
    const index = JSON.parse(readFileSync(companion, 'utf8')).traceIndex;
    const fd = openSync(file, 'r+');
    try { writeSync(fd, Buffer.from([0]), 0, 1, index.fixtures[0].blocks[0].offset); }
    finally { closeSync(fd); }
    expect(extractFixture(file, companion, 1)).toEqual(selected);
    expect(() => extractSample(file, companion, 0, 0)).toThrow('timing index');
    expect(() => compareBaseline(file, complete, timings)).toThrow('timing index');
    expect(runMatch({ ...config.jobs[1]!, samplePolicy: 'final' }).telemetry.players).toEqual(selected.telemetry.players);
  } finally {
    for (const file of readdirSync(tmp)) unlinkSync(join(tmp, file));
    rmdirSync(tmp);
  }
}, 15_000);
