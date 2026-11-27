import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterEach, expect, it, vi } from 'vitest';
import { restoreSkirmishConfig } from '../src/ui/lobby-roster.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
afterEach(() => vi.unstubAllGlobals());

function restore(saved: object) {
  const serialized = JSON.stringify(saved);
  vi.stubGlobal('localStorage', { getItem: () => serialized });
  return restoreSkirmishConfig(registry);
}

it('preserves legacy selections while filling in the classic match defaults', () => {
  expect(restore({ mapSize: 160, seed: 928 })).toMatchObject({
    mapSize: 160, seed: 928, startingAge: 'dark', startingResourcesMode: 'standard',
    revealMode: 'normal', treatyMinutes: 0, seasonsEnabled: false,
  });
});

it('restores every selected classic rule and repairs only invalid selections', () => {
  const rules = { startingAge: 'castle', startingResourcesMode: 'high', revealMode: 'explored',
    treatyMinutes: 10, seasonsEnabled: true };
  expect(restore(rules)).toMatchObject(rules);
  expect(restore({ ...rules, startingAge: 'future', treatyMinutes: 37 })).toMatchObject({
    ...rules, startingAge: 'dark', treatyMinutes: 0,
  });
});
