// Straight elevations on a 32-unit grid. The background shows through the
// lintels, window slits and doorways; nothing depends on the colour below.
const front = d => '<path d="' + d + '"/>';
const back = d => '<path fill="var(--sigil-mid)" d="' + d + '"/>';
const turn = (art, degrees) => '<g transform="rotate(' + degrees + ' 16 16)">' + art + '</g>';
const foot = back('M3 27H29V30H3Z');
const waves = back('M2 25Q6 22 9 24T16 24T23 24T30 24V28Q27 26 23 28T16 28T9 28T2 29Z');
const portico = front('M5 14H9V25H5ZM11 14H15V25H11ZM17 14H21V25H17ZM23 14H27V25H23Z') + foot;
const spire = front('M16 2L24 12H8Z');
const flag = front('M15 2H26L24 5L26 7H17V10H15Z');

// Economy. Use different skylines even with no labels: cut wheat, barn,
// domestic gable, timberline, striped valance, sails and a mine mouth.
const farm = front('M16 2Q23 9 16 14Q9 9 16 2ZM5 7Q14 8 14 17Q5 16 5 7ZM27 7Q18 8 18 17Q27 16 27 7Z' +
  'M3 16Q14 17 14 25Q4 24 3 16ZM29 16Q18 17 18 25Q28 24 29 16Z') +
  back('M2 25L14 27H18L30 25V29H2Z');
const granary = front('M2 14L6 6L16 2L26 6L30 14H26L23 9L16 6L9 9L6 14Z' +
  'M5 16H8L10 11L16 8L22 11L24 16H27V29H5ZM10 17V27H22V17ZM14 11H18V14H14Z') +
  back('M10 17H13L16 20L19 17H22V19L18 22L22 25V27H19L16 24L13 27H10V25L14 22L10 19Z');
const house = front('M2 15L16 3L22 8V4H26V11L30 15V18L16 8L2 18Z') +
  front('M6 18L16 11L26 18V29H19V20H13V29H6ZM8 20H11V24H8ZM21 20H24V24H21Z');
const pine = front('M12 2L20 13H17L23 21H14V28H10V21H2L8 13H4Z');
const timber = pine + back('M23 5L29 15H27L30 21H25L21 15H24L20 9ZM3 23H8V28H3ZM16 23H29V28H16Z');
const market = front('M6 4H26L30 13V16Q27 20 23 16Q20 20 16 16Q12 20 9 16Q5 20 2 16V13Z' +
  'M10 6H13L12 14H8ZM19 6H22L24 14H20Z') +
  back('M4 19H8V23H24V19H28V29H4Z');
const sail = front('M14 13L5 7L11 2L17 10V12Z');
const mill = back('M7 29L12 15H20L25 29H18V24H14V29Z') +
  [0,90,180,270].map(a => turn(sail,a)).join('') +
  front('M16 13A3 3 0 1 1 16 19A3 3 0 1 1 16 13Z');
const mine = back('M2 27V19L9 8L13 11L20 2L27 12L30 20V27H28L25 12H7L4 27Z') +
  front('M8 14H24L27 29H21L20 18H12L11 29H5Z');
const town = flag + front('M7 16L16 9L25 16V17H7ZM8 19H24V29H19V24A3 3 0 0 0 13 24V29H8Z') +
  back('M2 13L10 8V11L5 15V19H6V29H2ZM30 13L22 8V11L27 15V19H26V29H30Z');
const vault = front('M2 10L16 2L30 10V12H2ZM14 7H18V10H14ZM4 14H9V25H4ZM23 14H28V25H23Z') +
  front('M16 14A5.5 5.5 0 1 0 16 25A5.5 5.5 0 1 0 16 14ZM14 18H18V21H14Z') + foot;
const dock = front('M15 2H18V20H15ZM13 6V18H3ZM20 4Q28 8 29 18H20Z') +
  back('M2 20H30L26 24H6ZM5 26H27V29H5Z');

// Fortifications and service buildings. Gate arches are negative space;
// a single tower is always taller and narrower than a gate.
const flank = back('M2 9H5V12H7V9H10V29H2ZM5 17H7V22H5ZM22 9H25V12H27V9H30V29H22ZM25 17H27V22H25Z');
const tower = front('M6 3H11V8H14V3H18V8H21V3H26V13L23 16L25 29H7L9 16L6 13ZM14 18H18V24H14ZM10 11H22V13H10Z');
const castle = flank + front('M16 2L22 10H10ZM12 12H20V29H18V24A2 2 0 0 0 14 24V29H12ZM15 14H17V19H15Z');
const wall = front('M2 6H8V11H13V6H19V11H24V6H30V18H2ZM2 20H9V27H2ZM11 20H21V27H11ZM23 20H30V27H23Z');
const gate = front('M2 7H8V11H13V7H19V11H24V7H30V28H22V21A6 6 0 0 0 10 21V28H2ZM5 15H7V20H5ZM25 15H27V20H25Z');
const stake = x => 'M'+x+' 10l2.5-6 2.5 6v18h-5Z';
const pickets = front([3,10,17,24].map(stake).join(''));
const outpost = front('M3 12L16 2L29 12ZM6 14H11V19H21V14H26V22H6Z') +
  back('M7 24H14L12 30H4ZM18 24H25L28 30H20Z');
