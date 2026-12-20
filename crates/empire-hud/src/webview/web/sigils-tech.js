// Die-cut emblems on a 32-unit grid. Lit faces use currentColor; the shuttered
// side uses the field's single half-tone. Holes are cut out, not painted dark.
// All compositions are struck here once, not rebuilt during each HUD update.
const stamp = (face, side = '') => '<path d="' + face + '"/>' +
  (side ? '<path fill="var(--sigil-mid)" d="' + side + '"/>' : '');
const place = (shape, x, y, sx, sy = sx) =>
  '<g transform="translate(' + x + ' ' + y + ') scale(' + sx + ' ' + sy + ')">' + shape + '</g>';
const pair = shape => shape + place(shape,32,0,-1,1);
const disc = (x,y,r) => 'M' + (x-r) + ' ' + y + 'a' + r + ' ' + r + ' 0 1 1 ' + 2*r + ' 0a' + r + ' ' + r + ' 0 1 1 -' + 2*r + ' 0Z';
const ring = (x,y,r,h) => disc(x,y,r) + disc(x,y,h);
const bolt = 'M13 4L25 2L19 13H27L8 30L12 19H4Z';

// Shared cues are part of the picture: ground, wake, cart wheels, royal mark.
const wheels = stamp(ring(8,25.7,4.5,1.85) + ring(24,25.7,4.5,1.85),'M14 24H18V27H14Z');
const waves = stamp('M1 25Q5 21 11 25Q16 28 21 25Q27 21 31 25L30 29Q27 26 22 29Q16 32 10 29Q5 26 2 29Z');
const crownlet = stamp('M6 22L13 25L16 21L19 25L26 22L23 30H9Z');
const stride = stamp('M2 29L7 23H17L11 29ZM15 29L21 23H26L20 29ZM24 29L29 23L31 24L27 29Z');
const above = (art, ground) => place(art,.8,0,.95,.68) + ground;
const royal = art => place(art,1.6,9,.9,.71) + place(crownlet,0,-20,1);
const spark = stamp('M16 1L20 12L31 16L20 20L16 31L12 20L1 16L12 12Z',
  'M4 4L11 7L7 11ZM28 4L25 11L21 7ZM28 28L21 25L25 21ZM4 28L7 21L11 25Z');

// The bell, paired halls, sworn keep and crown share the town's roof line.
const belfry = stamp('M1 13L13 2H18L31 13H24L16 6L8 13ZM4 15H8V27H4ZM24 15H28V27H24Z',
  'M2 30V27H30V30Z') + stamp('M10 21Q12 19 12 16Q12 13 15 12V10H17V12Q20 13 20 16Q20 19 22 21V22H10Z' + disc(16,24.7,1.55));
const halls = stamp('M1 19L10 9L19 19H15L10 14L5 19ZM4 21L10 16L16 21V29H12V23H8V29H4Z' +
  'M14 10L19 5L31 17H26L19 10L17 13ZM18 21L22 18H28V29H18ZM21 21V25H24V21Z',
  'M18 6V1Q24 0 30 3L28 6L30 8Q24 6 20 7Z');
const citadel = stamp('M8 9L16 1L24 9ZM9 11H23V18Q23 25 16 30Q9 25 9 18ZM14 13V16H11V19H14V24H18V19H21V16H18V13Z') +
  pair(stamp('M1 8H3V11H5V8H7V20H2V15L1 14Z','M2 22H7L10 28H1Z'));
const crown = stamp('M2 9Q10 18 14 9L11 8L16 1L21 8L18 9Q22 18 30 9L26 22Q16 20 6 22Z' +
  'M16 12L13 16L16 19L19 16ZM6 24Q16 22 26 24L25 29Q16 27 7 29Z' + disc(3,6,2) + disc(29,6,2),
  'M8 9Q7 4 11 3L9 8L11 11ZM24 9Q25 4 21 3L23 8L21 11Z');

// In town, a loom's hanging cloth, a barrow's long handles and a two-wheel
// cart's slatted body stay distinct even under a short remaining-time mask.
const loom = stamp('M2 3H6V5H26V3H30V9H2ZM3 11H7V29H3ZM25 11H29V29H25ZM9 11H12V17H9ZM15 11H17V17H15ZM20 11H23V17H20Z' +
  'M9 23H23V29L19 27L16 30L13 27L9 29Z','M8 20L13 18H24L20 21H8Z');
const barrow = stamp('M1 6H7L11 11H30L26 19H11L5 10H1ZM11 21H16L12 28H8Z' + ring(22,25,5.5,2.3),
  'M11 9L16 4L22 5L27 9Z');
const cart = stamp('M2 7H6L8 10H30L27 19H7L4 11H2ZM10 12V15H15V12ZM19 12V15H25V12Z',
  'M9 4H28L30 8H10Z') + wheels;
