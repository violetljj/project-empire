import { once } from 'node:events';
import { mkdtemp, rmdir, unlink, writeFile } from 'node:fs/promises';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { LOCKSTEP_PROTOCOL_VERSION, ServerNetMessageSchema, SimCommandSchema, type MapDocument, type RenderSnapshot, type SimCommand } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '@empire/sim';
import { afterEach, expect, it, vi } from 'vitest';
import { createRoster } from '../src/worker/roster-builder.js';
import { AdvisorProgress } from '../src/ui/advisor-guide.js';
import { startDesktopHost } from '../../../tools/desktop-launcher/src/launcher.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const game = {
  localPlayerId: 0, selectedIds: new Set<number>(), latestSnapshot: null as RenderSnapshot | null,
  attackMoveMode: false, attackOrder: null, matchEnded: false, readOnly: false,
};
const orders: SimCommand[] = [];
vi.mock('../src/app/game-state.js', () => ({
  game, registry, assets: { getIconUrl: () => undefined }, BUILD_TABS: [], showToast: vi.fn(),
  canBuildWith: () => false, canAttackGround: () => false, setFlareMode: vi.fn(), setAttackOrder: vi.fn(),
  setAttackMoveMode: (active: boolean) => { game.attackMoveMode = active; },
  getSelectedEntities: () => game.latestSnapshot?.entities.filter(e => game.selectedIds.has(e.id)) ?? [],
  sendCommand: (command: SimCommand) => orders.push(SimCommandSchema.parse(command)),
}));
vi.mock('../src/app/battlefield-orders.js', () => ({ cancelWallConstruction: vi.fn() }));
vi.mock('../src/ui/age-branch-modal.js', () => ({ ageAdvanceIssue: vi.fn(), openAgeBranchModal: vi.fn() }));

function skirmish() {
  const seed = 192;
  const size = 40;
  const map: MapDocument = {
    formatVersion: 1, seed, id: 'drill', name: '操演场', templateId: 'open_plains', width: size, height: size,
    terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(1), placements: [], triggers: [],
    playerStarts: [{ playerIndex: 0, tileX: 8, tileY: 8 }, { playerIndex: 1, tileX: 34, tileY: 32 }],
  };
  const players = createRoster(registry, {
    seed, playerCivId: 'aegis_kingdom', enemyCivId: 'steppe_khanate', aiDifficulty: 'standard',
  }).map(p => ({ ...p, isAI: false }));
  return new SimEngine(registry, { map, seed, players });
}

// The HUD creates its own buttons and installs real click listeners on these EventTargets.
class HudNode extends EventTarget {
  readonly children: HudNode[] = [];
  readonly dataset: Record<string, string> = {};
  readonly style = {};
  readonly classList = { toggle: vi.fn(), add: vi.fn(), remove: vi.fn() };
  private readonly attrs = new Map<string, string>();
  private readonly spans = new Map<string, HudNode>();
  innerHTML = '';
  constructor(readonly tag: string) { super(); }
  setAttribute(key: string, value: string) { this.attrs.set(key, value); }
  getAttribute(key: string) { return this.attrs.get(key) ?? null; }
  removeAttribute(key: string) { this.attrs.delete(key); }
  appendChild(node: HudNode) { this.children.push(node); return node; }
  replaceChildren() { this.children.length = 0; }
  querySelectorAll(tag: string) { return this.children.filter(node => node.tag === tag); }
  querySelector(selector: string) {
    if (!selector.startsWith('.') || !this.innerHTML.includes(`class="${selector.slice(1)}"`)) return null;
    if (!this.spans.has(selector)) this.spans.set(selector, new HudNode('span'));
    return this.spans.get(selector)!;
  }
}

afterEach(() => {
  vi.unstubAllGlobals();
  orders.length = 0;
  game.selectedIds.clear();
  game.latestSnapshot = null;
  game.readOnly = false;
  game.attackMoveMode = false;
});

