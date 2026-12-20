import assert from 'node:assert/strict';
import { test } from 'node:test';
import { configureCompiler } from './dx12.mjs';

const win64 = process.platform === 'win32' && process.arch === 'x64';
const sdk = 'C:\\Program Files (x86)\\Windows Kits\\10\\bin\\10.0.26100.0\\x64';

test('only a sole DX12 backend without an explicit compiler can opt in', () => {
  const untouched = [{}, { WGPU_BACKEND: 'vulkan' }, { WGPU_BACKEND: 'vulkan,dx12' },
    { WGPU_BACKEND: 'dx12', WGPU_DX12_COMPILER: 'fxc' },
    { WGPU_BACKEND: 'dx12', wgpu_dx12_compiler: '' }];
  if (!win64) untouched.push({ WGPU_BACKEND: 'dx12' });
  for (const original of untouched) {
    const env = { ...original };
    configureCompiler(env, '.', '.', { lookup: () => assert.fail('must not look up SDK') });
    assert.deepEqual(env, original);
  }
});

test('preserve environment casing and the loader fallback', { skip: !win64 }, () => {
  const env = { wgpu_backend: 'DX12', Path: 'C:\\tools' };
  const original = { ...env };
  for (const value of [undefined, 'relative', '\\rooted', sdk + ';other', sdk + '\nwarning']) {
    configureCompiler(env, '.', '.', { lookup: () => value, exists: () => false });
    assert.deepEqual(env, original);
  }
  configureCompiler(env, '.', '.', { lookup: () => sdk, exists: () => false });
  assert.deepEqual(env, { ...original, WGPU_DX12_COMPILER: 'auto', Path: sdk + ';C:\\tools' });
});

test('an app-local or cwd DLL must not shadow an opted-in SDK', { skip: !win64 }, () => {
  for (const file of ['app\\dxcompiler.dll', 'cwd\\dxil.dll', process.env.SystemRoot + '\\System32\\dxil.dll']) {
    const env = { WGPU_BACKEND: 'dx12' };
    configureCompiler(env, 'app', 'cwd', { lookup: () => sdk, exists: candidate => candidate === file });
    assert.deepEqual(env, { WGPU_BACKEND: 'dx12' });
  }
});
