// Cut silhouettes in a 32-unit square. Open counters use the underlying HUD, not a painted outline.
const cut = d => `<path d="${d}"/>`;
const mid = d => `<path fill="var(--sigil-mid)" d="${d}"/>`;
const fit = (mark, x, y, scale) => `<g transform="translate(${x} ${y}) scale(${scale})">${mark}</g>`;

// Two sweeps, with clear air under the brim. The face is a profile, not a collection of features.
const brim = cut('M2 12.8L12 3.2Q14 1.2 17 3L30 11.5V13Q18 10.4 2 15Z');
const face = cut('M13 14.6L22.5 13.9L23 16.3L26 19L23.6 19.9L23 23.2L18 23L15 26.5L10.5 22L12.7 18L15.6 20Z');
const worker = brim + face + mid('M5 16L11.5 15L8.5 21ZM8 22L15 30H2Q2 26 8 22ZM20 24.8Q28 25 30 30H17Z');
const gatherer = brim + face + mid('M5 16L11.5 15L9 20Q8 26 2 26L6 20ZM9 23L16 30H3ZM20 25L29 30H16Z');
const crown = cut('M2 5L11 10L16 2L21 10L30 5L26 18H6Z');
const shoulders = mid('M9 21L15 30H2L4 24ZM23 21L17 30H30L28 24Z');
const spark = cut('M16 2L20 12L30 16L20 20L16 30L12 20L2 16L12 12Z');
const flare = cut('M16 2L19 10L27 5L23 14L30 18L21 20L22 29L16 23L9 29L11 20L2 18L9 13L5 5L13 10Z');

// Infantry: the cut of the brow, visor, neck guard and crest changes by rank.
const militia = cut('M3 14L6 10Q7 3 15 3L13 10H15L18 3Q25 5 26 11L29 14Z' +
  'M5 16H27V20L22 27L17.5 30V20H14.5V30L10 27L5 20ZM8 17.8L13.5 19V21L9 20ZM24 17.8L18.5 19V21L23 20Z');
const knight = cut('M5 8L16 2L27 8V15L16 13L5 15ZM5 17L15 19V30L6 24ZM27 17L17 19V30L26 24ZM9 20L11 21V24L9 23ZM23 20L21 21V24L23 23Z') +
  mid('M9 16L16 15L23 16L16 17Z');
const archer = cut('M4 22L6 11Q7 5 17 2Q26 6 27 14L24 18L22 13L17 10L12 15L13 22L20 29H4L8 24Z') +
  mid('M15 16L17 13L21 15L22 21L18 24L15 21ZM22 24L29 29H23L20 26Z');
const spear = cut('M16 2L23 13L18 17V30H14V17L9 13ZM16 6L13 12L16 14Z');
const lances = mid('M7 11L10 16L12 18V29L5 24L2 14ZM25 11L22 16L20 18V29L27 24L30 14Z');
const halberd = cut('M12 10L16 2L20 10L18 15V30H14V15ZM21 11L30 4Q27 13 30 24L20 19ZM11 11L2 17L12 19Z') +
  mid('M2 23L12 21V30L7 28Z');
const shield = cut('M4 6L16 2L28 6L27 17Q26 24 16 30Q6 24 5 17ZM8 9L16 6V25Q21 22 23 16L24 9L16 6Z');
const winged = cut('M13 11Q16 7 19 11L23 16L16 25L9 16ZM2 2L11 6L9 12L2 9ZM30 2L21 6L23 12L30 9Z') +
  mid('M3 11L8 14L11 22L6 19ZM29 11L24 14L21 22L26 19ZM10 21L16 28L22 21L21 27L16 30L11 27Z');
const horns = cut('M2 2Q4 8 9 8L7.5 16Q2 15 2 2ZM30 2Q28 8 23 8L24.5 16Q30 15 30 2Z');
const berserker = horns + cut('M9 17L11 7L16 3L21 7L23 17L17.5 15V23H14.5V15ZM7 18L12.5 20V25H19.5V20L25 18L24 25L16 30L8 25Z');
const lion = cut('M4 3L11 6L16 5L21 6L28 3L27 11L29 15L25 25L18 30V25L22 22L19 19H13L10 22L14 25V30L7 25L3 15L5 11ZM7 12L14 14L13 17L9 16ZM25 12L18 14L19 17L23 16Z') +
  mid('M13 21H19L16 24Z');
const standard = cut('M3 2H7V30H3ZM9 4Q15 2 21 5Q25 7 30 4L27 12L30 21Q25 23 20 21Q14 18 9 20ZM16 7V10H13V13H16V16H19V13H22V10H19V7Z');
const bolt = cut('M16 2L22 9H18.5V30H13.5V9H10ZM4 6L11.5 11V16L6 13L3 23L2 14ZM28 6L20.5 11V16L26 13L29 23L30 14Z') +
  mid('M6 16L12 20V27L5 20ZM26 16L20 20V27L27 20Z');
