import type { EntityDef, Vec2i, VisibleEntityView } from '@empire/contracts';
import { distMilli, normalizeMilli } from '@empire/math';
import { resourceInterests, type AIFrame } from './ai-context.js';
import type { BasePlanner } from './base-planner.js';
import type { BattleOrders } from './combined-arms.js';
import type { ScoutMemory } from './scout-memory.js';
import type { Posture } from './strategic-posture.js';

type Unit = VisibleEntityView;
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;
const dist = (a: Vec2i, b: Vec2i) => distMilli(a.x, a.y, b.x, b.y);
const nearest = (from: Vec2i) => (a: Unit, b: Unit) => sq(from, a) - sq(from, b) || a.id - b.id;

function canBuild(frame: AIFrame, soldier: Unit, building: EntityDef): boolean {
  const def = frame.defs.get(soldier.defId)!;
  return !!(def.canBuildTags?.some(t => building.tags.includes(t)) || frame.civHooks?.some(({ event, params }) =>
    event === 'onMatchStart' && typeof params.fieldBuilderTag === 'string' && def.tags.includes(params.fieldBuilderTag) &&
    Array.isArray(params.fieldBuildableTags) && params.fieldBuildableTags.some(t => building.tags.includes(t))));
}

/** After the home defense orders, use a safe foothold to shorten the next reinforcement trip. */
export function layFieldworks(frame: AIFrame, memory: ScoutMemory, posture: Posture, base: BasePlanner,
  reservedWood: () => number): void {
  const { home, view, budget } = frame;
  if (!home || !frame.profile || frame.profile.forwardBuildBias < 60 || posture === 'defend' ||
      view.age === 'dark' || frame.workers.length < 12 || budget.funds.wood < 200) return;
  budget.hold(frame.army.filter(u => u.action === 'building').map(u => u.id));
  const fronts = memory.campaignContacts.filter(e => !e.vacated && (frame.enemyDefs.get(e.defId)?.kind === 'building' ||
    view.tick - e.lastSeenTick < 360));
  if (!fronts.length || view.population + 1 >= view.populationCap) return;
  const eligible = frame.army.filter(u => (u.action === 'idle' || u.action === 'moving') && u.hp * 4 >= u.maxHp * 3 &&
    sq(u, home) >= 8000 ** 2 && budget.available(u.id) && fronts.some(e => sq(u, e) < sq(home, e)) &&
    !view.visibleEnemies.some(e => {
      const def = frame.enemyDefs.get(e.defId);
      return !def?.gatherer && def?.combat?.weapons.some(w => sq(e, u) < Math.max(5500, w.maxRangeMilli + 1800) ** 2);
    }));
  if (!eligible.length) return;
  const yard = (d: EntityDef) => !!d.production?.trainableIds.some(id => !frame.disabled.has(id) &&
    frame.defs.get(id)?.tags.includes('military'));
  const field = frame.own.filter(e => frame.defs.get(e.defId)?.kind === 'building' && sq(e, home) >= 7000 ** 2);
  if (field.some(e => (e.constructionProgress ?? 1) < 1)) return;
  const yards = field.filter(e => yard(frame.defs.get(e.defId)!)).length;
  const towers = field.filter(e => {
    const d = frame.defs.get(e.defId)!;
    return !yard(d) && (d.tags.includes('defense') || eligible.some(u => canBuild(frame, u, d)));
  }).length;
  const farm = frame.buildings.find(d => d.resourceNode?.isFarm);
  const shortFood = budget.funds.food < 4 * (frame.defs.get(frame.workers[0]!.defId)?.cost?.food ?? 0);
  const wood = 200 + reservedWood() + (shortFood ? farm?.cost?.wood ?? 0 : 0);
  const projects = frame.buildings.filter(b => b.cost && budget.funds.wood >= wood + b.cost.wood &&
    budget.canAfford(b.cost) && (yard(b) ? yards < 2 : towers < 2) && eligible.some(u => canBuild(frame, u, b)));
  const nearestEnemy = [...fronts].sort(nearest(home))[0]!;
  eligible.sort(nearest(nearestEnemy));
  // First establish a production base, then add sight or defense. Do not repeat either
  // role simply because the formation moved from one side of its new barracks to the other.
  projects.sort((a, b) => Number(yard(b)) - Number(yard(a)) || a.buildTicks - b.buildTicks || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  for (const def of projects) {
    const crew = eligible.filter(u => canBuild(frame, u, def));
    const lead = crew[0]!;
    if (frame.own.some(e => sq(e, lead) < 8500 ** 2 && sq(e, home) >= 7000 ** 2 &&
      (e.defId === def.id || (yard(def) && yard(frame.defs.get(e.defId)!))))) continue;
    if (base.build(frame, def, lead, false, crew)) return;
  }
}

interface Obstacle extends Vec2i { radius: number }

function clips(from: Vec2i, to: Vec2i, block: Obstacle): boolean {
  const dx = to.x - from.x, dy = to.y - from.y;
  const dot = (block.x - from.x) * dx + (block.y - from.y) * dy;
  if (dot <= 0 && sq(from, block) < block.radius ** 2) return false;
  const along = Math.max(0, Math.min(1000, Math.trunc(1000 * dot / Math.max(1, dx * dx + dy * dy))));
  return sq(block, { x: from.x + Math.trunc(dx * along / 1000), y: from.y + Math.trunc(dy * along / 1000) }) < block.radius ** 2;
}

/** Pick a two-leg ride around a scouted wall, spear screen or tower. The pathfinder
 * deals with terrain; an AI only knows static obstacles it or its scout has seen. */
function raidLeg(frame: AIFrame, start: Unit, target: Unit, blocks: Obstacle[]): Vec2i | undefined {
  const clear = (from: Vec2i, to: Vec2i) => frame.safeLeg(from, to) && !blocks.some(b => clips(from, to, b));
  if (clear(start, target)) return target;
  const crossed = blocks.filter(b => clips(start, target, b));
  if (!crossed.length || crossed.some(b => sq(target, b) < b.radius ** 2)) return;
  const dir = normalizeMilli(target.x - start.x, target.y - start.y);
  let best: Vec2i | undefined, shortest = Infinity;
  for (const block of crossed) for (const extra of [1800, 4200, 7400]) for (const sign of [-1, 1]) {
    const width = (block.radius + extra) * sign;
    const p = { x: block.x - Math.trunc(dir.y * width / 1000), y: block.y + Math.trunc(dir.x * width / 1000) };
    if (p.x < 500 || p.x > frame.view.mapWidth * 1000 - 500 || p.y < 500 || p.y > frame.view.mapHeight * 1000 - 500 ||
      !clear(start, p) || !clear(p, target)) continue;
    const length = dist(start, p) + dist(p, target);
    if (length < shortest) { shortest = length; best = p; }
  }
  return best;
}

function harass(frame: AIFrame, memory: ScoutMemory, orders: BattleOrders): void {
  const prey = memory.campaignContacts.filter(e => {
    const def = frame.enemyDefs.get(e.defId);
    return !e.vacated && frame.view.tick - e.lastSeenTick < 360 && (def?.gatherer || def?.tags.includes('trade'));
  });
  if (!prey.length) return;
  const riders = frame.army.filter(u => frame.defs.get(u.defId)?.tags.includes('cavalry') && frame.budget.available(u.id) &&
    u.hp * 3 >= u.maxHp * 2 && u.action !== 'building');
  const minimum = frame.workers.length ? 4 : 2;
  if (riders.length < minimum) return;
  const blocks: Obstacle[] = [...memory.fortifications];
  for (const e of memory.contacts) {
    const d = frame.enemyDefs.get(e.defId);
    if (!e.vacated && d?.tags.includes('wall')) blocks.push({ x: e.x, y: e.y,
      radius: 800 + 700 * Math.max(d.footprint.tilesX ?? 1, d.footprint.tilesY ?? 1) });
  }
  for (const e of frame.view.visibleEnemies) if (frame.enemyDefs.get(e.defId)?.tags.includes('anti_cavalry')) {
    blocks.push({ x: e.x, y: e.y, radius: 3000 });
  }
  for (const target of prey.sort(nearest(riders[0]!))) {
    const lead = [...riders].sort(nearest(target))[0]!;
    const point = raidLeg(frame, lead, target, blocks);
    if (!point) continue;
    const squad = riders.filter(u => sq(lead, u) <= 4500 ** 2 && frame.safeLeg(u, point) &&
      !blocks.some(b => clips(u, point, b))).sort(nearest(lead)).slice(0, 5);
    if (squad.length < minimum) continue;
    const seen = point === target && frame.view.visibleEnemies.find(e => e.id === target.id);
    if (seen && sq(lead, seen) <= 8200 ** 2) orders.focus(squad, seen);
    else orders.move(squad, 'raid-route-' + target.id + (point === target ? '-approach' : '-bypass'),
      point, 'flank', 60);
    frame.budget.hold(squad.map(u => u.id));
    return;
  }
}

/** Fast foot troops cover the conversion/capture party instead of mustering at home. */
function guardMonk(frame: AIFrame, orders: BattleOrders): void {
  const monks = frame.own.filter(u => frame.defs.get(u.defId)?.tags.includes('monk'));
  const sites = [...(frame.view.visibleObjectives ?? []), ...resourceInterests(frame, 'sacred')].filter(s =>
    s.ownerId !== frame.view.playerId && frame.enemyDefs.get(s.defId)?.tags.some(t => t === 'sacred_site' || t === 'relic'));
  if (!monks.length || !sites.length) return;
  const monk = monks.find(m => m.action === 'moving' || m.action === 'gathering') ?? monks[0]!;
  const site = sites.filter(s => frame.safeLeg(monk, s)).sort(nearest(monk))[0];
  if (!site) return;
  const guards = frame.army.filter(u => frame.budget.available(u.id) && frame.defs.get(u.defId)?.tags.includes('infantry') &&
    u.hp * 2 >= u.maxHp && sq(u, monk) <= 10_000 ** 2).sort(nearest(monk)).slice(0, 2);
  if (!guards.length) return;
  const pursuer = frame.view.visibleEnemies.filter(e => {
    const def = frame.enemyDefs.get(e.defId);
    return def?.kind === 'unit' && def.combat && !def.gatherer && sq(monk, e) <= 4500 ** 2 &&
      guards.every(guard => frame.safeLeg(guard, e));
  }).sort(nearest(monk))[0];
  if (pursuer) {
    orders.focus(guards, pursuer);
    frame.budget.hold(guards.map(u => u.id));
    return;
  }
  const dir = normalizeMilli(site.x - monk.x, site.y - monk.y);
  const step = Math.min(2000, dist(monk, site));
  const goal = { x: monk.x + Math.trunc(dir.x * step / 1000), y: monk.y + Math.trunc(dir.y * step / 1000) };
  const mobile = guards.filter(u => sq(u, goal) > 1500 ** 2 && frame.safeLeg(u, goal));
  if (mobile.length) orders.move(mobile, 'sacred-escort-' + monk.id, goal, 'line', 40);
  frame.budget.hold(guards.map(u => u.id));
}

/** An unsupported raiding cavalry group can ride past a walled town; it cannot besiege it. */
export function attackableOnRaid(frame: AIFrame, group: Unit[], mainPush = false): (enemy: Unit) => boolean {
  if (mainPush || group.length >= 10 || (frame.profile?.raidHarassWeight ?? 0) < 70 ||
      !group.every(u => frame.defs.get(u.defId)?.tags.includes('cavalry'))) return () => true;
  return enemy => {
    const d = frame.enemyDefs.get(enemy.defId);
    return d?.kind !== 'building' || (!d.combat && !d.tags.includes('wall'));
  };
}

export function deployFieldParties(frame: AIFrame, memory: ScoutMemory, posture: Posture, orders: BattleOrders): void {
  if (!frame.profile || posture === 'defend') return;
  if (frame.profile.preferredUnitTags.includes('monk') && posture === 'sacred') guardMonk(frame, orders);
  if (frame.profile.raidHarassWeight >= 70) harass(frame, memory, orders);
}
