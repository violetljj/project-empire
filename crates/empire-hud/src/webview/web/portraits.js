// One cut for the outline, open ground between the pieces. Every bust
// lands on y=60. Keep the large gaps readable in a 28px mixed roster too.
const cut = d => `<path d="${d}"/>`;

// Workers bend over their task. The hat leans with the head; the collar
// curves in the opposite direction. No internal strokes or shaded planes.
const straw = cut('M2 28L26 7Q29 5 33 7L62 30Q30 22 2 30Z');
const tunic = cut('M3 60Q7 48 22 44L37 60ZM43 60L34 50L39 48Q53 50 58 60Z');
const citizens = {
  villager: straw + cut('M14 31L24 30L18 41L9 43ZM28 30L45 30L46 35L50 40L46 41L44 47L36 45L32 48L24 41Z') + tunic,
  villager_female: straw + cut('M13 32L28 29Q25 46 3 56L9 45L2 45ZM32 30H45L46 35L50 39L46 41L44 46L38 45L34 49L27 41Z M13 60L24 44L40 60ZM46 60L37 52Q50 48 59 60Z'),
  field_pioneer: cut('M8 25Q12 9 30 11L36 5L41 14L59 22ZM5 27L19 28L13 36L2 40ZM23 28L47 26L49 33L54 38L49 39L48 46H39L35 50L20 40Z M3 60L12 40L38 60ZM45 60L38 52Q53 49 62 60Z'),
  solar_captive_laborer: cut('M7 29L14 10L19 16L35 10Q47 12 52 26ZM12 32L22 32L16 43L4 47ZM26 32L47 30L49 35L53 40L48 41L45 48L32 46L21 42Z M2 60Q4 46 18 46L28 60ZM34 60L25 49L43 52L56 60Z'),
  ward_official: cut('M16 24V15H23V4H42V15H48V24ZM2 14L13 17V22H5ZM51 17L62 13L59 21H51Z M20 28H44L46 33L50 36L46 38L45 45L35 43L30 50L20 40Z M4 60L10 50L17 42L37 60ZM42 60L34 52L44 47L59 60Z'),
  king: cut('M14 24L6 6L23 14L30 2L39 14L51 5L47 22Z M16 28L44 26L46 31L52 35L48 37L46 53L31 45L24 37L13 44Z M2 60L6 47L22 43L42 60ZM50 60L51 48L62 60Z'),
  monk: cut('M4 50Q13 41 14 24Q16 12 32 6Q49 10 53 30L35 21L24 39Z M37 27L46 32L51 39L47 40L43 54L28 40Z M4 60L8 53L24 45L42 60ZM48 60L50 47L60 60Z'),
};

// Foot soldiers stand upright. A round shoulder, rectangular mantle and
// high collar give distinct outlines even below head height.
const helm = cut('M10 26Q13 9 30 9Q45 9 49 19L56 24Z');
const open = cut('M18 30L44 28L46 33L51 38L46 39L45 46H37L33 50L20 41Z');
const visor = cut('M17 29L48 27L51 32L31 35L51 37L47 45L36 49L17 40Z');
const wide = cut('M2 60V48L14 42L32 48L39 60ZM45 60L40 52L52 47L62 52V60Z');
const guard = cut('M4 60Q2 42 19 44Q31 44 34 60ZM40 60L34 53L50 48L61 60Z');
const cross = cut('M3 60L8 48L20 43L40 60ZM16 49V52H12V55H16V58H19V55H23V52H19V49ZM46 60L37 52L46 49L61 60Z');
const infantry = {
  militia: helm + open + tunic,
  spearman: cut('M10 28L19 14L29 3L37 13L53 23Z M11 32L20 30L15 44L7 47Z') + open +
    cut('M4 60L9 50L20 45L43 60ZM50 60L39 51L47 50L60 60Z'),
  shield_swordsman: cut('M10 26L16 12L30 7L45 13L52 23Z M12 30H23L18 41L10 41ZM28 29L45 27L46 33L51 38L45 40L44 46L35 50L23 40Z') + guard,
  halberdier: cut('M11 28L17 15L7 16L3 5L21 7L27 14L38 7L50 24Z M7 21L15 20L8 36L2 39Z') + open + wide,
  heavy_crossbowman: cut('M5 28L15 16L22 11H42L58 23Z M8 31L13 31L11 39H5Z') + visor + wide,
  pavise_warden: cut('M12 26L17 14L31 5L46 15L53 23Z') + visor +
    cut('M3 60V39L22 45L29 60ZM35 60L30 48L39 54L54 45L61 60Z'),
  petard: cut('M9 26L13 15L24 10L30 4L45 11L53 23Z M8 30L49 28L48 33L26 36L48 37L40 48L18 42Z M3 60L8 45L29 49L49 60ZM55 60L43 51L52 45L61 60Z'),
  hand_cannoneer: cut('M6 27L18 18Q3 20 2 4Q19 5 24 14L39 11L57 24Z M16 30L45 28L46 34L51 38L46 39L43 51L24 42L13 43Z') + tunic,
  hand_cannoneer_guard: cut('M9 26L15 20L11 4L27 10L42 7L49 21L55 24Z') + visor + guard,
};

