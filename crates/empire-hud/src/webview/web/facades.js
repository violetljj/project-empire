import { roofline } from './rooflines.js';
import { buildings } from './sigils-buildings.js';

// Elevations share the 56 mark; use negative space for openings, not strokes.
const inkPath = (d, opacity = 1) => '<path fill-rule="evenodd" d="' + d + '" opacity="' + opacity + '"/>';
const strokes = (d, w = 1.7) => '<path fill="none" stroke="currentColor" stroke-width="' + w + '" d="' + d + '"/>';
const copies = (n, fn) => Array.from({ length: n }, (_, i) => fn(i)).join('');
const moveMark = (x, y, s, mark) => '<g transform="translate(' + x + ' ' + y + ') scale(' + s + ')">' + mark + '</g>';
const pennant = (x, y) => moveMark(x, y, 1, inkPath('M0 0H1.7V15H0ZM1 1C7 -2 10 4 17 1L13 5L17 7C10 10 8 4 1 8Z'));
const spruce = (x, h, y = 56) => moveMark(x, y, h / 42, inkPath('M-1 0V-6H-12L-6-16H-10L-4-26H-7L0-42L7-26H4L10-16H6L12-6H1V0Z'));
const stem = inkPath('M-1.4 0V-24Q-8-32 0-42Q8-33 1.4-24V0Z' + copies(3, i => 'M-2 ' + (-9 - i * 7) + 'q-9-1 -9-9q9 1 9 9 M2 ' + (-9 - i * 7) + 'q9-1 9-9q-9 1 -9 9'));
const post = inkPath('M8 56V23H6V14H11V18H15V14H20V18H24V14H29V23H27V56ZM16 26V33H19V26ZM16 38V43H19V38Z');
const cabin = inkPath('M6 37L26 18H45V11H50V24L59 37H41L25 22L10 37Z') +
  inkPath('M12 56V38L25 26L38 38V56H30V46Q25 41 20 46V56ZM23 35H27V40H23Z') +
  inkPath('M40 39H54V56H40ZM45 43V49H49V43Z', .72);
const temple = inkPath('M4 29L32 12L60 29ZM18 25H46L32 17Z M7 31H57V34H7Z M6 51H58V53H6Z M3 54H61V56H3Z' + copies(5, i => 'M' + (10 + 10 * i) + ' 36h5v13h-5Z'));
const clockLoft = inkPath('M19 31H45V56H36V47Q32 42 28 47V56H19ZM25 34V41H28V34ZM36 34V41H39V34Z M15 29L32 12L49 29Z');
const portico = inkPath('M4 56V36H60V56H54V46Q49 40 44 46V56H38V44Q32 35 26 44V56H20V46Q15 40 10 46V56Z');
// The first row in the field follows the native command order.

