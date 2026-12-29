import assert from 'node:assert/strict';
import test from 'node:test';
import { mkdtemp, mkdir, rmdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { prepareClient } from './client.mjs';
import { applyProbeDefaults } from './gpu-env.mjs';
import { BLACKWOOD_PATH, BLACKWOOD_VIEWS, cameraPath, fixedViews, frameReport, gpuFromLog, pngViewport } from './protocol.mjs';

test('probe GPU defaults preserve explicit debug and validation choices', () => {
  const env = { WGPU_BACKEND: 'vulkan', WGPU_VALIDATION: '1' };
  applyProbeDefaults(env);
  assert.deepEqual(env, { WGPU_BACKEND: 'vulkan', WGPU_VALIDATION: '1', WGPU_DEBUG: '0' });
  for (const key of ['WGPU_DEBUG', 'wgpu_debug']) {
    const explicit = { [key]: '1' };
    applyProbeDefaults(explicit);
    assert.deepEqual(explicit, { [key]: '1' });
  }
});

test('review launches default to no shader debug data without changing the shell', async t => {
  const repo = await mkdtemp(join(tmpdir(), 'empire-review-'));
  const assets = join(repo, 'assets');
  await mkdir(assets);
  t.after(async () => { await rmdir(assets); await rmdir(repo); });
  const original = process.env.WGPU_DEBUG;
  t.after(() => {
    if (original === undefined) delete process.env.WGPU_DEBUG;
    else process.env.WGPU_DEBUG = original;
  });
  const options = { repo, assets, executable: process.execPath, backend: 'vulkan' };
  delete process.env.WGPU_DEBUG;
  assert.equal((await prepareClient(options)).env.WGPU_DEBUG, '0');
  assert.equal(process.env.WGPU_DEBUG, undefined);
  process.env.WGPU_DEBUG = '1';
  assert.equal((await prepareClient(options)).env.WGPU_DEBUG, '1');
});

test('fixed captures keep their exact focus and reject ambiguous file names', () => {
  assert.deepEqual(fixedViews(BLACKWOOD_VIEWS), BLACKWOOD_VIEWS);
  assert.throws(() => fixedViews([BLACKWOOD_VIEWS[0], BLACKWOOD_VIEWS[0]]), /ID 重复/u);
  assert.throws(() => fixedViews([{ id: '../capture', focus: [1, 2], zoom: 34 }]), /无效/u);
  assert.throws(() => fixedViews([{ id: 'west', focus: [1, Infinity], zoom: 34 }]), /有限/u);
});

test('camera path requires a strictly ordered motion starting at 0 seconds', () => {
  assert.deepEqual(cameraPath(BLACKWOOD_PATH), BLACKWOOD_PATH);
  const [start, next] = BLACKWOOD_PATH.keyframes;
  const { version, warmupSeconds } = BLACKWOOD_PATH;
  assert.throws(() => cameraPath({ version, warmupSeconds, keyframes: [next, start] }), /从 0 秒/u);
  assert.throws(() => cameraPath({ version, warmupSeconds, keyframes: [start, start] }), /严格递增/u);
  assert.throws(() => cameraPath({ version, warmupSeconds, keyframes: [start, { ...start, atSeconds: 4 }] }), /平移或缩放/u);
});

test('P50 and P99 use nearest rank without losing the trailing long frames', () => {
  const samples = [125, ...Array(50).fill(9), 31, ...Array(48).fill(18)];
  const data = { version: 1, adapter: 'Test GPU', backend: 'dx12', frameTimesMs: samples };
  assert.deepEqual(frameReport(data, 'dx12'), {
    backend: 'dx12', adapter: 'Test GPU', frames: 100, totalMs: 1470, fps: 100_000 / 1470,
    p50Ms: 9, p99Ms: 31, maxMs: 125,
  });
  assert.equal(samples[0], 125);
  assert.throws(() => frameReport(data, 'vulkan'), /实际后端/u);
  assert.throws(() => frameReport({ ...data, frameTimesMs: [9, 0] }, 'dx12'), /正毫秒间隔/u);
});

test('legacy logs identify the actual backend and screenshot must reach PNG IEND', () => {
  assert.deepEqual(gpuFromLog('INFO empire_client::render::diagnostics: gpu: RTX 5060 · backend Dx12 · driver  Driver 604\r\n'),
    { backend: 'dx12', adapter: 'RTX 5060', driver: 'Driver 604' });
  assert.equal(gpuFromLog('EMPIRE WGPU_BACKEND=vulkan'), null);
  const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jFp0AAAAASUVORK5CYII=', 'base64');
  assert.deepEqual(pngViewport(png), [1, 1]);
  assert.throws(() => pngViewport(png.subarray(0, -2)), /结束块/u);
});
