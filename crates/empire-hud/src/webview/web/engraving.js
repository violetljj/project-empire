// The same 32-unit cutouts serve small counters and large selection marks.
// A glyph has two values of light. The rest is the field itself.
import { buildings } from './sigils-buildings.js';
import { wild } from './sigils-wild.js';
import { units } from './sigils-units.js';
import { technology } from './sigils-tech.js';

const solid = d => `<path d="${d}"/>`;
const facet = d => `<path d="${d}" fill="var(--sigil-mid)"/>`;
const trace = (d, w = 2.3) => `<path d="${d}" stroke="currentColor" stroke-width="${w}" fill="none"/>`;
const point = (x,y,r) => `<circle cx="${x}" cy="${y}" r="${r}"/>`;
const turn = (body, a) => `<g transform="rotate(${a} 16 16)">${body}</g>`;
const formation = points => points.map(([x,y]) => solid(`M${x} ${y-4}l4 4-4 4-4-4Z`)).join('');
const reflect = shape => `<g transform="translate(32 0) scale(-1 1)">${shape}</g>`;
const wingPair = shape => shape + reflect(shape);
const crown = solid('M2 9L9 14L16 3L23 14L30 9L27 23Q16 20 5 23ZM16 10L13 15L16 19L19 15ZM5 25Q16 22 27 25L26 29Q16 26 6 29Z');
const arrow = solid('M16 2L28 17L18 13V29H14V13L4 17Z');
const shield = solid('M16 1Q22 5 29 5C29 17 27 25 16 31C5 25 3 17 3 5Q10 5 16 1ZM16 4.5Q12 7 6 7.5Q6 21 16 27Q26 21 26 7.5Q20 7 16 4.5Z' +
  'M15 7V24Q9 19 8.5 9.5Q12 9 15 7Z') + facet('M17 7Q20 9 23.5 9.5Q23 19 17 24Z');
// One edge of the blade catches light. A clear notch above the fuller
// keeps the guard legible when the weapon is crossed or struck through.
const hilt = solid('M7 22L8 18Q16 20.8 24 18L25 22L18 22.8L17.6 29L19 31L16 34.5L13 31L14.4 29L14 22.8Z');
const blade = solid('M16 -3L19.6 3L19 16.7Q16 17.5 13 16.7L12.4 3ZM16 1L14.6 5L15 15H16Z');
const sword = turn(blade + hilt,45);
const openPalm = solid('M8 22L2 14Q1 11 4 11L9 15V5A1.7 1.7 0 0 1 12.4 5V13L14 12V2.6A1.7 1.7 0 0 1 17.4 2.6V12L19 12.5V4A1.7 1.7 0 0 1 22.4 4V13L24 14V8A1.7 1.7 0 0 1 27.4 8V16Q27.4 19 25 22ZM10 16Q16 17 17 21Q17 15 10 16Z' +
  'M8 24H25L27 30H6ZM16.5 24.7L14 27L16.5 29.3L19 27Z');
const sentry = solid('M4 3H10V8H13V3H19V8H22V3H28V11L25 14H7L4 11ZM8 16H24L26 26H19V22A3 3 0 0 0 13 22V26H6ZM3 28H29V31H3Z');
const noAttack = solid('M16 1L19 4L18 6V8H25L23 12L19 11L13 17V11L9 12L7 8H14V6L13 4Z' +
  'M13 24L19 18V25L16 31L13 25Z') + solid('M2 26L26 2L28 4L4 28Z');
const pursuit = solid('M1 12H10L13 15H19L15 8L31 16L15 24L19 18H13L10 21H1L6 16Z')
  + facet('M2 5H9L13 9H6ZM2 28H9L13 24H6Z');
const book = solid('M1 7Q8 5 14.8 9V28Q9 24 1 25ZM31 7Q24 5 17.2 9V28Q23 24 31 25Z' +
  'M4 11V13Q8 13 12 15V13Q8 11 4 11ZM4 16V18Q8 18 11 19.5V17.5ZM22 7L28 6.5V16L25 14L22 16Z');
