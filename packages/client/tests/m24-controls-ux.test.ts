import { FogState, type EntityRenderState, type PlayerHudState } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { Vector3 } from 'three';
import { afterAll, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { getPanKeys, resetGamePreferences, updateGamePreferences } from '../src/app/game-preferences.js';
import type { SessionController } from '../src/app/session-controller.js';
import { IsometricCameraRig } from '../src/render/camera-rig.js';
import { canBoardCarrier } from '../src/ui/battlefield-cursors.js';
import type { ClientBattleSnapshot } from '../src/worker/sim.worker.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const player: PlayerHudState = { playerId: 3, team: 0, name: 'Blue', colorIndex: 3, civId: 'aegis_kingdom',
  archStyle: 'west_europe', age: 'imperial', resources: { wood: 1000, food: 1000, gold: 1000, stone: 1000 },
  population: 4, populationCap: 15, researchedTechIds: [], idleVillagerIds: [], score: 0, defeated: false };
const rect = { left: 0, top: 0, width: 800, height: 600, right: 800, bottom: 600 } as DOMRect;

// The repo runs UI tests in Node. Model the controls, data attributes and event delegation;
// images and SVG paths have no bearing on these interactions.
class Control extends EventTarget {
  children: Control[] = [];
  parent?: Control;
  dataset: Record<string, string> = {};
  private attrs = new Map<string, string>();
  style = { setProperty: vi.fn(), removeProperty: vi.fn() };
  hidden = false;
  disabled = false;
  open = false;
  className = '';
  textContent = '';
  private markup = '';
  constructor(readonly tag: string) { super(); }
  classList = {
    contains: (name: string) => this.className.split(' ').includes(name),
    toggle: (name: string, enabled: boolean) => {
      const list = new Set(this.className.split(' ').filter(Boolean));
      if (enabled) list.add(name); else list.delete(name);
      this.className = [...list].join(' ');
    },
    add: (s: string) => this.classList.toggle(s, true),
    remove: (s: string) => this.classList.toggle(s, false),
  };
  get childElementCount() { return this.children.length; }
  append(...nodes: Control[]) { for (const child of nodes) { child.parent = this; this.children.push(child); } }
  appendChild(n: Control) { this.append(n); return n; }
  replaceChildren(...nodes: Control[]) { this.children = []; this.append(...nodes); }
  getBoundingClientRect() { return rect; }
  hasPointerCapture() { return false; }
  setPointerCapture() {}
  showModal() { this.open = true; }
  close() { this.open = false; }
  setAttribute(k: string, v: string) { this.attrs.set(k, v); }
  getAttribute(k: string) { return this.attrs.get(k) ?? null; }
  hasAttribute(k: string) { return this.attrs.has(k) || (k.startsWith('data-') && this.matches(`[${k}]`)); }
  removeAttribute(k: string) { this.attrs.delete(k); }
  get innerHTML() { return this.markup; }
  set innerHTML(html: string) { this.markup = html; this.replaceChildren(); this.insertAdjacentHTML('beforeend', html); }
  insertAdjacentHTML(_position: string, html: string) {
    const parents: Control[] = [this];
    for (const m of html.replace(/<svg\b[\s\S]*?<\/svg>/g, '').matchAll(/<(\/?)([\w-]+)\b([^>]*)>/g)) {
      const [, closing, tag, attributes] = m;
      if (closing) { parents.pop(); continue; }
      const child = new Control(tag!);
      child.className = attributes!.match(/\bclass="([^"]*)"/)?.[1] ?? '';
      for (const [, key, value] of attributes!.matchAll(/data-([\w-]+)(?:="([^"]*)")?/g)) {
        child.dataset[key!.replace(/-(\w)/g, (_, c: string) => c.toUpperCase())] = value ?? '';
      }
      parents.at(-1)!.append(child);
      if (!['br', 'img', 'input', 'hr'].includes(tag!) && !attributes!.endsWith('/')) parents.push(child);
    }
  }
  matches(s: string): boolean {
    if (s === ':disabled') return this.disabled;
    if (s.startsWith('.')) return this.classList.contains(s.slice(1));
    const attr = s.match(/^(\w*)\[data-([\w-]+)(?:="([^"]*)")?\]$/);
    if (!attr) return this.tag === s;
    const key = attr[2]!.replace(/-(\w)/g, (_, c: string) => c.toUpperCase());
    return (!attr[1] || this.tag === attr[1]) && key in this.dataset && (attr[3] === undefined || this.dataset[key] === attr[3]);
  }
  closest(s: string): Control | null { return this.matches(s) ? this : this.parent?.closest(s) ?? null; }
  querySelectorAll(s: string): Control[] {
    return this.children.flatMap(c => [...(c.matches(s) ? [c] : []), ...c.querySelectorAll(s)]);
  }
  querySelector(s: string): Control | null {
    const [outer, inner] = s.split(' > ');
    return inner ? this.querySelector(outer!)?.querySelector(inner) ?? null : this.querySelectorAll(s)[0] ?? null;
  }
  fire(type: string, detail = {}) {
    const ev = Object.assign(new Event(type, { cancelable: true }), detail);
    Object.defineProperty(ev, 'target', { value: this });
    for (let n: Control | undefined = this; n && !ev.cancelBubble; n = n.parent) n.dispatchEvent(ev);
  }
}
const body = new Control('body');
const canvas = new Control('canvas');
const win = Object.assign(new EventTarget(), { innerWidth: 800, innerHeight: 600,
  setTimeout: (fn: () => void, ms: number) => setTimeout(fn, ms), clearTimeout: (id: number) => clearTimeout(id) });
