import { FogState, MILLI_TILE, type MapDocument, type RenderSnapshot } from '@empire/contracts';
import { BASE_CONTENT_PACK, ContentRegistry } from '@empire/data';
import { SimEngine } from '@empire/sim';
import * as THREE from 'three';
import { afterEach, expect, it, vi } from 'vitest';
import { visibleEnemyForce, describeUnitRole, counterBadge } from '../src/app/selection-tactics.js';
import { CombatJuice } from '../src/render/combat-juice.js';
import { LivingAmbience } from '../src/render/living-ambience.js';
import { setAmbientParticles } from '../src/render/sunlight-atmosphere.js';
import { buildTerrainRig, type TerrainRig } from '../src/render/terrain-builder.js';
import { AdvisorGuide, diagnoseEmpire } from '../src/ui/advisor-guide.js';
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

function peacefulTown() {
  const { snapshot, local } = fixture();
  snapshot.entities = snapshot.entities.filter(e => e.ownerId === local.playerId);
  local.age = 'feudal';
  local.idleVillagerIds = [];
  local.populationCap = 50;
  local.resources = { wood: 200, food: 100, stone: 0, gold: 0 };
  local.prosperityTier = 0;
  const home = snapshot.entities.find(e => e.kind === 'building')!;
  return { snapshot, local, home, advice: () => diagnoseEmpire(snapshot, local.playerId, registry) };
}

it('advances from trade to defense to a prosperous town as the player completes each milestone', () => {
  const { snapshot, local, home, advice } = peacefulTown();
  const getStage = () => advice().find(a => ['market','defense','town'].includes(a.kind));
  const market = { ...home, id: 601, ownerId: 1, defId: 'market', constructionProgress: 1 };
  snapshot.entities.push(market, { ...home, id: 603, defId: 'trade_waystation' });
  const unbuilt = getStage();
  expect(unbuilt?.kind).toBe('market');
  market.ownerId = local.playerId;
  market.constructionProgress = .4;
  const construction = getStage();
  expect(construction?.kind).toBe('market');
  expect(construction?.text).not.toBe(unbuilt?.text);
  market.constructionProgress = 1;
  expect(getStage()?.kind).toBe('defense');
  snapshot.entities.push({ ...home, id: 602, defId: 'barracks', constructionProgress: 1 });
  expect(getStage()?.kind).toBe('town');
  local.prosperityTier = 1;
  expect(getStage()).toBeUndefined();
  expect(diagnoseEmpire(snapshot, local.playerId, registry, 0).map(a => a.text).join('')).toMatch(/村落.*商镇/);
});

it('gives immediate housing, idle-worker and attack warnings priority over optional construction', () => {
  const { snapshot, local, home, advice } = peacefulTown();
  const kinds = () => advice().map(a => a.kind);
  const hasMilestone = () => kinds().some(kind => ['market','defense','town'].includes(kind));
  local.populationCap = local.population + 1;
  expect(kinds()).toContain('population');
  expect(hasMilestone()).toBe(false);
  local.populationCap += 10;
  local.idleVillagerIds = [501,502,503];
  expect(kinds()).toContain('idle');
  expect(hasMilestone()).toBe(false);
  local.idleVillagerIds = [];
  const alarm = { type: 'under_attack', tick: snapshot.tick, playerId: local.playerId,
    entityId: home.id, x: home.x, y: home.y } as const;
  snapshot.events = [alarm];
  expect(kinds()).toContain('attack');
  expect(hasMilestone()).toBe(false);
  snapshot.events = [{ ...alarm, playerId: 1 }];
  expect(kinds()).toContain('market');
});

