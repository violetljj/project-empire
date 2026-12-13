// Architectural dialects of the same city line. Keep the market counter,
// granary doors, and military standards in place when the roof changes.
// All measurements are in the 64 × 60 command view, with ground at y=56.
const mass = (d, opacity = 1) => `<path fill="currentColor" fill-rule="evenodd" opacity="${opacity}" d="${d}"/>`;
const rod = (d, width = 2) => `<path fill="none" stroke="currentColor" stroke-width="${width}" d="${d}"/>`;
const at = (x, y, art, scale = 1) => `<g transform="translate(${x} ${y}) scale(${scale})">${art}</g>`;
const row = (x, y, n, gap, art) => Array.from({length:n}, (_,i) => at(x+i*gap,y,art)).join('');
const wings = art => art + '<g transform="translate(64 0) scale(-1 1)">' + art + '</g>';
const pennon = mass('M0 0H2V15H0Z') + mass('M1 1C7-2 11 4 17 1L13 5L17 7Q14 9 9 8Q5 6 1 8Z');
const standard = at(31,7,pennon);
const pair = at(12,8,pennon,.85) + at(46,8,pennon,.85);
const counter = mass('M10 41H14V56H10ZM50 41H54V56H50ZM17 48H47V56H17ZM20 42H27V46H20ZM30 41H38V46H30Z') +
  row(5,36,6,9,mass('M0 0H8Q8 4 4 4T0 0Z'));
const bin = mass('M8 34H56V56H40V41H24V56H8ZM13 39H17V48H13ZM47 39H51V48H47ZM29 36H35V39H29Z') +
  rod('M25 42L39 55M25 55L39 42',2.4);
const houseWall = mass('M11 37H53V56H37V43H27V56H11ZM16 42H21V49H16ZM43 42H48V49H43Z');
const lintel = mass('M5 36H59V56H53V43H45V56H39V41H25V56H19V43H11V56H5Z');
const arcade = mass('M4 36H60V56H54V46Q49 39 44 46V56H38V44Q32 35 26 44V56H20V46Q15 39 10 46V56H4Z');
const stair = mass('M6 51H58V53H6ZM2 54H62V56H2Z');
const portico = stair + row(7,36,6,9,mass('M0 0H5V13H0Z'));
const flame = mass('M10 19Q0 16 4 7L8 12Q7 6 14 0Q13 7 18 9Q23 17 14 19L11 11Z');
const shield = mass('M1 0H21V8Q21 15 11 20Q1 15 1 8ZM9 3V7H5V10H9V15H13V10H17V7H13V3Z');
const drum = mass('M21 20H43V34H21ZM25 23H28V31H25ZM31 23H34V31H31ZM37 23H40V31H37Z');

// Timber bays, double eaves and lifted corners. A single hall becomes a
// gate tower; the separate pagoda keeps its unmistakable repeated storeys.
const eave = mass('M2 6Q18 10 23 1H41Q46 10 62 6Q59 12 53 13H11Q5 12 2 6Z');
const ridge = mass('M13 9Q23 10 29 2L32 0L35 2Q41 10 51 9L47 14H17Z');
const pavilion = mass('M15 15H49V22H15ZM23 17H27V21H23ZM30 17H34V21H30ZM37 17H41V21H37Z');
function eastern(late) {
  const cap = late ? ridge + pavilion : at(0,9,ridge);
  const gate = cap + at(0,21,eave) + lintel;
  const pagoda = mass('M31 1H33V9H31Z') + at(8,5,ridge,.75) +
    mass('M21 17H43V22H21ZM17 33H47V39H17ZM14 48H50V56H36V51H28V56H14Z') +
    at(5,20,eave,.84) + at(0,34,eave);
  return {
    house: houseWall + at(4,23,eave,.88) + (late ? at(6,14,eave,.81) : ''),
    market: counter + at(0,22,eave) + standard +
      (late ? wings(mass('M7 28V20H9V28ZM5 20V14H11V20Z')) : ''),
    granary: bin + at(0,19,eave) + (late ? at(8,10,eave,.75) : ''),
    town_center: gate, wonder: pagoda,
    pagoda_beacon: at(22,1,flame,.9) + at(8,16,eave,.75) + at(0,27,eave) +
      mass('M21 26H43V30H21ZM16 42H48V56H38V46H26V56H16Z'),
    barracks: pair + at(0,21,eave) + lintel + (late ? at(16,10,eave,.5) : ''),
    imperial_academy: cap + at(0,21,eave) + portico,
    ward_workshop: at(0,19,eave) + at(40,9,mass('M0 0H11V4H9V16H2V4H0Z')) + bin,
    ward_drill: pair + at(0,20,eave) + wings(mass('M8 35H14V56H8ZM3 50H18V56H3Z')) +
      mass('M32 34A10 10 0 1 0 32 54A10 10 0 1 0 32 34ZM32 38A6 6 0 1 1 32 50A6 6 0 1 1 32 38ZM29 41H35V47H29Z'),
    ward_arsenal: at(0,12,ridge) + at(0,22,eave) + at(21,36,shield) +
      wings(mass('M7 37H19V56H7ZM11 40H15V50H11Z')),
  };
}

