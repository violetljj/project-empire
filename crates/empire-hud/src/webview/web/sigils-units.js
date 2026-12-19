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

// The vehicles follow the game models in profile: the merchant has a
// canvas tilt, the ore cart a high hopper, the steppe wagon a felt dome.
// A pierced axle remains open when the same cart is shown in a queue.
const hub = cut('M0 4A4 4 0 1 0 0 -4A4 4 0 1 0 0 4ZM0 1.6A1.6 1.6 0 1 0 0 -1.6A1.6 1.6 0 1 0 0 1.6Z');
const axle = (x, r = 4) => fit(hub, x, 30-r, r/4);
const spoked = cut('M0 8A8 8 0 1 0 0 -8A8 8 0 1 0 0 8Z' +
  'M-1 5.5Q-5 5 -5.5 1H-1ZM1 5.5Q5 5 5.5 1H1ZM-1 -5.5Q-5 -5 -5.5 -1H-1ZM1 -5.5Q5 -5 5.5 -1H1Z');
const merchant = cut('M2 14C2 4 6 4 11 4L22 3Q29 3 30 12Q26 14 23 12Q19 15 16 13Q16 7 10 6Q14 8 13 14H10Q10 9 7.5 9T5 14Z' +
  'M3 16H29V18Q22 16 18 20H10L4 22L1 19L5 18ZM16 4Q20 6 21 12L19 12Q19 7 16 4Z') +
  mid('M12 22H16L15 25H13Z') + axle(8, 3.8) + fit(spoked, 23, 24, .75);
const hopper = cut('M2 13H30V16H28L26 21H6L4 16H2ZM6 16L8 19H10L9 16ZM26 16H23L22 19H24Z' +
  'M4 11L8 6L12 5L14 7L11 11ZM13 11L17 3L22 2L25 7L21 6L19 11Z') +
  mid('M3 9L5 5L8 4ZM21 11L23 8L27 8L29 11ZM12 23H20V25H12Z') + axle(8, 3.6) + axle(24, 3.6);
const campWagon = cut('M2 12Q4 9 12 5V2H20V5Q27 8 30 12ZM8 11L12 7L15 6L12 11Z' +
  'M4 14H28V19H22V18C22 13.5 10 13.5 10 18V19H4ZM2 19H30V21H2Z') +
  mid('M14 18Q16 15 18 18V21H14ZM11 23H21V26H11Z') + axle(7, 3.6) + axle(25, 3.6);
const herdHorse = cut('M2 14L10 7L10 2L15 5L19 2L18 7Q25 10 24 30H8C10 23 20 21 16 14' +
  'Q14 17 10 16L6 20Q2 20 2 14ZM9 11L13 9L12 12Z') +
  mid('M20 5Q28 8 30 16L26 14Q31 19 30 25L27 22L29 30H26Q27 11 20 5Z');
const herdSheep = cut('M5 11Q4 4 11 5Q15 0 20 5Q27 3 28 10Q33 13 29 18L30 22L26 21Q26 24 22 24' +
  'L23 30H19L18 24L13 23L11 30H7L8 24Q16 10 5 11Z') +
  mid('M5 12Q13 12 7 22Q2 25 1 20ZM23 24L26 23L28 30H25Z') +
  cut('M6 15A1.25 1.25 0 1 0 8.5 15A1.25 1.25 0 1 0 6 15Z');

// Break the shared undercarriage with the weapon itself. A horn projects
// from the ram, the mangonel cups a boulder and the taller engine has a
// hanging counterweight. The bombard and organ show side and end views.
const ram = cut('M5 11L11 3H25L31 11H18L12 5L15 11Z' +
  'M1 17L5 13Q12 10 12 17Q12 22 7 22Q4 21 5 17L2 21L1 20ZM6 17A2 2 0 1 0 10 17A2 2 0 1 0 6 17Z' +
  'M14 15L30 15V19H14Z') +
  mid('M17 11H20V15H17ZM25 11H28V15H25ZM11 21H28V23H26L23 21L19 24H11Z') + axle(9, 3.4) + axle(24, 3.4);
const catapult = cut('M22 2A3.65 3.65 0 1 0 22 9.3A3.65 3.65 0 1 0 22 2Z' +
  'M14 3Q18 15 29 8Q27 15 19 13L10 21H3L16 11Q12 8 14 3Z' +
  'M2 17L9 8L12 11L6 17ZM13 21L17 17H29V21Z') +
  mid('M18 15L24 14L27 17H21ZM12 23H19V25H12Z') + axle(7, 3.7) + axle(24, 3.7);