const byId = new Map<string, Control>();
function el(id: string) {
  if (!byId.has(id)) byId.set(id, new Control('div'));
  return byId.get(id)!;
}
const nodePositions = new Map<number, { root: { visible: true; position: Vector3 }; fog: { state: number } }>();
const world = { entityNodes: nodePositions, spawnOrderPulse: vi.fn(), setHoveredEntity: vi.fn(), cameraRig: {
  setKey: vi.fn<(code: string, down: boolean) => void>(),
  projectWorldToScreen: (v: Vector3, _rect: DOMRect, out: {x: number; y: number}) => Object.assign(out, { x: v.x, y: v.z }),
  screenToMilli: (x: number, y: number) => ({ x: 1000 * x, y: 1000 * y }),
} };
const game = { localPlayerId: player.playerId, latestSnapshot: null as ClientBattleSnapshot | null,
  selectedIds: new Set<number>(), attackMoveMode: false, attackOrder: null, readOnly: false, matchEnded: false,
  villagerBuildTab: 'eco', speed: 0, world, currentMap: null, controlGroups: new Map(),
  clearSubgroupFocus: vi.fn(), focusedSubgroup: () => undefined };
const sendCommand = vi.fn(), showToast = vi.fn(), updateHud = vi.fn(), playUnitOrderSound = vi.fn();
const sound = { playError: vi.fn(), playWallMount: vi.fn(), playTownBell: vi.fn(), playGateToggle: vi.fn(),
  playSelectBuilding: vi.fn(), playTributeCoins: vi.fn(), playDiplomacyHorn: vi.fn(), playDepositResource: vi.fn() };
vi.mock('../src/app/game-state.js', () => ({
  registry, game, canvas, sendCommand, sound, playUnitOrderSound, playSelectionSound: vi.fn(), centerOnSelection: vi.fn(), showToast,
  clearSubgroupFocus: game.clearSubgroupFocus,
  BUILD_TABS: ['eco','tech','mil','def'], assets: { getIconUrl: () => '' }, canBuildWith: () => false,
  canAttackGround: () => false, getMarketFeePercent: () => 20, setAttackMoveMode: vi.fn(), setAttackOrder: vi.fn(),
  getSelectedEntities: () => game.latestSnapshot?.entities.filter(e => game.selectedIds.has(e.id)) ?? [],
}));
vi.mock('../src/app/hud-controller.js', () => ({
  get activeCommandHotkeys() { return panel.activeCommandHotkeys; }, invalidateCommands: vi.fn(), updateHud,
}));
vi.mock('../src/ui/hotkey-help-modal.js', () => ({ mountHotkeyHelp: () => vi.fn() }));
vi.mock('../src/ui/age-branch-modal.js', () => ({ ageAdvanceIssue: vi.fn(), openAgeBranchModal: vi.fn() }));
vi.mock('../src/render/build-placement.js', () => ({ placementFor: vi.fn(), pickGateInFootprint: vi.fn(() => null) }));
vi.mock('../src/ui/skirmish-lobby.js', () => ({ renderCivRules: vi.fn() }));