const basket = stamp('M2 12Q16 10 30 12V16H2ZM4 18H28L25 28Q16 30 7 28ZM9 20L11 26H13L12 20ZM15 20V26H17V20ZM20 20L19 26H21L23 20Z',
  'M6 10Q7 2 16 2Q25 2 26 10H22Q21 5 16 5Q11 5 10 10Z');
const crop = stamp('M16 1Q24 9 16 13Q8 9 16 1ZM4 7Q14 9 15 20Q4 18 4 7ZM17 20Q18 9 28 7Q28 18 17 20Z' +
  'M4 18Q14 20 15 28Q4 27 4 18ZM17 28Q18 20 28 18Q28 27 17 28Z');
const granary = stamp('M2 12L12 4H20L30 12ZM4 14H28V29H4ZM14 16H18V26H14ZM7 16V23L11 25V18ZM25 16V23L21 25V18Z');
const field = stamp('M2 14L15 8L22 11L8 17ZM10 19L24 12L30 15L16 22Z',
  'M18 23L30 17V21L18 28ZM2 17L15 23V28L2 22Z') + stamp('M4 11Q12 0 24 5L24 2L30 9L21 9L22 7Q13 4 4 11Z');
const plow = stamp('M2 5L6 3L16 14L24 13L28 9L31 11L26 17L19 18Q15 25 5 26Q10 21 10 16Z',
  'M15 10L20 5L25 4L20 11ZM1 30Q11 26 16 25L15 29Z') + stamp(ring(24,23.5,5,2));
const collar = stamp('M8 27Q-1 5 16 3Q33 5 24 27L20 24Q27 9 16 8Q5 9 12 24ZM9 28L16 23L23 28L16 31Z',
  'M1 6L5 4L3 12L1 11ZM31 6L27 4L29 12L31 11Z');
const cattle = pair(stamp('M1 3Q4 10 15 10V22H10L8 17L2 18L6 13Q1 10 1 3Z')) +
  stamp('M10 24H22L20 29H12Z','M9 5L15 2L23 7L16 8Z');
const ration = stamp('M3 20Q2 5 15 5Q28 3 30 16Q21 22 3 20ZM8 16L12 8L16 8L12 16ZM16 16L20 8L23 9L19 16Z',
  'M3 22Q18 24 30 18L28 24Q19 30 6 27Z');
const fire = stamp('M14 2Q24 7 22 16L26 11Q35 26 18 30Q24 23 15 16Q17 22 12 24L14 30Q-1 25 7 11L10 16Q15 11 14 2Z');
const hearth = stamp('M2 10L16 2L30 10V13L16 7L2 13ZM4 14L9 12V27H4ZM23 12L28 14V27H23Z','M2 30V27H30V30Z') +
  place(fire,10,10,.39,.54);

// Timber and ore. The adze, saw blades and pick each keep their working edge open.
const axe = pair(stamp('M4 3Q7 8 12 8V14Q6 14 4 20Q-1 13 4 3Z')) +
  stamp('M14 2H18V30H14Z');
const bowSaw = stamp('M2 17L3 10L19 2L27 4L23 7L19 6L6 13L5 18ZM2 22L28 6L30 10L27 15L25 13L22 19L19 17L15 23L13 21L9 27L5 25Z',
  'M10 10L13 8L17 14L13 16Z');
const saw = stamp('M2 3H6V15H2ZM26 3H30V15H26ZM1 17H31V22L26 27L21 23L16 28L11 23L6 27L1 22Z',
  'M8 10H24V14H8Z');
const log = stamp('M3 14L15 4Q23 0 27 7L13 18Q10 13 3 14Z' + ring(8.5,22,6.6,3.5),
  'M15 20L29 9Q32 15 27 19L15 28Z' + disc(8.5,22,1.7));
const sledge = stamp('M1 24H25L30 21Q31 28 25 28H4ZM6 21V18H9V21ZM19 21V18H22V21Z');
const sawLogs = stamp(ring(7,13,4.4,1.7) + ring(16,13,4.4,1.7) + ring(11.5,5,4.4,1.7),
  'M16 1H26L29 6H18ZM20 8H30L27 17H21Z');
const joint = stamp('M2 12L11 8L16 11L10 14L14 16L8 19L2 16ZM2 18L8 21V28L2 25ZM10 28V21L14 19V25Z' +
  'M18 11L25 7L30 10L23 14ZM16 14L21 16V22L16 20ZM23 16L30 12V19L23 23Z',
  'M4 9L11 4L16 7L10 10ZM19 8L25 4L29 6L24 9Z');
