import test from 'node:test';
import assert from 'node:assert/strict';
import { maxSeats, roomDescription, sizeName } from '../../crates/empire-hud/src/webview/web/lobby-format.js';

const duel = { seats: 2, teamSize: 1 };
const team = { seats: 4, teamSize: 2 };
const independent = { seats: 6, teamSize: 1, freeForAll: true };

test('manual joining uses the full catalog, not the host selection or a fixed four-seat cap', () => {
  assert.equal(maxSeats([{ sizes: [duel, team, independent] }, { sizes: [duel] }]), 6);
  assert.equal(maxSeats([{ sizes: [team, duel] }]), 4);
  assert.deepEqual([duel, team, independent].map(sizeName), ['双人对决', '组队对决', '六国争霸']);
});

test('team and diplomacy changes supersede the initial independent format in the room', () => {
  const seats = Array.from({ length: 6 }, (_, team) => ({ team }));
  const config = { seed: 1000, diplomacyLocked: false };
  assert.match(roomDescription({ seats, config }, independent), /六国争霸.*自由外交.*1000/);
  const teams = seats.map(s => ({ team: s.team % 2 }));
  const message = roomDescription({ seats: teams, config: { ...config, diplomacyLocked: true } }, independent);
  assert.match(message, /3 对 3.*锁定外交/);
  assert.doesNotMatch(message, /争霸|自由外交/);
});