const session = { isModalOpen: () => false, devDrawer: { getBrush: () => ({ active: false }) } } as unknown as SessionController;
vi.stubGlobal('Element', Control);
vi.stubGlobal('HTMLElement', Control);
vi.stubGlobal('DOMRect', class {});
vi.stubGlobal('window', win);
vi.stubGlobal('document', Object.assign(new EventTarget(), {
  body, getElementById: el, createElement: (tag: string) => new Control(tag),
  querySelector: (s: string) => body.querySelector(s), elementFromPoint: () => el('hud'),
}));
const [panel, orders, diplomacy, tree, input] = await Promise.all([
  import('../src/app/command-panel.js'), import('../src/app/battlefield-orders.js'), import('../src/ui/diplomacy-modal.js'),
  import('../src/ui/tech-tree-modal.js'), import('../src/app/input-controller.js'),
]);
beforeAll(() => input.bindInputEvents(session));
afterAll(() => vi.unstubAllGlobals());
beforeEach(() => {
  vi.clearAllMocks();
  panel.clearCommandSelection();
  nodePositions.clear();
  game.selectedIds.clear();
  game.latestSnapshot = null;
});
let nextId = 1;
function entity(defId: string, overrides: Partial<EntityRenderState> = {}): EntityRenderState {
  const id = nextId++;
  return { id, ownerId: player.playerId, defId, kind: registry.getEntity(defId).kind, age: 'imperial',
    archStyle: 'west_europe', action: 'idle', x: 100000, y: 100000, z: 0, hp: 80, maxHp: 80, facingMilliDeg: 0, ...overrides };
}
function stage(entities: EntityRenderState[], selected = entities, viewer = player) {
  game.latestSnapshot = { players: [viewer], viewerPlayerId: viewer.playerId, entities,
    tick: 10, stateHash: 0, mapWidth: 64, mapHeight: 64, fogGrid: new Uint8Array(4096), projectiles: [], events: [] };
  game.selectedIds = new Set(selected.map(e => e.id));
  for (const e of entities) nodePositions.set(e.id, {
    root: { visible: true, position: new Vector3(e.x / 1000, 0, e.y / 1000) }, fog: { state: FogState.VISIBLE },
  });
}
function deck(entities: EntityRenderState[], viewer = player) {
  stage(entities, entities, viewer);
  const render = () => panel.renderCommandButtons(entities, viewer, render);
  render();
}
const buttons = () => el('command-grid').querySelectorAll('button');
function card(match: RegExp) {
  const btn = buttons().find(b => match.test(b.getAttribute('aria-label') ?? ''));
  expect(btn, String(match)).toBeDefined();
  return btn!;
}
function leftClick(x: number, y: number, mods: {shiftKey?: boolean; ctrlKey?: boolean} = {}) {
  const init = { clientX: x, clientY: y, button: 0, pointerId: 11, shiftKey: false, ...mods };
  canvas.fire('pointerdown', { ...init, buttons: 1 });
  win.dispatchEvent(Object.assign(new Event('pointerup'), init, { buttons: 0 }));
}

it.each(['town_center','watch_tower','keep_tower','castle','stone_bastion','theodosian_bastion','harbor_fort','stone_wall'])(
  'boards and evacuates the eligible garrison in %s', id => {
    const host = entity(id, { x: 300000, garrisonCount: 1 });
    const troops = [entity('archer'), entity('villager')];
    const expected = id === 'stone_wall' ? [troops[0]!] : troops;
    const canBoard = (e: EntityRenderState, target: EntityRenderState) =>
      canBoardCarrier(e, registry.getEntity(e.defId), target, registry.getEntity(target.defId));
    for (const troop of troops) {
      expect(canBoard(troop, host)).toBe(expected.includes(troop));
      expect(canBoard(troop, { ...host, ownerId: 1 })).toBe(false);
      expect(canBoard(troop, { ...host, constructionProgress: 0.5 })).toBe(false);
    }
    stage([...troops, host], troops);
    orders.issueContextOrder({ clientX: 300, clientY: 100 } as PointerEvent, rect,
      world as unknown as Parameters<typeof orders.issueContextOrder>[2], session.devDrawer);
    expect(sendCommand.mock.calls).toEqual([[{ type: 'garrison', playerId: game.localPlayerId,
      entityIds: expected.map(e => e.id), buildingId: host.id }]]);
    expect(world.spawnOrderPulse).toHaveBeenCalledOnce();

    deck([host]);
    const exit = card(/全员出城|撤离城墙/);
    expect(exit.disabled).toBe(false);
    exit.fire('click');
    expect(sendCommand).toHaveBeenLastCalledWith({ type: 'ungarrison', buildingId: host.id, playerId: player.playerId });
    deck([{ ...host, garrisonCount: 0 }]);
    const empty = card(/全员出城|撤离城墙/);
    expect(empty.getAttribute('aria-disabled')).toBe('true');
    expect(empty.getAttribute('aria-label')).toContain('无驻军');
  });