const pick = stamp('M2 12Q10 -1 20 6L23 3L27 7L24 10Q30 15 29 26L22 16L17 11Q11 8 2 12ZM13 12L19 17L6 30L2 26Z');
const stone = stamp('M1 19L8 11L15 12L10 21ZM12 23L17 14L24 13L30 22L26 27L13 27Z',
  'M7 9L16 3L25 6L29 15L25 10L17 11ZM2 21L9 23L10 27L5 26Z');
const ingots = stamp('M9 8L16 4L26 5L22 9ZM8 10L21 11L23 16L6 15ZM3 18L14 19L16 26L1 25ZM18 19L28 18L31 25L20 26Z',
  'M23 10L28 6L30 12L25 16Z');
const shaft = stamp('M1 5H31V9H1ZM2 11H6V29H2ZM26 11H30V29H26Z',
  'M4 1H8V4H4ZM24 1H28V4H24ZM7 16V11H13ZM25 16V11H19Z');
const winch = stamp('M2 6L6 3H29V7H8V29H3ZM10 9H16L10 18ZM23 15V19Q30 25 24 29Q17 32 15 25H19Q25 29 23 23L20 21V15Z',
  'M20 8H23V14H20Z');
const oreCart = stamp('M1 9H31V13H1ZM4 15H28L26 20H6Z','M3 7L8 2L14 4L18 1L28 7Z') + wheels;
const wall = stamp('M2 5H14V11H2ZM16 5H30V11H16ZM2 21H14V27H2ZM16 21H30V27H16Z',
  'M2 13H8V19H2ZM10 13H22V19H10ZM24 13H30V19H24Z');
const arch = stamp('M2 10L16 2L30 10ZM4 12H28V16H4ZM5 18H11V28H5ZM21 18H27V28H21Z',
  'M14 18H18V28H14Z');
const mason = stamp('M2 17Q5 4 13 4L14 12Q10 13 9 17ZM18 4Q28 6 30 17H23L18 12ZM2 19H8V29H2ZM24 19H30V29H24Z',
  'M12 2H20L18 13H14ZM10 29V25H22V29Z');
const mill = stamp(ring(16,16,14,11) + disc(16,16,3.5),
  'M14.5 5H17.5V12H14.5ZM14.5 20H17.5V27H14.5ZM5 14.5H12V17.5H5ZM20 14.5H27V17.5H20Z' +
  'M7 9L10 7L13 11L11 13ZM19 21L21 19L25 23L22 25ZM7 23L11 19L13 21L10 25ZM19 11L22 7L25 9L21 13Z');
const aqueduct = stamp('M2 4H30V8H2ZM2 10H30V22H26V16Q22 8 18 16V22H14V16Q10 8 6 16V22H2Z') + waves;
const ram = stamp('M2 12L9 3H24L30 12H24L20 6H13L8 12ZM4 14H24V19H4ZM26 12H31V20H26Z','M10 12L15 8H19L22 12Z') + wheels;
const gear = stamp('M13 2H19L20 6L23 7L27 5L30 10L26 13V18L30 21L27 26L23 24L20 26L19 30H13L12 26L9 24L5 26L2 21L6 18V13L2 10L5 5L9 7L12 6Z' + disc(16,16,7),ring(16,16,5,2));

// Foundry and ordnance. Negative seams matter more than an outline.
const casting = stamp('M2 10L16 2L21 11L23 12L9 21ZM3 26H16V30H2ZM19 26H30V30H19Z', 'M25 14Q31 24 25 24Q20 24 25 14Z');
const hammer = stamp('M3 18Q5 9 13 5L18 2L23 9L17 13L11 12ZM20 2L24 1L31 8L27 12ZM12 15L17 14L28 26L23 30Z');
const anvil = stamp('M2 8H13V5H30V12H25L21 17H12Q5 15 2 8ZM12 19H21Q20 23 26 24V27H7V24Q12 23 12 19Z');
const furnace = stamp('M9 2H23V6H9ZM10 8H22L24 13H8ZM5 15H27L30 29H23V23Q16 14 9 23V29H2Z',
  'M11 28Q11 23 16 20Q19 23 17 25L21 23Q22 27 19 29H12Z');
const pot = stamp('M2 13H30V18H2ZM5 20H27L22 28L10 30ZM9 21L12 26L15 25L13 21Z',
  'M6 10Q8 4 11 2Q12 7 15 8L19 1L22 5L26 3L24 11Z');
const flask = stamp('M10 2H22V6H20V12L29 26L27 29H5L3 26L12 12V6H10ZM15 7V13L10 21Q15 18 22 21L17 13V7Z',
  disc(14,17,1.5) + disc(24,8,2));
const ball = stamp(disc(16,18,11.5) + 'M7 16Q9 10 15 10V13Q11 13 10 16Z',
  'M15 6L17 2L21 3L20 6ZM22 1L28 3L30 10L25 6Z');