// The felt roof is tied around a high smoke hole. The khan's pavilion
// has a pair of horsehair standards instead of the market's short pennon.
const felt = mass('M4 34Q6 26 25 20H39Q58 26 60 34ZM25 17H39V20H25Z');
const roundWall = mass('M7 36H57V56H40V42L32 38L24 42V56H7ZM10 40H20V43H10ZM44 40H54V43H44Z');
const paddock = rod('M2 49H62M2 53H62M5 45V56M15 45V56M49 45V56M59 45V56');
const tassel = rod('M6 0V43') + mass('M6 1L11 8H1ZM1 10H11V22L8 18L6 25L4 18L1 22Z');
function steppe(late) {
  const fringe = late ? rod('M9 31L2 55M55 31L62 55M25 14H39') : '';
  const mast = wings(at(0,late ? 3 : 12,tassel,late ? .95 : .8));
  const court = mast + at(7,1,felt,.78) + mass('M10 30H54L59 37H5Z') +
    mass('M10 39H54V56H39V47L32 41L25 47V56H10ZM14 42H20V47H14ZM44 42H50V47H44Z') +
    (late ? at(31,2,pennon,.83) : '');
  const palace = wings(mass('M2 56V38Q5 32 12 31V56ZM4 29L9 23L14 29Z',.75)) +
    mass('M12 29Q22 22 32 4Q42 22 52 29ZM14 32H50V56H40V41L32 35L24 41V56H14ZM17 36H20V48H17ZM44 36H47V48H44Z') +
    rod('M7 27V12M57 27V12M25 12L32 4L39 12');
  return {
    house: felt + roundWall + fringe,
    market: counter + felt + at(31,4,pennon) + (late ? wings(rod('M8 31L2 55')) : ''),
    town_center: court, wonder: palace,
    khan_ger_fort: felt + roundWall + at(30,3,pennon) +
      wings(mass('M1 55V35L6 26L11 35V55ZM4 38H7V47H4Z',.77)),
    granary: at(0,-2,felt) + bin + (late ? rod('M25 9L32 15L39 9') : ''),
    barracks: pair + mass('M3 56L17 21H47L61 56H39L32 32L25 56ZM20 24H44V27H20Z') +
      (late ? rod('M5 45L12 56M59 45L52 56') : ''),
    ovoo_pasture: at(10,5,felt,.68) + at(10,5,roundWall,.68) +
      paddock + at(31,3,pennon),
    steppe_pasture: paddock + mass('M15 46V28L22 23H36L42 12L42 6L48 11L52 10L58 21L54 25L48 22L43 34L45 46H41L37 36H25L21 46Z') +
      rod('M18 28Q10 24 9 38',3),
    steppe_slaughter_site: mass('M4 56L14 22H21L11 56ZM60 56L50 22H43L53 56ZM9 16H55V20H9Z') +
      rod('M32 20V29Q45 37 32 42Q26 43 25 35',3) + mass('M17 47H47L44 56H20Z'),
  };
}

