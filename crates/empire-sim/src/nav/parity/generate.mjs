// Run after: node node_modules/typescript/bin/tsc -b packages/sim
import { writeFileSync } from 'node:fs';
import { NavGrid } from '../../../../../packages/sim/dist/nav/nav-grid.js';
import { clearSweep, exitPoint, standingPoint } from '../../../../../packages/sim/dist/nav/clearance.js';
import { FlowFieldCache } from '../../../../../packages/sim/dist/nav/flow-field.js';
import { FormationPlanner } from '../../../../../packages/sim/dist/nav/formation.js';
import { lineFacing, planDrawnLine } from '../../../../../packages/sim/dist/nav/line-deploy.js';
import { MarchPlanner, planRoute } from '../../../../../packages/sim/dist/nav/march.js';
import { buildingAttackPath, buildingStrikeReach, siegeApproach } from '../../../../../packages/sim/dist/nav/building-approach.js';
import { OrcaSolver } from '../../../../../packages/sim/dist/nav/orca.js';
import { resolveContacts, restingPush } from '../../../../../packages/sim/dist/nav/contact.js';
import { aroundParked } from '../../../../../packages/sim/dist/nav/parked-path.js';
import { terrainVelocity } from '../../../../../packages/sim/dist/nav/yield-motion.js';
import { toward } from '../../../../../packages/sim/dist/nav/motion-recovery.js';
import { workApproach } from '../../../../../packages/sim/dist/nav/work-approach.js';
import { SpatialHashGrid } from '../../../../../packages/math/dist/index.js';

const cases = [];
let seed = 302164637;
function int(max) {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed % max;
}
const point = (x, y) => ({ x, y });
const center = (x, y) => point(x * 1000 + 500, y * 1000 + 500);

const width = 42, height = 35;
const paint = [[18, 0, 5, height, 'deep_water'], [7, 26, 31, 1, 'shallow_water'], [18, 25, 5, 2, 'shallow_water']];
const bridges = [{
  id: 'narrow', style: 'wood', startTileX: 17, startTileY: 9, endTileX: 23, endTileY: 9,
  widthTiles: 1, deckHeightOffset: 0,
}];
const terrain = Array(width * height).fill('grass');
for (const [left, top, w, h, kind] of paint) {
  for (let y = top; y < top + h; y++) for (let x = left; x < left + w; x++) terrain[y * width + x] = kind;
}
const nav = new NavGrid({
  formatVersion: 1, id: 'm2-nav', name: 'Navigation parity', templateId: 'fixture', seed: 0,
  width, height, elevation: Array(width * height).fill(0), terrain, bridges,
  placements: [], playerStarts: [], triggers: [],
});
cases.push({ case: 'map', width, height, paint, bridges });
const flow = new FlowFieldCache(nav);
function stamp(x, y, w, h, delta, team = null) {
  nav.stampObstacle(x, y, w, h, delta, team ?? undefined);
  cases.push({ case: 'stamp', x, y, w, h, delta, team });
}
function gate(x, y, owner, teams, locked, lockChanged) {
  nav.setGateAccess(nav.index(x, y), locked, owner, new Set(teams), undefined, lockChanged);
  cases.push({ case: 'gate', x, y, owner, teams, locked, lock_changed: lockChanged });
}
function freeze(frozen) {
  nav.setWinterFreeze(frozen);
  cases.push({ case: 'freeze', frozen });
}
function route(from, goal, mask, radius, team = null, max = null, useFlow = false) {
  const profile = { mask, radius, team: team ?? undefined };
  const field = useFlow ? flow.get(goal, mask, profile.team) : null;
  cases.push({
    case: 'route', from, goal, mask, radius, team, max, use_flow: useFlow,
    revision: nav.revision, direct: nav.canTravel(from, goal, mask, profile.team),
    sweep: clearSweep(nav, from, goal, profile),
    standing: standingPoint(nav, goal, profile),
    path: nav.findPath(from, goal, mask, max ?? undefined, profile.team, true),
    plan: planRoute(nav, from, goal, profile, field),
    flow_distance: field?.distance(from) ?? null,
    flow_next: field?.next(from) ?? null,
  });
}
stamp(7, 8, 3, 3, 1);
stamp(15, 7, 1, 2, 1);
stamp(15, 9, 1, 1, 1, 1);
stamp(15, 10, 1, 1, 1);
stamp(30, 15, 3, 6, 1);
const left = center(4, 6), right = center(38, 20);
route(left, right, 1, 290, 1, null, true);
route(left, right, 3, 480, 1, null, true);
route(left, right, 3, 520, 1, null, true);
route(left, right, 3, 290, null, 0, false);
route(left, right, 3, 290, null, 10, false);
route(center(14, 9), center(16, 9), 1, 290, 1);
route(center(14, 9), center(16, 9), 1, 290, 2);
gate(15, 9, 1, [1, 2], false, false);
route(center(14, 9), center(16, 9), 1, 290, 2);
gate(15, 9, 1, [1, 2], true, true);
route(center(14, 9), center(16, 9), 1, 290, 2);
route(left, right, 1, 290, 1, null, true);
stamp(30, 15, 3, 6, -1);
route(left, right, 1, 290, 1, null, true);
freeze(true);
route(center(14, 25), center(32, 25), 1, 290, 1, null, true);
route(center(14, 23), center(32, 23), 1, 290, 1, null, true);
freeze(false);
route(center(20, 1), center(20, 34), 6, 320, null, null, true);
route(point(300, 300), point(18_000, 8_995), 3, 330);
for (let i = 0; i < 18; i++) {
  const a = point(100 + int(width * 1000 - 200), 100 + int(height * 1000 - 200));
  const b = point(100 + int(width * 1000 - 200), 100 + int(height * 1000 - 200));
  route(a, b, [1, 3, 4, 7, 8][i % 5], [0, 300, 480, 520][i % 4], i % 3 ? 1 : null, null, i % 2 === 0);
}
for (const from of [center(7, 8), center(8, 9), center(8, 10), center(15, 9), point(17_350, 9_790)]) {
  const profile = { mask: 1, radius: 300, team: 2 };
  const options = { case: 'approach', from, center: point(8_500, 9_500), footprint: [3, 3] };
  cases.push({
    ...options, exit: exitPoint(nav, from, profile, point => point.x % 2 === 0 && point.y > 8000) ?? null,
    path: buildingAttackPath(nav, from, options.center, { tilesX: 3, tilesY: 3 }, profile),
  });
}