const voice = solid('M3 11H9L18 4V28L9 21H3Z');
const aim = trace('M3 16H9M16 3V9M23 16H29M16 23V29M16 6a10 10 0 1 1 0 20a10 10 0 1 1 0-20') + point(16,16,3);
const snow = [0,60,120].map(a => turn(trace('M16 2V30M11 5L16 10L21 5M11 27L16 22L21 27'),a)).join('');
const returnPath = trace('M5 18A11 11 0 1 1 14 27',3) + solid('M1 10L5 21L14 13Z');
const arc = trace('M5 24Q16 -10 27 24',2.8) + point(5,24,3.5) + solid('M20 20L30 16L29 27Z');
const pin = solid('M16 30C11 24 5 18 5 13A11 11 0 1 1 27 13Q27 19 16 30ZM16 8a5 5 0 1 0 0 10a5 5 0 1 0 0-10Z');
const flag = solid('M5 3H8V30H5ZM10 5Q14 2 20 5T30 5L26 11L30 18Q25 21 19 18T10 18Z');
const tent = solid('M11 3L16 8L21 3L23 5L18 10L30 28H2L14 10L9 5ZM11 25H21L16 16Z');
const eye = solid('M1 16Q16 -5 31 16Q16 37 1 16ZM16 9a7 7 0 1 0 0 14a7 7 0 1 0 0-14Z') + point(16,16,3.5);
const person = solid('M1 13L8 9L12 4H20L24 9L31 13ZM10 15H23L20 22L16 24L12 22ZM4 30L6 25L10 23L16 27L22 23L27 25L29 30Z');
const up = solid('M3 13L16 3L29 13V19L16 10L3 19Z') + facet('M3 23L16 13L29 23V29L16 20L3 29Z');
const bolt = solid('M16 2H26L18 13H28L9 31L13 19H4Z');
const ring = trace('M16 3a13 13 0 1 1 0 26a13 13 0 1 1 0-26');
const dice = solid('M4 4H28V28H4ZM10 7a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM16 13a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM22 19a3 3 0 1 0 0 6a3 3 0 1 0 0-6Z');
// Paired values and broad counters matter at the 18–23px sizes on the ruler.
const resources = {
  food: solid('M15 10C7 6 1 11 2.8 19C4 25 8 31 12.5 30L16 29Q18 28 20 30C26 30 30 20 29 15Q27 7 17.8 10L14.5 3L11.2 4ZM6.2 19C5 15 8 11 12 12Q9 14 9 19Z')
    + solid('M17 8Q18 1 27 1Q26 8 17 8Z'),
  wood: solid('M2 19L15 5Q20 0 25 4L13 16Q7 14 2 19ZM15 18L27 6Q32 11 28 16L15 29Q18 23 15 18ZM13 11L17 7L15 11Z')
    + solid('M14.5 23.8A6.5 6.5 0 1 0 1.5 23.8A6.5 6.5 0 1 0 14.5 23.8ZM12 24A4 4 0 1 0 4 24A4 4 0 1 0 12 24Z') + point(8,24,1.8),
  gold: solid('M11 5H20L23 12H8ZM4 15H13L15 22H1ZM19 15H28L31 22H17Z')
    + facet('M1 23.8H15V27H1ZM17 23.8H31V27H17Z'),
  stone: solid('M2 17L8 8L17 4L20 10L11 19ZM13 21L21 12L28 15L31 24L24 28L15 27Z')
    + facet('M2 19L10 21L12 27L4 25ZM20 4L26 6L29 13L22 10Z'),
  pop: solid('M5 10C5 2 18 2 18 10C18 13 15 17 11.5 17S5 14 5 10ZM1 28L2 23L8 18L11.5 22L15 18L21 23L22 28Z')
    + facet('M19 5C28 2 31 15 23 16L19 15Q22 10 19 5ZM18.5 18L24 17L30 22L31 28H24L23 22Z'),
};
const standard = solid('M5 1L8 5L6 8V30H3.5V8L2 5ZM8 6C16 2 20 12 30 7L25 14L29 21C20 25 16 15 8 19ZM11 8.5V11C17 10 20 17 25 12Q19 13 15 9Z');
const mantle = solid('M5 19C10 17 5 5 16 2Q24 3 25 15L28 19L22 21L18 18Q21 16 21 11L17 7Q11 10 11.5 13L14 18L10 21ZM9 22L16 27L23 22Q29 24 30 29H2Q3 24 9 22Z')
  + facet('M14 12L17 10L19.3 12L18 16L16 18L14 16Z');
const homestead = solid('M2 16L16 3L21 8V4H26V13L30 17H26V29H19V20H13V29H6V17H2ZM16 8L10 14H22ZM9 18V23H11V18ZM21 18V23H23V18Z');
const clockwork = Array.from({length:8}, (_,i) => turn(solid('M12 7L13 1.8H19L20 7Z'),45*i)).join('')
  + trace('M16 6a10 10 0 1 1 0 20a10 10 0 1 1 0-20',3.8) + trace('M16 11.8a4.2 4.2 0 1 1 0 8.4a4.2 4.2 0 1 1 0-8.4',2);
