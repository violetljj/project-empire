import { execFile } from 'node:child_process';
import { mkdtemp, readFile, rm, rmdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { promisify } from 'node:util';
import { expect, it } from 'vitest';
import type { BatchConfig } from '../src/batch/types.js';
import { packFleetKernel, startFleetWorker } from '../src/fleet/transport.js';

const config: BatchConfig = {
  mode: 'rts', matches: 8, workers: 1, seed: 17, ticks: null, untilVictory: true,
  units: ['spearman', 'knight'], civs: ['aegis_kingdom', 'steppe_khanate'],
  budget: 1000, hp: {}, difficulty: 'standard',
};

it('round-trips a shared UTF-8 kernel and rejects a corrupt bootstrap before dispatch', async () => {
  const bundle = `exports.createRunner = () => () => ({
    outcome: 'a', ticks: 1, aRemaining: '封建'.codePointAt(0), bRemaining: 0
  }); // ${'换边'.repeat(500)}`;
  const packet = packFleetKernel(bundle);
  expect(packet.gzip.length).toBeLessThan(Buffer.byteLength(bundle) / 2);
  const worker = await startFleetWorker('local', packet, config);
  try {
    expect((await worker.run(0)).aRemaining).toBe('封'.codePointAt(0));
  } finally { await worker.close(); }
  await expect(startFleetWorker('local', { gzip: packet.gzip.slice(0, -20) }, config)).rejects.toThrow(/unexpected end/i);
});

it('initializes one local runner for multiple global indices and identifies a failed fixture', async () => {
  const bundle = `
    exports.createRunner = config => {
      let count = 0;
      console.log('runner initialized');
      return index => {
        if (index === 7) throw Error('fixture failed');
        return { outcome: 'a', ticks: ++count, aRemaining: config.seed, bRemaining: index };
      };
    };
  `;
  const worker = await startFleetWorker('local', bundle, config);
  try {
    expect(await worker.run(4)).toEqual({ outcome: 'a', ticks: 1, aRemaining: 17, bRemaining: 4 });
    expect(await worker.run(1)).toEqual({ outcome: 'a', ticks: 2, aRemaining: 17, bRemaining: 1 });
    await expect(worker.run(7)).rejects.toThrow(/index 7.*fixture failed/);
  } finally { await worker.close(); }
});

it('cancels a synchronous match and waits for its local process to exit', async () => {
  const worker = await startFleetWorker('local', `
    exports.createRunner = () => index => {
      if (index === 1) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 60000);
      return { outcome: 'b', ticks: 1, aRemaining: 1, bRemaining: process.pid };
    };
  `, config);
  try {
    const pid = (await worker.run(0)).bRemaining;
    const interrupted = expect(worker.run(1)).rejects.toThrow(/index 1.*closed/);
    await worker.close();
    await interrupted;
    expect(() => process.kill(pid, 0)).toThrow();
  } finally { await worker.close(); }
});

it('rejects invalid initialization, process exits and score-only responses', async () => {
  await expect(startFleetWorker('local', 'throw Error("broken bundle")', config)).rejects.toThrow(/broken bundle/);
  for (const [body, error] of [
    ['process.exit(4)', /index 3.*code 4/],
    ["return {outcome:'limitA',ticks:1,aRemaining:1,bRemaining:0}", /index 3.*invalid/],
  ] as const) {
    const worker = await startFleetWorker('local', `exports.createRunner = () => () => { ${body} }`, config);
    try { await expect(worker.run(3)).rejects.toThrow(error); }
    finally { await worker.close(); }
  }
});

it('terminates a synchronous match after its dispatcher exits without closing the worker', async () => {
  const dir = await mkdtemp(join(tmpdir(), 'empire-fleet-eof-'));
  const marker = join(dir, 'started');
  const bundle = `
    exports.createRunner = () => () => {
      require('node:fs').writeFileSync(${JSON.stringify(marker)}, String(process.pid));
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 10000);
    };
  `;
  const moduleUrl = new URL('../src/fleet/transport.ts', import.meta.url).href;
  const harness = `
    import { existsSync } from 'node:fs';
    import { startFleetWorker } from ${JSON.stringify(moduleUrl)};
    const worker = await startFleetWorker('local', ${JSON.stringify(bundle)}, ${JSON.stringify(config)});
    void worker.run(0);
    const marker = ${JSON.stringify(marker)};
    setInterval(() => { if (existsSync(marker)) process.exit(0); }, 10);
  `;
  try {
    await promisify(execFile)(process.execPath, ['--import', 'tsx', '--input-type=module', '-e', harness], { timeout: 5000, windowsHide: true });
    const pid = Number(await readFile(marker, 'utf8'));
    await expect.poll(() => {
      try { process.kill(pid, 0); return false; }
      catch (error) { return (error as NodeJS.ErrnoException).code === 'ESRCH'; }
    }, { timeout: 2000 }).toBe(true);
  } finally {
    await rm(marker, { force: true });
    await rmdir(dir);
  }
}, 10000);

it('cancels the worker before it has finished initializing', async () => {
  const abort = new AbortController();
  const startup = startFleetWorker('local', 'Atomics.wait(new Int32Array(new SharedArrayBuffer(4)),0,0,10000)', config, abort.signal);
  const timer = setTimeout(() => abort.abort(new Error('deadline')), 50);
  try { await expect(startup).rejects.toThrow(/deadline/); }
  finally { clearTimeout(timer); }
  await expect(startFleetWorker('local', '', config, abort.signal)).rejects.toThrow(/deadline/);
});