it.each(['spearman','archer','knight','mangonel'])('recommends a partner for six %s units, including exactly 80%% of the army', defId => {
  const { snapshot, local, advice } = peacefulTown();
  const soldier = snapshot.entities.find(e => e.kind === 'unit')!;
  snapshot.entities = snapshot.entities.filter(e => e.kind !== 'unit');
  const troop = (id: number, unit = defId, ownerId = local.playerId) => ({ ...soldier, id, ownerId, defId: unit });
  const composition = () => advice().find(a => a.kind === 'composition');
  for (let i = 0; i < 5; i++) snapshot.entities.push(troop(701+i));
  snapshot.entities.push(troop(710,defId,1), { ...troop(711), hp: 0, action: 'dead' });
  expect(composition()).toBeUndefined();
  snapshot.entities.push(troop(712));
  expect(composition()?.text).toBeTruthy();
  const partner = defId === 'archer' ? 'spearman' : 'archer';
  snapshot.entities.push(troop(713), troop(714), troop(715, partner), troop(716, partner));
  expect(composition()).toBeDefined(); // 8 / 10 living friendly troops
  snapshot.entities.push(troop(717, partner));
  expect(composition()).toBeUndefined(); // 8 / 11
  const firstTroop = snapshot.entities.findIndex(e => e.kind === 'unit');
  snapshot.entities.splice(firstTroop, Infinity, ...['archer','spearman','knight','mangonel','archer','spearman','knight','mangonel']
    .map((unit, i) => troop(720 + i, unit)));
  expect(composition()).toBeUndefined();
});

// Only the browser primitives exercised by the real command tiles and their focus tooltip.
class Node extends EventTarget {
  readonly children: Node[] = [];
  readonly dataset: Record<string,string> = {};
  readonly style = { setProperty: vi.fn() };
  readonly attrs = new Map<string,string>();
  readonly classList = { add: vi.fn(), remove: vi.fn(), toggle: vi.fn() };
  className = ''; innerHTML = ''; textContent = '';
  constructor(readonly tag: string) { super(); }
  getBoundingClientRect() { return { top: 50, left: 10, width: 120, height: 30 }; }
  setAttribute(k: string, v: string) { this.attrs.set(k,v); }
  getAttribute(k: string) { return this.attrs.get(k) ?? null; }
  removeAttribute(k: string) { this.attrs.delete(k); }
  appendChild(n: Node) { this.children.push(n); return n; }
  append(...nodes: Node[]) { this.children.push(...nodes); }
  replaceChildren(...nodes: Node[]) { this.children.splice(0, this.children.length, ...nodes); }
  querySelectorAll(selector: string) {
    return this.children.filter(n => n.tag === selector || n.className === selector.slice(1));
  }
  querySelector(selector: string) {
    return this.innerHTML.includes('class="' + selector.slice(1) + '"') ? new Node('span') : null;
  }
}

it('enables both multiplayer advisor role buttons only when the room permits autopilot', () => {
  class GuideElement extends Node {
    disabled = false;
    hidden = false;
    readonly selectors = new Map<string, GuideElement>();
    override querySelector(selector: string): GuideElement {
      if (!this.selectors.has(selector)) this.selectors.set(selector, new GuideElement(selector));
      return this.selectors.get(selector)!;
    }
  }
  const root = new GuideElement('aside'), detail = root.querySelector('section');
  const actions = ['shelter','military','economy'].map(action => {
    const button = new GuideElement('button');
    button.dataset.action = action;
    detail.append(button);
    return button;
  });
  const win = new EventTarget();
  vi.stubGlobal('window', win);
  vi.stubGlobal('document', {
    createElement: (tag: string) => tag === 'aside' ? root : new GuideElement(tag),
    getElementById: (id: string) => root.querySelector('#' + id),
    querySelector: (selector: string) => root.querySelector(selector),
  });
  const { snapshot } = peacefulTown();
  const state = { ...game, multiplayer: true, autopilotAllowed: false, readOnly: false, matchEnded: false };
  const guide = new AdvisorGuide(state as unknown as ConstructorParameters<typeof AdvisorGuide>[0], registry);
  guide.sync(snapshot, true);
  root.querySelector('button').dispatchEvent(new Event('click'));
  expect(actions.map(button => button.disabled)).toEqual([false, true, true]);
  state.autopilotAllowed = true;
  guide.sync({ ...snapshot, tick: snapshot.tick + 100 }, true);
  expect(actions.map(button => button.disabled)).toEqual([false, false, false]);
  const sent: string[] = [];
  win.addEventListener('empire:advisor-action', e => sent.push((e as CustomEvent<string>).detail));
  for (const button of actions.slice(1)) {
    expect(root.innerHTML).toContain(`data-action="${button.dataset.action}"`);
    button.dispatchEvent(new Event('click'));
  }
  expect(sent).toEqual(['military','economy']);
});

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