const watch = front('M4 8H9V5H14V8H18V5H23V8H28V20H4ZM7 13Q16 5 25 13Q16 22 7 13Z' +
  'M16 10A3 3 0 1 1 16 16A3 3 0 1 1 16 10Z') + back('M10 22H22L25 29H7Z');
const camp = flag + front('M2 29L11 11H21L30 29H20L16 18L12 29Z') + back('M14 29L16 23L18 29Z');
const range = front('M16 2A12 12 0 1 0 16 26A12 12 0 1 0 16 2ZM16 6A8 8 0 1 0 16 22A8 8 0 1 0 16 6Z' +
  'M16 9A5 5 0 1 0 16 19A5 5 0 1 0 16 9Z') + back('M5 24L9 27L7 30H2ZM27 24L23 27L25 30H30Z');
const stable = front('M3 29L4 15C5-1 27-1 28 15L29 29H21V16C21 8 11 8 11 16V29Z' +
  'M7 14H10V17H7ZM22 14H25V17H22ZM7 22H10V25H7ZM22 22H25V25H22ZM15 5H17V8H15Z');
const anvil = front('M2 10H30V15L23 18L21 22L26 25V28H8V25L13 22L11 18Q4 17 2 10Z') +
  back('M12 4H28V8H12Z');
const wheels = front('M8 18A6 6 0 1 0 8 30A6 6 0 1 0 8 18ZM6 22H10V26H6Z' +
  'M24 18A6 6 0 1 0 24 30A6 6 0 1 0 24 18ZM22 22H26V26H22Z');
const workshop = wheels + back('M2 4L30 9V16H25V12L8 9V16H3Z');
const chapel = spire + front('M10 14H22V18L29 21V29H3V21L10 18ZM14 17V20H11V23H14V27H18V23H21V20H18V17Z');
const academy = front('M2 10L16 3L30 10V12H2ZM11 9L16 6L21 9Z') + portico;
const dome = front('M3 12Q3 7 12 5L16 2L20 5Q29 7 29 12Z');
const seal = front('M16 14L23 16V20Q23 25 16 29Q9 25 9 20V16ZM15 16V19H12V21H15V25H17V21H20V19H17V16Z');
const crown = front('M6 4L12 8L16 2L20 8L26 4L24 12H8Z');
const roof = front('M2 12L16 3L30 12Z');
const shrunk = art => '<g transform="translate(3.2 2) scale(.8)">'+art+'</g>';

// Civilisation landmarks reuse the same masonry rhythm but change the
// roofline or a large opening rather than adding illegible corner badges.
const arch = front('M5 14H27V29H21V23A5 5 0 0 0 11 23V29H5Z');
const lintel = front('M4 14H28V25H4ZM8 17V22H11V17ZM15 17V22H18V17ZM22 17V22H25V17Z');
const tent = front('M2 29L11 14H21L30 29H21L16 19L11 29Z');
const embers = front('M8 14L6 7L13 10L16 2L20 10L26 7L24 14Z');
const base = back('M4 16H28L23 21H19L25 28H7L13 21H9Z');
const chimneys = back('M4 12V5H9V12ZM12 12V2H17V12ZM20 12V5H25V12Z');
const treeLine = front('M8 2L14 12H2ZM23 2L30 12H16Z');
const twinFlags = front('M4 3H13L11 6L13 9H7V12H4ZM19 3H28V12H25V9H19L21 6Z');
const grass = front('M2 15H30L24 20H8ZM2 22H30L24 28H8Z');
const vents = front('M2 12V6H8V9H13V6H19V9H24V6H30V12Z');
const shrine = back('M2 13H8V29H2ZM24 13H30V29H24Z');

