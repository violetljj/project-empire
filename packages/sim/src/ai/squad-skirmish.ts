import { SIM_TPS, type Vec2i, type VisibleEntityView } from '@empire/contracts';
import type { AIFrame } from './ai-context.js';
import { spatialFor } from './ai-spatial.js';
import type { BattleOrders } from './combined-arms.js';
import { away, center, ids, nearest, sq } from './unit-micro.js';

type Unit = VisibleEntityView;
interface Withdrawal {
  troops: readonly number[];
  point: Vec2i;
  until: number;
}

/** Share a firing and withdrawal window among nearby ranged units. */
export class SquadSkirmish {
  private withdrawal?: Withdrawal;

  run(frame: AIFrame, troops: readonly Unit[], orders: BattleOrders): void {
    const now = frame.view.tick;
    const spatial = spatialFor(frame);
    if (this.withdrawal) {
      const { troops: members, point, until } = this.withdrawal;
      const withdrawing = troops.filter(u => members.includes(u.id) && frame.budget.available(u.id));
      if (withdrawing.length && now < until && sq(center(withdrawing), point) > 1500 ** 2) {
        const inDanger = spatial.any('enemies', center(withdrawing), 6500, foe =>
          frame.enemyDefs.get(foe.defId)?.kind === 'unit' && !!frame.enemyDefs.get(foe.defId)?.combat);
        if (inDanger) {
          frame.budget.hold(ids(withdrawing));
          return;
        }
      }
      this.withdrawal = undefined;
    }

    const bows = troops.filter(u => frame.budget.available(u.id) && u.attackCooldownTicks !== undefined &&
      (frame.defs.get(u.defId)?.combat?.weapons[0]?.maxRangeMilli ?? 0) >= 3000);
    if (bows.length < 2) return;
    for (const bow of bows) {
      const range = frame.defs.get(bow.defId)!.combat!.weapons[0]!.maxRangeMilli;
      const pursuer = spatial.nearest('enemies', bow, foe => {
        const def = frame.enemyDefs.get(foe.defId);
        const weapon = def?.combat?.weapons[0];
        return def?.kind === 'unit' && !!weapon && weapon.maxRangeMilli + 1200 < range;
      }, range + 400);
      if (!pursuer) continue;
      const weapon = frame.enemyDefs.get(pursuer.defId)!.combat!.weapons[0]!;
      const reach = weapon.maxRangeMilli;
      const squad = bows.filter(u => sq(u, bow) <= 4300 ** 2 &&
        (frame.defs.get(u.defId)!.combat!.weapons[0]!.maxRangeMilli >= reach + 1200)).slice(0, 6);
      if (squad.length < 2) continue;
      const from = center(squad);
      const reloading = squad.filter(u => u.attackCooldownTicks! > 6).length;
      if (reloading * 2 >= squad.length && sq(from, pursuer) <= (reach + 2600) ** 2) {
        const screening = spatial.near('army', from, 6200).filter(u => {
          const d = frame.defs.get(u.defId);
          return d?.tags.includes('infantry') && (d.combat?.weapons[0]?.maxRangeMilli ?? Infinity) < 2200 &&
            sq(u, pursuer) < sq(from, pursuer) && u.hp * 2 >= u.maxHp;
        });
        const cover = nearest(from, screening);
        const fallback = away(frame, from, pursuer, 2700);
        const behind = cover && away(frame, cover, pursuer, Math.max(2600, reach + 1900));
        const point = behind && sq(behind, pursuer) > sq(from, pursuer) && frame.safeLeg(from, behind)
          ? behind : fallback;
        if (sq(point, pursuer) <= sq(from, pursuer) || !frame.safeLeg(from, point)) continue;
        if (orders.move(squad, 'squad-withdraw-' + pursuer.id, point, 'line', SIM_TPS)) {
          this.withdrawal = { troops: ids(squad), point, until: now + 3 * SIM_TPS };
          return;
        }
      }
      const ready = squad.filter(u => u.attackCooldownTicks === 0 &&
        sq(u, pursuer) <= frame.defs.get(u.defId)!.combat!.weapons[0]!.maxRangeMilli ** 2);
      if (ready.length) {
        orders.focus(ready, pursuer);
        // Preserve the ranged firing window even when these units already focus this pursuer.
        frame.budget.hold(ids(ready));
        return;
      }
    }
  }
}