const powder = stamp('M9 8H23L27 13H5ZM5 15H27V23H5ZM6 25H26L23 29H9Z' + disc(16,19,2.5),
  disc(8,5,2) + disc(16,3,2) + disc(23,4,2));
const scatter = stamp('M2 23L12 12L20 20L9 30ZM13 10L17 6L26 15L22 19Z' + disc(26,5,3.5) + disc(29,13,2),
  disc(19,3,1.8) + disc(28,23,2) + disc(7,12,2.5));
const cannon = stamp('M2 16L24 5L27 13L5 22ZM24 3L28 1L31 12L29 14Z' + ring(18,22.5,7,3),
  'M2 25L9 21L10 28L2 30ZM24 18L29 16V21H26Z');
const trajectory = stamp('M3 18C6 -2 23 -2 28 13L31 11L29 21L20 16L24 14C19 4 10 5 7 18Z' + disc(5,24,3.5),
  'M15 29L23 22L26 24L31 22L29 29Z');
const helm = stamp('M3 14Q4 5 13 4V2H19V4Q28 5 29 14H18V24L14 27V14ZM4 17H11V29L4 25Z',
  'M21 17H28V25L21 29Z');
const shield = stamp('M3 6L16 2L29 6L27 19Q24 25 16 30Q8 25 5 19ZM16 6L8 9L9 18L16 25L23 18L24 9Z',
  'M16 7L23 9L22 17L16 24Z');
const cuirass = stamp('M2 8L10 3Q16 11 22 3L30 8L27 15L23 12L24 21L16 25L8 21L9 12L5 15Z' +
  'M14 10H18L17 19L16 21L15 19Z','M8 23L16 27L24 23L25 27L16 30L7 27Z');
const scale = stamp('M2 8L10 3L16 8L22 3L30 8L27 16L23 12H9L5 16ZM8 14H15Q15 20 11 20Q8 20 8 14ZM17 14H24Q24 20 21 20Q17 20 17 14Z',
  'M7 20L11 22V28H6ZM13 22L16 19L19 22V28L16 30L13 28ZM21 22L25 20L26 28H21Z');
const mail = stamp('M2 7L11 3Q16 12 21 3L30 7L29 21H25V13H23V29H9V13H7V21H3ZM11 12L16 15L21 12V15L16 18L11 15ZM11 19L16 22L21 19V22L16 25L11 22Z');
const vambrace = stamp('M4 8L17 3L24 6L11 12ZM12 14L26 8L29 24L17 29ZM16 16L25 12V15L17 19ZM17 21L26 17V20L18 24Z',
  'M4 11L10 15L15 29L7 25Z');
const sword = stamp('M10 16L23 3L30 2L29 9L16 22ZM14 16L26 6L16 18ZM4 14L7 12L20 25L18 28L13 24L8 29L3 24L8 19Z',
  disc(3.8,28,2.4));
const axeSword = stamp('M11 15L18 7L29 4L25 15L17 21ZM4 15L7 13L19 25L17 28L12 24L6 30L2 26L8 20Z');
const lance = stamp('M16 1L26 19L16 22L6 19ZM16 8V18L21 17ZM12 23H20V27H12ZM14 28H18V31H14Z');
const halberd = stamp('M16 1L20 10L18 14V30H14V14L12 10ZM11 10L3 6Q6 15 2 23L11 18ZM20 10L30 15L20 17Z');
const bow = stamp('M2 12Q6 5 14 6L16 1L18 6Q26 5 30 12L29 16Q20 8 18 10L19 27L16 30L13 27L14 10Q11 8 3 16Z',
  'M2 18L12 21V24L2 21ZM20 21L30 18L30 21L20 24Z');
const dart = stamp('M4 25L16 12L11 11L30 2L21 21L20 16L7 29Z','M2 18L9 15L2 23ZM9 30L17 22L15 29Z');
const quill = stamp('M3 30L10 18L8 12Q13 2 29 2L24 10L18 11L23 13L18 18L13 18L15 21L10 22L5 30Z',
  'M13 24L21 20L15 25ZM23 18L28 11L27 16Z');
const braceRing = stamp(ring(14,18,12.5,8.6),'M10 2L24 1L31 12L28 17L25 9Z');

// A horse is turned into the wind. Separate armour plates share its profile,
// rather than putting a numeric stripe under three identical horse heads.
const mane = stamp('M2 22Q2 10 11 7L8 4Q15 4 18 7L12 12L6 14L9 16Z');
const muzzle = stamp('M9 28Q10 18 17 14L12 15L18 9L19 2L23 7L30 16L27 20L21 17L19 21L20 27Z' +
  'M20 9L25 13L21 13Z');