// Longhouses carry crossed ridge poles and a shield course below the turf.
const gable = mass('M3 35L19 19H45L61 35H47L32 22L17 35Z');
const horns = rod('M17 33L40 11M47 33L24 11',3);
const dragon = wings(mass('M17 23L8 17L6 9L13 11L10 13L22 18Z'));
const shields = row(12,38,5,9,mass('M4 0A4 4 0 1 0 4 8A4 4 0 1 0 4 0ZM3 3H5V5H3Z'));
function northern(late) {
  const keel = late ? dragon : '';
  const roof = horns + gable;
  const hall = roof + keel + mass('M19 35L32 25L45 35ZM30 30H34V33H30Z') + lintel;
  return {
    house: roof + houseWall + (late ? mass('M24 34L32 26L40 34Z') : ''),
    market: counter + standard + mass('M3 35L16 21H48L61 35ZM12 32H52V30H12Z') + keel,
    granary: at(0,-3,roof) + bin + keel,
    town_center: hall + at(31,2,pennon,.82),
    wonder: mass('M4 42L17 30H47L60 42ZM11 44H53V56H36V48H28V56H11ZM16 47H19V52H16ZM45 47H48V52H45Z') +
      mass('M11 28L22 18H42L53 28ZM19 16L32 5L45 16Z') + rod('M22 14L37 1M42 14L27 1',2.7) + dragon,
    barracks: pair + gable + shields + mass('M8 48H25V56H8ZM39 48H56V56H39Z') + keel,
    mead_hall: roof + keel + shields + mass('M7 48H27V56H7ZM37 48H57V56H37Z'),
    runestone_circle: wings(mass('M4 56L6 28L15 22L18 25V56ZM10 34H13V45H10Z',.75)) +
      mass('M20 56L23 13L36 5L42 11L44 56ZM30 17H34V46H30ZM29 25L25 19V25L29 31ZM35 31L40 25V31L35 37Z'),
  };
}


// The stepped terrace and stair stay visible even at a single level.
const terrace = mass('M3 34V29H10V24H16V19H48V24H54V29H61V34ZM22 24H42V27H22Z');
const sun = mass('M32 5A6 6 0 1 0 32 17A6 6 0 1 0 32 5Z') +
  rod('M32 1V4M20 11H24M40 11H44M24 3L26 5M40 3L38 5');
const plaza = mass('M4 56V49H9V42H14V36H24L19 56ZM60 56V49H55V42H50V36H40L45 56Z') +
  mass('M26 36H38L39 39H25ZM25 41H39L40 44H24ZM24 46H40L41 49H23ZM23 51H41L43 56H21Z',.78);
function solar(late) {
  const shrine = terrace + plaza + (late ? sun : mass('M23 17V9H41V17H36V12H28V17Z'));
  const temple = sun + mass('M13 34V28H18V19H46V28H51V34ZM27 23H37V34H27ZM21 22H24V28H21ZM40 22H43V28H40Z') + plaza;
  return {
    house: houseWall + mass('M7 35L17 20H47L57 35ZM12 32H52V30H12Z') +
      (late ? mass('M19 18V14H45V18Z') : ''),
    market: counter + terrace + (late ? sun : at(31,5,pennon)),
    granary: bin + at(0,-2,terrace) + (late ? mass('M25 15L32 7L39 15Z') : ''),
    town_center: shrine, sun_pyramid: temple,
    wonder: sun + wings(mass('M1 16L12 23L21 22L26 19V33H11V29H7V25H4Z')) +
      mass('M2 56V48H7V41H12V35H52V41H57V48H62V56H40V46L32 40L24 46V56ZM15 42H19V51H15ZM45 42H49V51H45Z') +
      mass('M21 20H43V33H21ZM27 24H37V33H27Z'),
    obsidian_forge: at(21,1,flame) + terrace +
      mass('M8 36H56V56H40V46Q32 37 24 46V56H8ZM12 40H18V48H12ZM46 40H52V48H46Z'),
    barracks: pair + terrace + lintel + (late ? sun : ''),
  };
}

