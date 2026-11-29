import { SIM_TPS, TEAM_COLORS, type DiplomaticStance, type MatchAnalytics, type RenderSnapshot, type SimEvent } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { EventTicker } from '../src/ui/event-ticker.js';
import { PostmatchModal } from '../src/ui/postmatch-modal.js';

const audio = vi.hoisted(() => ({ playDiplomacyHorn: vi.fn(), playTributeCoins: vi.fn(), playVictoryFanfare: vi.fn() }));
vi.mock('../src/app/game-state.js', async () => {
  const { ContentRegistry, BASE_CONTENT_PACK } = await import('@empire/data');
  return { game: { localPlayerId: 0, multiplayer: false }, registry: new ContentRegistry([BASE_CONTENT_PACK]), sound: audio };
});
vi.mock('../src/ui/flare-wheel.js', () => ({ signalLabels: {} }));

class Node extends EventTarget {
  static focused?: Node;
  readonly children: Node[] = [];
  readonly dataset: Record<string, string> = {};
  readonly attributes = new Map<string, string>();
  readonly style = new MapStyle();
  parentElement?: Node;
  id = '';
  className = '';
  hidden = false;
  disabled = false;
  open = false;
  tabIndex = 0;
  value = '';
  private text = '';
  readonly classList = {
    contains: (name: string) => this.className.split(' ').includes(name),
    remove: (name: string) => { this.className = this.className.split(' ').filter(value => value !== name).join(' '); },
  };

  constructor(readonly tag: string) { super(); }
  get textContent(): string { return this.text + this.children.map(child => child.textContent).join(''); }
  set textContent(text: string) { this.text = text; this.replaceChildren(); }
  set innerHTML(html: string) {
    this.replaceChildren();
    const stack: Node[] = [this];
    for (const [token, tag, attrs, text] of html.matchAll(/<\/?([a-z][\w-]*)\b([^>]*)>|([^<]+)/gi)) {
      if (token.startsWith('</')) { if (stack.length > 1) stack.pop(); continue; }
      const parent = stack.at(-1)!;
      if (!tag) { if (text?.trim()) parent.append(text.trim()); continue; }
      const child = new Node(tag);
      for (const [, key, value] of attrs!.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) {
        child.setAttribute(key!, value ?? '');
      }
      parent.append(child);
      if (!['input', 'img', 'br', 'path'].includes(tag) && !token.endsWith('/>')) stack.push(child);
    }
  }
  setAttribute(key: string, value: string): void {
    this.attributes.set(key, value);
    if (key.startsWith('data-')) this.dataset[key.slice(5).replace(/-(\w)/g, (_, c: string) => c.toUpperCase())] = value;
    if (key === 'id') this.id = value;
    if (key === 'class') this.className = value;
    if (key === 'hidden') this.hidden = true;
  }
  removeAttribute(key: string): void { this.attributes.delete(key); }
  append(...nodes: (Node | string)[]): void {
    for (const node of nodes) {
      if (typeof node === 'string') this.text += node;
      else { node.parentElement = this; this.children.push(node); }
    }
  }
  appendChild(node: Node): void { this.append(node); }
  prepend(node: Node): void { node.parentElement = this; this.children.unshift(node); }
  replaceChildren(...nodes: Node[]): void {
    for (const child of this.children) child.parentElement = undefined;
    this.children.length = 0;
    this.append(...nodes);
  }
  remove(): void {
    const parent = this.parentElement;
    if (parent) parent.children.splice(parent.children.indexOf(this), 1);
    this.parentElement = undefined;
  }
  insertRow(): Node { const row = new Node('tr'); this.append(row); return row; }
  insertCell(): Node { const cell = new Node('td'); this.append(cell); return cell; }
  focus(): void { Node.focused = this; }
  showModal(): void { this.open = true; }
  close(): void { this.open = false; }
  querySelector(selector: string): Node | null { return this.querySelectorAll(selector)[0] ?? null; }
  querySelectorAll(selector: string): Node[] {
    if (selector.includes(',')) return selector.split(',').flatMap(part => this.querySelectorAll(part.trim()));
    if (selector.includes(' ')) {
      const [parent, child] = selector.split(' ');
      return this.querySelectorAll(parent!).flatMap(node => node.querySelectorAll(child!));
    }
    const matches = (node: Node) => selector[0] === '#' ? node.id === selector.slice(1) :
      selector[0] === '.' ? node.classList.contains(selector.slice(1)) :
        selector[0] === '[' ? node.attributes.has(selector.slice(1, -1)) : node.tag === selector;
    return this.children.flatMap(child => [...(matches(child) ? [child] : []), ...child.querySelectorAll(selector)]);
  }
}

class MapStyle extends Map<string, string> {
  setProperty(key: string, value: string): void { this.set(key, value); }
}

let body: Node;
const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const stock = { food: 0, wood: 0, gold: 0, stone: 0 };
const players = (diplomacy: DiplomaticStance = 'enemy'): RenderSnapshot['players'] => [
  { playerId: 0, name: '本方', civId: 'aegis_kingdom', team: 0, colorIndex: 0, age: 'feudal',
    resources: stock, population: 1, populationCap: 10, researchedTechIds: [], score: 120, diplomacy: { 1: diplomacy } },
  { playerId: 1, name: '对手', civId: 'steppe_khanate', team: 1, colorIndex: 1, age: 'dark',
    resources: stock, population: 1, populationCap: 10, researchedTechIds: [], score: 90, diplomacy: { 0: diplomacy } },
].map(player => ({ ...player, defeated: false })) as RenderSnapshot['players'];
const snapshot = (tick = 1, events: SimEvent[] = [], diplomacy?: DiplomaticStance): RenderSnapshot => ({
  tick, viewerPlayerId: 0, stateHash: 9, mapWidth: 1, mapHeight: 1, fogGrid: Uint8Array.of(2),
  entities: [], projectiles: [], players: players(diplomacy), events,
});
const get = (selector: string) => body.querySelector(selector)!;

