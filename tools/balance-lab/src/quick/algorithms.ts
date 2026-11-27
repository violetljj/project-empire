import { MILLI_TILE, type MapDocument, type MapEntityPlacement } from '../../../../packages/contracts/src/index.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../../packages/data/src/index.js';
import { StarterAIController } from '../../../../packages/sim/src/ai/starter-ai.js';
import { SimEngine } from '../../../../packages/sim/src/engine.js';
import type { QuickCase } from './types.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);

function field(placements: MapEntityPlacement[], seats: number): SimEngine {
  const width = 48;
  const map: MapDocument = {
    formatVersion: 1, id: 'quick-field', name: '算法快验', templateId: 'open_plains',
    seed: 41, width, height: width, terrain: Array(width * width).fill('grass'),
    elevation: Array(width * width).fill(1), playerStarts: [], placements, triggers: [],
  };
  return new SimEngine(registry, {
    seed: map.seed, map,
    players: Array.from({ length: seats }, (_, playerId) => ({
      playerId, team: playerId, colorIndex: playerId, name: String(playerId), civId: 'aegis_kingdom', isAI: false,
    })),
  });
}

export function runNav(): QuickCase[] {
  const sim = field([], 1);
  // The gate is off the direct line. Every route to the target must pass through it.
  const wallX = 16, gateY = 19, gateWidth = 2;
  sim.nav.stampObstacle(wallX, 0, 1, gateY, 1);
  sim.nav.stampObstacle(wallX, gateY + gateWidth, 1, sim.map.height - gateY - gateWidth, 1);
  const units = Array.from({ length: 12 }, (_, i) =>
    sim.spawnEntityAtTile('spearman', 0, 6 + i % 4, 12 + Math.floor(i / 4), true));
  const target = { x: 25_500, y: 13_500 };
  const crossed = new Set<number>();
  const inWall = new Set<number>();
  const arrived = () => units.filter(u =>
    u.action === 'idle' && (u.x - target.x) ** 2 + (u.y - target.y) ** 2 <= (4 * MILLI_TILE) ** 2).length;
  const order = { type: 'move' as const, playerId: 0, entityIds: units.map(u => u.id), target };
  do {
    sim.step(sim.tick === 0 ? [order] : []);
    for (const u of units) {
      if (Math.floor(u.x / MILLI_TILE) !== wallX) continue;
      const tileY = Math.floor(u.y / MILLI_TILE);
      if (tileY >= gateY && tileY < gateY + gateWidth) crossed.add(u.id);
      else inWall.add(u.id);
    }
  } while (sim.tick < 900 && arrived() !== units.length);
  const arrivedUnits = arrived();
  const failures: string[] = [];
  if (crossed.size !== units.length) failures.push(`穿过门洞 ${crossed.size}/${units.length} 人`);
  if (inWall.size) failures.push(`${inWall.size} 人进入墙体`);
  if (arrivedUnits !== units.length) failures.push(`到达目标并停稳 ${arrivedUnits}/${units.length} 人`);
  return [{
    id: 'nav.offset-gate', metrics: { units: units.length, crossed: crossed.size, arrived: arrivedUnits, inWall: inWall.size, ticks: sim.tick },
    failures,
  }];
}

function deployment(defId: string, ownerId: number, tileX: number, tileY: number): MapEntityPlacement {
  return { defId, ownerId, tileX, tileY, facingMilliDeg: 0 };
}

function recruitment(spearX: number) {
  const sim = field([
    deployment('town_center', 0, 8, 13), deployment('chapter_house', 0, 14, 15),
    deployment('archery_range', 0, 6, 8), deployment('house', 0, 5, 15),
    deployment('town_center', 1, 40, 38),
    ...Array.from({ length: 4 }, (_, i) => deployment('knight', 0, 11 + i, 12)),
    ...Array.from({ length: 4 }, (_, i) => deployment('spearman', 1, spearX, 11 + i)),
  ], 2);
  sim.step([{ type: 'debug_set_age', playerId: 0, age: 'castle' }]);
  const owner = sim.players.get(0)!;
  owner.resources = { food: 120, wood: 80, gold: 115, stone: 0 };
  // Reach the first normal grandmaster decision tick with identical domestic state in both runs.
  const ai = new StarterAIController('grandmaster', registry);
  while (sim.tick < 120 && !ai.shouldDecide(sim.tick, 0)) sim.step();
  const decisionTick = sim.tick;
  const visibleSpears = sim.getPlayerView(0).visibleEnemies.filter(e => e.defId === 'spearman').length;
  sim.setAIController(0, ai);
  sim.step();
  const queued = [...sim.entities.values()].filter(e => e.ownerId === 0)
    .flatMap(e => e.productionQueue.filter(q => q.kind === 'unit').map(q => registry.getEntity(q.id)));
  return {
    decisionTick, visibleSpears,
    cavalry: queued.filter(def => def.tags.includes('cavalry')).length,
    ranged: queued.filter(def => def.tags.includes('ranged')).length,
  };
}

export function runAi(): QuickCase[] {
  const hidden = recruitment(38);
  const visible = recruitment(17);
  const failures: string[] = [];
  if (hidden.visibleSpears !== 0 || visible.visibleSpears !== 4) failures.push('两局应分别观察到 0、4 名敌方长枪兵');
  if (!hidden.cavalry) failures.push('未见枪阵时没有骑兵进训练队列');
  if (!visible.ranged || visible.cavalry) failures.push('看见枪阵后没有从骑兵增援转为远程增援');
  return [{
    id: 'ai.scouted-counter', metrics: {
      decisionTick: visible.decisionTick,
      hiddenSpearsSeen: hidden.visibleSpears, exposedSpearsSeen: visible.visibleSpears,
      hiddenCavalryQueued: hidden.cavalry, exposedCavalryQueued: visible.cavalry, exposedRangedQueued: visible.ranged,
    }, failures,
  }];
}
