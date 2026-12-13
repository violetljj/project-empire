// The same 32-unit cutouts serve small counters and large selection marks.
// A glyph has two values of light. The rest is the field itself.
import { buildings } from './sigils-buildings.js';
import { units } from './sigils-units.js';
import { technology } from './sigils-tech.js';

const solid = d => `<path d="${d}"/>`;
const facet = d => `<path d="${d}" fill="var(--sigil-mid)"/>`;
const trace = (d, w = 2.3) => `<path d="${d}" stroke="currentColor" stroke-width="${w}" fill="none"/>`;
const point = (x,y,r) => `<circle cx="${x}" cy="${y}" r="${r}"/>`;
const turn = (body, a) => `<g transform="rotate(${a} 16 16)">${body}</g>`;
const formation = points => points.map(([x,y]) => solid(`M${x} ${y-4}l4 4-4 4-4-4Z`)).join('');
const crown = solid('M3 8L11 14L16 4L21 14L29 8L26 22H6ZM7 24H25V27H7Z');
const arrow = solid('M16 2L28 17L18 13V29H14V13L4 17Z');
const shield = solid('M4 7L16 2L28 7V14Q28 24 16 30Q4 24 4 14ZM16 6V26Q25 20 25 14V9Z');
const sword = solid('M29 3L27 11L14 22L10 18L21 5ZM6 16L8 14L18 24L16 26L12 23L6 30L2 26L9 20Z');
const book = solid('M2 6Q10 4 15 8V28Q9 24 2 25ZM30 6Q23 4 17 8V28Q22 24 30 25ZM5 10V12L12 13V11ZM5 15V17L12 18V16Z');
const voice = solid('M3 11H9L18 4V28L9 21H3Z');
const aim = trace('M3 16H9M16 3V9M23 16H29M16 23V29M16 6a10 10 0 1 1 0 20a10 10 0 1 1 0-20') + point(16,16,3);
const snow = [0,60,120].map(a => turn(trace('M16 2V30M11 5L16 10L21 5M11 27L16 22L21 27'),a)).join('');
const returnPath = trace('M5 18A11 11 0 1 1 14 27',3) + solid('M1 10L5 21L14 13Z');
const arc = trace('M5 24Q16 -10 27 24',2.8) + point(5,24,3.5) + solid('M20 20L30 16L29 27Z');
const pin = solid('M16 30C11 24 5 18 5 13A11 11 0 1 1 27 13Q27 19 16 30ZM16 8a5 5 0 1 0 0 10a5 5 0 1 0 0-10Z');
const flag = solid('M5 3H8V30H5ZM10 5Q14 2 20 5T30 5L26 11L30 18Q25 21 19 18T10 18Z');
const tent = solid('M11 3L16 8L21 3L23 5L18 10L30 28H2L14 10L9 5ZM11 25H21L16 16Z');
const eye = solid('M1 16Q16 -5 31 16Q16 37 1 16ZM16 9a7 7 0 1 0 0 14a7 7 0 1 0 0-14Z') + point(16,16,3.5);
const person = point(16,9,6) + solid('M4 28L5 22Q6 17 16 17Q26 17 27 22L28 28Z');
const up = solid('M3 13L16 3L29 13V19L16 10L3 19Z') + facet('M3 23L16 13L29 23V29L16 20L3 29Z');
const bolt = solid('M16 2H26L18 13H28L9 31L13 19H4Z');
const ring = trace('M16 3a13 13 0 1 1 0 26a13 13 0 1 1 0-26');
const dice = solid('M4 4H28V28H4ZM10 7a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM16 13a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM22 19a3 3 0 1 0 0 6a3 3 0 1 0 0-6Z');
const resources = {
  food: solid('M15 11C8 6 1 11 3 19Q6 31 13 29L16 28Q25 33 29 19C31 11 24 6 17 11ZM6 18Q6 12 12 12V15Q9 15 9 18ZM15 9Q18 1 27 2Q25 9 15 9Z'),
  wood: solid('M4 16L16 4Q21 0 26 5L13 18Q10 15 4 16ZM14 20L28 7Q32 12 27 17L15 29Q17 24 14 20Z') + point(8,24,6),
  gold: solid('M16 2A14 14 0 1 0 16 30A14 14 0 1 0 16 2ZM16 6L24 16L16 26L8 16Z') + facet('M16 10L21 16L16 22Z'),
  stone: solid('M2 20L9 6L21 3L14 14L6 24ZM9 26L17 15L29 20L26 28ZM19 13L24 5L30 17Z'),
  pop: point(12,10,6) + solid('M2 27V24Q2 18 12 18T22 24V27Z') + facet('M19 6A5 5 0 1 1 19 14Q21 10 19 6ZM20 18Q30 17 30 24V27H24Q25 20 20 18Z'),
};
const controls = {
  ...resources, aim, sword, shield, dice, idle: person, regent: crown, ageUp: up,
  // Two standards, civic hall, steward and circlet. Match the open strokes
  // of the help and options buttons at their 21px optical size.
  realms: trace('M5 29V4Q11 1 17 5T28 5L24 11L28 17Q23 20 16 16T5 16M10 22Q16 20 21 23T28 24'),
  ministry: trace('M2 12L16 3L30 12ZM7 16V24M16 16V24M25 16V24M3 28H29'),
  steward: trace('M10 10a6 6 0 1 1 12 0a6 6 0 1 1-12 0M4 28Q5 19 11 19L16 25L21 19Q27 19 28 28'),
  councilCrown: trace('M3 9L10 14L16 5L22 14L29 9L26 22H6ZM7 27H25'),
  home: buildings.house, ecoTab: buildings.farm, techTab: book, milTab: sword, fieldStakes: buildings.field_stakes,
  move: turn(arrow,45), retreat: turn(arrow,180), attackMove: sword + facet('M19 20L29 17L26 28Z'),
  attackGround: aim, patrol: returnPath, pivot: turn(returnPath,90), signalPin: pin, rally: flag,
  check: trace('M5 17L12 24L27 8',3.4), close: trace('M6 6L26 26M26 6L6 26',2.8),
  stop: solid('M10 3H22L29 10V22L22 29H10L3 22V10ZM8 14H24V18H8Z'),
  carry: solid('M11 9L8 3H24L21 9ZM11 11H21Q39 29 16 29T11 11ZM16 14L12 20L16 25L20 20Z'),
  bell: solid('M3 24L7 18V13Q7 6 14 5V2H18V5Q25 6 25 13V18L29 24ZM10 16H13Q12 10 16 8Q10 8 10 16ZM12 26H20Q16 34 12 26Z'),
  garrison: solid('M3 3H9V7H13V3H19V7H23V3H29V13H26V29H18V21H23L16 13L9 21H14V29H6V13H3Z'),
  defend: shield + facet('M16 6L25 9V14Q25 20 16 26Z'), shelter: tent, scout: units.scout_cavalry, vision: eye,
  lobby: buildings.town_center,
  unload: solid('M13 3H19V14H26L16 24L6 14H13ZM3 23H8V27H24V23H29V30H3Z'),
  slaughter: solid('M12 9C19 -4 37 8 27 20Q23 25 14 23L9 18Q9 12 12 9ZM7 19L13 25L10 28Q10 32 6 30L5 27Q0 27 2 23Z'),
  campPack: up, campUnpack: turn(up,180),
  rebuild: solid('M3 9L12 2L22 6L29 14L24 19L17 13L7 30L2 26L13 10Z'),
  trade: solid('M2 9H21V4L30 11L21 18V13H2ZM30 23H11V28L2 21L11 14V19H30Z'),
  advisor: book, research: solid('M4 29L8 20L4 17L14 6L29 2L25 17L14 28L11 24ZM10 19L22 9L12 21Z'),
  prestige: crown + facet('M10 29H22V31H10Z'), pause: solid('M7 5H13V27H7ZM19 5H25V27H19Z'),
  speed: solid('M3 5L16 16L3 27ZM16 5L30 16L16 27Z'), boltSmall: bolt,
  follow: point(22,9,6) + solid('M3 22L15 12L18 28L12 24L6 30L2 26L9 21Z'),
  formationLine: formation([[5,16],[16,16],[27,16]]), formationBox: formation([[6,6],[26,6],[6,26],[26,26],[16,16]]),
  formationStaggered: formation([[6,7],[19,7],[12,16],[26,16],[6,25],[19,25]]),
  formationFlank: formation([[5,12],[10,22],[16,6],[22,22],[27,12]]),
  pierceShield: shield + facet('M31 2L23 16L21 12L9 23L19 9L15 8Z'), statRange: arc,
  compass: ring + solid('M23 7L19 19L9 25L13 13ZM16 14L14 16L16 18L18 16Z'),
  discard: solid('M3 7H11V3H21V7H29V10H3ZM6 12H26L24 29H8ZM11 15L12 26H14V15ZM18 15V26H20L21 15Z'),
  forestCover: solid('M16 1L6 14H10L2 24H14V30H18V24H30L22 14H26Z'),
  frost: snow, icebound: snow + trace('M3 28H29'), ford: trace('M3 11Q8 7 16 11T29 11M3 21Q8 17 16 21T29 21',3.4),
  highGround: solid('M1 27L13 5L25 27ZM9 18L13 15L17 18L13 11Z') + facet('M17 9L21 4L31 27H27Z'),
  soundOn: voice + trace('M21 11Q26 16 21 21M25 6Q34 16 25 26'), soundOff: voice + trace('M22 12L30 20M22 20L30 12'),
  gear: trace('M13 2H19L20 6L23 8L27 7L30 12L27 15V17L30 20L27 25L23 24L20 26L19 30H13L12 26L9 24L5 25L2 20L5 17V15L2 12L5 7L9 8L12 6Z') +
    trace('M16 11a5 5 0 1 0 0 10a5 5 0 1 0 0-10'),
  helpBar: ring + trace('M11 12C11 6 21 6 21 12Q21 14 18 16Q16 17 16 19',2.6) + point(16,24,1.85),
  split: trace('M16 29V20L6 8M16 20L26 8',3) + solid('M2 4H13L3 15ZM30 4H19L29 15Z'),
  techTree: trace('M5 24V15H27V24M16 24V7') + formation([[16,6],[5,25],[16,25],[27,25]]),
  palette: solid('M19 29C0 33 -4 4 16 3C30 2 34 20 26 20Q15 19 19 29ZM9 11a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM17 6a3 3 0 1 0 0 6a3 3 0 1 0 0-6ZM24 11a3 3 0 1 0 0 6a3 3 0 1 0 0-6Z'),
};

const library = { controls, buildings, units, technology };
export function engraving(set, name, cls = 'hud-svg') {
  if (!Object.hasOwn(library, set) || !Object.hasOwn(library[set], name)) return;
  return `<span class="${cls} engraving" aria-hidden="true"><svg viewBox="0 0 32 32" focusable="false"
    fill="currentColor" fill-rule="evenodd" stroke="none" stroke-linecap="round" stroke-linejoin="round">${library[set][name]}</svg></span>`;
}