const elevation = {
  farm: moveMark(17, 56, .71, '<g transform="rotate(-23)">' + stem + '</g>') + moveMark(32, 56, 1, stem) + moveMark(46, 56, .7, '<g transform="rotate(23)">' + stem + '</g>') + strokes('M5 48Q32 53 59 48M2 53Q32 57 62 53', 2),
  lumber_camp: spruce(29, 49) + spruce(13, 30) + spruce(49, 37) + inkPath('M3 53H26V56H3ZM37 50H62V56H37Z M37 45H48V48H37Z'),
  house: cabin,
  mining_camp: inkPath('M3 56L13 29L30 23L49 27L61 56H50L42 34H24L15 56ZM14 21L27 11L39 17L51 13L57 27L41 21L28 19ZM24 56L29 46L37 44L45 56Z') + strokes('M19 33L9 56M47 33L56 56M13 42H20M11 49H17', 2),
  market: inkPath('M5 35L14 21H50L59 35Z M10 42H14V56H10ZM50 42H54V56H50Z M16 48H48V56H16Z M18 45H25V41H18ZM28 46V42H38V46Z') + copies(6, i => inkPath('M' + (5 + i * 9) + ' 36h8q0 8 -8 0', i % 2 ? .7 : 1)) + pennant(31, 7),
  mill: inkPath('M21 56L25 31L32 24L39 31L43 56H35V49Q32 45 29 49V56Z M16 56V44H21L19 56Z M43 44H50V56H45Z', .75) +
    copies(4, i => '<g transform="translate(32 25) rotate(' + (32 + i * 90) + ')">' + inkPath('M-1.5 0V-26H7V-8H1.5V0ZM1-24V-22H4V-24ZM1-20V-18H4V-20ZM1-16V-14H4V-16Z') + '</g>') + '<circle cx="32" cy="25" r="3"/>',
  granary: inkPath('M3 31L19 17H46L61 31H36L19 20L6 31ZM8 56V33L19 24L31 33V56H26V41H13V56ZM17 31H21V37H17ZM33 33H56V56H33ZM37 37V47H40V37ZM43 37V47H46V37ZM49 37V47H52V37ZM30 15L37 8L44 15Z') + strokes('M14 43L25 55M14 55L25 43', 2),
  town_center: portico + inkPath('M2 34L11 22H21V34ZM43 34V22H53L62 34Z M23 34V18H41V34Z M30 22V29H34V22ZM20 16L32 4L44 16Z') + strokes('M32 1V8'),
  treasury_vault: temple + inkPath('M28 23L32 19L36 23Z'),
  wonder: inkPath('M11 36Q10 18 28 14L32 3L36 14Q54 18 53 36H47Q46 22 36 17Q44 25 44 36H20Q20 25 28 17Q18 21 17 36Z M5 38H59V41H5Z M3 54H61V56H3Z' + copies(6, i => 'M' + (7 + 9 * i) + ' 43h5v9h-5Z')),
  // Institutions
  university: temple + pennant(31, 0),
  monastery: inkPath('M9 56V30L18 8L27 30V56H22V43Q18 36 14 43V56ZM16 25V32H20V25Z M29 56V31H46L60 41H29ZM29 43H56V56H29ZM35 46V52H38V46ZM45 46V52H48V46Z') + strokes('M18 3V14M14 7H22'),
  blacksmith: moveMark(1, 10, .82, cabin) + inkPath('M42 26L44 13H42V10H54V13H52L54 26V56H47V29Z M45 7Q42 4 47 0Q44 4 49 7Z'),
  guild_hall: portico + inkPath('M1 34L13 19H51L63 34ZM23 31H41L32 22ZM23 17V12H29V17ZM35 17V12H41V17Z') + strokes('M20 14H44', 2),
  // Training and defences
  war_camp: inkPath('M2 56Q23 40 31 17L25 56ZM62 56Q41 40 33 17L39 56Z') + pennant(31, 4),
  barracks: portico + inkPath('M4 34L16 21H48L60 34Z') + pennant(15, 7) + pennant(45, 7),
  archery_range: '<circle cx="32" cy="29" r="18" fill="none" stroke="currentColor" stroke-width="5"/><circle cx="32" cy="29" r="10" fill="none" stroke="currentColor" stroke-width="3"/><circle cx="32" cy="29" r="4"/>' + strokes('M22 46L16 56M42 46L48 56', 4),
  stable: moveMark(-1, 13, .77, cabin) + inkPath('M40 56V47L45 42L47 36L52 34L51 28L55 32L59 40L55 43L51 39L52 49L49 56Z'),
  dock: inkPath('M3 43H61L50 54H14ZM30 9L6 40H30ZM34 17L55 40H34Z') + pennant(31, 4),
  siege_workshop: moveMark(2, 11, .8, cabin) + '<circle cx="47" cy="44" r="10" fill="none" stroke="currentColor" stroke-width="4"/>' + strokes('M37 44H57M47 34V54M41 38L53 50M41 50L53 38', 1.8),
  outpost: inkPath('M13 28L32 13L51 28ZM17 30H47V34H17ZM21 35H25L22 56H18ZM39 35H43L46 56H42Z') + strokes('M22 36L42 56M42 36L22 56', 3) + pennant(31, 1),
  watch_tower: moveMark(11, -11, 1.2, post) + pennant(31, 3),
  keep_tower: moveMark(10, -12, 1.22, post) + inkPath("M6 56V39H13V56ZM49 56V39H56V56Z") + pennant(30, 2),
  palisade_gate: inkPath("M5 56V30L12 19L19 30V56H14V43H10V56ZM45 56V30L52 19L59 30V56H54V43H50V56ZM19 32L32 18L45 32ZM20 34H44V40H20Z"),
  palisade_wall: copies(6, i => inkPath('M' + (6 + 9 * i) + ' 56v-19l3.5-7l3.5 7v19Z')) + strokes('M2 42H62M2 51H62'),
  stone_wall: inkPath('M3 56V31H11V36H18V31H27V36H37V31H46V36H53V31H61V56Z M7 41H24V43H7ZM28 41H45V43H28ZM16 48H33V50H16ZM37 48H54V50H37Z'),
  stone_gate: moveMark(0, 17, .7, post) + moveMark(39, 17, .7, post) + inkPath('M21 56V32H43V56H40V45Q32 31 24 45V56Z'),
  castle: moveMark(-2, 16, .72, post) + moveMark(41, 16, .72, post) + clockLoft + pennant(31, 1),
  chapter_house: portico + inkPath('M7 34L32 13L57 34H35V28H41V25H35V20H30V25H24V28H30V34Z') + pennant(31, 1),
  jousting_arena: portico + pennant(8, 14) + pennant(31, 7) + pennant(54, 14) + strokes('M9 22V39M32 19V39M55 22V39', 2)
};