const trebuchet = cut('M1 13L29 1L30 4L2 17Z' +
  'M14 14L18 12L26 26H21L16 18L11 26H6ZM3 27H28V30H3Z') +
  mid('M2 18L10 15L9 21L4 24L2 23ZM26 7L28 6V17Q33 20 27 24Q21 22 26 17Z');
const barrel = cut('M1 6L7 3L8 7L10 13L5 16Q6 10 1 6ZM9 6L21 9L22 15L13 14ZM23 9Q31 10 29 16L25 16Z') +
  mid('M7 5L9 6L13 14L10 13ZM21 9H23L25 16L22 15Z');
const cannon = barrel + fit(spoked, 11, 23, .875) +
  mid('M17 16L24 17Q22 22 30 24L31 29H27L20 24Q20 19 17 16Z');
const ballista = cut('M1 11L11 5L10 9H26L30 7L29 11L30 15L26 13H10L11 17Z' +
  'M12 7Q17 1 28 2Q21 3 18 7ZM12 15H18Q21 19 28 20Q17 21 12 15Z');
const springald = ballista + mid('M3 19H13L17 22H3ZM24 16H29V19ZM12 24H19V26H12Z') +
  axle(7, 3.2) + axle(24, 3.2);
const organ = cut('M3 6L9 4L12 16H8ZM13 2H19L18 16H14ZM23 4L29 6L24 16H20Z' +
  'M3 18H29V22H19V24H13V22H3ZM3 22H8V30H3ZM24 22H29V30H24Z' +
  'M6 7L7 9L9 8L8 6ZM15 4H17V7H15ZM23 8L25 9L26 7L24 6Z') +
  mid('M8 23H13V26H8ZM19 23H24V26H19Z');
const powder = cut('M4 14Q15 11 26 14V17Q15 15 4 17ZM4 24Q15 26 26 24V28Q15 31 4 28ZM8 18H13V23H8ZM15 18H22V23H15Z' +
  'M21 7L24 4V1L26 4L30 3L28 6L31 8H27L25 11L24 8Z') +
  mid('M11 11C11 6 14 3 20 5Q16 6 15 11ZM4 19H6V22H4ZM24 19H26V22H24Z');

// A common crenellated footing links all three rampart upgrades.
const tower = mid('M4 19H9V22H13V19H19V22H23V19H28V24L26 26V30H6V26L4 24ZM11 26H14V29H11ZM18 26H21V29H18Z');
const cauldron = cut('M2 3L5 1L24 8L26 12L20 10ZM5 6L20 12Q9 23 5 6Z' +
  'M27 10Q33 15 29 18Q25 19 27 10ZM14 2Q16 0 19 2L18 4ZM21 5Q24 2 27 4L25 6Z') +
  mid('M4 3Q0 9 5 11L7 9Q3 8 6 4Z');

// Each rig has a distinct cut. Sail and cargo stay clear of the gunwale;
// the galley is the only hull with long sweeps crossing the waterline.
const fishing = cut('M1 12Q5 6 11 6L17 3L16 7L22 11Q26 7 30 6L28 12L30 17Q25 16 22 14' +
  'Q16 19 11 17Q8 12 13 8Q8 9 9 16Q3 15 1 12ZM4.5 11A1.4 1.4 0 1 0 7.3 11A1.4 1.4 0 1 0 4.5 11Z' +
  'M1 19Q15 24 30 18L28 22Q19 26 5 23Z') +
  mid('M7 25Q17 28 27 24L23 29H12Z');
const warGalley = cut('M5 16L21 2Q18 8 21 18Q15 14 5 16ZM23 6L30 8L25 10V18H23Z' +
  'M1 18Q13 22 30 18L27 24H23L25 21H22L20 24H17L19 21H16L14 24H11L13 21H10L8 24H4Z') +
  mid('M9 23L6 30H3ZM15 23L12 30H9ZM21 23L18 30H15Z');
const carrier = cut('M5 4Q14 6 22 3Q19 9 22 17Q14 14 5 17Q2 11 5 4ZM7 7Q15 9 20 6L18 9Q13 10 6 9Z' +
  'M23 11H30V14H23ZM24 16H29V18H24Z' +
  'M1 18Q13 22 31 19L27 27L22 30H10ZM8 22L10 26H12V22ZM15 22V26H18V22ZM21 22V26H23L25 22Z') +
  mid('M12 3V1H15V3Z');