// Pointed arches, striped awnings and a thin crescent distinguish the
// oasis skyline from the low, many-windowed domes of the coastal empire.
const lantern = mass('M3 47V17H1V14H10V17H8V47ZM1 12L5.5 1L10 12ZM4 20H7V26H4Z');
const moon = mass('M37 3A6 6 0 1 0 39 10Q28 13 32 3Q34 1 37 3Z');
const onion = mass('M16 34Q9 26 22 20Q30 16 32 12Q34 16 42 20Q55 26 48 34ZM21 31Q19 25 29 21Q23 28 25 31Z');
const pointed = mass('M6 36H58V56H52V47L47 42L42 47V56H39V44L32 38L25 44V56H22V47L17 42L12 47V56H6Z');
const cloth = mass('M3 35L12 23H52L61 35ZM11 33L16 25H20L17 33ZM24 33L26 25H30V33ZM34 33V25H38L40 33ZM47 33L44 25H48L53 33Z');
function oasis(late) {
  const turrets = wings(at(1,late ? 1 : 11,lantern,late ? .95 : .74));
  const court = pointed + onion + (late ? moon : rod('M32 5V14')) +
    mass('M3 34V30H12V34ZM61 34V30H52V34Z') + wings(at(4,15,lantern,.8));
  const college = onion + portico + moon;
  return {
    house: mass('M6 56V33H23V26H54V56H45V44Q40 33 35 44V56ZM12 39H17V46H12ZM26 33H30V39H26ZM23 24Q25 13 38 13Q51 13 53 24Z') +
      (late ? mass('M9 31V20H18V31ZM8 18H20V15H8Z') : ''),
    market: cloth + counter + (late ? at(0,7,moon) + rod('M32 17V23') : standard),
    granary: bin + mass('M6 32H58V26H54Q53 17 43 17Q33 17 32 26Q31 17 21 17Q11 17 10 26H6Z') +
      (late ? rod('M21 10V19M43 10V19') : ''),
    town_center: court, wonder: moon + onion + turrets + pointed,
    barracks: pair + cloth + pointed, madrasa_dome: college + wings(at(3,16,lantern,.76)),
    university: college,
    oasis_well: mass('M5 34Q12 22 32 15Q52 22 59 34ZM10 36H15V48H10ZM49 36H54V48H49ZM6 50H58V56H6Z') +
      rod('M32 30V42') + mass('M26 41H38L36 47H28Z'),
  };
}

const hemisphere = mass('M14 19A18 14 0 0 1 50 19ZM19 17Q20 12 27 9Q23 13 23 17ZM45 17Q44 12 37 9Q41 13 41 17Z');
const cross = rod('M32 1V10M28 4H36',2.2);
const halfDomes = wings(mass('M2 34Q2 22 19 22V34ZM10 28H14V32H10Z',.76));
const tiles = mass('M3 34L14 23H50L61 34ZM9 31H55V29H9Z');
function imperial(late) {
  const flanks = late ? halfDomes : wings(mass('M3 34L19 26V34Z',.74));
  const royal = hemisphere + drum + flanks;
  return {
    house: mass('M4 34L16 22H48L60 34ZM8 56V36H56V56H37V47Q32 38 27 47V56ZM14 40Q17 34 20 40V47H14ZM44 40Q47 34 50 40V47H44Z') +
      (late ? at(8,4,hemisphere,.75) + mass('M19 20H45V22H19Z') : ''),
    market: tiles + counter + (late ? at(7,6,hemisphere,.78) : standard),
    granary: bin + at(0,-2,tiles) + (late ? mass('M19 19A13 10 0 0 1 45 19Z') : ''),
    town_center: royal + arcade,
    wonder: at(4,5,hemisphere,.875) + at(4,4,drum,.875) + cross + portico +
      wings(mass('M3 34V24L10 14L19 24V34ZM9 23H12V29H9Z')),
    barracks: pair + tiles + arcade,
    monastery: royal + cross + lintel,
    terraced_vineyard: mass('M4 56L8 49H56L60 56ZM10 46L14 39H50L54 46ZM16 36L20 29H44L48 36Z') +
      row(20,13,3,10,mass('M2 14V10Q-4 9-4 3Q1 3 3 8Q4 2 10 2Q10 8 4 10V14Z')),
    olive_estate: at(0,14,tiles,.65) + mass('M6 38H34V56H24V47H16V56H6Z') +
      mass('M47 56V37Q34 36 38 24Q32 13 46 13Q54 4 59 18Q67 30 53 36V56Z'),
    theme_barracks: pair + tiles + at(21,36,shield) + wings(mass('M4 36H19V56H4ZM9 41H14V49H9Z')),
    aqueduct_cistern: row(2,19,4,15,mass('M0 37V0H15V37H12V19Q8 10 3 19V37ZM4 5H11V9H4Z')),
  };
}

