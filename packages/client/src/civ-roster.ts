import type { CivilizationDef } from '@empire/contracts';

export function uniqueBuildingsOf(civ: CivilizationDef): string[] {
  const ids = new Set<string>();
  if (civ.uniqueBuildingId) ids.add(civ.uniqueBuildingId);
  for (const id of civ.extraUniqueBuildingIds ?? []) ids.add(id);
  return [...ids];
}

export function uniqueUnitsOf(civ: CivilizationDef): string[] {
  return [...new Set([civ.uniqueUnitId, ...(civ.extraUniqueUnitIds ?? [])])];
}
