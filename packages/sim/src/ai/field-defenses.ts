import { AGE_ORDER, GAIA_PLAYER_ID, MILLI_TILE, type EntityDef, type ResourceBundle,
  type TurretUpgradeDef, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import { distMilli, normalizeMilli } from '@empire/math';
import { resourceKeys, type AIFrame } from './ai-context.js';
import type { BasePlanner } from './base-planner.js';

const finished = (e: VisibleEntityView) => (e.constructionProgress ?? 1) >= 1 && e.action !== 'dead';
const sq = (a: Vec2i, b: Vec2i) => (a.x - b.x) ** 2 + (a.y - b.y) ** 2;

function spareFunds(frame: AIFrame, cost: ResourceBundle, woodFloor: number, age?: ResourceBundle): boolean {
  return resourceKeys.every(k => !cost[k] || frame.budget.funds[k] >= cost[k] + (age?.[k] ?? 0) +
    (k === 'wood' ? woodFloor : 0));
}

interface Threat {
  unit: VisibleEntityView;
  range: number;
  siege: boolean;
  mounted: boolean;
}

function threats(frame: AIFrame): Threat[] {
  const result: Threat[] = [];
  for (const unit of frame.view.visibleEnemies) {
    if (unit.ownerId === GAIA_PLAYER_ID || unit.hp <= 0 || unit.action === 'dead') continue;
    const def = frame.enemyDefs.get(unit.defId);
    if (def?.kind !== 'unit' || def.gatherer || !def.combat?.weapons.length) continue;
    result.push({
      unit, range: Math.max(...def.combat.weapons.map(w => w.maxRangeMilli)),
      siege: def.tags.includes('siege'),
      mounted: (def.tags.includes('cavalry') || def.tags.includes('camel')) &&
        (!def.tags.includes('scout') || unit.action === 'attacking'),
    });
  }
  return result;
}

function turretValue(upgrade: TurretUpgradeDef, counts: { close: number; siege: number; ranged: number },
  imperial: boolean, strongpoint: boolean): number {
  const w = upgrade.weapon;
  const closeSupport = w.maxRangeMilli <= 5000 && w.splashRadiusMilli > 0;
  const heavyBattery = (w.damageByClass.building ?? 0) >= 30 && w.maxRangeMilli >= 8000;
  const antiSiege = (w.damageByClass.siege ?? 0) >= 20 && w.maxRangeMilli >= 8000;
  if (closeSupport) return counts.close ? 70 + counts.close * 28 : 0;
  if (heavyBattery) return imperial && strongpoint ? 100 + counts.siege * 55 + counts.ranged * 35 : 0;
  if (antiSiege) return counts.siege * 55 + counts.ranged * 30;
  return counts.close + counts.siege + counts.ranged > 0 ? 20 : 0;
}

export class FieldDefenses {
  private next = 0;
  private readonly attemptedTurrets = new Map<number, number>();

  run(frame: AIFrame, upgrades: Iterable<TurretUpgradeDef>, base: BasePlanner, ageCost?: ResourceBundle): void {
    const { view, budget } = frame;
    if (!frame.rules.microDepth || view.age === 'dark' || view.tick < this.next) return;
    if (budget.funds.wood < 200 && budget.funds.gold < 100) return;
    if (!view.visibleEnemies.length && view.age !== 'imperial') return;
    // A 48-tick minimum gives an approximately 50–60 tick interval at most AI cadences.
    this.next = view.tick + 48;
    const visible = threats(frame);
    if (visible.length || view.age === 'imperial') this.turret(frame, upgrades, visible, ageCost);
    if (visible.length && frame.workers.length) this.stakes(frame, base, visible, ageCost);
  }

  private turret(frame: AIFrame, upgrades: Iterable<TurretUpgradeDef>, visible: readonly Threat[], ageCost?: ResourceBundle): void {
    const { view, budget, home, own } = frame;
    const age = AGE_ORDER.indexOf(view.age);
    const stoneFloor = visible.length ? 0 : 300;
    const candidates = [...upgrades].filter(u =>
      AGE_ORDER.indexOf(u.minAge) <= age && spareFunds(frame, u.cost, 150, ageCost) &&
      (!u.cost.stone || budget.funds.stone >= u.cost.stone + stoneFloor));
    if (!candidates.length) return;
    for (const [id, until] of this.attemptedTurrets) if (until <= view.tick) this.attemptedTurrets.delete(id);
    let best: { at: VisibleEntityView; upgrade: TurretUpgradeDef; value: number } | undefined;
    for (const at of own) {
      if (!finished(at) || at.turretUpgrade || at.pendingTurretUpgrade || this.attemptedTurrets.has(at.id) ||
          !budget.available(at.id)) continue;
      const def = frame.defs.get(at.defId);
      if (!def || def.kind !== 'building') continue;
      const eligible = candidates.filter(u => u.applicableTags.some(t => def.tags.includes(t)));
      if (!eligible.length) continue;
      let close = 0, siege = 0, ranged = 0, nearby = 0;
      for (const foe of visible) {
        const distance = sq(at, foe.unit);
        if (distance > 14_000 ** 2) continue;
        nearby++;
        if (foe.siege) siege++;
        if (foe.range >= 4000) ranged++;
        if (distance <= 6500 ** 2 && foe.range < 4000) close++;
      }
      const strongpoint = def.tags.includes('castle') ||
        (def.tags.includes('tower') && (nearby > 0 ||
          (home !== undefined && sq(at, home) >= 8500 ** 2 && sq(at, home) <= 20_000 ** 2)));
      for (const upgrade of eligible) {
        const value = turretValue(upgrade, { close, siege, ranged }, view.age === 'imperial', strongpoint);
        if (value <= 0) continue;
        const hold = value + (def.tags.includes('castle') ? 10 : 0);
        if (!best || hold > best.value ||
            (hold === best.value && (at.id < best.at.id || (at.id === best.at.id && upgrade.id < best.upgrade.id)))) {
          best = { at, upgrade, value: hold };
        }
      }
    }
    if (!best) return;
    if (budget.issue({ type: 'upgrade_turret', playerId: view.playerId, buildingId: best.at.id, turretId: best.upgrade.id },
      best.upgrade.cost)) this.attemptedTurrets.set(best.at.id, view.tick + Math.max(240, best.upgrade.researchTicks));
  }

  private stakes(frame: AIFrame, base: BasePlanner, visible: readonly Threat[], ageCost?: ResourceBundle): void {
    const mounted = visible.filter(e => e.mounted);
    if (!mounted.length) return;
    const trap = frame.buildings.find(def => def.kind === 'building' && def.footprint.shape === 'grid' &&
      def.tags.includes('stakes') && !frame.disabled.has(def.id));
    if (!trap?.cost || !spareFunds(frame, trap.cost, 200, ageCost)) return;
    const placed = frame.own.filter(e => e.action !== 'dead' && frame.defs.get(e.defId)?.tags.includes('stakes'));
    if (placed.length >= 4) return;
    let line: { at: VisibleEntityView; def: EntityDef; threat: VisibleEntityView; score: number } | undefined;
    for (const at of frame.own) {
      if (!finished(at)) continue;
      const def = frame.defs.get(at.defId);
      if (!def || def.kind !== 'building' || def.tags.includes('stakes') ||
          (!def.tags.includes('defense') && !def.dropOffResources?.length)) continue;
      if (placed.filter(e => sq(at, e) <= 6500 ** 2).length >= 3) continue;
      for (const foe of mounted) {
        const distance = sq(at, foe.unit);
        if (distance < 4200 ** 2 || distance > 13_000 ** 2) continue;
        const priority = distance - (def.tags.includes('defense') ? 3000 ** 2 : 0);
        if (!line || priority < line.score) line = { at, def, threat: foe.unit, score: priority };
      }
    }
    if (!line) return;
    const { at, def, threat } = line;
    const bearing = normalizeMilli(threat.x - at.x, threat.y - at.y);
    const depth = Math.max(def.footprint.tilesX ?? 1, def.footprint.tilesY ?? 1);
    const ahead = Math.min(depth * 500 + 2300, distMilli(at.x, at.y, threat.x, threat.y) - 2500);
    const positions: Vec2i[] = [];
    // A line across the approach has overlapping slowing zones without obstructing our exit.
    for (const offset of [0, -1500, 1500, -3000, 3000]) {
      const point = {
        x: at.x + Math.trunc((bearing.x * ahead - bearing.y * offset) / MILLI_TILE),
        y: at.y + Math.trunc((bearing.y * ahead + bearing.x * offset) / MILLI_TILE),
      };
      if (visible.some(e => sq(point, e.unit) < Math.max(2400, e.range + 1000) ** 2)) continue;
      positions.push(point);
    }
    if (positions.length) base.buildTrap(frame, trap, positions);
  }
}
