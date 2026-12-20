import assert from 'node:assert/strict';
import { test } from 'node:test';
import { nativeRuntime, publicEndpoint } from './relay.mjs';

test('portable builds are offline by default and can preconfigure a clean public endpoint', () => {
  assert.equal(publicEndpoint(undefined), undefined);
  assert.equal(publicEndpoint('wss://ROOM.example:443'), 'wss://room.example/');
  assert.equal(publicEndpoint('wss://[::1]:8443/mp'), 'wss://[::1]:8443/mp');
});

test('a public setting never copies credentials into a release or its build logs', () => {
  for (const raw of [
    '', 'ws://room.example/', 'wss://room.example:0', 'wss://room.example:70000/mp',
    'wss://name:PRIVATE@room.example', 'wss://host/mp?token=PRIVATE', 'wss://host/#PRIVATE',
    'wss://host/PRIVATE/../mp', 'wss://host/%50RIVATE', 'wss://host\\PRIVATE', 'wss://host\nPRIVATE',
  ]) {
    assert.throws(() => publicEndpoint(raw), error => !error.message.includes('PRIVATE'));
  }
});

test('portable P2P helper contains only the runtime for Windows x64, no build trees or other platforms',
  { skip: process.platform !== 'win32' || process.arch !== 'x64' }, () => {
    const files = nativeRuntime();
    const names = Object.keys(files);
    assert.deepEqual(names.filter(name => name.endsWith('.node')),
      ['node_modules/@node-datachannel/win32-x64-msvc/node_datachannel.node']);
    assert.ok(files['node_modules/node-datachannel/LICENSE'].includes('Mozilla Public License'));
    assert.ok(files['node_modules/detect-libc/LICENSE'].includes('Apache License'));
    assert.ok(!names.some(name => /(?:^|\/)(?:src|build|polyfill)\/|\.(?:map|ts|cpp)$/.test(name)));
  });