const horse = mane + muzzle + stamp('M12 27L20 26L25 30H8Z','M4 30L5 23L11 18L7 30Z');
const scaleHorse = place(horse,6,0,.83,.75) + stamp('M1 11L8 8L5 15L1 17ZM1 20L8 17L7 24L3 26ZM9 21L16 23L15 29L8 27ZM17 24L24 23L23 30L17 29Z');
const mailHorse = pair(stamp('M3 11L5 2L12 8H15V19L9 14L8 22L2 19ZM7 10L12 12L9 14Z',
  'M2 21L8 24L12 30H5Z')) + stamp('M12 18L16 22L20 18L22 24L19 29H13L10 24Z');
const plateHorse = stamp('M2 13L6 7L14 4L17 8L9 12ZM2 16L12 12L10 18L2 23ZM2 26L9 21L7 30H2Z' +
  'M10 30L13 17L18 12L20 1L24 7L30 17L26 21L22 18L19 21L23 30ZM19 9L22 13L26 13L22 9Z',
  'M15 9L12 13L13 16L17 12Z');
const hoof = stamp('M4 29Q-4 2 16 2Q36 2 28 29L20 28L22 23Q27 9 16 9Q5 9 10 23L12 28ZM4 13H7V16H4ZM25 13H28V16H25Z' +
  disc(7,22,1.5) + disc(25,22,1.5));
const saddle = stamp('M3 8L7 4Q13 16 24 11L26 5L30 6L28 19Q14 23 5 16ZM8 20L14 22V29L6 27Z',
  'M17 22H26L24 28H17Z');
const drum = stamp('M2 11H30V15H2ZM4 25H28V29H4ZM4 17H9L6 23H4ZM12 17H20L16 23ZM23 17H28V23H26Z' +
  'M4 4L6 1L20 9H13ZM17 5L27 1L28 4L21 7Z','M9 23L12 19L14 23ZM18 23L20 19L23 23Z');
const horn = stamp('M1 10L10 1L13 4L4 13ZM7 13L14 6Q21 16 30 5Q29 27 8 29L7 24Q16 22 7 13Z' +
  'M11 11L13 9L18 14L16 16Z');
const camp = stamp('M1 18L16 6L31 18ZM4 20H28V29H20L16 21L12 29H4ZM15 5V1L26 3L17 6Z',
  'M8 13L8 8L13 6ZM24 13V8L19 6Z');
const eye = stamp('M1 16Q16 -5 31 16Q16 37 1 16Z'+disc(16,16,7.3),disc(16,16,4.8));
const watch = stamp('M3 13L12 5H21L29 13ZM6 15H26V21H6ZM9 16V19H12V16ZM20 16V19H23V16Z' +
  'M9 23H23L26 29H6ZM15 6V1H25L21 3L25 5H17V6Z');
const beacon = stamp('M6 17H26L23 21H9ZM10 23H22L25 30H7Z','M2 13L4 9L6 15ZM26 14L30 7L29 13Z') +
  place(fire,7,0,.58,.54);
const gate = stamp('M3 3H9V7H13V3H19V7H23V3H29V13H3ZM5 15H27L29 29H20V22Q16 16 12 22V29H3Z');
const slit = stamp('M5 3H27V29H5ZM14 6H18V13H23V16H18V25H14V16H9V13H14Z');
const turret = stamp('M1 6H5V9H9V6H13V9H17V6H21V14H1ZM3 16H19V29H2ZM6 19V24H9V19ZM13 19V24H16V19Z',
  'M23 6H26V9H28V6H31V14H23ZM21 16H29L30 28H21Z');
const lantern = stamp('M7 6L13 3L19 3L25 6V10H7ZM9 12H23V23H9ZM12 14V21H15V14ZM17 14V21H20V14ZM7 25H25V28H7Z' +
  'M1 10L6 14V17ZM25 14L31 10L25 18Z','M15 29H17V31H15Z');
const bowHull = stamp('M2 9L16 3L30 9L24 25L17 30V17L27 10L16 7L5 10L15 17V30L8 25Z',
  'M8 10L16 9L24 10L16 15Z');
const sail = stamp('M2 19H30L26 26Q16 31 6 26ZM14 2V17H4Q11 10 14 2ZM17 4Q26 6 29 16H17Z');
const net = stamp('M3 5Q16 1 29 5L25 15L18 22H14L7 15ZM7 7L11 11L14 7ZM13 12L16 15L19 12L16 9ZM18 7L21 11L25 7Z' +
  'M9 14L13 18L14 16L11 13ZM18 16L19 18L23 14L21 13Z') + waves;
const chain = stamp('M3 10L9 5Q15 1 20 9L16 13L14 11L16 9Q14 5 11 8L6 13Q4 16 9 17L6 20Q-1 18 3 10Z' +
  'M13 14L21 7Q28 3 30 11Q31 15 24 20L21 18Q30 11 24 10L16 17Z') + waves;