const target = point(30_207, 17_550);
for (let i = 0; i < 8; i++) {
  const members = Array.from({ length: 8 + i }, (_, j) => ({
    id: 33 - j, x: int(10_000), y: int(10_000), rank: int(3), radius: 210 + int(401),
  }));
  const facing = [null, point(1, 1), point(-1, 0), point(0, 0)][i % 4];
  const formation = ['box', 'staggered', 'flank', 'line'][i % 4];
  const start = center(12 + i, 14), end = center(8 + 2 * i, 17);
  const explicit = i % 3 === 0 ? -106_457 : null;
  const angle = lineFacing(start, end, explicit ?? undefined);
  cases.push({
    case: 'formation', members, target, facing, formation, start, end, explicit, angle,
    expected: [...FormationPlanner.plan(members, target, formation, facing ?? undefined)],
    line: angle === undefined ? [] : [...planDrawnLine(members, start, end, angle)],
  });
}

function testCrowd(agents, preferred) {
  const spatial = new SpatialHashGrid();
  const map = new Map(agents.map(a => [a.id, a]));
  for (const a of agents) spatial.insertOrUpdate(a.id, a.x, a.y);
  const solver = new OrcaSolver();
  solver.beginFrame(map);
  const nearby = new Map();
  const picks = preferred.map(([id, p]) => {
    const contacts = { radius: -1, ids: [] };
    nearby.set(id, contacts);
    return [id, solver.solve(map.get(id), p, spatial, map, contacts)];
  });
  const maxRadius = Math.max(...agents.map(a => a.radius));
  const resting = agents.filter(a => !a.moving).map(a => [a.id, restingPush(a, map, spatial, maxRadius) ?? null]);
  const velocities = new Map(picks);
  for (const [id, push] of resting) if (push) velocities.set(id, push);
  resolveContacts(map, velocities, spatial, maxRadius, id => nearby.get(id));
  cases.push({ case: 'crowd', agents, preferred, picks, nearby: [...nearby], resting, settled: [...velocities].sort((a, b) => a[0] - b[0]) });
}
const walker = (id, x, y, vx = 0, vy = 0, speed = 125, radius = 300, moving = true, layer = 0) =>
  ({ id, x, y, vx, vy, speed, radius, moving, layer });
