import { FogState, MILLI_TILE, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '@empire/sim';
import * as THREE from 'three';
import { afterEach, expect, it, vi } from 'vitest';
import { visibleEnemyForce, describeUnitRole, counterBadge } from '../src/app/selection-tactics.js';
import { CombatJuice } from '../src/render/combat-juice.js';
import { LivingAmbience } from '../src/render/living-ambience.js';
import { setAmbientParticles } from '../src/render/sunlight-atmosphere.js';
import type { TerrainRig } from '../src/render/terrain-builder.js';
import { diagnoseEmpire } from '../src/ui/advisor-guide.js';
import { createRoster } from '../src/worker/roster-builder.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const game = { localPlayerId: 0, selectedIds: new Set<number>(), latestSnapshot: null as RenderSnapshot | null };
vi.mock('../src/app/game-state.js', () => ({
  registry, game, assets: { getIconUrl: () => undefined }, BUILD_TABS: [],
  canAttackGround: () => false, canBuildWith: () => false, sendCommand: vi.fn(), showToast: vi.fn(),
  getSelectedEntities: () => game.latestSnapshot?.entities.filter(e => game.selectedIds.has(e.id)) ?? [],
}));
vi.mock('../src/app/battlefield-orders.js', () => ({ cancelWallConstruction: vi.fn() }));
vi.mock('../src/ui/age-branch-modal.js', () => ({ ageAdvanceIssue: vi.fn(), openAgeBranchModal: vi.fn() }));

function fixture() {
  const size = 32, seed = 30;
  const map: MapDocument = { formatVersion: 1, seed, id: 'm30', name: '城郊', templateId: 'open_plains',
    width: size, height: size, terrain: Array(size * size).fill('grass'), elevation: Array(size * size).fill(0),
    placements: [], triggers: [], playerStarts: [{ playerIndex: 0, tileX: 8, tileY: 8 }, { playerIndex: 1, tileX: 24, tileY: 24 }],
  };
  const players = createRoster(registry, { seed, playerCivId: 'aegis_kingdom', enemyCivId: 'steppe_khanate',
    aiDifficulty: 'standard' }).map(p => ({ ...p, isAI: false }));
  const sim = new SimEngine(registry, { map, players, seed });
  const snapshot = sim.getRenderSnapshot(0);
  const template = snapshot.entities.find(e => e.kind === 'unit')!;
  const horse = (id: number, x: number) => ({ ...template, id, x: x * MILLI_TILE, y: 10 * MILLI_TILE, defId: 'knight', ownerId: 1 });
  snapshot.entities = [...snapshot.entities.filter(e => e.ownerId === 0), horse(9001, 12), horse(9002, 13)];
  snapshot.fogGrid.fill(FogState.VISIBLE);
  return { map, snapshot, local: snapshot.players.find(p => p.playerId === 0)!, tile: size * 10 + 13 };
}

afterEach(() => { vi.unstubAllGlobals(); game.latestSnapshot = null; game.selectedIds.clear(); });

it('prioritizes two actionable observations and drops cavalry advice when the second rider leaves sight', () => {
  const { snapshot, local, tile } = fixture();
  local.population = local.populationCap;
  local.resources.wood = 0;
  expect(diagnoseEmpire(snapshot, 0, registry).map(a => a.kind)).toEqual(['counter', 'population']);
  snapshot.fogGrid[tile] = FogState.EXPLORED;
  expect(diagnoseEmpire(snapshot, 0, registry).map(a => a.kind)).toEqual(['population', 'wood']);
  local.population = 0;
  local.populationCap = 100;
  local.resources.wood = 200;
  local.prosperityTier = 2;
  expect(diagnoseEmpire(snapshot, 0, registry, 1).map(a => a.text).join('')).toMatch(/商镇.*重镇/);
  expect(diagnoseEmpire(snapshot, 1, registry)).toEqual([]);
});

it('reads anti-cavalry bonuses from the definition and ignores allied, hidden and solitary riders', () => {
  const { snapshot, local, tile } = fixture();
  const spear = { ...registry.getEntity('spearman'), id: 'new_content_spear' };
  expect(describeUnitRole(spear)).toMatchObject({ strongAgainst: expect.stringContaining('骑兵'),
    headline: expect.any(String), watchFor: expect.any(String), advice: expect.any(String) });
  expect(counterBadge(spear, 'cavalry')).toBe('克骑');
  expect(visibleEnemyForce(snapshot, registry.entities)).toMatchObject({ type: 'cavalry', count: 2 });
  snapshot.fogGrid[tile] = FogState.EXPLORED;
  expect(visibleEnemyForce(snapshot, registry.entities)).toBeUndefined();
  snapshot.fogGrid[tile] = FogState.VISIBLE;
  const ally = snapshot.players.find(p => p.playerId === 1)!;
  local.diplomacy = { [ally.playerId]: 'ally' };
  ally.diplomacy = { [local.playerId]: 'ally' };
  expect(visibleEnemyForce(snapshot, registry.entities)).toBeUndefined();
});

// Only the browser primitives exercised by the real command tiles and their focus tooltip.
class Node extends EventTarget {
  readonly children: Node[] = [];
  readonly dataset: Record<string,string> = {};
  readonly style = {};
  readonly attrs = new Map<string,string>();
  readonly classList = { add: vi.fn(), remove: vi.fn(), toggle: vi.fn() };
  className = ''; innerHTML = ''; textContent = '';
  constructor(readonly tag: string) { super(); }
  getBoundingClientRect() { return { top: 50, left: 10, width: 120, height: 30 }; }
  setAttribute(k: string, v: string) { this.attrs.set(k,v); }
  getAttribute(k: string) { return this.attrs.get(k) ?? null; }
  removeAttribute(k: string) { this.attrs.delete(k); }
  appendChild(n: Node) { this.children.push(n); return n; }
  replaceChildren() { this.children.length = 0; }
  querySelectorAll(selector: string) {
    return this.children.filter(n => n.tag === selector || n.className === selector.slice(1));
  }
  querySelector(selector: string) {
    return this.innerHTML.includes('class="' + selector.slice(1) + '"') ? new Node('span') : null;
  }
}

it('marks the live barracks recruit, puts plain-language tactics above stats and clears the mark without reselecting', async () => {
  const nodes = new Map<string,Node>();
  const node = (id: string) => { if (!nodes.has(id)) nodes.set(id,new Node('div')); return nodes.get(id)!; };
  vi.stubGlobal('document', { getElementById: node, createElement: (tag: string) => new Node(tag) });
  vi.stubGlobal('window', { innerWidth: 1280 });
  const { renderCommandButtons } = await import('../src/app/command-panel.js');
  const { snapshot, local, tile } = fixture();
  const barracks = { ...snapshot.entities.find(e => e.kind === 'building')!, id: 8080, defId: 'barracks', constructionProgress: 1 };
  snapshot.entities.push(barracks);
  local.age = 'feudal';
  game.latestSnapshot = snapshot;
  game.selectedIds.add(barracks.id);
  renderCommandButtons([barracks], local, vi.fn());
  const recruit = node('command-grid').children.find(n => n.dataset.productId === 'spearman')!;
  expect(recruit?.dataset.counter).toBe('克骑');
  recruit.dispatchEvent(new Event('focus'));
  const tooltip = node('cmd-tooltip').innerHTML;
  expect(tooltip).toContain('擅长对抗');
  expect(tooltip.indexOf('擅长对抗')).toBeLessThan(tooltip.indexOf('tip-stats'));
  game.latestSnapshot = { ...snapshot, tick: snapshot.tick + 1, fogGrid: snapshot.fogGrid.slice() };
  game.latestSnapshot.fogGrid[tile] = FogState.EXPLORED;
  renderCommandButtons([barracks], local, vi.fn());
  expect(recruit.dataset.counter).toBeUndefined();
});

it('warms two fixed street batches, grows traffic with prosperity, shelters on alarms and respects fog', () => {
  const { map, snapshot, local } = fixture();
  const scene = new THREE.Scene(), fogTexture = new THREE.DataTexture();
  const terrain = { fogTexture, getHeightAtWorld: () => 0 } as TerrainRig;
  const ambient = new LivingAmbience(scene, map, terrain);
  setAmbientParticles(scene, false); // R2 disables airborne motes. A town still has streets.
  try {
    const batch = (name: string) => scene.getObjectByName(name) as THREE.InstancedMesh;
    const folk = batch('streetFolk'), lanes = batch('townLanes');
    expect([folk.instanceMatrix.count, lanes.instanceMatrix.count]).toEqual([48,160]);
    expect(folk.material).toBe(batch('Circling swallows').material);
    expect(lanes.material).toBe(folk.material);
    const town = snapshot.entities.find(e => e.kind === 'building')!;
    const track = (id: number, defId: string, x: number) => {
      const entity = { ...town, id, defId, x: x * MILLI_TILE, y: 10500, constructionProgress: 1 };
      const root = new THREE.Group(), model = new THREE.Group();
      root.position.set(x,0,10.5); root.add(model);
      ambient.track({ root, model, entity, modelHeight: 2, inView: true }, registry.getEntity(defId));
      return entity;
    };
    const center = track(51,'town_center',10.5);
    track(52,'market',16.5);
    const frame = (t: number) => ambient.frame(t,snapshot.fogGrid,new THREE.Frustum());
    local.prosperityTier = 0;
    ambient.syncTown(snapshot); frame(0);
    const villageCount = folk.count;
    expect(villageCount).toBeGreaterThan(0);
    expect(lanes.count).toBeGreaterThan(0);
    local.prosperityTier = 3;
    ambient.syncTown(snapshot); frame(1);
    expect(folk.count).toBeGreaterThan(villageCount);
    const peaceful = folk.count;
    ambient.syncTown({ ...snapshot, tick: 20, events: [{ type: 'under_attack', tick: 20, playerId: 0, entityId: center.id, x:center.x, y:center.y }] });
    frame(1.1); expect(folk.count).toBeGreaterThan(0);
    frame(6); expect(folk.count).toBe(0);
    frame(11); expect(folk.count).toBe(peaceful);
    center.townBellActive = true;
    frame(12); frame(18); expect(folk.count).toBe(0);
    center.townBellActive = false;
    snapshot.fogGrid.fill(FogState.EXPLORED); frame(19);
    expect(folk.count).toBe(0); expect(lanes.count).toBeGreaterThan(0);
    snapshot.fogGrid.fill(FogState.UNEXPLORED); frame(20);
    expect(lanes.count).toBe(0); expect(batch('streetFolk')).toBe(folk);
  } finally { ambient.dispose(); fogTexture.dispose(); }
});

it('notifies once for repeated visible counter-hits on friendly units and stays quiet for hits on enemies', () => {
  const { snapshot, map } = fixture();
  const win = Object.assign(new EventTarget(), { matchMedia: () => ({ matches: true }) });
  vi.stubGlobal('window', win); vi.stubGlobal('document', { documentElement: { dataset: {} } });
  const pressure = vi.fn();
  win.addEventListener('empire:counter-pressure', pressure);
  const camera = new THREE.OrthographicCamera(-32,32,32,-32,.1,100);
  camera.position.set(16,50,16); camera.lookAt(16,0,16); camera.updateMatrixWorld();
  const juice = new CombatJuice(new THREE.Scene(), { getHeightAtWorld: () => 0 } as TerrainRig,
    { camera, setImpactOffset: vi.fn() } as unknown as ConstructorParameters<typeof CombatJuice>[2],
    { spawnFloatingLabel: vi.fn() } as unknown as ConstructorParameters<typeof CombatJuice>[3], map);
  const own = snapshot.entities.find(e => e.kind === 'unit' && e.ownerId === 0)!;
  const enemy = snapshot.entities.find(e => e.ownerId === 1)!;
  const hit = (tick: number, { x, y }: typeof own) => juice.sync({ ...snapshot, tick,
    events: [{ type:'tactical_callout', kind:'counter', tick, x, y }] });
  try {
    hit(1,enemy); hit(61,enemy); expect(pressure).not.toHaveBeenCalled();
    hit(121,own); hit(181,own); hit(241,own); hit(301,own);
    expect(pressure).toHaveBeenCalledTimes(1);
    expect(pressure.mock.calls[0]![0].detail).toMatchObject({ playerId: 0, tick: 181, x: own.x, y: own.y });
  } finally { juice.dispose(); }
});
