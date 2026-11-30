import type { EntityRenderState, PlayerHudState } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { afterAll, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { hudIcon } from '../src/ui/svg-icons.js';
import type { ClientBattleSnapshot } from '../src/worker/sim.worker.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const game = { localPlayerId: 0, villagerBuildTab: 'eco', pendingBuildDefId: null as string | null,
  attackMoveMode: false, attackOrder: null, latestSnapshot: null as ClientBattleSnapshot | null,
  selectedIds: new Set<number>(), readOnly: false, matchEnded: false };
const sendCommand = vi.fn();
const updateHud = vi.fn();
const canBuildWith = vi.fn(() => false);
vi.mock('../src/app/game-state.js', () => ({
  registry, game, sendCommand, BUILD_TABS: ['eco','tech','mil','def'],
  canAttackGround: (e: EntityRenderState) => e.defId === 'mangonel', canBuildWith,
  assets: { getIconUrl: (id: string) => '/assets/icons/' + id + '.png' },
  getSelectedEntities: () => game.latestSnapshot?.entities.filter(e => game.selectedIds.has(e.id)) ?? [],
  sound: { playDepositResource: vi.fn() }, setFlareMode: vi.fn(), setAttackMoveMode: vi.fn(), showToast: vi.fn(),
}));
vi.mock('../src/app/hud-controller.js', () => ({ updateHud }));
vi.mock('../src/ui/age-branch-modal.js', () => ({ ageAdvanceIssue: vi.fn(), openAgeBranchModal: vi.fn() }));
vi.mock('../src/app/battlefield-orders.js', () => ({ cancelWallConstruction: vi.fn() }));

// Node's real EventTarget keeps listeners on the original object between HUD renders.
class Tile extends EventTarget {
  children: Tile[] = [];
  attributes = new Map<string,string>();
  dataset: Record<string,string> = {};
  style = { setProperty: vi.fn(), removeProperty: vi.fn() };
  hidden = false;
  disabled = false;
  textContent = '';
  className = '';
  private markup = '';
  constructor(readonly tag: string) { super(); }
  get childElementCount() { return this.children.length; }
  getBoundingClientRect() { return { top: 200, left: 0, width: 120, height: 32 }; }
  get innerHTML() { return this.markup; }
  set innerHTML(value: string) {
    this.markup = value;
    this.children = [];
    for (const match of value.matchAll(/<button\b([^>]*)>([\s\S]*?)<\/button>/g)) {
      const button = new Tile('button');
      button.className = match[1]!.match(/class="([^"]+)"/)?.[1] ?? '';
      for (const [, key, val] of match[1]!.matchAll(/(data-[\w-]+)="([^"]*)"/g)) {
        button.setAttribute(key!, val!);
        button.dataset[key!.slice(5).replace(/-(\w)/g, (_, c: string) => c.toUpperCase())] = val!;
      }
      button.markup = match[2]!;
      this.append(button);
    }
  }
  readonly classList = {
    contains: (s: string) => this.className.split(' ').includes(s),
    toggle: (s: string, on: boolean) => {
      const names = new Set(this.className.split(' ').filter(Boolean));
      if (on) names.add(s); else names.delete(s);
      this.className = [...names].join(' ');
    },
    add: (s: string) => this.classList.toggle(s, true),
    remove: (s: string) => this.classList.toggle(s, false),
  };
  setAttribute(key: string, value: string) { this.attributes.set(key, value); }
  getAttribute(key: string) { return this.attributes.get(key) ?? null; }
  removeAttribute(key: string) { this.attributes.delete(key); }
  append(...nodes: Tile[]) { this.children.push(...nodes); }
  appendChild(node: Tile) { this.append(node); return node; }
  replaceChildren(...nodes: Tile[]) { this.children = nodes; }
  matches(selector: string) {
    return selector === this.tag || selector.startsWith('.') && this.classList.contains(selector.slice(1))
      || selector.startsWith('[') && this.attributes.has(selector.slice(1, -1));
  }
  closest(selector: string) { return this.matches(selector) ? this : null; }
  querySelectorAll(selector: string): Tile[] {
    return this.children.flatMap(child => [...(child.matches(selector) ? [child] : []), ...child.querySelectorAll(selector)]);
  }
  querySelector(selector: string): Tile | null {
    const [parent, tag] = selector.split(' > ');
    if (tag) {
      const container = this.querySelector(parent!);
      return container?.querySelector(tag) ?? container?.appendChild(new Tile(tag)) ?? null;
    }
    const node = this.querySelectorAll(selector)[0];
    if (node || !selector.startsWith('.') || !this.markup.includes('class="' + selector.slice(1) + '"')) return node ?? null;
    const span = new Tile('span');
    span.className = selector.slice(1);
    this.append(span);
    return span;
  }
}

