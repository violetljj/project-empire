// Profile dies for training, the queue and the selection roster. Keep y=60
// as the common shoulder line. No face details: identify a unit by its
// headdress, pose, weapon and the negative space between the pieces.
const cut = d => `<path d="${d}"/>`;
const half = d => `<path opacity=".64" d="${d}"/>`;
const move = (body, x, y, scale = 1) => `<g transform="translate(${x} ${y}) scale(${scale})">${body}</g>`;

const worker = cut('M2 27Q4 22 15 19L23 8Q27 5 38 7L47 19Q61 23 62 29Q36 23 2 29Z' +
  'M19 19L26 18L30 10Q24 12 19 19Z') + half('M12 30L24 29Q23 37 17 41L9 42Z');
const tunic = cut('M2 60Q7 47 20 44Q32 45 39 60Z') + half('M32 50L42 48Q54 49 60 60H44Z');
const chin = cut('M26 29H44L45 34L51 39L46 40L44 46L35 45L31 48L22 41Z');
const veil = half('M23 29L36 28L28 40L19 46L8 44Q19 41 23 29Z');
const citizens = {
  villager: worker + chin + tunic,
  villager_female: cut('M6 36Q7 10 27 6Q43 3 50 24L32 21Q25 35 16 38L12 51L2 56L6 43L3 42Z') +
    half('M27 21Q18 30 10 33L15 24Z') +
    cut('M34 24L45 26L46 31L51 36L46 37L44 43H36L32 47L24 37Z' +
      'M12 60L18 43Q24 43 45 60Z') + half('M37 49L44 46Q56 48 61 60H50Z'),
  field_pioneer: cut('M6 26L14 20Q13 5 30 9L36 2L40 10Q49 12 50 19L60 22Z' +
    'M19 18L27 18L34 12L24 13Z') + veil + move(chin, 3, -1) + tunic,
  solar_captive_laborer: cut('M8 23Q16 12 19 9L28 14L34 4L38 12Q49 11 52 24ZM12 25H51L54 31Q31 27 10 30Z' +
    'M9 33L22 33L14 44L4 46Z') + move(chin, 0, 4, .98) + move(tunic, 2, 6, .9),
  ward_official: cut('M15 22L17 12L23 11V5Q33 2 42 5V12L49 14V23ZM2 12Q9 13 13 17V22L4 20ZM51 17L62 12L60 20L51 22Z') +
    half('M17 26H25L20 40H14Z') + move(chin, 1, -2) +
    cut('M3 60Q6 47 19 44L41 60ZM36 52L46 47Q55 48 61 60H48Z'),
  king: cut('M12 23L6 6L20 13L31 1L41 13L54 5L48 22Q28 18 12 23ZM26 13L31 8L35 13L31 17Z') +
    half('M13 26L26 23L21 40L9 43Z') +
    cut('M29 23L45 24L46 30L52 36L48 37Q48 46 43 55Q29 49 24 36ZM3 60L2 47L11 48L20 44L43 60Z') +
    half('M49 60L51 44L61 50L62 60Z'),
  monk: cut('M5 49C14 39 9 17 32 4Q49 9 54 34L38 20L26 36Z' +
    'M15 36Q18 17 32 11Q25 18 24 28Z') +
    half('M38 25L46 32L50 38L45 39L42 51L29 38Z') +
    cut('M2 60Q16 52 25 42L45 60ZM50 60L47 47L59 53L62 60Z'),
};

// Broad helmets, chamfered armour and a high shoulder line on foot.
const kettle = cut('M5 27L13 19Q13 10 30 7Q45 9 47 18L57 23Z' +
  'M17 19L26 18L29 10Q21 12 17 19Z');
const open = cut('M23 30L44 27L45 33L51 38L46 39L44 46L36 45L33 49L20 40Z');
const visor = half('M13 30H22L19 41L12 43Z') +
  cut('M25 29L48 27L51 32L34 34L51 37L47 44L36 49L21 40Z' +
    'M35 37L37 45L39 44L38 37ZM41 37L42 43L44 42V37Z');
const guard = cut('M3 56Q5 41 18 44Q29 46 34 60H29Q17 51 3 56Z') +
  half('M3 60Q12 55 24 60ZM39 60L34 53L50 48Q58 51 61 60Z');
const wide = cut('M3 60V49L13 44L26 47L36 60ZM44 60L40 52L52 47L61 51L62 60Z') +
  half('M1 44L4 38L18 41L11 42Z');
const cross = cut('M3 60Q6 46 19 43L40 60ZM15 48V52H11V55H15V59H18V55H22V52H18V48Z') +
  half('M46 60L37 52L46 49L61 60Z');