const help = ring + solid('M10 12C9 5 23 5 22 12Q22 15 18 17L17 20H14.6Q14 17 17 14C21 10 15 7 13.6 11A1.8 1.8 0 0 1 10 12Z') + point(15.9,24,2);
const detachment = (numbers, dx, dy) => numbers.map((count, row) =>
  Array.from({ length: count }, (_, col) => {
    const x = 16 + (col - (count - 1) / 2) * dx;
    const y = 16 + (row - (numbers.length - 1) / 2) * dy;
    return solid(`M${x-3} ${y-3}h6v4l-3 2.6-3-2.6Z`);
  }).join('')).join('');
const pincer = wingPair(solid('M14 29Q-1 21 5.5 9L2 7L13 2L12 14L9 11C5 17 10 22 14 24Z'))
  + solid('M16 15L19 18L16 21L13 18Z');
const guardPair = solid('M10 24V20Q16 22 22 20V24H17.5V28L19 30L16 33L13 30L14.5 28V24Z');
const crossed = turn(guardPair + solid('M16 -3L19 3L18.5 19H13.5L13 3Z'),45)
  + turn(guardPair + solid('M16 -3L19 3L18.5 11H13.5L13 3Z'),-45);
const edict = solid('M10 3H27Q24 5 24 10V15Q20 13 16 16Q13 18 14 22H5V9Q5 3 10 3ZM9 9V11H21V9ZM9 14V16H15V14ZM1 24H13V28H6Q1 28 1 24Z')
  + facet('M26 10Q26 6 28 5Q31 7 31 10Z') + point(21.5,21,5)
  + solid('M17 25L21 28L17 31L15 31ZM26 25L29 31H26L22 28Z');
