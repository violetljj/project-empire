import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { LoadingCurtain } from '../src/ui/loading-curtain.js';

const match = { mode: '遭遇战', title: '同盟战', subtitle: '圣盾王国 · 江南 · 160×160' } as const;
const findSplash = vi.fn();
const fields = new Map<string, ReturnType<typeof createField>>();
function createField() {
  return { textContent: '', style: { transform: '' }, setAttribute: vi.fn() };
}
function field(selector: string) {
  if (!fields.has(selector)) fields.set(selector, createField());
  return fields.get(selector)!;
}

let curtain: LoadingCurtain;
beforeEach(() => {
  vi.useFakeTimers();
  fields.clear();
  vi.stubGlobal('document', {
    documentElement: { dataset: {} }, body: { append: vi.fn() }, getElementById: findSplash,
    createElement: () => ({ dataset: {}, setAttribute: vi.fn(), querySelector: field }),
  });
  vi.stubGlobal('window', {
    setTimeout, clearTimeout, setInterval, clearInterval, matchMedia: () => ({ matches: false }),
    requestAnimationFrame: (callback: () => void) => setTimeout(callback, 16), cancelAnimationFrame: clearTimeout,
  });
  curtain = new LoadingCurtain();
});
afterEach(() => { vi.clearAllTimers(); vi.useRealTimers(); vi.unstubAllGlobals(); });

it('leaves the cold boot splash alone, then uses the actual launch configuration', () => {
  findSplash.mockReturnValueOnce({ classList: { contains: () => false } });
  const registry = new ContentRegistry([BASE_CONTENT_PACK]);
  const init = { type: 'init', seed: 12, aiDifficulty: 'standard', playerCivId: 'aegis_kingdom',
    enemyCivId: 'random', templateId: 'open_plains', mapSize: 160 } as const;
  expect(curtain.startSession(init, '', registry)).toBeUndefined();
  expect(curtain.root.hidden).toBe(true);
  expect(vi.getTimerCount()).toBe(0);
  curtain.startSession(init, '', registry);
  expect(field('#lc-title').textContent).toBe('开阔平原');
  expect(field('.lc-meta').textContent).toBe('圣盾王国 · 1v1 单挑 · 160×160');
});

it('presents the briefing, advances on ready, and uncovers only after a drawn frame', () => {
  expect(curtain.root.hidden).toBe(true);
  const trip = curtain.show(match);
  expect(curtain.root.hidden).toBe(false);
  expect(field('#lc-title').textContent).toBe(match.title);
  expect(field('.lc-stage').textContent).toBe('正在准备对局');
  vi.advanceTimersByTime(180);
  expect(field('.lc-track').setAttribute).toHaveBeenLastCalledWith('aria-valuenow', '0');
  trip.requested();
  expect(field('.lc-stage').textContent).toBe('等待战场就绪');
  expect(field('.lc-track').setAttribute).toHaveBeenLastCalledWith('aria-valuenow', '33');
  trip.rendering('圣盾王国 · 江南 · 96×96');
  expect(field('.lc-meta').textContent).toContain('96×96');
  expect(field('.lc-stage').textContent).toBe('正在载入战场画面');
  expect(field('.lc-track').setAttribute).toHaveBeenLastCalledWith('aria-valuenow', '67');
  trip.reveal();
  vi.advanceTimersByTime(16);
  expect(field('.lc-track').setAttribute).toHaveBeenLastCalledWith('aria-valuenow', '100');
  expect(curtain.root.dataset.phase).toBe('active');
  vi.advanceTimersByTime(16);
  expect(curtain.root.dataset.phase).toBe('leaving');
  vi.advanceTimersByTime(360);
  expect(curtain.root.hidden).toBe(true);
  expect(vi.getTimerCount()).toBe(0);
});

it('can dismiss on a worker error without a ready message or a rendering frame', () => {
  const trip = curtain.show(match);
  trip.dismiss();
  trip.rendering('late ready');
  trip.reveal();
  vi.advanceTimersByTime(360);
  expect(curtain.root.hidden).toBe(true);
  expect(field('.lc-stage').textContent).not.toBe('载入完成');
  expect(vi.getTimerCount()).toBe(0);
});

it('rotates tactical tips both while waiting and between short sessions', () => {
  curtain.show(match);
  const tips = new Set([field('.lc-tip span').textContent]);
  for (let i = 1; i < 12; i++) {
    vi.advanceTimersByTime(6500);
    tips.add(field('.lc-tip span').textContent);
  }
  expect(tips.size).toBe(12);
  curtain.show(match);
  expect(field('.lc-tip span').textContent).toBe([...tips][0]);
});

it('ignores stale ready, frame and fade callbacks during rapid transitions', () => {
  const first = curtain.show(match);
  first.rendering('old');
  first.reveal();
  const second = curtain.show(match);
  second.dismiss();
  const last = curtain.show({ ...match, mode: '返回主城', title: '帝国主城' });
  first.dismiss();
  second.rendering('late');
  vi.advanceTimersByTime(500);
  expect(curtain.root.hidden).toBe(false);
  expect(field('.lc-mode').textContent).toBe('返回主城');
  expect(field('.lc-meta').textContent).toBe(match.subtitle);
  last.rendering('主城');
  last.reveal();
  document.documentElement.dataset.motion = 'reduced';
  vi.advanceTimersByTime(33);
  expect(curtain.root.hidden).toBe(true);
  expect(vi.getTimerCount()).toBe(0);
});
