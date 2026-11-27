export const mapPropGenerator = 'gen_m10_map_landmarks.py';
export const mapPropSpecs = new Map<string, { footprint: [number, number]; hardLimit: number }>([
  ['prop_waystone_milestone', { footprint: [.42, .42], hardLimit: 900 }],
  ['prop_ancient_ruins',      { footprint: [1.35, 1.15], hardLimit: 1600 }],
  ['prop_cliff_outcrop',      { footprint: [1.45, 1.10], hardLimit: 1100 }],
  ['prop_hedgerow_bush',      { footprint: [1.25, .95], hardLimit: 1200 }],
  ['prop_stone_arch_bridge',  { footprint: [2.60, 1.65], hardLimit: 2200 }],
]);

// Cosmetic villagers share the command-card portrait of their simulation entity.
export function portraitId(id: string): string {
  return id === 'villager_female' ? 'villager' : id;
}

export function iconPath(id: string): string {
  id = portraitId(id);
  return mapPropSpecs.has(id) ? `icons/props/${id}.png` : `icons/${id}.png`;
}