const controls = {
  ...resources, aim, sword, shield, dice, idle: person, regent: crown, ageUp: up,
  swords: crossed, caravan: units.trade_cart,
  breach: solid('M3 4H9V9H12V4H18L11 15H16L8 26H4L7 15L3 11ZM22 5H28V12L25 15L28 26H13L22 12H17Z')
    + facet('M1 28H11V31H1ZM14 28H31V31H14Z'),
  laurel: trace('M4 29L24 8M12 21L11 12M17 16L23 17', 1.8) +
    solid('M22 10Q21 3 30 1Q29 10 22 10ZM17 14Q12 11 17 3Q21 10 17 14ZM10 19Q4 17 6 8Q12 11 10 19ZM17 16Q22 11 30 15Q23 21 17 16ZM11 23Q18 20 24 25Q14 28 11 23Z'),
  scroll: edict,
  lowerFlag: trace('M5 3V29', 2.6) + solid('M8 10Q14 7 21 11T30 11L26 17L30 23Q23 26 18 22Q13 19 8 22Z'),
  pennon: trace('M6 4V29', 2.5) + '<path fill="var(--seat)" d="M9 4H29L21 10L29 16H9Z"/><path fill="var(--title)" d="M9 19H21L9 24Z"/>',
  locate: trace('M7 25L25 7M10 7H25V22', 2.5),
  realms: standard, steward: mantle, councilCrown: crown,
  ministry: trace('M2 12L16 3L30 12ZM7 16V24M16 16V24M25 16V24M3 28H29'),
  home: homestead, ecoTab: buildings.farm, techTab: book, milTab: sword, fieldStakes: buildings.field_stakes,
  move: turn(arrow,45), retreat: turn(arrow,180), attackMove: sword + facet('M2 11L10 5H16L10 11ZM21 22L27 16V22L21 30Z'),
  attackGround: aim, patrol: returnPath, pivot: turn(returnPath,90), signalPin: pin, rally: flag,
  check: trace('M5 17L12 24L27 8',3.4), close: trace('M6 6L26 26M26 6L6 26',2.8),
  stop: openPalm,
  carry: solid('M11 9L8 3H24L21 9ZM11 11H21Q39 29 16 29T11 11ZM16 14L12 20L16 25L20 20Z'),
  bell: solid('M3 24L7 18V13Q7 6 14 5V2H18V5Q25 6 25 13V18L29 24ZM10 16H13Q12 10 16 8Q10 8 10 16ZM12 26H20Q16 34 12 26Z'),
  garrison: solid('M3 3H9V7H13V3H19V7H23V3H29V13H26V29H18V21H23L16 13L9 21H14V29H6V13H3Z'),
  pursue: pursuit, guard: sentry, cease: noAttack, defend: shield,
  shelter: tent, scout: units.scout_cavalry, vision: eye,
  lobby: buildings.town_center,
  unload: solid('M13 3H19V14H26L16 24L6 14H13ZM3 23H8V27H24V23H29V30H3Z'),
  slaughter: solid('M12 9C19 -4 37 8 27 20Q23 25 14 23L9 18Q9 12 12 9ZM7 19L13 25L10 28Q10 32 6 30L5 27Q0 27 2 23Z'),
  campPack: up, campUnpack: turn(up,180),
  rebuild: solid('M3 9L12 2L22 6L29 14L24 19L17 13L7 30L2 26L13 10Z'),
  trade: solid('M2 9H21V4L30 11L21 18V13H2ZM30 23H11V28L2 21L11 14V19H30Z'),
  advisor: book, research: solid('M4 29L8 20L4 17L14 6L29 2L25 17L14 28L11 24ZM10 19L22 9L12 21Z'),
  prestige: crown + facet('M10 29H22V31H10Z'), pause: solid('M7 5H13V27H7ZM19 5H25V27H19Z'),
  resume: solid('M8 4L28 16L8 28Z'),
  speed: solid('M1 4Q13 9 24 5Q24 14 13 13Q5 11 1 4ZM5 13Q12 16 20 14Q16 22 5 13ZM9 20L19 18 24 22 30 23Q33 27 29 28H15L10 25Z'), boltSmall: bolt,
  follow: point(22,9,6) + solid('M3 22L15 12L18 28L12 24L6 30L2 26L9 21Z'),
  // A split advance and staggered ranks represent different orders, not a chosen one.
  mixedStances: solid('M14 29V20L5 11L1 15V2H14L10 6L17 13L15 15L20 19V29Z') +
    facet('M17 13L23 7L19 3H31V15L27 11L21 17Z'),
  mixedRanks: formation([[6,6],[6,16],[6,26],[16,6],[16,16],[16,26]]) +
    facet('M26 7L30 11 26 15 22 11ZM26 17L30 21 26 25 22 21Z'),
  formationLine: detachment([4], 7.8, 0) + facet('M1 23H31V26H1Z'),
  deployLine: point(5,23,4) + point(27,23,4) + trace('M5 23H27') +
    solid('M14 19V11H8L16 2L24 11H18V19Z'),
  formationBox: detachment([3,3,3], 9.4, 9.4),
  formationStaggered: detachment([2,1,2], 19, 10), formationFlank: pincer,
  pierceShield: solid('M3 7L14 2 19 4 16 8 14 6 7 10Q7 22 15 27Q23 23 24 15L28 12Q29 23 15 31Q2 26 3 7ZM31 1L27 13 24 10 14 22 11 19 21 8 18 6Z'), statRange: arc,
  compass: ring + solid('M23 7L19 19L9 25L13 13ZM16 14L14 16L16 18L18 16Z'),
  discard: solid('M3 7H11V3H21V7H29V10H3ZM6 12H26L24 29H8ZM11 15L12 26H14V15ZM18 15V26H20L21 15Z'),
  forestCover: solid('M16 1L6 14H10L2 24H14V30H18V24H30L22 14H26Z'),
  frost: snow, icebound: snow + trace('M3 28H29'), ford: trace('M3 11Q8 7 16 11T29 11M3 21Q8 17 16 21T29 21',3.4),
  highGround: solid('M1 27L13 5L25 27ZM9 18L13 15L17 18L13 11Z') + facet('M17 9L21 4L31 27H27Z'),
  soundOn: voice + trace('M21 11Q26 16 21 21M25 6Q34 16 25 26'), soundOff: voice + trace('M22 12L30 20M22 20L30 12'),
  gear: clockwork, helpBar: help,
  split: trace('M16 29V20L6 8M16 20L26 8',3) + solid('M2 4H13L3 15ZM30 4H19L29 15Z'),
  techTree: trace('M5 24V15H27V24M16 24V7') + formation([[16,6],[5,25],[16,25],[27,25]]),
  palette: solid('M19 29C0 33 -4 4 16 3C30 2 34 20 26 20Q15 19 19 29ZM9 11a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM17 6a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM24 11a3 3 0 1 0 0 6a3 3 0 1 0 0-6Z'),
};

const library = { controls, buildings, units, technology, wild };
export function engraving(set, name, cls = 'hud-svg') {
  if (!Object.hasOwn(library, set) || !Object.hasOwn(library[set], name)) return;
  return `<span class="${cls} engraving" aria-hidden="true"><svg viewBox="0 0 32 32" focusable="false"
    fill="currentColor" fill-rule="evenodd" stroke="none" stroke-linecap="round" stroke-linejoin="round">${library[set][name]}</svg></span>`;
}