export const buildings = {
  manor_grange: front('M1 15L16 2L31 15H26L16 7L6 15ZM6 16L16 10L26 16V28H21V18H11V28H6Z') +
    back('M3 29V26H5V29ZM13 24L16 19L19 24V29H13ZM27 26H30V29H27Z'),
  remount_corral: front('M2 15L7 10H18L22 15ZM5 17H19V20H5ZM21 3H30V6H28V26H25V6H21Z') +
    back('M2 21H5V24H11V21H14V24H19V21H22V30H19V27H14V30H11V27H5V30H2ZM17 7H23V12H20Z'),
  ward_drum: front('M1 9L8 10L15 4V2H17V4L24 10L31 9L27 14H5ZM4 25H28L31 29H1Z') +
    back('M6 15H9V24H6ZM23 15H26V24H23ZM16 15A4.6 4.6 0 1 0 16 24.2A4.6 4.6 0 1 0 16 15Z'),
  caravan_court: front('M7 12Q7 6 16 2Q25 6 25 12ZM3 19H29V29H25V22H21V29H19V24Q16 19 13 24V29H11V22H7V29H3Z') +
    back('M4 14H28L31 18H1Z'),
  fjord_beacon: front('M10 12Q7 9 11 4L13 8L17 1L18 7L22 4Q25 9 21 12ZM6 17L2 9L9 14H23L30 9L26 17Z') +
    back('M10 19H14L9 30H4ZM18 19H22L28 30H23ZM15 22H17L19 29H13Z'),
  cistern_gate: front('M4 9L10 3L16 9ZM6 11H14V16H11V13H9V16H6ZM2 17H30V27H26V23Q23 18 20 23V27H18V23Q16 18 14 23V27H12V23Q9 18 6 23V27H2Z') + waves,
  snare_lodge: front('M2 8H30V12H2ZM5 14H8V22H5ZM24 14H27V22H24ZM5 23H27V26H5ZM2 27H30V30H2Z') +
    back('M6 3H11V6H6ZM14 3H18V6H14ZM21 3H26V6H21ZM10 14H13L16 17L19 14H22L18 18L21 21H18L16 19L14 21H11L14 18Z'),
  rail_hammer: front('M4 2H11V8L4 12ZM1 18L16 7L31 18H25L16 12L7 18ZM5 19H8V27H5ZM24 19H27V27H24ZM2 28H30V31H2Z') +
    back('M10 20L19 15L22 20L18 22L16 19L11 22ZM12 23H21V26H12Z'),
  farm, granary, house, lumber_camp:timber, market, mill, mining_camp:mine, town_center:town, treasury_vault:vault,
  dock, neutral_market:front('M3 11L8 4H24L29 11H20L16 6L12 11Z')+lintel+foot, monastery:chapel, university:academy, blacksmith:anvil, barracks:camp,
  archery_range:range, stable, siege_workshop:workshop, castle, outpost, watch_tower:watch, keep_tower:tower,
  palisade_wall:pickets, stone_wall:wall, stone_gate:gate,
  palisade_gate:front(stake(3)+stake(24)+'M10 11L16 4L22 11V15H10Z') + back('M10 17H14V28H10ZM18 17H22V28H18Z'),
  field_stakes:front('M2 28L9 6L12 3L13 8L7 28ZM10 28L17 6L20 3L21 8L15 28ZM18 28L25 6L28 3L29 8L23 28Z'),
  harbor_fort:shrunk(castle)+waves, wonder:spire+shrine+front('M10 14H22V29H10ZM14 17H18V26H14Z'),
  aqueduct_cistern:front('M2 4H30V22H26V15A3 3 0 0 0 20 15V22H12V15A3 3 0 0 0 6 15V22H2ZM5 7H27V9H5Z')+waves,
  aegis_hospital:roof+seal, arsenal:flank+shrunk(seal), guild_armory:crown+seal,
  bellows_foundry:embers+base, steam_foundry:chimneys+base, caravanserai_palace:dome+arch, chapter_house:spire+lintel+foot,
  estate_manor:roof+lintel+foot, guild_hall:roof+arch, imperial_academy:crown+portico,
  iron_rail_depot:roof+wheels, timber_rail_depot:back('M3 6H29V12H3Z')+wheels,
  jousting_arena:twinFlags+lintel+foot, khan_ger_fort:dome+tent, madrasa_dome:dome+portico, mead_hall:roof+tent,
  oasis_well:roof+back('M6 14H10V18H22V14H26V22H6Z')+waves, obsidian_forge:front('M16 2L24 9L16 15L8 9Z')+base,
  olive_estate:treeLine+lintel+foot, ovoo_pasture:spire+grass, sun_pyramid:front('M2 29V23H6V17H10V11H22V17H26V23H30V29H19L17 15H15L13 29Z') + back('M12 2H20V9H12Z'),
  pagoda_beacon:spire+front('M8 14H24L30 20H2ZM8 22H24L30 29H2ZM15 24H17V29H15Z'),
  runestone_circle:front('M2 12L8 8V28H2ZM10 6L16 2L22 6V28H10ZM14 12L16 8L18 12L16 22ZM24 8L30 12V28H24Z'),
  steppe_pasture:twinFlags+grass, steppe_slaughter_site:spire+tent, stone_bastion:vents+arch, theodosian_bastion:vents+lintel+foot,
  terraced_vineyard:treeLine+grass, theme_barracks:twinFlags+tent, trade_waystation:treeLine+arch, war_camp:vents+tent,
  ward_arsenal:spire+seal, ward_drill:twinFlags+arch, ward_workshop:spire+wheels,
  landmark_feudal_eco:treeLine+portico, landmark_feudal_mil:spire+arch,
  landmark_castle_eco:dome+lintel+foot, landmark_castle_mil:vents+seal,
  landmark_imperial_eco:crown+lintel+foot, landmark_imperial_mil:crown+arch,
};