const spear = cut('M7 1L12 13L8 17L10 44L7 46L5 18L1 14Z');
const feather = cut('M22 14Q13 10 11 7L14 13Q5 13 2 2Q18 -1 22 14Z');
const foot = {
  militia: kettle + move(open,1,0) + half('M14 29H21L17 39L11 43Z') + tunic,
  spearman: spear + cut('M14 28Q16 18 27 13L32 2L37 12Q50 14 55 24Z' +
    'M20 24L27 22L30 14L24 17Z') + open + guard,
  shield_swordsman: cut('M10 26L15 14L30 6L45 12L52 23ZM17 21L24 20L30 10L19 16Z') +
    open + half('M12 30H21L17 41L10 42Z') +
    cut('M2 60L1 46L12 43L27 48L23 60H20L22 50L12 46L5 49L6 60Z') + half('M27 60L30 51L51 48L61 60Z'),
  halberdier: cut('M11 28L17 15L10 15L4 19L1 7L10 9L19 1L21 8L26 11L24 17L38 8L51 23Z' +
    'M7 22L14 20L7 37L1 40Z') + open + wide,
  heavy_crossbowman: cut('M5 27Q16 12 24 10L42 11L59 23ZM12 21L34 13L23 14Z') + visor + wide,
  pavise_warden: cut('M13 26Q17 13 31 5L45 13L53 23Z') +
    move(visor,7,0,.92) + cut('M3 60V32L20 36L29 60H25L17 39L7 36V60Z') +
    half('M10 40L15 42L21 60H10ZM34 60L29 46L39 51L54 45L61 60Z'),
  petard: cut('M9 26L15 12L28 9L35 3L45 12L54 22Q29 19 9 26ZM11 29Q28 24 49 25V31L26 33L49 36L41 46L17 42Z') +
    half('M2 60L8 44L23 46L37 60Z') + cut('M42 60L32 48L50 46L62 60Z'),
  hand_cannoneer: feather + cut('M6 27L19 17L39 10Q48 20 57 23ZM14 31L21 30L16 40L8 43Z') + open + tunic,
  hand_cannoneer_guard: cut('M8 26L15 20L9 4L27 10L42 7L49 20L55 24ZM16 10L20 18L25 15Z') + visor + guard,
};

// A recurve shows above the shoulder. Leave a notch of open air under
// the hood; it keeps the rangers distinct from the steel helmets.
const cowl = cut('M8 43Q16 35 15 24Q17 13 34 6Q50 9 57 25L35 22L23 38Z' +
  'M20 29L27 22L33 12Q22 17 20 29Z');
const bowman = cut('M37 26L48 28L49 33L54 39L49 40L47 46L40 47L29 39Z');
const quiver = half('M2 11L7 14L10 27L6 25L3 32ZM7 30L10 33L7 40L3 41ZM11 9L15 11L14 19L12 22Z');
const archers = {
  archer: quiver + cowl + bowman + cut('M2 60Q6 46 25 42L50 60Z') + half('M54 60L42 50L52 49L62 60Z'),
  royal_longbowman: feather + cowl + bowman + guard,
  hospitaller_standard: cowl + bowman + cross,
  skirmisher: cut('M6 19L25 11Q36 10 51 23L12 26ZM8 24L1 35L14 30ZM24 29L46 27L48 34L54 39L49 40L46 47L34 44L21 39Z') +
    half('M11 35L20 30L16 39L3 41Z') + tunic,
  repeater_crossbowman: cut('M1 26L24 10L33 4L41 14L63 23ZM13 22L30 18L33 8ZM8 30L13 30L10 39L3 43Z') +
    visor + tunic,
};



// A raised plume, a slit across the visor and an overlapping gorget.
// The three gaps, not a drawn face, carry the profile on small orders.
const plume = cut('M39 10C31 -1 14 0 8 9C5 14 5 19 1 23Q9 22 14 15L12 21C23 18 20 6 39 10Z');
const armet = cut('M15 28C18 19 25 13 37 12Q48 13 53 24L32 23L25 29Z' +
  'M22 24L30 22L35 15Q28 17 22 24Z') +
  half('M15 31L25 32L32 43L21 39L14 40Z') +
  cut('M28 30L34 25L54 27V30L38 31L55 34L49 45L39 46L31 38Z' +
    'M37 35L39 41L41 42L40 35ZM42 35L43 42H45V35ZM47 36V42L49 41L50 36ZM31 30L32 33L35 32L34 29Z');