// Trade and learning: a rolled grant, an open codex, and a bound ledger
// have different outer contours; their subjects are never conveyed by type.
const wagon = stamp('M2 14Q2 3 12 3H21Q30 3 30 14L26 16Q26 8 21 8Q17 8 17 15H2ZM3 17H29V20H3Z',
  'M19 15Q19 10 22 10Q24 10 24 15Z') + wheels;
const coin = stamp(ring(16,16,14,10.5),'M7 15L12 17L16 10L20 17L25 15L22 22H10Z');
const satchel = stamp('M6 3L13 5L18 2L25 4L21 10H11ZM11 12H21Q37 30 21 30H11Q-5 30 11 12Z' +
  'M16 15L11 22L16 27L21 22Z','M22 9L29 10L27 13L31 16L28 18Z');
const scales = stamp('M14 3H18V6H28V9H18V26L23 27V30H9V27L14 26V9H4V6H14ZM1 18H12Q6 27 1 18ZM20 18H31Q26 27 20 18Z',
  'M2 16L5 10H8L11 16H9L6 12L4 16ZM21 16L24 10H27L30 16H28L25 12L23 16Z');
const scroll = stamp('M5 8Q5 3 10 3H26Q23 4 23 9V21H13L10 25H5ZM9 9V12H19V9ZM9 15V18H16V15Z',
  'M13 23H29Q30 29 24 29H7Q12 28 13 23ZM25 10Q25 3 28 3L30 10Z');
const ledger = stamp('M8 3H27V29H8ZM11 9V12H23V9ZM11 15V18H23V15ZM11 21V24H18V21Z',
  'M3 5L6 3V29L3 27Z');
const book = stamp('M2 5Q10 4 15 9V28Q10 24 2 25ZM17 9Q22 4 30 5V25Q22 24 17 28ZM6 10V13L12 15V12ZM20 16V19L26 17V14Z');
const chart = stamp('M2 7L11 3L21 7L30 3V25L21 29L11 25L2 29ZM4 20L10 11L15 18L20 12L28 22H23L20 17L15 23L10 16L7 21Z');
const cross = stamp('M12 3H20V12H29V20H20V29H12V20H3V12H12Z');
const leaf = stamp('M3 28L12 19Q8 5 30 3Q28 24 15 21L6 30ZM15 18L24 8L18 18Z',
  'M2 6Q10 8 10 16Q2 15 2 6Z');
const orrery = stamp(ring(16,14,12,9) + 'M10 28H22L25 31H7Z') +
  stamp('M2 21L28 4L30 7L4 24Z','M11 4L15 3L22 24L18 25Z');
const shrine = stamp('M2 27H30V30H2ZM7 22H25V25H7ZM11 17H21V20H11Z') +
  place(spark,8,0,.5,.5);

// Small subject-specific variations. Keep the most recognisable contour
// full-width; crowns, wheels or subjects in a shaft use the remaining space.
const seal = icon => place(icon,0,0,.78,.86) + stamp(ring(25,24,5,1.9),'M22 28L21 31L25 30L29 31L28 28Z');
const crusade = stamp('M4 3H7V30H4ZM9 4Q17 2 23 5L30 5L26 12L30 20Q21 21 16 18L9 18Z' +
  'M15 7V10H12V13H15V16H19V13H22V10H19V7Z');
const standard = stamp('M3 2H6V30H3ZM8 4L19 4L30 10L8 15Z') + place(helm,9,13,.65,.56);
const lanternPath = place(lantern,0,4,.7,.85) + place(lantern,18,0,.42,.6);
const tournament = stamp('M3 6L6 2L15 10L9 12ZM29 6L26 2L17 10L23 12ZM2 27L8 21L11 24L6 30ZM30 27L24 21L21 24L26 30Z') +
  place(shield,7,8,.56,.78);
const greatWall = place(turret,0,0,.61,.69) + place(wall,1,18,1,.45) + place(watch,17,2,.45,.62);
const barbs = stamp('M2 25L10 16L8 12L17 13L14 8L30 2L24 18L19 15L20 24L16 22L7 30Z',
  'M5 15L2 7L11 10ZM14 28L22 23L24 30Z');
const steelArrow = stamp('M12 19L21 3L31 1L29 11L13 20ZM11 14L4 21L8 22L2 28L5 30L11 24L12 29L18 22Z');
const riders = place(horse,0,0,.83,1) + stamp('M25 5L28 1L31 5L29 7V29H26V7Z');
const wind = stamp('M2 9L16 3L13 10ZM3 17L10 13L9 19ZM1 25L8 22L7 28Z') + place(horse,8,2,.77,.95);
const forage = place(crop,0,0,.45,.8) + place(saddle,10,8,.72,.75);
const forward = stamp('M2 29L6 22L10 29ZM12 29L16 22L20 29ZM22 29L26 22L30 29Z');
const buttress = stamp('M3 30L6 22H11V30ZM21 30V22H26L29 30Z');
const gallows = stamp('M2 26H30V30H2ZM5 22H27V24H5Z');
const axle = place(mill,0,3,.73,.84) +
  stamp('M21 8L25 4Q35 14 25 27L21 24L24 20H21V12H24Z');