const thicket = inkPath('M-1 0V-5Q-8-6 -3-16L0-25L3-16Q8-6 1-5V0Z');
const fenceMark = strokes('M-10-6H10M-8 0V-9M8 0V-9M0 0V-8', 1.7);

const scenery = {
  farm: moveMark(2, 0, .82, fenceMark),
  lumber_camp: moveMark(-1, 0, .48, spruce(0, 36, 0)),
  house: moveMark(-3, 0, .92, thicket) + moveMark(4, 0, .6, thicket),
  mining_camp: moveMark(-3, 0, .7, thicket),
  market: moveMark(0, 0, .72, fenceMark),
  mill: moveMark(-2, 0, .59, thicket) + moveMark(4, 0, .88, thicket),
  granary: moveMark(0, 0, .95, fenceMark),
  town_center: moveMark(0, 0, 1.15, thicket),
  treasury_vault: moveMark(-4, 0, .78, thicket) + moveMark(3, 0, .98, thicket),
};

// Keep the opening and the position of the windmill hub constant across ages.
// Only the silhouette over the door, the wings of the hall and the street grow.
const thatch = inkPath('M3 44L27 19H40L61 44H52L28 25L10 44Z M12 56V45L28 30L45 45V56H34V46H23V56Z') +
  inkPath('M47 45H54V56H47Z', .68);
const porch = inkPath('M5 56V38H12V56ZM52 56V38H59V56Z M1 36L13 23H22V36ZM42 23H51L63 36H42Z', .76);
const steeple = inkPath('M18 56V28H46V56H38V42Q32 34 26 42V56ZM14 26L32 12L50 26Z') + pennant(31, 1);
const belfry = inkPath('M19 25L12 10L5 25Z M59 25L52 10L45 25Z M7 27H17V34H7ZM47 27H57V34H47Z');
const western = {
  dark: { house: thatch, town_center: steeple },
  feudal: { house: moveMark(3.2, 5.6, .9, cabin), town_center: porch + steeple },
  imperial: { town_center: belfry + elevation.town_center, house: cabin + pennant(30, 4) },
};

export function facade(id, civ, age) {
  const art = roofline(civ, id, age) ?? western[age]?.[id] ?? elevation[id];
  // Smaller regional buildings already have individual 32-unit engravings.
  const die = Object.hasOwn(buildings, id) ? buildings[id] : buildings.house;
  const face = art ?? moveMark(5, 7, 1.7, die);
  const verge = scenery[id];
  return `<svg class="frontage" viewBox="0 0 64 60" fill="currentColor" fill-rule="evenodd" aria-hidden="true">${face}</svg>` +
    (verge ? `<svg class="verge" viewBox="-12 -28 24 30" fill="currentColor" aria-hidden="true">${verge}</svg>` : '');
}