const quiver = cut('M5 2L11 7V14L5 10ZM13 2L19 7V14L13 10ZM21 2L27 7V14L21 10ZM4 16H28L27 20H5Z') +
  mid('M7 22H25L23 30H9Z');

// Mounted units share a single forward gesture; specialist silhouettes have a different mane or pennon.
const horse = cut('M4 28Q5 21 13 17L16 12L9 15L4 13L3 10L11 6L13 2L17 5L22 3L21 7Q29 12 29 28H20Q23 18 18 13Q21 22 17 28ZM9 10L13 8L12 10.5Z');
const mount = cut('M3 29Q4 23 11 19L14 14L8 17L3 15L2 12L10 8L12 4L16 7L20 5L19 10Q24 15 23 29H17Q20 21 16 16Q18 24 14 29ZM9 12L12 10L11 12.5Z');
const plume = mid('M21 6Q24 2 30 2L27 9L22 12L28 11L25 17Z');
const camel = cut('M2 11L8 6H14L16 3L19 5L17 9Q15 20 21 20Q23 11 28 15L30 29H18Q11 25 12 12L6 15L2 14ZM8 10L11 8L10 10.5Z');
const barded = cut('M3 10L12 6L14 2L18 6L24 4L22 10L28 17L18 16L14 11L5 16L2 14ZM8 10L12 8L11 11Z') +
  mid('M13 14L17 18L10 23L3 21ZM3 24L10 25L16 22L15 30H3ZM19 18L28 19L29 29H18Z');

// Civilian and siege transport. Axles read as punched holes, even at toolbar size.
const wheels = cut('M4 26A4 4 0 1 1 12 26A4 4 0 1 1 4 26M6.5 26A1.5 1.5 0 1 1 9.5 26A1.5 1.5 0 1 1 6.5 26M20 26A4 4 0 1 1 28 26A4 4 0 1 1 20 26M22.5 26A1.5 1.5 0 1 1 25.5 26A1.5 1.5 0 1 1 22.5 26');
const cart = cut('M2 13H30L27 20H5Z') + wheels;
const cannon = cut('M3 6L8 5L10 13L5 15ZM10 6L25 10L28 15L25 18L12 14Z') +
  mid('M2 22L10 17Q16 15 19 22L30 26V29H18Q12 32 8 24H2ZM11 23A2.5 2.5 0 1 0 16 23A2.5 2.5 0 1 0 11 23');
const springald = cut('M2 11L10 4V8.5H30V13.5H10V16ZM12 7L19 2L25 3L19 7ZM12 15H19L26 21H19Z') +
  mid('M3 17H11L16 21H3ZM24 17H29V21H27Z') + fit(wheels, 3.2, 5.8, .8);
const tower = mid('M4 18H10V21H14V18H18V21H22V18H28V24L25 26V30H7V26L4 24Z');
const flame = cut('M16 2C23 8 14 11 16 16Q20 14 21 8Q31 17 19 22L16 19L12 22Q1 17 8 9Q8 13 11 14Q10 7 16 2Z');

// Hull, rigging and cargo stay separate. No waterline or decorative border.
const hull = mid('M2 20Q14 24 30 19L25 30H8Z');
const sail = cut('M13 2Q18 11 12 19L27 16Q26 7 13 2ZM12 6L3 16L10 18Z');
const galley = cut('M2 20L11 22H20L30 18L26 27L19 30H8ZM9 24H12V26H9ZM15 24H18V26H15ZM21 23H24V25H21Z');
const fish = cut('M2 11Q11 1 22 10L29 5L28 17L22 13Q11 21 2 11ZM7 10H10V13H7Z');

