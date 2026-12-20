import assert from 'node:assert/strict';
import { test } from 'node:test';
import { publicEndpoint } from './relay.mjs';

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