beforeEach(() => {
  body = new Node('body');
  vi.stubGlobal('document', { body, createElement: (tag: string) => new Node(tag) });
  vi.stubGlobal('window', { setTimeout: vi.fn(() => 1), clearTimeout: vi.fn() });
  vi.stubGlobal('cancelAnimationFrame', vi.fn());
  vi.clearAllMocks();
});
afterEach(() => vi.unstubAllGlobals());

describe('M25 chronicle UI', () => {
  it('opens the fifth tab by keyboard, handles legacy reports, and renders, labels and filters live analytics', () => {
    const modal = new PostmatchModal(registry, audio, vi.fn(), vi.fn());
    modal.show(snapshot(), { type: 'game_over', tick: 1400, reason: 'conquest', winnerTeam: 0 });
    const key = (node: Node, value: string) => node.dispatchEvent(Object.assign(new Event('keydown', { cancelable: true }), { key: value }));
    key(get('#postmatch-tab-overview'), 'End');
    const tab = get('#postmatch-tab-chronicle'), list = get('#postmatch-chronicle-entries'), empty = get('#postmatch-chronicle-empty');
    expect(Node.focused).toBe(tab);
    expect(tab.textContent).toBe('帝国编年史');
    expect(tab.attributes.get('aria-selected')).toBe('true');
    expect(get('#postmatch-chronicle').hidden).toBe(false);
    expect(empty.hidden).toBe(false);
    expect(empty.textContent).toContain('暂无编年史记录');
    const analytics: MatchAnalytics = { finalTick: 1400, sampleIntervalTicks: 600, players: [], chronicle: [
      { tick: 65 * SIM_TPS, kind: 'battle', playerIds: [0, 1], title: '关键战役', detail: '<营地>争夺。' },
      { tick: 10 * SIM_TPS, kind: 'age', playerIds: [0], title: '晋升封建时代', detail: '进入封建时代。' },
    ] };
    modal.setAnalytics(analytics);
    expect(list.querySelectorAll('time').map(node => node.textContent)).toEqual(['0:10', '1:05']);
    expect(list.querySelectorAll('.chronicle-badge').map(node => node.textContent)).toEqual(['时代晋升', '战役']);
    expect(list.querySelectorAll('.seat-dot').map(dot => dot.style.get('--seat-color')))
      .toEqual([TEAM_COLORS[0], TEAM_COLORS[0], TEAM_COLORS[1]]);
    expect(list.textContent).toContain('<营地>争夺。');
    const filter = get('#postmatch-chronicle-filter');
    filter.value = 'battle';
    filter.dispatchEvent(new Event('change'));
    expect(list.children).toHaveLength(1);
    expect(get('#postmatch-chronicle-count').textContent).toBe('1 / 2 条');
    filter.value = 'raid';
    filter.dispatchEvent(new Event('change'));
    expect(empty.textContent).toBe('此分类暂无纪事。');
    key(tab, 'ArrowRight');
    expect(Node.focused).toBe(get('#postmatch-tab-overview'));
    expect(get('#postmatch-chronicle').hidden).toBe(true);
  });

  it('distinguishes alliance, truce and war horns and coalesces short tribute bursts', () => {
    const ticker = new EventTicker(body as unknown as HTMLElement);
    const diplomacy = (tick: number, stance: DiplomaticStance, playerId = 1): SimEvent =>
      ({ type: 'diplomacy_changed', tick, stance, playerId, targetPlayerId: 1 - playerId });
    ticker.update(snapshot(21, [diplomacy(20, 'ally'), diplomacy(20, 'ally', 0)], 'ally'));
    ticker.update(snapshot(41, [diplomacy(40, 'neutral')], 'neutral'));
    ticker.update(snapshot(61, [diplomacy(60, 'enemy')]));
    expect(audio.playDiplomacyHorn.mock.calls).toEqual([['ally'], ['neutral'], ['enemy']]);
    const list = get('#battle-report-list');
    expect(list.children.map(row => row.textContent)).toEqual([
      expect.stringContaining('向我方宣战'), expect.stringContaining('与我方达成停战'), expect.stringContaining('与我方缔结同盟'),
    ]);
    const tribute = (tick: number, netAmount: number): SimEvent => ({ type: 'tribute_sent', tick,
      fromPlayerId: 1, toPlayerId: 0, amount: 100, netAmount, resource: 'gold' });
    ticker.update(snapshot(71, [tribute(70, 80)]));
    ticker.update(snapshot(79, [tribute(78, 70)]));
    expect(list.children).toHaveLength(4);
    expect(list.children[0]!.textContent).toContain('向我方进贡 · 实收 150 黄金');
    expect(audio.playTributeCoins).toHaveBeenCalledTimes(1);
    ticker.update(snapshot(71 + 5 * SIM_TPS, [tribute(70 + 5 * SIM_TPS, 62)]));
    expect(list.children).toHaveLength(5);
    expect(audio.playTributeCoins).toHaveBeenCalledTimes(2);
    ticker.reset();
    expect(list.children).toHaveLength(0);
  });
});
