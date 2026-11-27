import { GAIA_PLAYER_ID, type EntityDef, type PlayerView, type VisibleEntityView } from '@empire/contracts';
import { milliToTile } from '@empire/math';

/** PlayerView reports gatherables on explored tiles. A mobile animal must be
 * seen now; a stationary deposit can only be remembered as last observed. */
export class ResourceMemory {
  private readonly deposits = new Map<number, VisibleEntityView>();

  observe(view: PlayerView, defs: ReadonlyMap<string, EntityDef>): VisibleEntityView[] {
    const ownIds = new Set(view.ownEntities.map(e => e.id));
    const eyes = view.ownEntities.flatMap(e => {
      const d = defs.get(e.defId);
      if (!d || d.visionRadiusTiles <= 0 || e.action === 'dead') return [];
      // The engine initializes sight at tick zero and refreshes after every even
      // simulation step. On intervening views a mobile eye may have crossed a tile edge.
      const staleGrid = view.tick > 0 && view.tick % 2 === 0;
      const mobile = d.locomotion || d.tags.includes('herdable');
      const radius = d.visionRadiusTiles - (staleGrid && mobile ? 2 : 0);
      return radius < 0 ? [] : [{ x: milliToTile(e.x), y: milliToTile(e.y), radiusSq: radius ** 2 }];
    });
    const observed = (e: VisibleEntityView): boolean => {
      const x = milliToTile(e.x), y = milliToTile(e.y);
      return eyes.some(eye => (x - eye.x) ** 2 + (y - eye.y) ** 2 <= eye.radiusSq);
    };
    const current = new Map<number, VisibleEntityView>();
    for (const e of view.visibleResources) {
      if (ownIds.has(e.id)) continue;
      const d = defs.get(e.defId);
      if (d?.wildlifeBehavior && !observed(e)) continue;
      if (e.ownerId !== GAIA_PLAYER_ID || !d?.resourceNode) {
        current.set(e.id, e);
        continue;
      }
      if (!observed(e) || (e.resourceRemaining ?? 0) <= 0) continue;
      current.set(e.id, e);
      if (!d.locomotion && !d.wildlifeBehavior && !d.tags.some(t => t === 'herdable' || t === 'huntable')) this.deposits.set(e.id, { ...e });
    }
    for (const [id, last] of this.deposits) {
      if (current.has(id)) continue;
      if (ownIds.has(id) || observed(last)) this.deposits.delete(id);
      else current.set(id, { ...last });
    }
    return [...current.values()].sort((a, b) => a.id - b.id);
  }
}