const nodes = new Map<string,Tile>();
function element(id: string) {
  if (!nodes.has(id)) nodes.set(id,new Tile('div'));
  return nodes.get(id)!;
}
let panel: typeof import('../src/app/command-panel.js');
let selection: typeof import('../src/app/selection-panel.js');
beforeAll(async () => {
  vi.stubGlobal('Element', Tile);
  vi.stubGlobal('window', { innerWidth: 1280 });
  vi.stubGlobal('document', { getElementById: element, createElement: (tag: string) => new Tile(tag) });
  panel = await import('../src/app/command-panel.js');
  selection = await import('../src/app/selection-panel.js');
});
beforeEach(() => {
  vi.clearAllMocks();
  game.latestSnapshot = null;
  game.readOnly = false;
  game.pendingBuildDefId = null;
  game.villagerBuildTab = 'eco';
  panel.clearCommandSelection();
});

function select(entities: EntityRenderState[]) {
  const snapshot: ClientBattleSnapshot = { players: [player], viewerPlayerId: 0, entities, tick: 1,
    stateHash: 0, mapWidth: 1, mapHeight: 1, fogGrid: new Uint8Array(1), projectiles: [], events: [] };
  game.latestSnapshot = snapshot;
  game.selectedIds = new Set(entities.map(e => e.id));
  selection.renderSelectionDetails(entities, player, snapshot, (node, html) => { node.innerHTML = html; });
}

// Node EventTarget has no DOM bubbling. Deliver the click at the delegate with its rendered button as target.
function clickChild(container: Tile, child: Tile, shiftKey = false) {
  const event = Object.assign(new Event('click'), { shiftKey });
  Object.defineProperty(event, 'target', { value: child });
  container.dispatchEvent(event);
}
afterAll(() => vi.unstubAllGlobals());

const player: PlayerHudState = { playerId: 0, team: 1, name: '', colorIndex: 0, civId: 'solaris_dominion',
  archStyle: 'meso_sun', age: 'dark', resources: { wood: 1000, food: 1000, stone: 1000, gold: 1000 },
  population: 4, populationCap: 15, researchedTechIds: [], idleVillagerIds: [], score: 0, defeated: false };
const unit: EntityRenderState = { id: 7, ownerId: 0, defId: 'villager', kind: 'unit', age: 'dark',
  archStyle: 'meso_sun', action: 'idle', x: 0, y: 0, z: 0, facingMilliDeg: 0, hp: 30, maxHp: 30 };
const buttons = () => element('command-grid').querySelectorAll('button');
function byTitle(title: string) {
  const tile = buttons().find(node => node.getAttribute('aria-label')?.startsWith(title));
  if (!tile) throw new Error('Missing tile: ' + title);
  return tile;
}