testCrowd([walker(4, 1500, 2500, 125), walker(2, 2280, 2500, -125)], [[4, point(125, 0)], [2, point(-125, 0)]]);
testCrowd([walker(1, 2000, 2000), walker(2, 2000, 2000, 0, 0, 80, 320, false), walker(3, 2000, 2000, 0, 0, 90, 440)], [[1, point(30, 80)], [3, point(80, -90)]]);
for (let i = 0; i < 28; i++) {
  const agents = Array.from({ length: 6 + i % 8 }, (_, j) => walker(
    1 + j * 3, 3800 + int(2000), 3800 + int(2000), int(241) - 120, int(241) - 120,
    20 + int(141), 200 + int(301), !!int(3), j === 0 ? 8 : 0,
  ));
  const moving = agents.filter(a => a.moving).map(a => [a.id, point(int(301) - 150, int(301) - 150)]);
  testCrowd(agents, moving);
}
for (const [x, y, spacing] of [[4800, 4800, 1000], [5400, 6500, 1080], [11500, 5400, 1250], [3000, 5500, 630]]) {
  const agents = [walker(1, x, y)];
  for (let i = 0; i < 7; i++) {
    agents.push(walker(i + 2, x + 2200, y + (i - 3) * spacing, 0, 0, 100, 260, false));
  }
  const spatial = new SpatialHashGrid();
  const map = new Map(agents.map(a => [a.id, a]));
  for (const a of agents) spatial.insertOrUpdate(a.id, a.x, a.y);
  const from = agents[0];
  const goal = point(x + 4300, y);
  const query = { includeStalled: false, blocked: false, empty: [] };
  const profile = { mask: 1, radius: 300, team: 1 };
  const path = aroundParked(nav, from, goal, profile, spatial, map, 260, false, query);
  cases.push({ case: 'parked', agents, goal, path, blocked: query.blocked });
}
for (const [x, y, vx, vy] of [[6720, 9750, 180, 30], [9500, 7690, 40, 180], [10080, 10280, -140, -130], [18900, 9200, 360, 35]]) {
  const a = walker(6, x, y, 0, 0, 480);
  const velocity = point(vx, vy);
  const goal = point(x + 240, y - 110);
  const preferred = toward(a, goal, a.speed);
  const mask = 1, radius = 300;
  const expected = terrainVelocity(nav, a, velocity, { mask, radius, team: 1 }, preferred);
  cases.push({ case: 'steering', a, velocity, goal, mask, radius, preferred, expected });
}

const march = new MarchPlanner(nav);
const units = Array.from({ length: 26 }, (_, i) => ({
  id: 101 + i, x: 4100 + i % 7 * 860, y: 8900 + Math.floor(i / 7) * 870,
  rank: i % 3, radius: 260 + i % 3 * 20, mask: 1, action: 'idle', waypoints: [],
}));
const getDef = e => ({ formationRank: e.rank, footprint: { passabilityMask: e.mask, radiusMilli: e.radius } });
const marchTarget = point(32_050, 12_200);
march.issue(units, marchTarget, 'flank', false, 1, getDef);
const orders = units.map(u => {
  const order = march.orders.get(u.id);
  return { id: u.id, goal: order.goal, route: u.waypoints, shared: order.shared, revision: order.revision };
});
const held = [...march.traffic.schedule(units.map(u => ({ id: u.id, position: u, route: u.waypoints, order: march.orders.get(u.id) })))].sort((a, b) => a - b);
const guides = units.flatMap(u => {
  const guide = march.traffic.guide(u.id);
  return guide ? [[u.id, guide]] : [];
});
const passages = units.flatMap(u => {
  const passage = march.traffic.queuedPassage(march.orders.get(u.id), u);
  return passage ? [[u.id, passage.key]] : [];
});
cases.push({
  case: 'march', units: units.map(u => ({ id: u.id, position: point(u.x, u.y), rank: u.rank, radius: u.radius, mask: u.mask, on_march: false })),
  target: marchTarget, orders, held, guides, passages,
});