const bombs = place(ball,0,5,.7,.83) + place(ball,16,0,.5,.57);
const lanceRibbon = place(lance,1,0,.75,1) + stamp('M19 9L30 11L26 15L31 20L21 19Z');
const pikePair = place(lance,-3,6,.61,.77) + place(lance,10,0,.76,1);
const well = ore => shaft + place(ore,6,12,.62,.68);
const ironTower = stamp('M2 3H7V8H13V3H19V8H25V3H30V14H2ZM4 16H28V27H4ZM7 20H13V24H7ZM19 20H25V24H19Z',
  'M2 29H30V31H2Z');
const turretBase = stamp('M2 22H7V25H13V22H19V25H25V22H30V30H2Z');

const heavyBow = stamp('M1 11Q8 4 13 6L16 1L19 6Q24 4 31 11L30 15Q23 10 19 10L20 28L16 31L12 28L13 10Q9 10 2 15ZM15 11H17V22H15Z',
  'M2 17L11 13V17L6 19L11 22V26L2 22ZM21 13L30 17V22L21 26V22L26 19L21 17Z');
const burningBolt = place(fire,0,0,.5,.53) + place(dart,3,3,.96,.96);
const phalanx = place(shield,0,3,.72,.9) + place(lance,17,0,.5,1);
const tithe = stamp(ring(16,16,14,11)) + place(cross,7,7,.56);
const breeding = place(horse,0,0,.77,1) + stamp('M26 11Q35 25 26 26Q19 25 26 11Z');
const obsidian = stamp('M2 27L9 18L5 15L9 10L18 9L22 4L30 1L29 9L24 13L23 22L18 26L14 22L6 30Z' +
  'M11 14L19 12L26 6L19 17L19 21Z');
const scriptorium = place(book,0,12,1,.6) + place(spark,8,0,.5,.56);

// Guild technologies: waterwheel, balanced hoist, sieve and timber rails.
const waterwheel = stamp(ring(16,12,11,8) + disc(16,12,3)) +
  stamp('M15 3H17V21H15ZM7 11H25V13H7Z', 'M9 7L11 5L23 17L21 19ZM9 17L21 5L23 7L11 19Z') + waves;
const hoist = stamp('M2 4H30V8H2ZM11 10H15V26H19V30H6V26H10ZM16 10H21L16 16ZM3 9H8V16H3Z',
  'M23 9H26V18H23Z') + stamp('M18 21L24.5 16L31 21V28H18ZM22 21H27L24.5 19Z');
const sieve = stamp('M2 8H30V11H2ZM4 13H28L25 18H7Z' + disc(11,22,2) +
  disc(21,22,2) + disc(16,28,2.5), 'M5 6L12 2L17 4L22 1L28 6Z' + disc(6,27,1.5) + disc(26,27,1.5));
const rails = stamp('M1 30L9 21H13L7 30ZM31 30L23 21H19L25 30Z', 'M9 24H23V27H9Z');