export const units = {
  villager: worker, villager_female: gatherer,
  ward_official: cut('M2 8H9L10 3H22L23 8H30V11H23L21 13H11L9 11H2ZM10 15H22L20 21L16 27L12 21Z') + shoulders,
  field_pioneer: brim + cut('M7 16L14 15L12 20L8 22ZM16 15L23 14L26 18L21 23H18ZM10 23L15 27L19 25L21 30H3L4 26Z') + mid('M23 24L26 21L30 24L26 30Z'),
  solar_captive_laborer: fit(spark, 8, 1, .52) + cut('M2 16L11 12L16 18L21 12L30 16L27 24L16 30L5 24ZM10 19L16 23L22 19L16 27Z'),
  monk: mid('M4 24Q2 8 16 2Q30 8 28 24L23 21L21 12L16 8L11 12L9 21Z') + cut('M12 17L16 13L20 17L19 22L16 25L13 22ZM3 30L8 23L14 30ZM29 30L24 23L18 30Z'),
  king: crown + mid('M6 20H26L23 24H9ZM11 26H21L16 30Z'),
  militia, archer, spearman: spear + lances,
  knight, skirmisher: fit(shield, -.9, 5, .74) + cut('M25 2L30 11L27 15V29H23V14L21 11Z'),
  shield_swordsman: shield,
  halberdier: halberd,
  heavy_crossbowman: bolt,
  repeater_crossbowman: quiver,
  royal_longbowman: fit(crown, 5, 1, .72) + cut('M2 30Q10 1 30 30L23 28Q16 14 9 28ZM14 23H18V30H14Z'),
  hand_cannoneer: fit(militia, -.4, 5.1, .83) + fit(flare, 17.4, 1.2, .42),
  hand_cannoneer_guard: fit(shield, 0, 6, .8) + fit(flare, 16.5, 1.1, .45),
  frost_berserker: berserker, jaguar_warrior: lion, eagle_scout: winged,
  saga_champion: horns + fit(spark, 5, 2, .72) + mid('M5 19L12 22L16 28L20 22L27 19L25 26L16 30L7 26Z'),
  hospitaller_standard: standard,
  pavise_warden: cut('M5 6L16 2L27 6V28H19V9H13V28H5ZM7 10V23H9V9ZM25 10V23H23V9Z') + mid('M15 12H17V30H15Z'),
  templar_paladin: cut('M4 9L16 3L28 9V20L16 30L4 20ZM14 8V13H8V16H14V25H18V16H24V13H18V8Z'),
  scout_cavalry: mount + mid('M22 7L29 11L28 15L23 13ZM24 16L30 19V25L26 23Z'),
  hussar_raider: mount + plume,
  cavalry_archer: mount + mid('M22 3Q36 15 25 29L26 20L23 11Z'),
  carbine_dragoon: fit(horse, 0, 6, .81) + fit(flare, 17, 1.2, .43),
  nomad_horse_archer: mount + mid('M22 4L25 2L26 15L23 11ZM27 6L30 4V19L28 17Z'),
  steppe_mangudai: fit(archer, 0, 5, .84) + mid('M2 11L15 2L25 9L16 7Z') + mid('M24 11L29 6V20L26 25Z'),
  cataphract: barded, camel_rider: camel,
  imperial_camel: camel + fit(crown, 18.5, 2, .38),
  trade_cart: cart + mid('M3 11L6 4L15 3V11ZM17 11V5L25 6L28 11Z'),
  horse_ore_cart: cart + mid('M3 11L8 5L15 2L17 7L13 11ZM16 11L21 4L28 11Z'),
  steppe_camp_wagon: wheels + cut('M3 20V11Q4 2 16 2Q28 2 29 11V20H22V13Q22 7 16 7Q10 7 10 13V20Z') + mid('M12.5 20V13Q16 6 19.5 13V20Z'),
  steppe_herd_horse: horse,
  steppe_herd_sheep: cut('M7 19Q1 15 4 10Q3 5 10 5Q16 0 22 5Q29 5 29 12Q30 18 24 20L22 12L16 9L10 12ZM10 15L16 12L22 15L19.5 24L16 30L12.5 24Z') + mid('M2 18L8 21L10 27L4 24ZM30 18L24 21L22 27L28 24Z'),
  battering_ram: cart + mid('M2 11L8 4H24L30 11Z'),
  mangonel: wheels + cut('M2 20L9 11L13 13L10 16H24L29 20ZM2 5L5 2L26 15L19 15Z') + mid('M20 2H29L26 8L20 9Z'),
  trebuchet: wheels + cut('M2 13L22 2H30L5 17ZM15 13L19 11L27 20H20ZM10 16H15L12 20H6Z') + mid('M24 7H30V13H24Z'),
  bombard_cannon: cannon, springald,
  organ_gun: mid('M3 4H8L11 14H6ZM11 3H16L19 14H14ZM19 2H24L27 14H22Z') + cut('M3 16H29L25 20H7Z') + wheels,
  petard: cut('M11 9H21V13Q28 17 26 24Q24 30 16 30Q8 30 6 24Q4 17 11 13ZM10 23L15 27L11 26Z') + mid('M14 7L19 2H27L23 7Z'),
  'turret-boiling_oil': tower + fit(flame, 6, .8, .67),
  'turret-cannon': tower + cut('M2 2H7L10 11L5 13ZM10 4L25 8L29 14H12Z'),
  'turret-springald': tower + fit(bolt, 7, 1, .54),
  fishing_boat: fish + hull, war_galley: sail + galley,
  transport_ship: hull + cut('M4 17L16 3V19ZM18 5L29 16L18 19Z'),
  treasure_junk: hull + cut('M3 17L4 12H13V19ZM5 10L6 5L13 2V10ZM15 3L22 5L24 8L15 9ZM15 11L25 10L28 16L15 19Z'),
  viking_longboat: galley + mid('M2 16L9 9L10 16ZM11 3H25L22 10L25 17L12 19L14 10Z'),
  fire_ship: hull + fit(flame, 2, .5, .84),
  dromon_fire_ship: galley + fit(flame, -1.5, .7, .68) + fit(flame, 13.6, 2, .635),
  demolition_raft: fit(flare, 4.6, .6, .71) + mid('M2 22H30L28 25.5H4ZM3 27H29V30H3Z'),
  cannon_galleon: hull + fit(flare, 13.8, 1, .54) + cut('M3 17L12 3L15 19Z'),
  mamluk_dhow: hull + cut('M2 18L28 2Q24 10 27 17L14 20Z'),
};
