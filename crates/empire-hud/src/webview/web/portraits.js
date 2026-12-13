// Like the city line, the head, headwear and shoulders are paper cut-outs.
// Their gaps show the terrain. No drawn features, shading or enclosing disk.
const cut = d => `<path d="${d}"/>`;
const brim = cut('M2 30Q12 19 26 7Q30 4 34 6L61 24V26Q30 22 2 32Z');
const face = cut('M22 30Q31 28 44 28L45 33L50 39L46 40L45 46H37L33 50L21 42L26 38Z');
const lock = cut('M13 32L21 30L18 42L11 44Q15 38 13 32Z');
const plait = cut('M12 32L20 30L17 42Q14 48 4 48L10 41Z');
const linen = cut('M3 58Q6 50 18 44L34 60H3ZM38 60L32 54L38 49Q52 50 59 60Z');
const cape = cut('M4 60L14 46L21 45L41 60ZM46 60L35 51L41 48L55 53L60 60Z');
const collar = cut('M3 60Q7 48 18 45L40 60ZM45 60L36 52L44 49L53 51L61 60Z');
const guard = cut('M13 31L23 29L18 42L9 45Z');
const mask = cut('M24 30L46 28L48 33L32 35L49 37L46 45L36 49L23 40Z');
const scarf = cut('M24 31L44 28L46 33L29 37L49 36L47 44L30 49L20 43Z');
const beard = cut('M26 37L40 42L47 40L42 50L34 49L24 42Z');
const field = cut('M9 30Q13 11 31 11Q45 11 50 25Q32 23 9 30Z');
const peak = cut('M10 29L18 18Q28 10 41 15L56 25Q33 23 10 29Z');
const helm = cut('M9 30L11 23Q16 11 31 10Q46 9 49 20L55 25Q32 22 9 30Z');
const cone = cut('M11 29L17 18L32 5L46 18L50 25Q33 23 11 29Z');
const crest = cut('M13 15Q2 17 3 29L10 24L8 30Q14 21 22 19L32 12Q18 -1 4 7Z');
const plume = cut('M15 20L6 5Q18 3 24 14Z');
const hood = cut('M5 50L13 30Q15 14 34 6Q46 11 52 25L27 26L17 42Z');
const band = cut('M10 30L12 20Q23 6 42 11L51 21L49 25L39 22L13 27ZM12 19L37 19L30 16Z');
const hooded = hood + face + cape;
const rider = face + guard + cape;
const mailed = mask + guard + collar;
const court = cut('M15 28L14 14H21V7H40V14H48L47 25L15 28ZM2 18H12V23H5ZM50 16H62L59 21H50Z');
const coronet = cut('M13 29L8 7L23 16L30 2L40 15L52 6L47 25Z');
const cross = cut('M3 60L15 45L20 44L39 60ZM15 51V54H12V56H15V59H18V56H21V54H18V51ZM45 60L35 52L43 49L54 52L61 60Z');
const mane = cut('M12 29Q4 23 8 6L23 14L30 9L45 12L54 6L51 24L40 22Z');
const feathered = cut('M9 32L2 19L13 22L8 8L23 16L26 2L34 15L47 11L57 25L39 23Z');

const portraits = {
  villager: brim + lock + face + linen,
  villager_female: brim + plait + face + cape,
  field_pioneer: plume + peak + face + linen,
  solar_captive_laborer: field + face + plait + linen,
  ward_official: court + rider,
  king: coronet + rider + beard,
  monk: hooded + beard,
  militia: helm + face + linen,
  archer: hooded,
  spearman: cone + rider,
  shield_swordsman: field + guard + face + collar,
  skirmisher: plume + peak + rider,
  halberdier: crest + cone + rider,
  knight: crest + helm + mailed,
  cataphract: crest + cone + mailed,
  heavy_crossbowman: helm + mailed,
  hand_cannoneer: plume + peak + rider + beard,
  hand_cannoneer_guard: field + plume + mailed,
  petard: band + scarf + linen,
  scout_cavalry: peak + rider,
  cavalry_archer: peak + scarf + guard + cape,
  camel_rider: band + rider + beard,
  imperial_camel: band + plume + scarf + guard + cape,
  royal_longbowman: hooded + plume,
  hospitaller_standard: hood + face + cross,
  templar_paladin: crest + cone + mask + guard + cross,
  pavise_warden: cone + mailed,
  repeater_crossbowman: brim + face + guard + collar,
  hussar_raider: plume + helm + rider,
  carbine_dragoon: crest + helm + rider,
  nomad_horse_archer: peak + rider + beard,
  steppe_mangudai: peak + plume + scarf + guard + cape,
  frost_berserker: mane + rider + beard,
  saga_champion: helm + rider + beard,
  eagle_scout: feathered + rider,
  jaguar_warrior: mane + rider,
};

export function effigy(id) {
  if (!Object.hasOwn(portraits, id)) return null;
  return `<svg class="hud-svg effigy" viewBox="0 0 64 64" fill="currentColor" fill-rule="evenodd" aria-hidden="true" focusable="false">${portraits[id]}</svg>`;
}