export const technology = {
  bellows_timing: waterwheel, counterweight_jigs: hoist,
  powder_grading: sieve, horse_rail_haulage: above(horse,rails),
  'age-dark': belfry, 'age-feudal': halls, 'age-castle': citadel, 'age-imperial': crown,
  loom, wheelbarrow: barrow, hand_cart: cart, harvest_baskets: basket, horse_collar: collar,
  hearth_kinship: hearth, village_militia_levy: helm,
  heavy_plow: plow, crop_rotation: field, imperial_harvest: royal(granary), field_rations: ration,
  pastoral_herding: cattle, steppe_nomadic_herds: above(cattle,stride),
  double_bit_axe: axe, bow_saw: bowSaw, two_man_saw: saw, log_sleds: above(log,sledge),
  timber_sledges: sawLogs + sledge, timber_framing: joint,
  ore_prospecting: pick, stone_mining: stone, stone_shaft_mining: well(stone),
  gold_mining: ingots, gold_shaft_mining: well(ingots), vein_refining: above(ingots,gallows),
  mine_carts: oreCart, pulley_scaffolding: winch,
  masonry: wall, master_masonry: mason, architecture: arch, waterwheel_milling: above(mill,waves),
  hydraulic_watermills: aqueduct, siege_engineers: hammer, chemistry: flask,
  ballistics: trajectory, iron_axles: axle, ironclad_rams: ram, greased_torsion_springs: above(gear,stride),
  granulated_powder: powder, shrapnel_canisters: scatter, arson: fire, heated_shot: ball,
  forging: anvil, iron_casting: casting, blast_furnace: furnace, crucible_steel: pot,
  man_at_arms: axeSword, long_swordsman: sword, champion: royal(sword),
  pikeman: lance, halberdier: halberd, tempered_spearheads: pikePair,
  light_cavalry: horse, cavalier: riders, squires: above(helm,stride),
  bloodlines: breeding, husbandry: hoof, forced_march_drums: drum,
  crossbowman: bow, arbalester: heavyBow, heavy_crossbow_bolts: steelArrow,
  fletching: quill, bodkin_arrow: dart, bracer: vambrace, thumb_ring: braceRing,
  scale_mail_armor: scale, chain_mail_armor: mail, plate_mail_armor: cuirass,
  scale_barding: scaleHorse, chain_barding: mailHorse, plate_barding: plateHorse,
  town_watch: eye, town_patrol: watch, frontier_signal_fires: beacon,
  arrowslits: slit, murder_holes: above(gate,stamp(disc(6,26,3.7) + disc(16,26,3.7) + disc(26,26,3.7))),
  fortified_casemates: turret, bastion_artillery_ports: above(turret,wheels), imperial_field_fortifications: gate,
  coastal_chain_boom: chain, signal_lantern_network: lanternPath, gillnets: net, clinker_hulls: bowHull,
  careening: sail, dry_dock: above(sail,buttress), naval_ram_prows: above(bowHull,forward),
  shipwright: above(hammer,waves), steam_rail_haulage: above(gear,wheels), armored_supply_bogies: above(shield,wheels),
  ordnance_standardized_bore: above(cannon,gallows), byzantine_greek_fire_siphons: above(fire,waves),
  heavy_caravans: wagon, armed_caravans: above(helm,wheels), caravan_ledgers: above(ledger,wheels),
  coinage_charter: coin, bullion_standard: scales, merchant_exemptions: above(scroll,stride),
  guilds_tax: satchel, royal_exchequer: royal(satchel), world_clearinghouse: above(coin,gallows),
  urban_charters: scroll, chartered_ledgers: ledger, imperial_bureaucracy: royal(arch),
  imperial_guild_charter: seal(scroll), grand_merchant_guild: above(arch,gallows),
  monumental_patronage: above(arch,buttress), burgage_crafts: above(hammer,stamp('M3 24H15V29H3ZM17 24H29V29H17Z')),
  sanctity: spark, fervor: above(cross,stride), monastic_chronicles: book,
  illumination: scriptorium, theocracy_tithe: tithe,
  sanctuary_alms: above(cross,stamp('M2 24Q8 22 16 25L30 21Q27 28 17 30L2 28Z')),
  herbal_medicine: leaf, abbey_scriptorium: above(quill,gallows),
  sovereign_crusade: crusade, house_of_wisdom_astronomy: orrery,
  royal_war_college: royal(book), lionheart_cavalry_drills: royal(hoof),
  chivalric_tournaments: tournament, skaldic_war_chants: above(horn,gallows),
  volcanic_glass_tempering: above(stone,forward), muster_roll_call: standard,
  m21_march_column: above(wagon,stride), m21_watch_districts: above(eye,turretBase),
  m21_trail_survey: chart, m21_hospital_stations: cross, m21_siege_arrows: burningBolt,
  m21_rider_barbs: barbs, m21_remount_posts: forage, m21_shock_saddles: saddle,
  spec_heavy_phalanx: phalanx, spec_swift_raiders: wind,
  spec_royal_mint: royal(coin), spec_imperial_granaries: granary,
  spec_heavy_bombardment: bombs, spec_rapid_engineering: above(hammer,stride),
  ut_arsenal_rotations: above(cuirass,stride), ut_berserk_horn: horn,
  ut_caravan_bonds: above(coin,wheels), ut_cataphract_trample: above(plateHorse,forward),
  ut_cistern_rolls: above(scroll,waves), ut_dawn_procession: above(spark,stride),
  ut_estate_lances: lanceRibbon, ut_furnace_gauges: above(furnace,gallows),
  ut_golden_altar: shrine, ut_great_wall_masonry: greatWall,
  ut_hearth_muster: above(hearth,stride), ut_heavy_barding: royal(plateHorse),
  ut_heavy_siegecraft: above(ram,forward), ut_imperial_themes: royal(citadel),
  ut_iron_crenellations: ironTower, ut_kurultai_spoils: above(satchel,stride),
  ut_nomadic_camp: camp, ut_northern_raid: above(sail,stride), ut_oasis_caravan: above(wagon,waves),
  ut_obsidian_blades: obsidian, ut_repeating_trigger: above(bow,stride),
  ut_siege_artillery: cannon, ut_steel_gears: gear, ut_wind_gallop: above(stamp(bolt),stride),
};