// Brick corbels and quoin stairs, with the wheel and bellows rather than a
// factory stack. The tall chimneys are capped masonry shafts.
const flue = mass('M0 0H9V4H8V21H1V4H0ZM3 7H6V12H3Z');
const stepped = mass('M6 34V29H12V24H18V19H24V14H40V19H46V24H52V29H58V34ZM30 19H34V25H30ZM18 29H46V31H18Z');
const wheel = '<circle cx="32" cy="23" r="8.5" fill="none" stroke="currentColor" stroke-width="3"/>' +
  rod('M32 15V31M24 23H40M26 17L38 29M26 29L38 17');
const kiln = mass('M5 56V35L15 26H32V35H40L45 16H55L60 56H42V38H35V56H25V45Q20 40 15 45V56ZM46 33H54V37H46ZM43 10H57V14H43Z');
function guild(late) {
  const caps = wings(at(8,late ? 7 : 14,flue,.88));
  const hall = mass('M3 34L12 24H20V34ZM44 34V24H52L61 34ZM19 13L32 4L45 13Z') +
    wheel + arcade;
  return {
    house: at(0,1,stepped) + houseWall + (late ? at(43,10,flue,.7) : ''),
    market: counter + mass('M4 34L12 22H52L60 34ZM12 30H52V32H12Z') + standard +
      (late ? wings(at(11,11,flue,.55)) : ''),
    granary: at(0,-2,stepped) + bin + (late ? wings(at(10,10,flue,.7)) : ''),
    town_center: hall + caps,
    wonder: mass('M14 34V21H18V16H21V11H25V6H39V11H43V16H46V21H50V34ZM21 15H43V34H21Z') +
      wheel + portico + wings(at(4,4,flue,1.35)),
    barracks: at(0,6,stepped,.99) + pair + lintel,
    blacksmith: kiln + (late ? at(18,5,flue) : ''),
    bellows_foundry: kiln + at(9,6,flue) + at(21,11,flue,.8),
    guild_armory: stepped + pair + wings(mass('M9 36H19V56H9ZM12 40H16V49H12Z')) + at(21,36,shield),
    timber_rail_depot: mass('M9 17H55L49 33H15ZM21 11H43V15H21ZM3 46H61V50H3ZM7 52H18V56H7ZM26 52H38V56H26ZM46 52H57V56H46Z') +
      row(21,40,2,22,mass('M-5 0A5 5 0 1 0 5 0A5 5 0 1 0-5 0ZM-2-2H2V2H-2Z')),
  };
}

// Resolve once, not per HUD update. Unhandled definitions (including the
// western kingdom) are left to the common silhouettes in the command strip.
const styles = {
  steppe_khanate: steppe, xuanyao_dynasty: eastern, frostwolf_jarldom: northern,
  solaris_dominion: solar, crescent_sultanate: oasis, aurelian_empire: imperial,
  ironforge_guild: guild,
};
const skylines = new Map(Object.entries(styles).map(([key,draw]) => [key,[draw(false),draw(true)]]));
export function roofline(civId, id, age) {
  const late = age === 'castle' || age === 'imperial';
  const sheet = skylines.get(civId)?.[late ? 1 : 0];
  return sheet && Object.hasOwn(sheet,id) ? sheet[id] : null;
}