const work = { id: 63, x: 4700, y: 10500, waypoints: [] };
const site = {
  id: 80, x: 8500, y: 9500, action: 'idle',
  def: { kind: 'building', footprint: { shape: 'grid', tilesX: 3, tilesY: 3 } },
};
const occupants = [
  { id: 64, x: 5930, y: 9700, action: 'gathering', gatherTargetId: site.id,
    def: { footprint: { shape: 'circle', radiusMilli: 320 } }, waypoints: [point(6630, 9500)] },
  { id: 65, x: 9630, y: 11940, action: 'idle',
    def: { footprint: { shape: 'circle', radiusMilli: 300 } }, waypoints: [] },
];
const actors = new Map([work, site, ...occupants].map(e => [e.id, e]));
const docket = new SpatialHashGrid();
for (const e of [work, ...occupants]) docket.insertOrUpdate(e.id, e.x, e.y);
const dockCtx = { nav, spatial: docket, entities: actors, getDef: e => e.def };
const dockProfile = { mask: 1, radius: 300, team: 1 };
const crew = occupants.map(e => e.id);
for (const rotation of [0, 2, 5]) {
  const path = workApproach(dockCtx, work, site, dockProfile, new Map([[site.id, crew]]), rotation);
  const bodies = occupants.flatMap(e => [
    [point(e.x, e.y), e.def.footprint.radiusMilli],
    ...e.waypoints.map(goal => [goal, e.def.footprint.radiusMilli]),
  ]);
  cases.push({ case: 'dock', fixture: {
    kind: 'work', id: work.id, from: point(work.x, work.y), rotation, path,
    at: point(site.x, site.y), size: [3, 3], bodies,
  } });
}
work.def = { combat: { weapons: [{ maxRangeMilli: 1250, projectileSpeedMilliPerTick: 0 }] } };
work.waypoints.push(point(6620, 9500));
const guard = occupants[0];
guard.action = 'attacking';
guard.targetEntityId = site.id;
guard.def.combat = work.def.combat;
guard.waypoints = [point(6600, 9500)];
for (const retry of [false, true]) {
  const path = siegeApproach(dockCtx, work, site, dockProfile, crew, retry);
  const bodies = occupants.map(e => ({
    position: point(e.x, e.y), radius: e.def.footprint.radiusMilli, last_waypoint: e.waypoints.at(-1) ?? null,
    melee_reach: e.def.combat ? buildingStrikeReach(e.def.combat.weapons[0], e.def.footprint.radiusMilli) : null,
  }));
  cases.push({ case: 'dock', fixture: {
    kind: 'siege', id: work.id, from: point(work.x, work.y), retry, path,
    at: point(site.x, site.y), size: [3, 3], bodies, previous: work.waypoints.at(-1),
    melee_reach: buildingStrikeReach(work.def.combat.weapons[0], 300),
  } });
}
// The Aurelian economy replay passes just beyond the end of a side railing.
const bridgehead = [
  { id: 'vertical', style: 'wood', startTileX: 18, startTileY: 36,
    endTileX: 18, endTileY: 42, widthTiles: 3, deckHeightOffset: 0 },
  { id: 'horizontal', style: 'wood', startTileX: 7, startTileY: 14,
    endTileX: 13, endTileY: 14, widthTiles: 3, deckHeightOffset: 0 },
];
const bridgeGrid = new NavGrid({ width: 24, height: 48, terrain: Array(24 * 48).fill('grass'),
  elevation: Array(24 * 48).fill(0), bridges: bridgehead });
cases.push({ case: 'map', width: 24, height: 48, paint: [], bridges: bridgehead });
for (const [from, goal] of [
  [point(16527, 43557), point(16627, 43492)],
  [point(16527, 42957), point(16627, 42892)],
  [point(10500, 16450), point(10500, 16300)],
]) {
  const profile = { mask: 1, radius: 380 };
  cases.push({ case: 'route', from, goal, ...profile, use_flow: false,
    revision: bridgeGrid.revision, direct: bridgeGrid.canTravel(from, goal, profile.mask),
    sweep: clearSweep(bridgeGrid, from, goal, profile), standing: standingPoint(bridgeGrid, goal, profile),
    path: bridgeGrid.findPath(from, goal, profile.mask), plan: planRoute(bridgeGrid, from, goal, profile) });
}
writeFileSync(new URL('./fixtures.jsonl', import.meta.url), cases.map(x => JSON.stringify(x)).join('\n') + '\n');