const junk = cut('M1 19Q19 23 30 18L28 26L24 29H7ZM10 23H13V26H10ZM16 23H19V26H16ZM22 22H25V25H22Z' +
  'M2 14L4 11L12 10V13ZM3 16L12 15V19L5 18ZM5 9Q7 5 12 4V8Z' +
  'M14 7V3L21 1L25 5ZM14 9L26 7L27 11L14 13ZM14 15L27 13L24 17L14 19Z') +
  mid('M4 12L6 8H9L8 12ZM17 7L22 6L23 8H17ZM19 12H24L23 14L18 15Z');
const longboat = cut('M1 9L5 6L8 2L9 7Q13 9 9 16Q6 21 18 22Q27 23 28 16L24 18Q26 11 31 14' +
  'Q31 29 17 29Q3 29 4 17L7 12L6 10L2 13Z' +
  'M10 25A1.5 1.5 0 1 0 13 25A1.5 1.5 0 1 0 10 25Z' +
  'M16 26A1.5 1.5 0 1 0 19 26A1.5 1.5 0 1 0 16 26Z' +
  'M22 25A1.5 1.5 0 1 0 25 25A1.5 1.5 0 1 0 22 25Z') +
  mid('M13 4H17Q13 11 17 19L13 18Q11 11 13 4Z') + cut('M19 4H24Q20 9 24 18L19 19Q15 10 19 4Z');
const fireShip = cut('M12 19Q4 16 10 6Q10 11 13 10Q17 8 14 1Q24 5 20 13Q23 12 24 8' +
  'Q29 16 17 19Q20 16 16 12Q11 15 12 19ZM2 14L5 15L7 20Q19 23 31 17L27 25L23 29H10L4 24Z') +
  mid('M7 6L7 12Q4 13 4 9ZM26 4Q30 11 27 12Z');
const dromon = cut('M1 5Q5 9 8 8Q6 6 7 3C16 6 11 14 19 16L15 19Q12 16 5 17L8 15Q1 14 1 5ZM5 10Q9 10 12 15Z' +
  'M17 2L30 6Q27 8 30 16L18 13Q14 7 17 2Z' +
  'M4 21L15 21L30 18L27 26L22 29H11ZM12 23V26H15V23ZM19 22V25H22V22Z') +
  mid('M1 18L9 19L10 22L5 21Z');
const demolition = cut('M3 11L11 12L9 4L16 10L20 1L21 10L30 6L25 13L31 16L24 18L22 15L15 14L10 16L6 14Z' +
  'M2 24H30L27 27H4ZM5 29L28 28L26 30H7Z') +
  mid('M3 22Q1 19 4 16L9 17V22ZM11 22V17L19 16V22ZM21 22V18Q28 18 28 22Z');
const galleon = cut('M1 19L8 19V21H21V17H24V13H31V25L26 30H12L6 26Z' +
  'M10 24H13V27H10ZM16 24H19V27H16ZM22 23H25V26H22Z' +
  'M5 9L7 6H12V9ZM5 11H12L11 18L4 17ZM14 7L15 2H22L23 7ZM14 9H22L20 17L13 19Z') +
  mid('M25 6L30 8L25 11Z');
const dhow = cut('M3 19L29 1Q21 10 23 18Q13 14 3 19ZM27 10L30 18L25 19Z' +
  'M1 20Q13 26 31 20L25 27L12 30Q5 28 1 20Z') +
  mid('M10 18Q18 15 23 20L19 21Z');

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
  trade_cart: merchant, horse_ore_cart: hopper, steppe_camp_wagon: campWagon,
  steppe_herd_horse: herdHorse, steppe_herd_sheep: herdSheep,
  battering_ram: ram, mangonel: catapult, trebuchet,
  bombard_cannon: cannon, springald, organ_gun: organ, petard: powder,
  'turret-boiling_oil': tower + cauldron,
  'turret-cannon': tower + barrel,
  'turret-springald': tower + fit(ballista, 2.75, 0, .84),
  fishing_boat: fishing, war_galley: warGalley, transport_ship: carrier,
  treasure_junk: junk, viking_longboat: longboat, fire_ship: fireShip,
  dromon_fire_ship: dromon, demolition_raft: demolition,
  cannon_galleon: galleon, mamluk_dhow: dhow,
};
