import { strict as assert } from 'node:assert';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readdirSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { gzipSync } from 'node:zlib';

test('pair by fixture across out-of-order gzip members; reject stale, torn and mismatched inputs', () => {
  const root = mkdtempSync(join(tmpdir(), 'empire-diff-'));
  const a = join(root, 'a'), b = join(root, 'b');
  function compare(status) {
    const result = spawnSync(process.execPath, [join(import.meta.dirname, 'diff.mjs'), a, b,
      '--assert-identical', '--json'], { encoding: 'utf8' });
    assert.equal(result.status, status, result.stderr + result.stdout);
    if (status !== 2) return JSON.parse(result.stdout);
    assert.match(result.stderr, /\[sim:diff\]/);
  }
  try {
    const header = { version: 1, settings: { maxTicks: 10, matches: 2, map: 'plain', size: 64,
      seed: 1000, difficulty: 'standard' }, civilizations: ['a', 'b'] };
    const summary = JSON.stringify({ schemaVersion: 1, ticksPerSecond: 20, totals: { games: 2, totalTicks: 20 } });
    for (const dir of [a, b]) {
      mkdirSync(dir);
      writeFileSync(join(dir, 'summary.json'), summary);
    }
    const [x, y] = [0, 1].map(index => ({ index, seed: 1000 + index, map: 'plain', ticks: 10,
      stateHash: index, outcome: { kind: 'timeout' }, seats: header.civilizations.map(civ => ({
        civ, samples: [{ tick: 0, population: 3 }, { tick: 10, population: 6 }],
      })) }));
    x.replayCheck = { liveFinalStateHash: 0, replayFinalStateHash: 0 };
    const line = row => JSON.stringify(row) + '\n';
    writeFileSync(join(a, 'checkpoint.jsonl'), [header, y, x].map(line).join(''));
    const save = (...rows) => writeFileSync(join(b, 'checkpoint.jsonl.gz'),
      Buffer.concat([header, ...rows].map(row => gzipSync(line(row)))));
    save(x, y);
    assert.equal(compare(0).games, 2);
    const timing = { resumedGames: 0, completedThisRun: 2, ticksThisRun: 20, elapsedSeconds: 2, workers: 1 };
    writeFileSync(join(a, 'timing.json'), JSON.stringify(timing));
    writeFileSync(join(b, 'timing.json'), JSON.stringify({ ...timing, elapsedSeconds: 1 }));
    assert.equal(compare(0).batch.speedup, 2);
    writeFileSync(join(b, 'timing.json'), JSON.stringify({ ...timing, resumedGames: 1 }));
    assert.equal(compare(0).batch.speedup, null);
    y.seats[1].samples[1].population++;
    save(x, y);
    const diff = compare(1);
    assert.equal(diff.first.index, 1);
    assert.deepEqual(diff.first.replayArgs, ['--matches', '2', '--seed', '1000', '--max-ticks', '10',
      '--fixture', '1', '--map', 'plain', '--difficulty', 'standard', '--size', '64']);
    assert.equal(diff.first.firstDifferentSharedSample.tick, 10);
    assert.equal(diff.hashChanges, 0);
    save(x); compare(2);
    save(x, { ...y, seed: 999 }); compare(2);
    save(x, x); compare(2);
    save(x, y);
    writeFileSync(join(a, 'checkpoint.jsonl'), [header, y, x].map(line).join('').trimEnd());
    compare(2);
  } finally {
    for (const dir of [a, b]) {
      for (const file of readdirSync(dir)) unlinkSync(join(dir, file));
      rmdirSync(dir);
    }
    rmdirSync(root);
  }
});
