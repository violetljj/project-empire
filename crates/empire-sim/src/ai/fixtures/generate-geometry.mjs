// Run from the repository root after pnpm --filter @empire/sim build.
import { writeFileSync } from 'node:fs';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../../packages/data/dist/index.js';
import { SpatialBuckets } from '../../../../../packages/sim/dist/ai/ai-spatial.js';
import { SightGrid } from '../../../../../packages/sim/dist/ai/sight-grid.js';
import { ScoutMemory } from '../../../../../packages/sim/dist/ai/scout-memory.js';

const point = (x, y) => ({ x, y });
const width = 74, height = 43;
const entities = new ContentRegistry([BASE_CONTENT_PACK]).entities;
const points = Array.from({ length: 41 }, (_, i) => ({
  id: 41 - i, x: (i * 4019 % 27000) - 14000, y: (i * 4129 % 27000) - 11000,
})).concat([{ id: 2, x: 13, y: 8 }, { id: 1, x: -13, y: -8 }]);
const queries = [
  [point(0, 0), 999], [point(34, 76), 6500], [point(0, 0), 33_000],
  [point(8300, 10_000), 100], [point(-4020, -7850), 4000], [point(0, 0), undefined],
];
const spatial = [[], points.slice(0, 12), points.slice(0, 13), points].map(items => {
  const index = new SpatialBuckets(items);
  return {
    items,
    queries: queries.map(([center, radius], query) => {
      const visited = [];
      const accept = item => query % 2 === 0 ? item.id % 4 !== 0 : item.id % 4 === 0;
      const found = radius === undefined ? undefined : index.any(center, radius, item => {
        visited.push(item.id);
        return accept(item) && item.id >= 4;
      });
      return {
        center, radius, query, visited, found,
        near: radius === undefined ? undefined : index.near(center, radius).map(item => item.id),
        nearest: index.nearest(center, accept, radius ?? Infinity, (a, b) => a.id < b.id)?.id,
      };
    }),
  };
});

const eyeTypes = [
  { id: 'static', visionRadiusTiles: 11, kind: 'building', tags: [] },
  { id: 'mobile', visionRadiusTiles: 5, kind: 'unit', tags: [], locomotion: {} },
  { id: 'herd', visionRadiusTiles: 2, kind: 'gaia', tags: ['herdable'] },
  { id: 'tiny', visionRadiusTiles: 1, kind: 'unit', tags: [], locomotion: {} },
  { id: 'wide', visionRadiusTiles: 35, kind: 'building', tags: [] },
];
const defs = new Map([...entities, ...eyeTypes.map(d => [d.id, d])]);
const ownEntities = [
  { id: 1, defId: 'static', x: 32500, y: 22500 },
  { id: 2, defId: 'mobile', x: 6000, y: 18999 },
  { id: 3, defId: 'herd', x: 73999, y: 1500 },
  { id: 4, defId: 'tiny', x: 59500, y: 5950 },
  { id: 5, defId: 'wide', x: 1500, y: 3500, action: 'dead' },
];
const sight = new SightGrid();
const probes = Array.from({ length: width * height }, (_, i) =>
  point(i % width * 1000 + 500, Math.floor(i / width) * 1000 + 500));
probes.push(point(-1, 0), point(0, -1), point(width * 1000, 0), point(0, height * 1000));
const raster = [0, 1, 2, 3, 8].map(tick => {
  const own = tick === 8 ? [{ ...ownEntities[4], action: 'idle' }] : ownEntities;
  sight.observe({ tick, mapWidth: width, mapHeight: height, ownEntities: own }, defs);
  const eyes = own.filter(e => e.action !== 'dead').map(e => ({
    position: point(e.x, e.y), radiusTiles: defs.get(e.defId).visionRadiusTiles,
    mobile: !!defs.get(e.defId).locomotion || defs.get(e.defId).tags.includes('herdable'),
  }));
  const encoded = probes.map(p => +sight.sees(p) + 2 * sight.seesInner(p) + 4 * sight.seesSector(p)).join('');
  return { tick, eyes, encoded };
});

const enemy = (id, defId, x, y, constructionProgress = 1) => ({
  id, defId, x, y, ownerId: 2, hp: 100, maxHp: 100, action: 'idle', constructionProgress,
});
const enemyForts = [
  enemy(101, 'watch_tower', 22500, 10500), enemy(102, 'castle', 59500, 24500),
  enemy(110, 'watch_tower', 33500, 3500, 0.8), enemy(111, 'watch_tower', 6000, 5500, 0.79),
];
const memory = new ScoutMemory(), localSight = new SightGrid();
const pairs = [
  [point(500, 500), point(27500, 25000)],
  [point(17500, 10500), point(12500, 10500)],
  [point(17500, 10500), point(22300, 10500)],
  [point(17500, 10500), point(17500, 10500)],
  [point(0, 0), point(33500, 23500)],
  [point(0, 0), point(33500, 23500), 101],
  [point(-3000, -3300), point(56000, 25000), 102],
  [point(9000, 8000), point(9400, 8000), 101],
  [point(17500, 10500), point(22300, 10500), 101],
];
const scout = [
  { tick: 1, own: ownEntities, visibleEnemies: enemyForts, from: point(4500, 4500) },
  { tick: 2, own: ownEntities, visibleEnemies: [enemyForts[0]], from: point(7900, 6000) },
  { tick: 71, own: [{ ...ownEntities[0], x: 59500, y: 24500 }], visibleEnemies: [enemyForts[0]], from: point(22800, 9000) },
  { tick: 1551, own: [{ ...ownEntities[1], x: 28000, y: 6500 }], visibleEnemies: [enemyForts[2]], from: point(27500, 18500) },
  { tick: 7200, own: [], visibleEnemies: [enemyForts[1]], from: point(18000, 14000) },
].map(({ tick, own, visibleEnemies, from }) => {
  const view = { tick, playerId: 1, mapWidth: width, mapHeight: height, ownEntities: own, visibleEnemies };
  localSight.observe(view, defs);
  memory.observe(view, defs, defs, localSight);
  const origin = point(2500, 2500);
  const frontier = memory.frontier(view, from, origin);
  if (frontier) memory.recordDestination(frontier.sector, tick);
  const eyes = own.filter(e => e.action !== 'dead').map(e => ({
    position: point(e.x, e.y), radiusTiles: defs.get(e.defId).visionRadiusTiles,
    mobile: !!defs.get(e.defId).locomotion || defs.get(e.defId).tags.includes('herdable'),
  }));
  return {
    tick, eyes, from, origin, frontier, forts: [...memory.fortifications],
    paths: pairs.map(([from, to, breach]) => ({ from, to, breach, safe: memory.safeLeg(from, to, breach) })),
    posts: enemyForts.map(fort => ({ objective: point(fort.x, fort.y), post: memory.observationPost(view, from, fort) })),
  };
});

writeFileSync(new URL('./geometry.json', import.meta.url),
  JSON.stringify({ width, height, spatial, raster, scout }, null, 2) + '\n');