it('cycles all four stances and issues an outbound and queued return patrol from the rendered tactical buttons', async () => {
  const nodes = new Map<string, HudNode>();
  const node = (id: string) => {
    if (!nodes.has(id)) nodes.set(id, new HudNode('div'));
    return nodes.get(id)!;
  };
  vi.stubGlobal('document', { getElementById: node, createElement: (tag: string) => new HudNode(tag) });
  const { renderCommandButtons, commitPatrol } = await import('../src/app/command-panel.js');
  const sim = skirmish();
  const start = sim.map.playerStarts[0]!;
  const soldiers = [4, 5, 6].map(dx => sim.spawnEntityAtTile('spearman', 0, start.tileX + dx, start.tileY, true));
  const selected = soldiers.slice(0, 2).map(soldier => soldier.id);
  game.selectedIds = new Set(selected);
  for (const [current, next] of [
    ['主动进攻', 'defensive'], ['防御反击', 'stand_ground'],
    ['坚守阵地', 'no_attack'], ['按兵不动', 'aggressive'],
  ] as const) {
    const snapshot = game.latestSnapshot = sim.getRenderSnapshot(0);
    renderCommandButtons(snapshot.entities.filter(e => game.selectedIds.has(e.id)), snapshot.players[0]!, () => {});
    const button = node('command-grid').children.find(el => el.getAttribute('aria-label')?.includes(current));
    expect(button, `stance card must reflect the engine's ${current} snapshot`).toBeDefined();
    button!.dispatchEvent(new Event('click'));
    expect(orders).toMatchObject([{ type: 'set_stance', playerId: 0, entityIds: selected, stance: next }]);
    sim.step(orders.splice(0));
    expect(soldiers.map(soldier => soldier.stance)).toEqual([next, next, 'aggressive']);
  }
  const snapshot = game.latestSnapshot = sim.getRenderSnapshot(0);
  const troops = snapshot.entities.filter(e => game.selectedIds.has(e.id));
  renderCommandButtons(troops, snapshot.players[0]!, () => {});
  const patrol = node('command-grid').children.find(el => el.getAttribute('aria-keyshortcuts') === 'P');
  expect(patrol?.getAttribute('aria-label')).toContain('巡逻');
  patrol!.dispatchEvent(new Event('click'));
  const home = {
    x: Math.round((troops[0]!.x + troops[1]!.x) / 2),
    y: Math.round((troops[0]!.y + troops[1]!.y) / 2),
  };
  const far = { x: 21500, y: 10500 };
  expect(commitPatrol(far)).toBe(true);
  expect(orders).toEqual([
    { type: 'attack_move', playerId: 0, entityIds: selected, target: far },
    { type: 'attack_move', playerId: 0, entityIds: selected, target: home, queued: true },
  ]);
  sim.step(orders.splice(0));
  for (const soldier of soldiers.slice(0, 2)) {
    expect(soldier.commandQueue).toMatchObject([{ kind: 'attack_move', x: home.x, y: home.y }]);
  }
  expect(commitPatrol(far)).toBe(false);
});

