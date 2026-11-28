import type { AgeId, ArchStyleId, ModelAssetEntry, RenderSnapshot } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';

export type OpeningSnapshot = Pick<RenderSnapshot, 'entities' | 'fogGrid' | 'mapWidth'> & Partial<Pick<RenderSnapshot, 'players'>>;
export type OpeningRegistry = Pick<ContentRegistry, 'entities'> & Partial<Pick<ContentRegistry, 'civilizations'>>;

/** Include a bounded cross-section of each participant's actual roster, also for a Dark Age start. */
export function openingRoster(registry: OpeningRegistry | undefined, initial: OpeningSnapshot | undefined,
  resolve: (key: string, style: ArchStyleId, age: AgeId) => ModelAssetEntry | undefined): Set<string> {
  const ids = new Set<string>();
  const seats = new Set<string>();
  const uniqueUnits = new Set<string>();
  for (const civ of registry?.civilizations?.values() ?? []) {
    uniqueUnits.add(civ.uniqueUnitId);
    for (const id of civ.extraUniqueUnitIds ?? []) uniqueUnits.add(id);
  }
  for (const player of initial?.players ?? []) {
    const civ = registry?.civilizations?.get(player.civId);
    if (!registry || !civ || seats.has(civ.id + '/' + player.age)) continue;
    seats.add(civ.id + '/' + player.age);
    const add = (key: string, age = player.age) => {
      const entry = resolve(key, civ.archStyle, age);
      if (entry) ids.add(entry.id);
      return entry !== undefined;
    };
    for (const start of civ.startingUnits) add(start.defId);
    add(civ.uniqueUnitId);
    if (civ.uniqueBuildingId) add(civ.uniqueBuildingId);
    for (const key of civ.extraUniqueUnitIds ?? []) {
      if (registry.entities.get(key)?.tags.includes('ship')) add(key);
    }
    // Trainable representatives cover rigged infantry, horses, siege carriages and ships.
    // Follow civilization replacement/disable rules and stop after one model per role.
    const roles = new Set(['infantry', 'archer', 'cavalry', 'siege', 'ship']);
    for (const producer of registry.entities.values()) {
      if (!producer.production || civ.disabledEntityIds.includes(producer.id)) continue;
      if (producer.production.canAdvanceAge) {
        add(producer.id, 'castle');
        add(producer.id, 'imperial');
      }
      for (const generic of producer.production.trainableIds) {
        const key = civ.replacesEntities[generic] ?? generic;
        if (civ.disabledEntityIds.includes(key) || (uniqueUnits.has(key) &&
            key !== civ.uniqueUnitId && !civ.extraUniqueUnitIds?.includes(key))) continue;
        const unit = registry.entities.get(key);
        if (!unit?.tags.includes('military') || unit.tags.includes('demolisher')) continue;
        const role = unit.tags.find(tag => roles.has(tag));
        if (role && add(key, unit.age)) roles.delete(role);
      }
    }
  }
  return ids;
}
