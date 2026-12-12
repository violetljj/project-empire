// Painted 4×4 plates for inspected subjects. Orders still use engravings: the
// portrait is a place or a person, the shorthand below a key is an action.
const PEOPLE = [
  'villager', 'villager_female', 'militia', 'spearman',
  'archer', 'knight', 'scout_cavalry', 'monk',
  'king', 'frost_berserker', 'nomad_horse_archer', 'ward_official',
  'steppe_herd_horse', 'steppe_herd_sheep', 'shield_swordsman', 'hospitaller_standard',
];
const PLACES = [
  'town_center', 'house', 'farm', 'oasis_well',
  'granary', 'mill', 'lumber_camp', 'mining_camp',
  'market', 'barracks', 'stable', 'archery_range',
  'castle', 'watch_tower', 'blacksmith', 'dock',
];

export function miniature(id, kind, engraving) {
  const building = kind === 'building';
  const index = (building ? PLACES : PEOPLE).indexOf(id);
  if (index < 0) return engraving;
  const x = (index % 4) * 100 / 3, y = Math.floor(index / 4) * 100 / 3;
  // Keep an engraving under the painting, including during decode and on
  // missing images. Clip off the shared edge between adjacent cells in CSS.
  return `<span class="miniature ${building ? 'place' : 'person'}" aria-hidden="true"
    style="--plate-x:${x}%;--plate-y:${y}%">${engraving}</span>`;
}

const REALMS = [
  'random', 'aegis_kingdom', 'steppe_khanate',
  'xuanyao_dynasty', 'frostwolf_jarldom', 'solaris_dominion',
  'crescent_sultanate', 'aurelian_empire', 'ironforge_guild',
];

// Use the same skyline in the lobby and in the research folio. Never infer
// culture from a seat number, catalog order or the localized display name.
export function vista(id) {
  const i = REALMS.indexOf(id ?? 'random');
  if (i < 0) return '';
  return `<span class="realm-vista" aria-hidden="true"
    style="--view-x:${i % 3 * 50}%;--view-y:${Math.floor(i / 3) * 50}%"></span>`;
}