it('keeps a feathered ground quad visible in explored terrain, clears it in fog and leaves street folk hidden', () => {
  const { map, snapshot, local } = fixture();
  const scene = new THREE.Scene(), fogTexture = new THREE.DataTexture();
  const terrain = { fogTexture, getHeightAtWorld: () => 0 } as TerrainRig;
  const ambient = new LivingAmbience(scene, map, terrain);
  setAmbientParticles(scene, false); // R2 disables airborne motes. A town still has streets.
  try {
    const batch = (name: string) => scene.getObjectByName(name) as THREE.InstancedMesh;
    const folk = batch('streetFolk'), lanes = batch('townLanes');
    expect([folk.instanceMatrix.count, lanes.instanceMatrix.count]).toEqual([48,160]);
    const surface = lanes.material as THREE.ShaderMaterial;
    expect(surface).not.toBe(batch('Circling swallows').material);
    expect(surface).toMatchObject({ transparent: true, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
    expect(Object.values(surface.uniforms).some(u => u.value === fogTexture)).toBe(true);
    expect(surface.fragmentShader).toMatch(/smoothstep\s*\(/);
    expect(surface.fragmentShader).toMatch(/if\s*\(\s*!known\(\s*ground\s*,\s*1\s*\)\s*\)\s*discard/);
    const positions = lanes.geometry.getAttribute('position'), uv = lanes.geometry.getAttribute('uv');
    expect(positions.count).toBe(4);
    expect(new Set(Array.from({ length: positions.count }, (_, i) => positions.getY(i))).size).toBe(1);
    expect(new Set(Array.from({ length: uv.count }, (_, i) => [uv.getX(i), uv.getY(i)].join(',')))).toEqual(
      new Set(['-0.5,-0.5', '-0.5,0.5', '0.5,-0.5', '0.5,0.5']));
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
    expect(folk).toMatchObject({ visible: false, count: 0 });
    expect(lanes.count).toBeGreaterThan(0);
    local.prosperityTier = 3;
    ambient.syncTown(snapshot); frame(1);
    expect(folk).toMatchObject({ visible: false, count: 0 });
    ambient.syncTown({ ...snapshot, tick: 20, events: [{ type: 'under_attack', tick: 20, playerId: 0, entityId: center.id, x:center.x, y:center.y }] });
    frame(1.1); expect(folk).toMatchObject({ visible: false, count: 0 });
    center.townBellActive = true;
    frame(12); frame(18); expect(folk.count).toBe(0);
    center.townBellActive = false;
    snapshot.fogGrid.fill(FogState.EXPLORED); frame(19);
    expect(folk.count).toBe(0); expect(lanes.count).toBeGreaterThan(0);
    snapshot.fogGrid.fill(FogState.UNEXPLORED); frame(20);
    expect(lanes.count).toBe(0); expect(batch('streetFolk')).toBe(folk);
  } finally { ambient.dispose(); fogTexture.dispose(); }
});

it('rejects a road crossed by a wall or grazed by a barracks foundation, and allows a gate', () => {
  const { map, snapshot } = fixture();
  const scene = new THREE.Scene(), fogTexture = new THREE.DataTexture();
  const ambient = new LivingAmbience(scene, map, { fogTexture, getHeightAtWorld: () => 0 } as TerrainRig);
  const street = scene.getObjectByName('townLanes') as THREE.InstancedMesh;
  const home = snapshot.entities.find(e => e.kind === 'building')!;
  function track(id: number, defId: string, x: number, z: number, ownerId = 0, progress = 1) {
    const def = registry.getEntity(defId);
    const entity = { ...home, id, defId, ownerId, x: x * MILLI_TILE, y: z * MILLI_TILE,
      footprintTilesX: def.footprint.tilesX, footprintTilesY: def.footprint.tilesY, constructionProgress: progress };
    const root = new THREE.Group(), model = new THREE.Group();
    root.position.set(x, 0, z); root.add(model);
    ambient.track({ root, model, entity, modelHeight: 2, inView: true }, def);
    return root;
  }
  const frustum = new THREE.Frustum();
  function draw(t: number) { ambient.frame(t, snapshot.fogGrid, frustum); return street.count; }
  try {
    track(101, 'town_center', 9, 10);
    track(102, 'market', 17.5, 11.5);
    const openRoad = draw(0);
    expect(openRoad).toBeGreaterThan(0);
    const wall = track(103, 'stone_wall', 13.5, 10.5);
    expect(draw(1)).toBe(0);
    ambient.untrack(wall);
    track(104, 'stone_gate', 13.5, 10.5);
    expect(draw(2)).toBe(openRoad);
    // At the foundation's far corner (14,11) the road centre is at z=10.88.
    // Only the edge of the paved strip crosses its footprint.
    const barracks = track(105, 'barracks', 12.5, 12.5, 1, .35);
    expect(draw(3)).toBe(0);
    ambient.untrack(barracks);
    expect(draw(4)).toBe(openRoad);
  } finally { ambient.dispose(); fogTexture.dispose(); }
});

it('connects the market threshold to worn soil only on the street-facing side', () => {
  const { map, snapshot } = fixture();
  map.terrain[16 * map.width + 12] = 'dirt';
  const terrain = buildTerrainRig(map), scene = new THREE.Scene();
  const ambient = new LivingAmbience(scene, map, terrain);
  const root = new THREE.Group(), model = new THREE.Group();
  root.position.set(12.5, 0, 11.5); root.add(model);
  const def = registry.getEntity('market');
  const entity = { ...snapshot.entities.find(e => e.kind === 'building')!, defId: 'market',
    x: 12500, y: 11500, footprintTilesX: def.footprint.tilesX, footprintTilesY: def.footprint.tilesY };
  ambient.track({ entity, root, model, modelHeight: 2, inView: true }, def);
  const lanes = scene.getObjectByName('townLanes') as THREE.InstancedMesh;
  try {
    ambient.frame(0, snapshot.fogGrid, new THREE.Frustum());
    expect(lanes.count).toBeGreaterThan(0);
    const segment = new THREE.Matrix4();
    for (let i = 0; i < lanes.count; i++) {
      lanes.getMatrixAt(i, segment);
      expect(segment.elements[14]).toBeGreaterThan(root.position.z + def.footprint.tilesY / 2);
    }
    model.rotation.y = Math.PI;
    ambient.frame(1, snapshot.fogGrid, new THREE.Frustum());
    expect(lanes.count).toBe(0);
  } finally { ambient.dispose(); terrain.dispose(); }
});

it('bakes broad warm and shaded ground on open plains while keeping the starting hall level', () => {
  const { map } = fixture(), rig = buildTerrainRig(map);
  try {
    const field = rig.terrainMesh.geometry.getAttribute('aLandform');
    const warmth = Array.from({length: field.count}, (_, i) => field.getZ(i));
    expect(Math.max(...warmth) - Math.min(...warmth)).toBeGreaterThan(.60);
    expect(rig.getHeightAtWorld(8.5,8.5)).toBeCloseTo(0);
    expect(rig.terrainMesh.material.roughness).toBeGreaterThanOrEqual(.94);
  } finally { rig.dispose(); }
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