const gorget = cut('M18 42Q28 42 38 49L49 48L54 56L42 60L34 56Q30 46 18 42Z') +
  half('M51 46L60 51L63 59H57Z') +
  cut('M2 55Q6 43 15 44Q25 46 31 56Q15 48 2 55Z') +
  half('M2 58Q14 52 27 57L32 60H2Z');
// Riders lean into the charge. The short banner and shoulder line sweep
// against the direction of movement rather than turning every head upright.
const streaming = cut('M2 60L15 48L3 43L25 41L53 60Z') + half('M58 60L47 51L54 47L63 60Z');
const leaning = cut('M29 30L51 26L52 32L58 37L53 39L51 46L43 45L40 48L27 38Z');
const riderVeil = half('M16 30L24 29L22 39L12 38Z') +
  cut('M28 30L51 26L53 32L34 35L54 38L47 48L26 38Z');
const riders = {
  scout_cavalry: cut('M8 26L23 17Q37 8 45 12L61 21ZM20 23L36 19L41 14L27 18Z') +
    half('M25 29L17 38L3 34L10 31L2 26Z') + leaning + streaming,
  cavalry_archer: cut('M13 27Q22 13 31 7Q45 10 58 22ZM22 22L34 18L31 12Z') + quiver + riderVeil + streaming,
  knight: plume + armet + gorget,
  cataphract: cut('M9 26L19 14L30 3Q50 14 54 23ZM17 20L27 17L30 8ZM8 15L14 14L10 25L2 34L4 20Z') +
    visor + wide,
  templar_paladin: cut('M13 25V14L23 10V4H37V10L50 13V23ZM27 9V13H23V16H27V21H31V16H35V13H31V9Z') +
    visor + guard,
  camel_rider: cut('M4 27Q11 12 21 11Q40 2 52 19L28 19Z' +
    'M15 26Q28 20 53 22L43 25L16 29ZM12 31H21L14 47L4 51Z') +
    move(open,5,0) + cut('M3 60L19 46L28 48L43 60Z') + half('M50 60L39 51L53 48L60 60Z'),
  imperial_camel: cut('M10 26Q13 13 24 11L31 1L35 12Q48 12 55 24L34 21ZM25 18L30 13L33 18L29 21Z' +
    'M5 46L11 30L17 29L12 43Z') + riderVeil + guard,
  hussar_raider: cut('M19 24L15 6L31 12L46 4L51 21L58 24L25 26ZM27 15L32 21L40 13L32 16Z') +
    half('M12 7Q4 9 2 31L14 22Z') + leaning + streaming,
  carbine_dragoon: feather + cut('M8 27L21 17Q41 8 45 15L60 23ZM12 30H21L18 42H6Z') + open + guard,
  nomad_horse_archer: cut('M15 26L27 14L34 2L43 15L61 22ZM24 22L32 18L33 11Z') +
    quiver + leaning + streaming,
  steppe_mangudai: cut('M17 26Q15 19 27 14L15 10L5 16Q9 -1 27 4L35 11Q47 10 59 22Z' +
    'M9 24L16 30L9 36L2 33L7 28Z') + riderVeil + streaming,
};

const champions = {
  frost_berserker: cut('M11 27Q5 24 3 6Q11 15 19 13Q31 8 40 13Q49 15 55 4Q55 18 49 25L33 20L20 28L11 40L5 38Z' +
    'M18 19L22 22L32 13Z') + half('M35 25L46 28L47 32L53 37L48 39L44 54L24 38Z') +
    cut('M1 60L7 47L14 49L21 42L42 60ZM50 60L52 47L61 53Z'),
  saga_champion: kettle + open + half('M14 30L20 30L15 41L6 44Z') +
    cut('M1 60L4 46L15 49L22 43L44 60Z') + half('M50 60L49 48L59 51L63 60Z'),
  eagle_scout: cut('M11 37L1 20L16 25L7 7L25 16L26 2L39 13Q57 9 61 30L40 24L23 32Z' +
    'M14 15L23 25L29 23Z') + move(bowman,-3,1) + streaming,
  jaguar_warrior: cut('M8 41L12 24Q1 13 10 7Q16 4 20 13Q32 8 40 12Q52 4 55 14L50 22L62 29L38 23L23 36Z' +
    'M10 13Q12 9 16 15L14 19ZM23 25L30 20L23 16Z') + bowman + guard,
};

const portraits = { ...citizens, ...foot, ...archers, ...riders, ...champions };

export function effigy(id) {
  if (!Object.hasOwn(portraits, id)) return null;
  return `<svg class="hud-svg effigy" viewBox="0 0 64 64" fill="currentColor" fill-rule="evenodd" aria-hidden="true" focusable="false">${portraits[id]}</svg>`;
}
