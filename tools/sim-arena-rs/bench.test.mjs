import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import { fileURLToPath } from 'node:url';

test('endgame budgets reject cached, truncated and timed-out batches and guard both wall-time limits', () => {
  const script = `
from types import SimpleNamespace
from bench import budgets, completed_batch, exclusive_lease
from unittest import TestCase
from unittest.mock import patch
import os, json

case = TestCase()
for value in [None, {}, {"exclusive": "true"}, {"resource": "light", "threads": 1, "exclusive": False}]:
    with patch.dict(os.environ, EMPIRE_JOB_LOCK_LEASE=json.dumps(value)), case.assertRaises(ValueError):
        exclusive_lease()
with patch.dict(os.environ, EMPIRE_JOB_LOCK_LEASE=json.dumps({"exclusive": True, "waitMs": 17})):
    case.assertEqual(exclusive_lease()["waitMs"], 17)
run = dict(workers=8, resumedGames=0, completedThisRun=56, ticksThisRun=1703231)
totals = dict(games=56, totalTicks=1703231, decisiveGames=55, draws=1, timeouts=0)
case.assertEqual(completed_batch(run, totals, "test", True)["draws"], 1)
for field in ("resumedGames", "reusedGames", "completedThisRun", "ticksThisRun"):
    with case.assertRaises(ValueError):
        completed_batch({**run, field: 1}, totals, "test", True)
timeout = dict(totals, draws=0, timeouts=1)
completed_batch(run, timeout, "test", False)
for unfinished in (timeout, dict(totals, decisiveGames=54)):
    with case.assertRaises(ValueError):
        completed_batch(run, unfinished, "test", True)
options = SimpleNamespace(min_speedup=5, max_seconds=30, max_cpu=None, max_memory=None, max_bytes=None)
for before, after, expected in ((150, 30, (True, True)), (200, 32, (True, False)), (149, 30, (False, True))):
    status = budgets(dict(wallMs=dict(before=before*1000, after=after*1000)), before/after, options)
    case.assertEqual((status["wallSpeedup"]["pass"], status["wallSeconds"]["pass"]), expected)
`;
  const result = spawnSync('python', ['-B', '-c', script], {
    cwd: fileURLToPath(new URL('.', import.meta.url)), windowsHide: true, encoding: 'utf8',
  });
  assert.equal(result.status, 0, result.error?.message ?? result.stderr);
});
