import { describe, expect, it } from 'vitest';
import type { PlayerHudState, RenderSnapshot } from '@empire/contracts';
import { SystemUnlocks, type UnlockContext } from '../src/app/system-unlocks.js';

class FakeEl {
  readonly attrs = new Set<string>();
  readonly classes = new Set<string>();
  readonly classList = { add: (c: string) => this.classes.add(c), remove: (c: string) => this.classes.delete(c), contains: (c: string) => this.classes.has(c) };
  offsetWidth = 0;
  hasAttribute(name: string) { return this.attrs.has(name); }
  removeAttribute(name: string) { this.attrs.delete(name); }
  toggleAttribute(name: string, force: boolean) { if (force) this.attrs.add(name); else this.attrs.delete(name); return force; }
  addEventListener() {}
}

const els = new Map<string, FakeEl>();
const root = { querySelector: (sel: string) => els.get(sel) ?? null } as unknown as ParentNode;

function setup() {
  els.clear();
  for (const id of ['#btn-diplomacy', '#btn-imperial-policy', '#btn-prestige', '#power-scoreboard']) els.set(id, new FakeEl());
  const news: string[] = [];
  return { unlocks: new SystemUnlocks({ announce: text => news.push(text) }, root), news };
}

function ctx(patch: Partial<PlayerHudState>, players = 2, diplomacyLocked = false): UnlockContext {
  const player = { playerId: 0, age: 'dark', prestige: 0, defeated: false, ...patch } as PlayerHudState;
  const rivals = Array.from({ length: players - 1 }, (_, i) => ({ playerId: i + 1, defeated: false }) as PlayerHudState);
  return { player, snapshot: { players: [player, ...rivals] } as unknown as RenderSnapshot, diplomacyLocked };
}

const locked = (id: string) => els.get(id)!.hasAttribute('data-locked');

describe('progressive system unlocks', () => {
  it('opens with only the essentials and unlocks systems by age and prestige', () => {
    const { unlocks, news } = setup();
    unlocks.sync(ctx({}), false);
    expect(locked('#btn-imperial-policy')).toBe(true);
    expect(locked('#btn-prestige')).toBe(true);
    expect(locked('#power-scoreboard')).toBe(true);
    expect(news).toEqual([]);

    unlocks.sync(ctx({ age: 'feudal' }), false);
    expect(locked('#btn-imperial-policy')).toBe(false);
    expect(locked('#power-scoreboard')).toBe(false);
    expect(locked('#btn-prestige')).toBe(true);
    expect(news).toHaveLength(1);
    expect(news[0]).toContain('国策开放');
    expect(news[0]).toContain('国力榜开放');

    unlocks.sync(ctx({ age: 'feudal', prestige: 50 }), false);
    expect(locked('#btn-prestige')).toBe(false);
    expect(els.get('#btn-prestige')!.classList.contains('system-unveil')).toBe(true);
  });

  it('unlocks silently what the player already qualifies for at the start, and never re-locks', () => {
    const { unlocks, news } = setup();
    unlocks.sync(ctx({ age: 'castle' }), false);
    expect(locked('#btn-imperial-policy')).toBe(false);
    expect(locked('#btn-prestige')).toBe(false);
    expect(news).toEqual([]);
    unlocks.sync(ctx({ age: 'dark' }), false);
    expect(locked('#btn-imperial-policy')).toBe(false);
  });

  it('shows diplomacy only under free diplomacy with three or more nations', () => {
    const { unlocks } = setup();
    unlocks.sync(ctx({}, 2), false);
    expect(locked('#btn-diplomacy')).toBe(true);
    unlocks.reset();
    unlocks.sync(ctx({}, 6), false);
    expect(locked('#btn-diplomacy')).toBe(false);
    unlocks.reset();
    unlocks.sync(ctx({}, 6, true), false);
    expect(locked('#btn-diplomacy')).toBe(true);
  });

  it('reveals everything for observers and the reveal-all preference', () => {
    const { unlocks, news } = setup();
    unlocks.sync(ctx({}), true);
    expect(locked('#btn-imperial-policy')).toBe(false);
    expect(locked('#btn-prestige')).toBe(false);
    unlocks.reset();
    unlocks.sync(undefined, false);
    expect(locked('#power-scoreboard')).toBe(false);
    expect(news).toEqual([]);
  });
});