// Deep hoods and swept backs. The notch under the hood is open to the sky.
const cowl = cut('M4 42Q12 34 12 24Q13 15 33 7Q46 8 57 24L35 22L23 38Z');
const bowman = cut('M37 26L48 27L49 33L54 39L49 40L47 46H39L29 39Z');
const archers = {
  archer: cowl + bowman + cut('M3 60L9 46L25 42L50 60ZM56 60L43 50L51 49L62 60Z'),
  royal_longbowman: cut('M6 45L13 22Q2 18 3 2Q18 4 20 14Q38 2 54 23L33 20L19 40Z M35 25L45 26L47 32L53 36L48 38L47 45L37 48L25 39Z') + guard,
  hospitaller_standard: cowl + bowman + cross,
  skirmisher: cut('M6 18L26 12L41 15L51 23L12 26ZM8 24L1 35L13 31ZM17 30L46 27L48 34L54 39L49 40L46 47L34 44L24 40Z M1 60L9 45L20 41L48 60ZM55 60L39 48Q53 47 62 60Z'),
  repeater_crossbowman: cut('M1 26L24 10L33 4L41 14L63 23Z M10 30H19L13 40L5 43Z') + visor + tunic,
};

// Mounted figures pitch forward, their mantles trail to the left. In a
// small silhouette the curve of the back carries more than a face detail.
const streaming = cut('M2 60L15 46L3 43L25 40L53 60ZM59 60L47 50L55 47L63 60Z');
const leaning = cut('M29 30L51 26L52 32L58 37L53 39L51 46L43 45L40 48L27 38Z');
const veil = cut('M25 29L51 27L53 33L32 36L54 37L47 48L25 37Z');
const tuft = cut('M12 26Q20 9 35 12Q48 13 52 23Z M32 8Q16 6 13 18L2 28Q3 9 14 5Q24 1 32 8Z');
const riders = {
  scout_cavalry: cut('M13 27L26 14L42 12L60 20Z M23 28L18 37L3 34L12 31L3 26Z') + leaning + streaming,
  cavalry_archer: cut('M12 25L21 19L30 8L44 12L57 23Z M6 29L20 29L13 37L2 42Z') + veil + streaming,
  knight: tuft + visor + guard,
  cataphract: cut('M7 26L19 16L30 3L43 15L57 23Z M9 14L15 14L4 23Z') + visor + wide,
  templar_paladin: cut('M13 26V13L22 10V4H37V10L48 13V24Z') + visor + cross,
  camel_rider: cut('M10 27Q7 14 21 12Q38 3 48 16L54 23Z M12 31L25 29L19 46L5 51Z M29 29L48 27L48 33L54 37L49 40L47 52L33 44L24 39Z M3 60L9 54L22 47L44 60ZM51 60L53 48L62 60Z'),
  imperial_camel: cut('M11 26Q10 14 24 13L29 2L35 11Q46 7 53 22Z M13 30H21L17 39L5 41Z') + veil + wide,
  hussar_raider: cut('M23 27L17 8L31 13L47 4L51 18L60 21Z M13 10Q6 16 5 33L16 24Z') + leaning + streaming,
  carbine_dragoon: cut('M9 26L16 13L5 13L13 5L40 9L47 18L57 22Z') + open + cut('M2 60L8 40L18 44L42 60ZM48 60L39 50L51 45L62 60Z'),
  nomad_horse_archer: cut('M13 25L22 17L30 6L44 12L55 21Z M12 29L23 28L18 36L3 40ZM27 29L49 26L50 33L57 37L53 39L52 51L26 38Z') + streaming,
  steppe_mangudai: cut('M17 26Q16 19 26 14L14 9L5 16Q9 -1 27 4L35 11L50 15L59 22Z M19 30L11 36L2 33L7 28Z') + veil + streaming,
};

const champions = {
  frost_berserker: cut('M10 30L5 7L19 15L30 9L46 14L57 8L51 25L34 22L19 31L10 40L4 37Z M35 27L46 28L47 32L53 37L48 39L44 53L24 38Z M1 60L7 47L14 48L21 42L42 60ZM51 60L51 46L62 60Z'),
  saga_champion: helm + cut('M13 30H22L19 39L5 44ZM27 29L45 28L47 34L52 37L47 39L44 55L24 40Z M1 60L8 48L21 44L38 60ZM49 60L51 46L63 60Z'),
  eagle_scout: cut('M11 35L1 20L15 23L7 7L25 16L26 2L39 13Q56 9 61 29L44 23L31 25Z M31 30L46 27L51 38L46 39L43 46L35 45L23 35Z M3 60L13 39L25 42L52 60ZM59 60L45 50L54 48L63 60Z'),
  jaguar_warrior: cut('M11 40L10 24L5 12Q11 4 19 14Q31 7 44 13Q54 5 56 17L51 21L61 30L36 24L22 41Z M37 29L47 31L51 38L46 39L44 46L28 40Z') + guard,
};

const portraits = { ...citizens, ...infantry, ...archers, ...riders, ...champions };

export function effigy(id) {
  if (!Object.hasOwn(portraits, id)) return null;
  return `<svg class="hud-svg effigy" viewBox="0 0 64 64" fill="currentColor" fill-rule="evenodd" aria-hidden="true" focusable="false">${portraits[id]}</svg>`;
}
