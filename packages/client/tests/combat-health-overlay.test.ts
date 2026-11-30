import { expect, it } from 'vitest';
import type { EntityRenderState } from '@empire/contracts';
import { shouldShowCombatHealthBar } from '../src/render/combat-health-overlay.js';

const barracks: EntityRenderState = {
  id: 1, defId: 'barracks', kind: 'building', ownerId: 0, archStyle: 'generic', age: 'dark',
  x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 1200, maxHp: 1200, action: 'idle',
};

it('smart mode keeps a healthy selected building clear and shows real damage or ongoing construction', () => {
  expect(shouldShowCombatHealthBar(barracks, 'smart', true)).toBe(false);
  // A scratch stays quiet unless the building is selected; a tenth lost always shows.
  expect(shouldShowCombatHealthBar({ ...barracks, hp: 1199 }, 'smart', false)).toBe(false);
  expect(shouldShowCombatHealthBar({ ...barracks, hp: 1199 }, 'smart', true)).toBe(true);
  expect(shouldShowCombatHealthBar({ ...barracks, hp: 1079 }, 'smart', false)).toBe(true);
  expect(shouldShowCombatHealthBar({ ...barracks, constructionProgress: 0 }, 'smart', false)).toBe(true);
  expect(shouldShowCombatHealthBar({ ...barracks, constructionProgress: 1 }, 'smart', true)).toBe(false);
});

it('preserves explicit display preferences and shows selected or wounded unit health', () => {
  const militia = { ...barracks, kind: 'unit', defId: 'militia' } as const;
  expect(shouldShowCombatHealthBar(barracks, 'always', false)).toBe(true);
  expect(shouldShowCombatHealthBar(barracks, 'selected', true)).toBe(true);
  expect(shouldShowCombatHealthBar({ ...barracks, hp: 1 }, 'selected', false)).toBe(false);
  expect(shouldShowCombatHealthBar(militia, 'smart', true)).toBe(true);
  expect(shouldShowCombatHealthBar({ ...militia, action: 'attacking' }, 'smart', false)).toBe(false);
  expect(shouldShowCombatHealthBar({ ...militia, action: 'attacking', hp: 1100 }, 'smart', false)).toBe(true);
});