it('uses researched town-center seats for both right-click and G shelter', () => {
  const baseSeats = registry.getEntity('town_center').garrison!.capacity;
  const town = entity('town_center', { x: 300000, garrisonCount: baseSeats });
  const workers = [entity('villager'), entity('villager')];
  const upgraded = { ...player, researchedTechIds: ['village_militia_levy'] };
  const rightClick = () => orders.issueContextOrder({ clientX: 300, clientY: 100 } as PointerEvent, rect,
    world as unknown as Parameters<typeof orders.issueContextOrder>[2], session.devDrawer);
  stage([town, ...workers], workers);
  rightClick();
  expect(sendCommand).not.toHaveBeenCalled();
  // Building snapshots carry the owner's research; only transports have explicit capacity overrides.
  town.garrisonCount = baseSeats + 4;
  stage([town, ...workers], workers, upgraded);
  rightClick();
  const order = { type: 'garrison', playerId: player.playerId, buildingId: town.id, entityIds: [workers[0]!.id] };
  expect(sendCommand.mock.calls).toEqual([[order]]);
  sendCommand.mockClear();
  panel.renderCommandButtons(workers, upgraded, updateHud);
  panel.activeCommandHotkeys.get('KeyG')!();
  expect(sendCommand.mock.calls).toEqual([[order]]);
});

it('offers shared research, town bells and gate locks on multiple buildings', () => {
  const towns = [entity('town_center'), entity('town_center')];
  deck(towns);
  const research = buttons().filter(b => b.dataset.productId === 'loom');
  expect(research).toHaveLength(1);
  research[0]!.fire('click');
  expect(sendCommand).toHaveBeenCalledTimes(1);
  expect(sendCommand.mock.calls[0]![0]).toMatchObject({ type: 'research', techId: 'loom' });
  card(/警钟/).fire('click');
  expect(sendCommand.mock.calls.slice(1).map(([c]) => c)).toEqual(towns.map(t => (
    { type: 'town_bell', playerId: player.playerId, buildingId: t.id, ring: true })));
  const gates = [entity('stone_gate'), entity('palisade_gate')];
  deck(gates);
  sendCommand.mockClear();
  card(/锁.*门/).fire('click');
  expect(sendCommand.mock.calls.map(([c]) => c)).toEqual(gates.map(g => (
    { type: 'toggle_gate_lock', playerId: player.playerId, buildingId: g.id, locked: true })));
});

it('appends same-type units across the HUD with Shift-double-click and selects buildings with Ctrl-click', () => {
  const prior = entity('spearman');
  const first = entity('archer', { x: 200000 });
  const others = [entity('archer', { x: 390000 }), entity('archer', { x: 400000, hp: 0 }),
    entity('archer', { x: 420000, action: 'dead' }), entity('archer', { x: 810000 }),
    entity('archer', { x: 320000, ownerId: 1 })];
  const houses = [entity('house', { x: 500000 }), entity('house', { x: 670000 })];
  stage([prior, first, ...others, ...houses], [prior]);
  leftClick(200, 100, { shiftKey: true });
  leftClick(200, 100, { shiftKey: true });
  expect(game.selectedIds).toEqual(new Set([prior.id, first.id, others[0]!.id]));
  leftClick(500, 100, { ctrlKey: true });
  expect(game.selectedIds).toEqual(new Set(houses.map(e => e.id)));
});

it('pans with arrows in both schemes and reserves W for an active command', () => {
  resetGamePreferences();
  const rig = new IsometricCameraRig(96, 96, 800, 600);
  world.cameraRig.setKey.mockImplementation((code, down) => rig.setKey(code, down));
  const moves = (key: string) => {
    const from = rig.target.clone();
    win.dispatchEvent(Object.assign(new Event('keydown', { cancelable: true }), { code: key }));
    rig.update(.1);
    win.dispatchEvent(Object.assign(new Event('keyup'), { code: key }));
    return rig.target.distanceToSquared(from) > 0;
  };
  try {
    expect(getPanKeys()).toBe('arrows');
    expect(moves('KeyW')).toBe(false);
    expect(moves('ArrowUp')).toBe(true);
    updateGamePreferences({ panKeys: 'wasd' });
    expect(moves('KeyW')).toBe(true);
    expect(moves('ArrowUp')).toBe(true);
    const command = vi.fn();
    panel.activeCommandHotkeys.set('KeyW', command);
    expect(moves('KeyW')).toBe(false);
    expect(command).toHaveBeenCalledOnce();
  } finally {
    panel.activeCommandHotkeys.delete('KeyW');
    world.cameraRig.setKey.mockReset();
    resetGamePreferences();
  }
});