it('credits the five lessons from local gameplay and remembers dismissal until explicitly reopened', () => {
  const data = new Map<string, string>();
  const storage = { getItem: (key: string) => data.get(key) ?? null, setItem: (k: string, v: string) => { data.set(k, v); } };
  const guide = new AdvisorProgress(registry, storage);
  const sim = skirmish();
  const start = sim.map.playerStarts[0]!;
  const soldier = sim.spawnEntityAtTile('spearman', 0, start.tileX + 1, start.tileY, true);
  const snapshot = sim.getRenderSnapshot(0);
  const local = snapshot.players.find(p => p.playerId === 0)!;
  const completed = () => [...guide.completed];
  const completion = { type: 'building_completed', tick: 2, entityId: 501, defId: 'house', ownerId: 0 } as const;
  snapshot.events = [];
  guide.update(snapshot, 0);
  expect(completed()).toEqual([false, false, false, false, false]);
  local.gatherersByResource = { food: 1, wood: 0, stone: 0, gold: 0 };
  snapshot.events = [{ ...completion, ownerId: 1 }];
  guide.update(snapshot, 0);
  expect(completed()[0]).toBe(false);
  snapshot.events = [completion];
  guide.update(snapshot, 0);
  expect(completed()).toEqual([true, false, false, false, false]);
  snapshot.events = [];
  guide.update(snapshot, 0, true);
  expect(completed()).toEqual([true, true, false, false, false]);
  local.age = 'feudal';
  guide.update(snapshot, 0);
  expect(completed()).toEqual([true, true, true, false, false]);
  snapshot.entities.find(e => e.id === soldier.id)!.stance = 'stand_ground';
  guide.update(snapshot, 0);
  expect(completed()).toEqual([true, true, true, true, false]);
  snapshot.events = [{ type: 'edict_enacted', playerId: 0, tick: 5, edictId: 'tribute', label: '敕令' }];
  guide.update(snapshot, 0);
  expect(completed()).toEqual([true, true, true, true, true]);
  guide.dismiss();
  const nextSession = new AdvisorProgress(registry, storage);
  expect(nextSession.dismissed).toBe(true);
  nextSession.reopen();
  expect(new AdvisorProgress(registry, storage).dismissed).toBe(false);
});

it('serves the desktop game and a working /mp room on the next port when its preferred port is busy', async () => {
  const directory = await mkdtemp(join(tmpdir(), 'empire-desktop-'));
  const index = join(directory, 'index.html');
  const busy = createServer();
  const sockets: WebSocket[] = [];
  let host: Awaited<ReturnType<typeof startDesktopHost>> | undefined;
  const receive = async (socket: WebSocket) => {
    const [event] = await once(socket, 'message', { signal: AbortSignal.timeout(3000) });
    return ServerNetMessageSchema.parse(JSON.parse(event.data));
  };
  const connect = async (url: URL) => {
    const socket = new WebSocket(url);
    sockets.push(socket);
    expect((await receive(socket)).type).toBe('welcome');
    return socket;
  };
  try {
    const html = '<!doctype html><title>Empire desktop fixture</title>';
    await writeFile(index, html);
    busy.listen(0, '127.0.0.1');
    await once(busy, 'listening');
    const address = busy.address();
    if (!address || typeof address === 'string') throw new Error('Missing listening TCP port');
    host = await startDesktopHost(directory, address.port, '127.0.0.1');
    expect(host.port).toBeGreaterThan(address.port);
    const page = await fetch(host.url);
    expect(page.headers.get('content-type')).toContain('text/html');
    expect(await page.text()).toBe(html);
    const relay = new URL('/mp', host.url);
    relay.protocol = 'ws:';
    const versions = { protocolVersion: LOCKSTEP_PROTOCOL_VERSION, simulationBuild: 'desktop-fixture' };
    const owner = await connect(relay);
    const roomCreated = receive(owner);
    owner.send(JSON.stringify({ type: 'create_room', playerName: '房主', seatCount: 2, ...versions }));
    const created = await roomCreated;
    if (created.type !== 'room_state') throw new Error('Desktop relay did not create a room');
    expect(created.room.roomCode).toMatch(/^[A-Z0-9]{6}$/);
    const guest = await connect(relay);
    const roomJoined = receive(guest);
    guest.send(JSON.stringify({ type: 'join_room', playerName: '盟友', roomCode: created.room.roomCode, ...versions }));
    expect(await roomJoined).toMatchObject({ type: 'room_state', room: {
      roomCode: created.room.roomCode, seats: [{ name: '房主' }, { name: '盟友' }],
    } });
  } finally {
    for (const socket of sockets) socket.close();
    await host?.close();
    if (busy.listening) await new Promise<void>(done => busy.close(() => done()));
    await unlink(index).catch((err: NodeJS.ErrnoException) => { if (err.code !== 'ENOENT') throw err; });
    await rmdir(directory);
  }
});