describe('command deck', () => {
  it('keeps future villager buildings in an expandable catalog without assigning hotkeys to locked options', () => {
    panel.renderCommandButtons([unit], player, vi.fn());
    const disclosure = element('cmd-future');
    const future = buttons().filter(btn => btn.classList.contains('is-locked'));
    expect(future).toHaveLength(5);
    expect(disclosure.hidden).toBe(false);
    expect(disclosure.getAttribute('aria-expanded')).toBe('false');
    disclosure.dispatchEvent(new Event('click'));
    panel.renderCommandButtons([unit], { ...player, resources: { ...player.resources, wood: 1 } }, vi.fn());
    expect(disclosure.getAttribute('aria-expanded')).toBe('true');
    expect(byTitle('房屋').dataset.productId).toBe('house');
    expect(future.every(btn => btn.getAttribute('aria-disabled') === 'true' && btn.getAttribute('aria-keyshortcuts') === null)).toBe(true);
    future[0]!.dispatchEvent(new Event('focus'));
    expect(element('cmd-tooltip').innerHTML).toContain('解锁');
    future[0]!.dispatchEvent(new Event('click'));
    expect(game.pendingBuildDefId).toBeNull();
    game.villagerBuildTab = 'mil';
    panel.renderCommandButtons([{ ...unit, id: 8 }], player, vi.fn());
    expect(disclosure.hidden).toBe(false);
    expect(disclosure.getAttribute('aria-expanded')).toBe('false');
    expect(buttons()[0]?.dataset.productId).toBe('barracks');
    expect(buttons().filter(btn => btn.getAttribute('aria-disabled') === 'true')).toHaveLength(6);
  });

  it('reserves QWER for unlocked economic buildings, then promotes the unlocked unique', () => {
    panel.renderCommandButtons([unit], player, vi.fn());
    const first = ['house','farm','lumber_camp','mill'];
    for (const [i,id] of first.entries()) {
      const key = 'QWER'[i]!;
      expect(buttons()[i]?.getAttribute('aria-label')).toContain(registry.getEntity(id).displayName);
      expect(buttons()[i]?.getAttribute('aria-keyshortcuts')).toBe(key);
      panel.activeCommandHotkeys.get('Key'+key)?.();
      expect(game.pendingBuildDefId).toBe(id);
    }
    const locked = byTitle(registry.getEntity('obsidian_forge').displayName);
    expect(locked.getAttribute('aria-disabled')).toBe('true');
    expect(locked.getAttribute('aria-keyshortcuts')).toBeNull();
    panel.activeCommandHotkeys.get('KeyS')?.();
    expect(sendCommand).toHaveBeenLastCalledWith({type: 'stop', playerId: 0, entityIds: [unit.id]});
    panel.renderCommandButtons([unit], {...player, age:'castle'}, vi.fn());
    expect(buttons()[0]?.classList.contains('cmd-unique')).toBe(true);
    expect(byTitle(registry.getEntity('obsidian_forge').displayName).getAttribute('aria-disabled')).toBeNull();
  });

  it('shows training keys on demand and leaves research and age advancement unbound', () => {
    const building: EntityRenderState = { ...unit, kind: 'building', defId: 'town_center' };
    panel.renderCommandButtons([building], player, vi.fn());
    const train = byTitle('训练 ' + registry.getEntity('villager').displayName);
    expect(train.innerHTML).not.toContain('<kbd');
    expect(train.getAttribute('aria-keyshortcuts')).toBe('Q');
    train.dispatchEvent(new Event('focus'));
    expect(element('cmd-tooltip').innerHTML).toContain('<kbd class="cmd-tip-key">Q</kbd>');
    for (const button of buttons().filter(b => b.dataset.productKind === 'tech' || b.dataset.productKind === 'age'))
      expect(button.getAttribute('aria-keyshortcuts')).toBeNull();
    expect(panel.activeCommandHotkeys.has('KeyW')).toBe(false);
  });

  it('shows the opening town-center actions in the production grid and keeps the cards mounted while training', () => {
    const town: EntityRenderState = { ...unit, defId: 'town_center', kind: 'building' };
    panel.renderCommandButtons([town], player, vi.fn());
    expect(element('orders-dock').classList.contains('production-orders')).toBe(true);
    expect(element('command-title').textContent).toBe('');
    const cards = buttons();
    const labels = cards.map(btn => btn.querySelector('.cmd-btn-title')!.textContent);
    expect(labels).toEqual(expect.arrayContaining(['训练村民', '织布机', '晋升封建时代', '警钟避难']));
    const rally = byTitle('设置集结点');
    expect(rally.dataset.commandState).toBeUndefined();
    panel.renderCommandButtons([{ ...town, rallyX: 1000, rallyY: 1000,
      productionQueue: [{ kind: 'unit', id: 'villager', progressTicks: 4, totalTicks: 500 }] }], player, vi.fn());
    expect(element('orders-dock').classList.contains('production-orders')).toBe(true);
    expect(buttons()[0]).toBe(cards[0]);
    expect(rally.querySelector('.cmd-btn-status')).toBeNull();
    expect(rally.dataset.commandState).toBe('set');
    rally.dispatchEvent(new Event('focus'));
    expect(element('cmd-tooltip').innerHTML).toContain('已设集结');
  });

  it('shows the building health ratio at full health and while damaged', () => {
    const building: EntityRenderState = { ...unit, kind: 'building', defId: 'town_center', hp: 2400, maxHp: 2400 };
    const inspector = element('sel-inspector');
    select([building]);
    expect(inspector.innerHTML).toContain('<span>生命</span><strong>2400/2400</strong>');
    expect(inspector.innerHTML).toContain('width:100%');
    select([{ ...building, hp: 500 }]);
    expect(inspector.innerHTML).toContain('building-health crit');
    expect(inspector.innerHTML).toContain('500/2400');
    select([unit]);
    expect(inspector.innerHTML).not.toContain('hp-track');
    expect(inspector.innerHTML).toContain('<span>生命</span><strong>30</strong>');
    select([{ ...unit, hp: 6 }]);
    expect(inspector.innerHTML).toContain('sel-durability crit');
    expect(inspector.innerHTML).toContain('<span>生命</span><strong>6 / 30</strong>');
  });

  it('keeps the pressed button and calls the current handler when wood arrives before click', () => {
    const before = vi.fn(), after = vi.fn();
    panel.renderCommandButtons([unit], {...player, resources:{...player.resources, wood:0}}, before);
    const house = byTitle('房屋');
    expect(house.classList.contains('cant-afford')).toBe(true);
    expect(house.querySelector('.cmd-btn-status')).toBeNull();
    expect(house.innerHTML).not.toContain('cost-item');
    expect(house.getAttribute('aria-label')).toContain('资源不足');
    house.dispatchEvent(new Event('mouseenter'));
    expect(element('cmd-tooltip').innerHTML).toContain('class="cost-item lack" data-resource="wood"');
    expect(element('cmd-tooltip').innerHTML).not.toContain('data-short');
    house.dispatchEvent(new Event('pointerdown'));
    panel.renderCommandButtons([unit],player,after);
    expect(byTitle('房屋')).toBe(house);
    expect(house.classList.contains('cant-afford')).toBe(false);
    expect(house.getAttribute('aria-label')).not.toContain('资源不足');
    expect(element('cmd-tooltip').innerHTML).not.toContain('cost-item lack');
    house.dispatchEvent(new Event('click'));
    expect(game.pendingBuildDefId).toBe('house');
    expect(after).toHaveBeenCalledOnce();
    expect(before).not.toHaveBeenCalled();
  });

  it('keeps the single training action stable and shows progress in the selected building queue', () => {
    const building: EntityRenderState = { ...unit, kind: 'building', defId: 'barracks' };
    const trainee = { kind: 'unit' as const, id: 'militia', progressTicks: 4, totalTicks: 10 };
    const order = '训练 ' + registry.getEntity('militia').displayName;
    panel.renderCommandButtons([building], player, vi.fn());
    const train = byTitle(order);
    const active = { ...building, productionQueue: [trainee, { ...trainee, progressTicks: 0 }] };
    panel.renderCommandButtons([active], player, vi.fn());
    expect(byTitle(order)).toBe(train);
    expect(train.querySelector('.cmd-btn-badge')!.hidden).toBe(true);
    expect(train.style.setProperty).not.toHaveBeenCalled();
    select([active]);
    expect(element('sel-queue').querySelector('.queue-row > span')!.textContent).toBe('40%');
    panel.renderCommandButtons([active, { ...building, id: 8 }], player, vi.fn());
    expect(byTitle(order).querySelector('.cmd-btn-badge')!.textContent).toBe('2');
  });

  it('orders siege actions before formations and uses distinct tactical glyph silhouettes', () => {
    panel.renderCommandButtons([{...unit,defId:'mangonel'}],player,vi.fn());
    const names = buttons().map(node => node.getAttribute('aria-label'));
    for (const [i,name] of ['攻击移动','停止待命','轰击地面','方阵队形','散阵躲避','分翼包抄'].entries())
      expect(names[i]).toContain(name);
    const flank = byTitle('分翼包抄');
    expect(flank.querySelector('.cmd-btn-status')).toBeNull();
    flank.dispatchEvent(new Event('focus'));
    expect(element('cmd-tooltip').innerHTML).toContain('从两翼夹击敌阵');
    const keys = ['attackMove','stop','attackGround','formationBox','formationStaggered','formationFlank'] as const;
    const headings = element('command-grid').querySelectorAll('.cmd-group-heading').map(node => node.textContent);
    expect(headings).toEqual(['行动指令', '部队阵形']);
    const tabs = element('tactical-tabs').querySelectorAll('button');
    expect(tabs.map(tab => tab.textContent)).toEqual(headings);
    expect(flank.classList.contains('other-tactical-group')).toBe(true);
    tabs[1]!.dispatchEvent(new Event('click'));
    expect(tabs[1]!.getAttribute('aria-pressed')).toBe('true');
    expect(flank.classList.contains('other-tactical-group')).toBe(false);
    expect(byTitle('攻击移动').classList.contains('other-tactical-group')).toBe(true);
    const glyphs = keys.map(key => hudIcon(key));
    expect(new Set(glyphs).size).toBe(keys.length);
    glyphs.forEach((glyph, i) => {
      expect(glyph).toBe(hudIcon(keys[i]!));
      expect(glyph).toContain('/assets/ui/generated/controls/' + keys[i] + '.png');
      expect(glyph).not.toContain('<svg');
      expect(buttons()[i]?.innerHTML).toContain(glyph);
    });
  });

  it('keeps villager build tabs hidden for infantry with field fortifications and groups them under 野战筑城', () => {
    canBuildWith.mockImplementation((_e: unknown, def: { id: string }) => def.id === 'field_stakes');
    try {
      panel.renderCommandButtons([{ ...unit, defId: 'militia' }], { ...player, age: 'feudal' }, vi.fn());
      expect(element('vil-build-tabs').classList.contains('hidden')).toBe(true);
      const headings = element('command-grid').querySelectorAll('.cmd-group-heading').map(node => node.textContent);
      expect(headings).toEqual(['行动指令', '部队阵形', '野战筑城']);
      expect(byTitle(registry.getEntity('field_stakes').displayName)).toBeTruthy();
    } finally {
      canBuildWith.mockImplementation(() => false);
    }
  });

  it('cancels either rendered queue entry by index and guards stale or read-only clicks', () => {
    const queued = { kind: 'unit' as const, id: 'militia', progressTicks: 2, totalTicks: 10 };
    const producer: EntityRenderState = { ...unit, defId: 'barracks', kind: 'building',
      productionQueue: [queued, { ...queued, id: 'spearman', progressTicks: 0 }] };
    select([producer]);
    const queue = element('sel-queue');
    const head = queue.querySelector('.queue-head')!, waiting = queue.querySelector('.queue-chip')!;
    for (const [queueIndex, button] of [head, waiting].entries()) {
      clickChild(queue, button);
      expect(sendCommand).toHaveBeenLastCalledWith({ type: 'cancel_train', playerId: 0, buildingId: producer.id, queueIndex });
    }
    select([{ ...producer, productionQueue: [queued] }]);
    clickChild(queue, waiting);
    game.readOnly = true;
    clickChild(queue, head);
    select([producer]);
    expect(queue.querySelectorAll('button')).toHaveLength(0);
    expect(sendCommand).toHaveBeenCalledTimes(2);
  });

  it('shows the selection queue only while a building has a project and labels its combat stats', () => {
    const town: EntityRenderState = { ...unit, kind: 'building', defId: 'town_center' };
    const queue = element('sel-queue');
    select([town]);
    expect(queue.innerHTML).toBe('');
    const stats = element('sel-inspector').innerHTML;
    for (const label of ['攻击', '射程', '护甲']) expect(stats).toContain(`class="stat-label">${label}</small>`);
    select([{ ...town, productionQueue: [{ kind: 'tech', id: 'loom', progressTicks: 2, totalTicks: 10 }] }]);
    expect(queue.querySelector('.queue-row > span')!.textContent).toBe('20%');
    select([town]);
    expect(queue.innerHTML).toBe('');
    for (const selected of [[{ ...town, ownerId: 1 }], [{ ...town, defId: 'farm' }],
      [{ ...town, constructionProgress: 0.75 }], [town, { ...town, id: 8 }], [unit]]) {
      select(selected);
      expect(queue.innerHTML).toBe('');
    }
  });

  it('keeps single-unit tasks, actual cargo and common stats in the dossier and clears them when selection changes', () => {
    const inspector = element('sel-inspector');
    select([unit]);
    expect(inspector.dataset.kind).toBe('unit');
    expect(inspector.innerHTML).toContain('class="sel-order-label">当前任务');
    expect(inspector.innerHTML).toContain('data-tone="idle"><strong>待命</strong>');
    expect(inspector.innerHTML).toContain('右键资源开始采集');
    select([{ ...unit, action: 'gathering', carryType: 'food', carryAmount: 3 }]);
    const task = inspector.innerHTML.split('class="sel-unit-order"')[1]!;
    expect(task).toContain('data-tone="work"><strong>采集中</strong>');
    expect(task).toContain('data-stat="carry"');
    expect(task).toContain('<span>3 食物</span>');
    expect(task).not.toContain('右键资源');
    select([{ ...unit, defId: 'archer', action: 'moving' }]);
    expect(inspector.innerHTML).toContain('data-tone="march"><strong>行军中</strong>');
    for (const label of ['攻击', '射程', '护甲', '移速']) expect(inspector.innerHTML).toContain(`class="stat-label">${label}</small>`);
    expect(inspector.innerHTML).not.toContain('data-stat="carry"');
    select([{ ...unit, ownerId: 1 }]);
    expect(inspector.innerHTML).toContain('待命');
    expect(inspector.innerHTML).not.toContain('右键资源');
    select([{ ...unit, kind: 'building', defId: 'house', constructionProgress: 0.5 }]);
    expect(inspector.dataset.kind).toBe('building');
    expect(inspector.innerHTML).toContain('建造进度');
    expect(inspector.innerHTML).not.toContain('sel-unit-order');
    select([{ ...unit, kind: 'resource', defId: 'berry_bush', resourceRemaining: 100 }]);
    expect(inspector.dataset.kind).toBe('resource');
    expect(inspector.innerHTML).toContain('右键派遣村民');
    expect(inspector.innerHTML).not.toContain('sel-unit-order');
    select([unit, { ...unit, id: 8 }]);
    expect(inspector.dataset.kind).toBeUndefined();
    expect(inspector.innerHTML).toBe('');
  });

  it('filters a mixed selection in both directions and marks wounded units', () => {
    const troops = [unit, { ...unit, id: 8, hp: 15 }, { ...unit, id: 9, defId: 'knight', hp: 7 }];
    const grid = element('sel-grid');
    for (const shift of [false, true]) {
      select(troops);
      const chips = grid.querySelectorAll('.sel-type-chip');
      expect(chips.map(chip => chip.dataset.filterDef)).toEqual(['villager', 'knight']);
      const fills = grid.querySelectorAll('.unit-tile').map(card => card.querySelector('.unit-tile-hp > div')?.className);
      expect(fills).toEqual(['', 'warn', 'crit']);
      clickChild(grid, chips[0]!, shift);
      expect([...game.selectedIds]).toEqual(shift ? [9] : [7, 8]);
    }
    expect(updateHud).toHaveBeenCalledTimes(2);
  });

  it('distinguishes each selected production building and reflects its own queue while switching back to one', () => {
    const yard: EntityRenderState = { ...unit, kind: 'building', defId: 'barracks' };
    const order = { kind: 'unit' as const, id: 'militia', progressTicks: 4, totalTicks: 10 };
    const busy = { ...yard, productionQueue: [order, order, order] };
    const idle = { ...yard, id: 8 };
    select([busy, idle]);
    const roster = element('sel-grid');
    expect(roster.dataset.kind).toBe('buildings');
    expect(element('sel-title').textContent).toBe('已选建筑');
    const tiles = roster.querySelectorAll('.unit-tile');
    expect(tiles.map(tile => tile.getAttribute('aria-label'))).toEqual(['兵营 1，排队 3', '兵营 2，队列空闲']);
    expect(tiles.map(tile => tile.querySelector('.sel-building-load')!.textContent)).toEqual(['排队 3', '队列空闲']);
    select([busy]);
    expect(roster.dataset.kind).toBeUndefined();
    expect(element('sel-queue').querySelector('.queue-row > span')!.textContent).toBe('40%');
  });
});