it('expires paused dismiss confirmations and protects mixed royal selections', () => {
  vi.useFakeTimers();
  try {
    const soldier = entity('militia');
    deck([soldier]);
    const remove = el('btn-sel-remove');
    expect(remove.hidden).toBe(false);
    expect(buttons().some(btn => btn.getAttribute('aria-label')?.includes('遣散'))).toBe(false);
    panel.activeCommandHotkeys.get('Delete')!();
    expect(sendCommand).not.toHaveBeenCalled();
    expect(remove.getAttribute('aria-label')).toBe('确认遣散');
    vi.advanceTimersByTime(3501);
    expect(remove.getAttribute('aria-label')).toBe('遣散单位');
    remove.fire('click');
    expect(remove.getAttribute('aria-label')).toBe('确认遣散');
    const heldEnter = Object.assign(new Event('keydown', { cancelable: true }), { key: 'Enter', repeat: true });
    remove.dispatchEvent(heldEnter);
    expect(heldEnter.defaultPrevented).toBe(true);
    expect(sendCommand).not.toHaveBeenCalled();
    remove.fire('click');
    expect(sendCommand).toHaveBeenCalledWith({ type: 'delete_entity', playerId: player.playerId, entityIds: [soldier.id] });
    deck([soldier, entity('king')]);
    expect(remove.hidden).toBe(true);
    expect(panel.activeCommandHotkeys.has('Delete')).toBe(false);
  } finally { vi.useRealTimers(); }
});

it('cancels the last matching queued item at the building which owns it', () => {
  const soldier = { kind: 'unit' as const, id: 'militia', totalTicks: 110, progressTicks: 0 };
  const empty = entity('barracks');
  const active = entity('barracks', { productionQueue: [soldier, { ...soldier, id: 'spearman' }, soldier] });
  deck([empty, active]);
  const train = buttons().find(b => b.dataset.productId === 'militia')!;
  const badge = train.querySelector('.cmd-btn-badge')!;
  expect(badge.hidden).toBe(false);
  badge.fire('contextmenu', { button: 2 });
  expect(sendCommand.mock.calls).toEqual([[{ type: 'cancel_train', playerId: player.playerId, buildingId: active.id, queueIndex: 2 }]]);
});

it('keeps unaffordable turret and tribute buttons clickable for rejection feedback', () => {
  const poor = { ...player, resources: { food: 0, wood: 0, stone: 0, gold: 0 } };
  deck([entity('watch_tower')], poor);
  const turret = buttons().find(b => b.dataset.productKind === 'turret')!;
  expect(turret.disabled).toBe(false);
  expect(turret.classList.contains('cant-afford')).toBe(true);
  turret.fire('click');
  expect(sendCommand).not.toHaveBeenCalled();
  expect(sound.playError).toHaveBeenCalledOnce();
  expect(showToast).toHaveBeenCalled();
  const modal = new diplomacy.DiplomacyModal(registry, sendCommand, sound);
  modal.toggle({ ...game.latestSnapshot!, players: [poor, { ...player, playerId: 4 }] }, false);
  const tribute = body.querySelector('button[data-resource="gold"]')!;
  expect(tribute.disabled).toBe(false);
  expect(tribute.classList.contains('cant-afford')).toBe(true);
  sound.playError.mockClear();
  tribute.fire('click');
  expect(sendCommand).not.toHaveBeenCalled();
  expect(sound.playError).toHaveBeenCalledOnce();
  expect(body.querySelector('.dip-response')?.textContent).toContain('100');
  modal.hide();
});

it('assigns each shared tech to one encyclopedia row and lists field stakes', () => {
  const modal = new tree.TechTreeModal(registry, {} as ConstructorParameters<typeof tree.TechTreeModal>[1]);
  const rows = modal['buildRowsForCiv'](registry.getCivilization(player.civId), new Set(), new Set(), new Map());
  const items = rows.flatMap(row => row.items);
  const techIds = items.filter(item => item.kind === 'tech').map(item => item.id);
  expect(techIds).toContain('town_watch');
  expect(techIds).toContain('heated_shot');
  expect(new Set(techIds).size).toBe(techIds.length);
  expect(items.find(item => item.id === 'field_stakes')?.kind).toBe('entity');
});
