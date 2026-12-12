// A 32-unit engraving. A closed contour is silhouetted in ink, a facet has
// no outline, and a graver line can catch the light or cut into the surface.
// Assemble the dies once. Updates to the command card only select a string.
const fill = metal => 'var(--cut-' + metal + ')';
const plate = (d, c = 'bone') => '<path fill="' + fill(c) + '" d="' + d + '"/>';
const plane = (d, c = 'light') => '<path fill="' + fill(c) + '" stroke="none" d="' + d + '"/>';
const line = (d, c = 'line', w = 1.6) => '<path fill="none" stroke="' + fill(c) + '" stroke-width="' + w + '" d="' + d + '"/>';
const disc = (x, y, r, c = 'gold') => '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + fill(c) + '"/>';
const at = (art, x, y, scale = 1, angle = 0) => '<g transform="translate(' + x + ' ' + y + ') scale(' + scale + ') rotate(' + angle + ' 16 16)">' + art + '</g>';
const ray = n => Array.from({ length: n }, (_, i) => i * 360 / n);
const star = plate('M16 1L19.5 12.5L31 16L19.5 19.5L16 31L12.5 19.5L1 16L12.5 12.5Z', 'gold') + plane('M16 3V16H3L13 13ZM29 16H16V29L19 19Z');
const sun = ray(8).map(a => at(plane('M14.5 6L16 1L17.5 6Z', 'gold'), 0, 0, 1, a)).join('') + disc(16,16,9,'gold') + plane('M8 16Q10 7 18 8L13 12Z');
const grain = line('M13 30Q20 17 15 6','gold',2.6) + plate('M16 11Q11 6 16 1Q21 6 16 11ZM16 17Q9 16 9 9Q15 10 16 17ZM17 18Q16 10 24 8Q24 15 17 18ZM16 24Q8 22 8 16Q15 16 16 24ZM16 25Q16 18 24 17Q22 24 16 25Z','gold') + plane('M11 10L14 15L11 13ZM19 15L22 10L21 14ZM15 8L16 3L17 6Z');
const apple = plate('M13 10Q10 4 15 3L16 8Q21 1 27 5Q24 12 16 10L16 13Z','leaf') +
  plate('M15 11C21 7 29 9 28 17C27 24 23 30 19 30L15 29C9 33 4 24 3 18C2 10 9 7 15 11Z','red') +
  plane('M26 14Q28 23 20 28L16 27Q24 26 26 14Z','amber') + line('M7 17Q7 13 11 13','light',2.5);
const log = plate('M4 13L19 3Q25 1 28 7L29 11L13 23Z','copper') + plane('M10 17L27 6L28 10L13 22Z','amber') +
  line('M12 12L21 6','bone',1.5) + disc(9,18,6,'gold') + line('M7 20Q4 15 9 15Q13 15 11 20L9 19','amber',1.7);
const ore = plate('M1 24L6 12L15 6L24 8L31 22L21 28L9 28Z','steel') +
  plane('M14 7L17 16L8 25L3 23L7 13ZM18 17L24 10L30 22L21 27Z','slate') +
  plane('M7 13L15 7L22 9L16 12ZM18 17L24 10L27 15Z') + line('M14 8L17 16L20 27M17 16L28 15','line',1.25);
const ingot = plate('M2 20L5 11L18 7L27 10L30 18L14 24Z','gold') +
  plane('M14 18L26 12L29 18L14 23Z','amber') + plane('M6 12L18 8L25 10L14 14Z') + line('M5 12L14 15L27 10M14 15V23','amber',1.3);
const people = plate('M18 27V18Q19 15 25 16Q31 17 31 26Z','blue') + disc(23,10,4.5,'shade') +
  plate('M2 29Q2 18 12 17Q22 18 23 29Z') + plane('M12 18L16 25L18 20Q21 22 22 28H10Z','gold') +
  disc(12,10,6,'bone') + plane('M7 10Q9 5 15 6L11 8L10 12Z');
const goods = {
  food: at(apple,0,0,.97) + at(grain,15,4,.54,24),
  wood: at(log,1,0,.96,-4) + at(log,2,8,.92,5),
  gold: at(ingot,10,12,.7) + at(ingot,0,13,.74) + at(ingot,3,-1,.81) + at(star,19,0,.37),
  stone: ore + at(ore,16,18,.44), pop: people,
};
const shield = plate('M3 6Q10 6 16 2Q22 6 29 6L27 19Q25 26 16 31Q7 26 5 19Z','gold') +
  plate('M7 9L16 6L25 9L24 18Q23 23 16 27Q9 23 8 18Z','blue') +
  plane('M16 7V26Q22 22 23 17L24 10Z','deep') + plane('M6 7L15 4L10 7L6 16Z') + at(star,10,10,.38);
const sword = plate('M10 19L22 5L30 2L28 10L14 23Z','steel') + plane('M12 19L24 5L28 4L13 21Z') +
  plate('M5 14L10 15L18 23L18 28L14 25L11 23L7 28L4 25L9 20Z','gold') + disc(5,27,3,'copper');
const pennant = plate('M8 5Q15 1 21 6L30 5L25 11L29 17Q23 19 18 16Q12 13 8 16Z','gold') +
  plane('M11 7Q17 4 21 9L25 9L20 13Q15 10 11 13Z','blue') +
  line('M7 5V29','bone',2.8) + disc(7,4,2.3) + line('M2 29H14','gold',2.5);
const bell = plate('M4 24Q9 21 8 14Q8 7 14 6L14 3H18V6Q24 7 24 14Q23 21 28 24L27 26H5Z','gold') +
  plane('M21 10Q20 21 24 23H15L19 17Z','amber') + line('M11 17Q10 10 15 9','light',2.4) + line('M7 22H25','amber') + plate('M12 26H20Q19 33 12 26Z');
const cross = line('M6 6L26 26M26 6L6 26','bone',4.2);
const aim = disc(16,16,11,'blue') + disc(16,16,7,'deep') + disc(16,16,3,'gold') + line('M16 1V9M16 23V31M1 16H9M23 16H31','bone',2.6);
const bag = plate('M12 11L8 3L16 5L22 3L20 11Q31 20 27 26Q24 31 16 30Q5 31 4 24Q3 18 12 11Z','gold') +
  plane('M20 13Q24 26 9 28Q27 31 26 22Z','amber') + line('M10 10L21 10','deep',2.7) + line('M8 20L12 14','light',2.3) + at(star,11,14,.37);
const book = plate('M2 7L10 6L16 9L22 6L30 7V27L22 26L16 29L10 26L2 27Z','gold') +
  plate('M4 4Q11 3 16 8Q21 3 28 4V23Q21 22 16 26Q11 22 4 23Z') +
  plane('M17 10L27 6V22L17 25Z','shade') + line('M16 9V25M7 10L12 12M7 15L12 17M20 12L25 10M20 17L25 15','amber',1.4);
const quill = plate('M4 29L10 17Q13 4 29 2Q28 10 26 13L21 14L24 16Q17 22 11 22L6 30Z') +
  plane('M9 23L27 5L20 13L17 18Z','gold') + line('M5 29Q12 18 23 9','amber',1.7);
const person = plate('M4 29L6 21L12 17V10L17 7L22 10L20 17L27 22L29 29Z','blue') +
  plate('M10 10Q10 4 17 4Q24 6 23 13L21 18L15 20L11 17Z') +
  plane('M16 8L22 10L21 16L18 19L15 18L19 15Z','shade') +
  line('M11 12L16 12M20 12H22','line',1.8) + line('M10 20L17 26L22 20','gold',2.3);
const hat = plate('M3 11L8 8L10 4L22 4L24 8L30 11L29 12H4Z','gold') +
  plane('M9 9L12 5L19 5L15 9Z') + line('M9 9H24','amber');
const worker = plate('M3 29L5 23L12 19H20L27 23L29 29Z','blue') +
  plane('M6 24L11 22L17 29H12ZM21 21L23 22L20 29H16Z','gold') +
  plate('M9 11L22 10L21 14L23 17L21 18L20 21L16 22L12 19L9 18Z') +
  plane('M10 12L20 13L16 15L14 18L16 21L12 18L10 17Z','shade') +
  line('M18 15H20M12 11L12 15','deep',1.5) + hat;
const horse = plate('M7 30Q17 23 15 16L10 18L5 22L1 18L9 8L9 3L14 6L18 2V6Q28 7 30 28Z') +
  plane('M16 7Q23 12 19 25L12 29L28 27L23 11Z','blue') + plane('M23 9L27 18L25 18L28 26L29 23L27 14Z','gold') +
  line('M5 14L10 18L18 9M10 18L17 23','amber',1.9) + disc(11,11,1.2,'line');
const wheel = disc(16,16,13,'amber') + disc(16,16,10,'deep') + line('M6 16H26M16 6V26M9 9L23 23M23 9L9 23','bone',2.1) + disc(16,16,3);
const crown = plate('M3 7L10 14L16 3L22 14L29 7L26 25H6Z','gold') + plane('M6 12L10 17L16 8L21 17L26 12L24 20H8Z','amber') +
  line('M7 22H25','light',2.2) + disc(16,16,2.4,'blue') + disc(4,7,1.9) + disc(28,7,1.9);
const arrows = plate('M2 9H17V3L30 14L17 25V19H2Z') + plane('M3 14H27L18 22V17H3Z','gold');
const chevron = plate('M1 18L16 3L31 18L24 20L16 12L8 20Z','gold') + plate('M4 27L16 16L28 27H21L16 23L11 27Z');
const watch = plate('M1 16Q15 -4 31 16Q15 36 1 16Z') + disc(16,16,7,'blue') + disc(16,16,4,'deep') + disc(14,13,1.9,'light');

// The command set is intentionally freestanding: no medals behind motion,
// stance or economy orders. Silhouettes stay different at one em.
const circle = (x,y,r,c='gold',w=2) => '<circle fill="none" cx="'+x+'" cy="'+y+'" r="'+r+'" stroke="'+fill(c)+'" stroke-width="'+w+'"/>';
const tent = plate('M1 27L13 6L15 2L18 6L22 10L31 27Z') + plane('M16 6L29 26H18Z','gold') +
  plane('M9 26L15 12L19 26Z','deep') + line('M2 28H30M12 5H20','amber',2.3);
const hammer = plate('M3 25L17 11L21 15L7 29Z','copper') + plate('M9 8L16 3L26 10L29 17L24 19Z','steel') +
  plane('M10 8L16 4L23 10L19 13Z') + line('M14 8L18 11','gold',2.2);
const tower = plate('M7 28L9 13L5 10V4H10V7H14V3H18V7H22V4H27V10L23 13L25 28Z') +
  plane('M18 9H26L22 13L24 27H18Z','shade') + plane('M13 28V21Q16 16 19 21V28Z','deep') +
  line('M6 10H26M6 28H26','gold',2.1) + line('M12 14H14M18 14H20');
const formation = points => points.map(([x,y]) => plate('M'+x+' '+(y-4)+'l4 4l-4 4l-4 -4Z', y<12?'gold':'bone')).join('');
const flagPin = plate('M16 31L6 16Q1 3 16 2Q31 3 26 16Z','gold') + disc(16,12,6,'deep') + disc(16,12,3,'bone');
const tree = plate('M13 29V24H3L9 16H5L11 9H9L16 1L23 9H21L27 16H23L29 24H19V29Z','leaf') + plane('M16 5L20 9H17L23 15H18L25 22H16Z','deep') + line('M16 20V30','copper',3);
const checkmark = plate('M2 17L6 12L13 19L26 4L31 8L13 28Z');
const patrol = line('M4 17C2 5 18 -1 26 10M28 16C30 28 14 34 6 22','bone',3.5) +
  plane('M20 12L29 3L30 15ZM12 20L3 29L2 17Z','gold') + disc(16,16,3,'blue');
const rows = plate('M3 6H18L14 2H21L30 9L21 16H14L18 12H3Z','gold') + plate('M29 26H14L18 30H11L2 23L11 16H18L14 20H29Z');
const horn = plate('M2 12H8L17 5V27L8 20H2Z') + plane('M10 13L16 8V25L10 19Z','gold');
const snow = ray(6).map(a => at(line('M16 16V2M12 6L16 10L20 6','steel',2.3),0,0,1,a)).join('') + disc(16,16,3,'light');
const controls = {
  ...goods, aim, sword, shield, bell, patrol, carry:bag, vision:watch, rally:pennant, close:cross, check:checkmark,
  move:at(arrows,4,4,.8,-39), attackMove:at(arrows,8,8,.74)+at(sword,0,1,.82),
  attackGround:at(aim,0,7,.76)+at(arrows,10,2,.58,137), stop:plate('M9 3H23L29 9V23L23 29H9L3 23V9Z','red')+line('M8 16H24','bone',4),
  garrison:at(tower,5,0,.95)+at(arrows,0,13,.62), defend:shield+at(chevron,6,5,.62), shelter:tent+at(shield,16,15,.48),
  campPack:at(tent,2,7,.85)+at(chevron,6,0,.62), campUnpack:at(tent,2,7,.85)+at(chevron,6,-1,.62,180),
  rebuild:hammer, trade:rows,
  ecoTab:at(grain,-1,2,.9,-22)+at(grain,5,2,.89,22), milTab:at(sword,2,2,.9,90)+sword, techTab:book,
  research:at(book,-1,6,.87)+at(quill,7,-1,.81), advisor:at(book,0,5,.9)+at(star,16,0,.49),
  regent:crown, prestige:at(crown,2,-1,.9)+line('M7 27H25','bone',2.1), ageUp:chevron,
  pause:plate('M6 4H13V28H6ZM19 4H26V28H19Z'), speed:plate('M3 4L17 16L3 28Z')+plate('M15 4L30 16L15 28Z','gold'),
  retreat:at(arrows,0,-1,1,180), follow:disc(21,10,7,'bone')+at(arrows,2,12,.58,-40),
  formationLine:formation([[5,16],[16,16],[27,16]]), formationBox:formation([[6,6],[26,6],[6,26],[26,26],[16,16]]),
  formationStaggered:formation([[6,7],[19,7],[12,16],[26,16],[6,25],[19,25]]),
  formationFlank:formation([[4,12],[9,23],[16,7],[24,23],[28,12]]),
  pivot:at(patrol,3,3,.81,50), signalPin:flagPin, scout:at(horse,0,2,.95)+at(star,17,0,.46),
  boltSmall:plate('M18 1L4 18H14L11 31L28 12H18L23 1Z','gold'), pierceShield:shield+at(sword,10,0,.69),
  statRange:line('M4 23Q16 -8 28 22','bone',3)+disc(5,24,4)+plane('M19 20L31 15L29 28Z','gold'),
  compass:circle(16,16,12,'bone',2.3)+plate('M25 2L19 18L6 30L13 14Z','gold')+disc(16,16,2.3,'deep'),
  discard:at(bag,1,0,.9)+at(cross,14,13,.54), forestCover:tree, frost:snow, icebound:snow+line('M3 27L11 24L20 27L29 24','blue',3),
  ford:line('M2 13Q9 8 16 13T30 13M2 22Q9 17 16 22T30 22','steel',3)+disc(11,11,3)+disc(19,20,3),
  highGround:plate('M1 26L13 5L18 14L23 9L31 26Z','slate')+plane('M7 17L13 6L19 17L14 15L10 18L9 15Z')+at(pennant,10,0,.55),
  soundOn:horn+line('M21 11Q26 16 21 21M25 6Q34 16 25 26','gold',2.5), soundOff:horn+at(cross,16,8,.5),
  gear:ray(8).map(a=>at(plane('M13 2H19L20 11H12Z','bone'),0,0,1,a)).join('')+disc(16,16,10,'bone')+disc(16,16,5,'deep'),
  helpBar:circle(16,16,13,'gold',2)+line('M11 12C11 4 24 6 21 13Q20 15 17 17L16 20','bone',3)+disc(16,25,2,'bone'),
  split:at(arrows,2,2,.54,-136)+at(arrows,13,2,.54,-44)+line('M16 28V17','gold',3.2),
  techTree:line('M6 25V16H26V25M16 24V7','gold',2.4)+formation([[16,6],[6,25],[16,25],[26,25]]),
  palette:plate('M16 27C9 32 1 23 3 14C6 1 25 -2 29 13C31 23 23 18 20 23Z')+disc(10,13,3,'blue')+disc(19,9,3,'red')+disc(12,22,2.5),
  dice:plate('M2 10L16 3L30 10V23L16 30L2 23Z')+plane('M16 16L29 11V22L16 29Z','gold')+line('M2 10L16 16L30 10M16 16V29')+disc(16,10,2,'deep')+disc(8,19,2,'deep')+disc(21,22,1.5,'deep')+disc(26,16,1.5,'deep'),
};


// Architectural vignettes, seen from just above the lintel. The main identifying
// shape (mill sail, gable, sheaf, arcade, palisade) occupies the whole die.
const foot = line('M3 28H29','gold',2.3);
const cottage = plate('M5 14L15 6L27 15V28H5Z') + plane('M19 11L27 16V27H19Z','shade') +
  plate('M22 4H26V15H22Z','copper') + plate('M1 15L14 3L18 3L31 15L26 17L16 8L6 17Z','blue') +
  line('M4 14L15 4H18L27 13','gold',1.7) + plane('M12 28V21Q15 16 18 21V28ZM21 18H25V22H21ZM7 18H10V22H7Z','deep') + foot;
const shutters = line('M6 26V14M11 26V14M21 26V14M26 26V14','bone',3.6) + line('M7 26V15M22 26V15','shade',1.3);
const pediment = plate('M1 13L16 3L31 13Z','gold') + plane('M8 11L16 6L24 11Z','deep') + line('M3 14H29','bone',2);
const arcade = shutters + pediment + line('M5 26H27M2 29H30','gold',2.2);
const town = plate('M2 26V17L7 12H25L30 17V26Z','shade') + line('M2 17H30','gold',2.5) +
  plate('M9 27V11H23V27Z') + plate('M6 12L16 3L26 12Z','blue') + disc(16,13,2.1) +
  plane('M13 27V20Q16 16 19 20V27ZM4 20H7V24H4ZM25 20H28V24H25Z','deep') + at(pennant,13,0,.42) + foot;
const fort = at(tower,-2,5,.74) + at(tower,10,5,.74) +
  plate('M10 28V11L16 6L22 11V28Z','gold') + plate('M7 12L16 4L25 12Z','blue') +
  plane('M13 28V21Q16 16 19 21V28Z','deep') + line('M13 14H19','bone',1.8) + foot;
const barn = plate('M3 27V16L7 9L16 4L25 9L29 16V27Z','copper') + plate('M9 28V16H23V28Z','deep') +
  line('M1 16L6 8L16 3L26 8L31 16','gold',2.6) + line('M9 16L23 27M23 16L9 27M12 11H20','bone',1.9) + foot;
const field = plate('M1 18L17 11L31 17L16 30Z','amber') + line('M5 20L23 13M10 24L27 15M15 28L30 17','gold',2.4) +
  at(grain,0,2,.79,-22) + at(grain,12,1,.65,16);
const mill = plate('M6 29L10 13L16 6L22 13L26 29Z') + plane('M16 11L21 15L25 28H16Z','shade') + line('M16 24V28','deep',4) + foot +
  [0,90,180,270].map(a=>at(plate('M15 16L11 8L15 1L18 2L17 16Z','gold')+line('M16 15V3','bone',1.4),0,-1,1,a+38)).join('') + disc(16,15,3.2,'deep');
const trestle = plate('M1 9L29 5L31 10L2 14Z','gold') + line('M5 12L4 27M26 10L27 27','copper',3.4);
const timber = at(tree,12,0,.65)+at(trestle,0,-1)+disc(10,24,4.5,'copper')+disc(21,24,4.5,'copper')+disc(15.5,17,4.5)+line('M9 24H11M20 24H22M15 17H17','amber',1.9);
const mine = plate('M1 26L5 14L13 4L23 6L31 25Z','slate') + plane('M6 15L14 5L20 7L15 13L21 11L28 20Z','steel') +
  plate('M8 26L11 15H21L24 26Z','line')+line('M8 26L10 15H22L24 26M7 14H25','gold',2.4)+line('M14 22L10 29M18 22L22 29','bone',2.1);
const market = plate('M5 27V11H27V27Z','deep') + line('M6 15V26H26V15','copper',3.3) + line('M4 23H28','gold',3.3) +
  plate('M2 13L7 5H25L30 13V16Q26 20 23 15Q19 21 16 15Q12 20 9 15Q5 20 2 16Z') +
  plane('M10 6H14L13 15Q11 18 8 15ZM18 6H22L24 15Q22 18 19 15Z','blue')+line('M6 5H26','gold',2);
const waves = line('M2 26Q6 23 10 26Q14 29 18 26Q22 23 26 26L30 26','steel',2.3);
const ship = plate('M1 18L10 20H24L31 16L26 25H6Z','gold') + line('M15 2V20','bone',2) +
  plate('M16 3Q25 9 26 16L16 18Z') + plate('M12 5L12 17L3 16Z','blue') + waves;
const dock = line('M4 13V28M16 13V28M27 13V28','copper',3.2) + plate('M2 15L9 7H22L30 15L28 18H3Z','gold') +
  line('M8 10H23M5 14H27','amber') + at(pennant,11,0,.54) + waves;
const fire = plate('M15 30C4 28 2 16 9 9Q9 15 13 16C11 9 18 7 16 1Q24 4 22 15L26 10C30 17 29 27 19 30Z','red') +
  plane('M16 29C11 27 10 22 16 16Q16 20 21 19Q24 24 19 29Z','gold');
const anvil = plate('M2 10L14 12V9H30V16L22 18Q18 23 26 26V29H8V26L13 23V19Q6 18 2 10Z','steel') +
  plane('M14 13H29V16L21 17L17 22L14 23Z','slate') + line('M5 12H15M15 10H29','light',2) + at(star,3,0,.38) + line('M9 27H25','gold',2);
const keep = plate('M10 28L11 17H21L23 28Z','shade')+plate('M7 17V10H25V17Z')+plate('M4 10L16 2L28 10Z','blue')+
  plane('M10 11H14V15H10ZM18 11H22V15H18ZM14 28V21H18V28Z','deep')+line('M6 17H26M7 28H25','gold',2.3);
const archery = line('M5 29L14 10M27 29L19 8','gold',3.2) + disc(16,13,11,'bone') + disc(16,13,7,'red') + disc(16,13,3);
const pickets = [0,1,2,3,4].map(i=>at(plate('M1 28V10L4 4L7 10V28Z',i%2?'gold':'bone'),i*6,0)).join('') +
  line('M2 14H30M2 23H30','amber',2.4);
const wall = plate('M2 27V6H8V11H13V6H19V11H24V6H30V27Z','shade') +
  plane('M3 7H7V12H14V7H18V12H25V7H29V18H3Z') + line('M3 18H29M12 12V18M21 12V18M8 19V26M17 19V26M26 19V26','amber') + foot;
const arch = plate('M8 29V19Q16 6 24 19V29Z','gold') + plane('M12 29V20Q16 12 20 20V29Z','deep');
const steeple = plate('M3 27V18L10 14V10H22V14L29 18V27Z') + plate('M7 12L16 1L25 12Z','blue') +
  line('M16 15V22M13 17H19','amber',2.3) + line('M6 21V25M26 21V25','deep',2.2) + foot;
const dome = shutters+foot+plate('M4 14Q4 9 11 6L16 2L21 6Q28 9 28 14Z','blue')+
  plane('M7 12Q10 7 16 5L12 12Z') + line('M2 15H30','gold',2.5);
const step = plate('M2 28V22H6V16H10V10H22V16H26V22H30V28Z','gold') +
  plane('M15 11L12 28H20L17 11Z','amber') + line('M11 16H21M7 22H25','bone',1.6) + at(sun,8,0,.5);
const palisade = at(pickets,0,1,.98);
const store = at(barn,0,1,.99) + at(grain,10,9,.68,18);
const rail = line('M4 30L14 12M28 30L18 12','steel',2.8) + line('M11 18H21M8 23H24M5 28H27','gold',2.4);
const railDepot = rail + at(barn,6,-1,.64);
const beacon = at(tower,2,7,.85) + at(fire,7,0,.57);
const camp = tent + at(pennant,13,0,.5);
const guild = at(arcade,-1,1,1) + at(wheel,15,14,.52);
const estate = at(cottage,1,2,.89) + at(tree,11,3,.69);
const basilica = at(tower,-2,6,.77) + at(tower,10,6,.77) + at(dome,4,0,.76) + foot;
const gate = wall+arch;
const buildings = {
  house:cottage, town_center:town, farm:field, mill, lumber_camp:timber, mining_camp:mine, granary:store,
  dock, market, neutral_market:market, monastery:steeple, university:arcade, blacksmith:anvil,
  barracks:camp, archery_range:archery, stable:at(barn,0,5,.88)+at(horse,6,-1,.78), siege_workshop:at(trestle,0,0,.96)+at(wheel,8,10,.67),
  castle:fort, outpost:keep, watch_tower:at(keep,0,2,.95)+at(watch,9,-2,.54), keep_tower:tower,
  palisade_wall:palisade, stone_wall:wall, palisade_gate:pickets+arch, stone_gate:gate, field_stakes:at(pickets,2,2,.86,14),
  harbor_fort:at(fort,1,0,.92)+waves, wonder:at(basilica,0,2,.98)+at(star,9,0,.44),
  aqueduct_cistern:at(gate,0,-1,.99)+waves, aegis_hospital:steeple+at(shield,16,15,.5),
  arsenal:tower+at(shield,14,12,.58), guild_armory:at(wall,0,0,.89)+at(shield,9,4,.76),
  bellows_foundry:at(fire,3,0,.73)+at(anvil,0,6,.87), steam_foundry:barn+at(wheel,15,13,.55),
  caravanserai_palace:at(gate,1,5,.9)+at(dome,5,-1,.72), chapter_house:at(steeple,0,2,.96)+at(book,13,14,.59),
  estate_manor:estate, guild_hall:guild, imperial_academy:at(arcade,0,3,.93)+at(crown,8,0,.5),
  iron_rail_depot:railDepot, timber_rail_depot:railDepot+at(log,0,7,.51),
  jousting_arena:at(camp,0,4,.91)+at(horse,8,7,.76), khan_ger_fort:at(dome,0,2,.95)+at(pennant,13,0,.62),
  madrasa_dome:dome, mead_hall:at(barn,0,2,.96)+at(grain,16,6,.59),
  oasis_well:at(trestle,0,0,.95)+at(wall,5,10,.7)+waves, obsidian_forge:anvil+at(fire,13,0,.55),
  olive_estate:estate+at(apple,15,11,.56), ovoo_pasture:field+at(pennant,8,-1,.63), sun_pyramid:step,
  pagoda_beacon:at(keep,0,5,.92)+at(keep,5,-1,.69), runestone_circle:at(ore,0,5,.9)+at(star,8,1,.6),
  steppe_pasture:field+at(horse,7,-1,.59), steppe_slaughter_site:tent+at(apple,13,13,.63),
  stone_bastion:fort+at(shield,10,12,.49), theodosian_bastion:wall+at(tower,8,-1,.72), terraced_vineyard:field+at(tree,9,0,.67),
  theme_barracks:camp+at(shield,15,12,.55), trade_waystation:at(cottage,0,0,.93)+at(rows,11,10,.66),
  treasury_vault:at(gate,0,1,.95)+at(goods.gold,10,10,.67), war_camp:camp+at(shield,1,11,.59),
  ward_arsenal:beacon+at(shield,12,12,.59), ward_drill:at(keep,-1,0,.98)+at(pennant,14,0,.57), ward_workshop:at(keep,0,0,.94)+at(hammer,11,10,.69),
  landmark_feudal_eco:estate+at(grain,1,11,.59), landmark_feudal_mil:keep+at(shield,14,12,.57),
  landmark_castle_eco:guild+at(crown,10,-1,.43), landmark_castle_mil:fort+at(pennant,13,0,.44),
  landmark_imperial_eco:basilica+at(goods.gold,7,12,.65), landmark_imperial_mil:fort+at(crown,7,-1,.56),
};
Object.assign(controls, {home:cottage, castle:fort, lobby:arcade, fieldStakes:pickets, unload:at(ship,0,1,.93)+at(arrows,11,2,.57,-55)});

// Portraits on order caps, distinguished by the outline of a cap, shoulder
// wrap, crest or mount. The full-size selection portraits use their own art.
const helm = plate('M4 27L7 17Q3 5 16 3Q29 4 27 18L29 26L20 30L16 26L12 30Z','steel') +
  plane('M16 4Q24 4 26 16L25 20L28 25L21 28L17 23Z','slate') +
  plane('M8 14L16 16L25 14L22 19L18 20L16 25L13 20L9 19Z','line') +
  line('M15 5V13L16 21M7 13Q15 15 26 12','gold',2.6)+line('M9 10L12 6','light',2);
const hood = plate('M3 28L8 17L7 12Q8 4 20 2L18 5Q28 11 23 20L30 27L17 31Z','blue') +
  plane('M15 7Q23 12 22 20L17 25L10 20L9 14Z','deep') +
  plate('M10 14L15 10L21 15L19 20L15 22L11 20Z') + line('M11 16H16M19 16H20') + line('M7 24L16 29L25 24','gold',2);
const plume = plate('M8 10Q7 0 21 1Q30 2 31 10Q27 6 24 9Q18 4 14 11Z','red') + line('M11 7Q15 1 24 5','gold',1.7);
const quiver = plate('M20 12L27 1L26 7L31 4L26 13L22 15Z','gold') + plate('M18 27L22 11L30 14L25 28Z','copper') + line('M23 14L28 16','bone',2.1);
const archer = quiver + at(hood,-1,2,.92);
const knight = horse + plate('M9 9L12 5L19 7L18 13L14 17L11 13Z','steel') + line('M12 8L16 11L14 14','gold',2.1);
const camel = plate('M2 8L9 3L14 6L14 15Q15 21 19 16Q25 6 29 19L31 28H11L7 25L11 21Q8 17 8 11L3 13Z') +
  plane('M16 21L24 15L29 20L28 26H16Z','gold')+line('M5 8L9 11L12 6M10 22L17 24','amber',1.8);
const wings = plate('M2 6L13 12L16 8L19 12L30 6L25 18L19 20L16 29L13 20L7 18Z','gold') +
  plane('M4 9L13 14L14 18L8 15ZM28 9L19 14L18 18L24 15Z')+line('M16 12V21','amber',2);
const monk = at(hood,-1,0,1) + line('M25 9V30M21 13H29','gold',2.6) + disc(25,7,2);
const cloak = plate('M2 12L10 8H22L30 12L25 29L15 24L6 29Z','blue') + plane('M6 14L11 17L9 25ZM22 16L27 13L23 24Z','deep');
const ram = plate('M2 21L9 8H23L30 21Z','copper')+line('M7 17L12 10M14 17L18 10M21 17L24 11','gold',1.9)+
  line('M2 20H30','bone',3)+disc(9,25,4,'slate')+disc(24,25,4,'slate');
const cart = line('M1 10L7 13L11 22H28','gold',2.4) + plate('M6 10H30L26 20H11Z','copper') +
  line('M10 14H27M16 11L18 19','gold',1.9) + disc(16,25,5,'bone') + disc(16,25,2,'deep') + disc(25,24,3,'bone');
const wagon = at(cart,0,1,.99)+plate('M7 13Q7 3 18 2Q29 2 29 13Z')+line('M11 12Q14 5 11 5M20 12L19 3M26 13L25 6','shade',1.6);
const basket = plate('M3 15Q15 -8 29 15L24 28H8Z','gold')+plane('M7 14Q16 1 25 14Z','deep') +
  line('M5 18H27M8 23H24M13 16V27M20 16L19 27','amber');
const sheep = plate('M3 16Q0 9 8 9Q10 3 16 7Q21 3 25 9Q31 11 27 19L25 28H21L19 22H12L10 28H6L6 22Q0 22 3 16Z') +
  plate('M16 10L22 12L29 10L26 15Q28 23 22 22Q17 22 19 15Z','slate') + line('M20 16H25','deep',1.7);
const horned = at(helm,3,6,.8) + plate('M7 17Q0 13 2 3L7 9L12 11ZM25 17Q32 13 30 3L25 9L20 11Z','gold');
const fish = plate('M2 15Q9 5 22 12L30 7L28 16L30 24L22 19Q9 27 2 15Z','steel')+
  plane('M3 15Q10 11 20 14L9 12Z')+disc(10,15,1.6,'deep')+line('M15 11L17 16L15 21','slate');
const gear = controls.gear;
const cartArm = at(wheel,3,11,.59)+line('M2 23H29M12 23L18 10L23 23','gold',2.8)+line('M3 6L28 13','bone',3)+disc(5,6,4,'copper');
const flare = at(star,17,0,.46);
const boom = at(wheel,9,12,.63)+plate('M3 6L7 4L23 14L19 21L2 13Z','steel')+line('M5 7L5 13M12 10L10 16','slate',2.7);
const bannerGuard = at(helm,-1,5,.8)+at(pennant,15,0,.56);
const crossbow = at(aim,0,1,.94)+at(arrows,10,3,.59,135);
const sail = at(ship,-1,2,1);
const units = {
  villager:worker, villager_female:hood+at(grain,14,6,.63), militia:helm, archer, spearman:bannerGuard,
  knight, scout_cavalry:horse, monk, king:at(person,0,4,.94)+at(crown,3,-2,.83),
  skirmisher:at(hood,-2,1,.95)+at(shield,13,10,.64), shield_swordsman:at(helm,-1,0,.94)+at(shield,14,12,.57),
  halberdier:at(helm,2,5,.84)+plume, cavalry_archer:quiver+at(horse,0,3,.88),
  heavy_crossbowman:at(helm,0,-1,.9)+at(crossbow,11,11,.61), hussar_raider:horse+plume,
  hand_cannoneer:at(person,0,2,.97)+at(hat,1,0,.92)+flare, hand_cannoneer_guard:bannerGuard+flare,
  cataphract:knight+at(shield,15,12,.53), camel_rider:camel, imperial_camel:camel+at(crown,13,-1,.58),
  frost_berserker:horned, saga_champion:horned+at(star,9,9,.44), hospitaller_standard:at(pennant,0,0,.96)+at(shield,10,9,.72),
  jaguar_warrior:at(person,0,3,.96)+at(horned,0,-2,.98), eagle_scout:at(person,2,6,.79)+at(wings,0,-1,.99),
  pavise_warden:at(helm,0,-1,.78)+at(shield,7,4,.83), templar_paladin:knight+at(crown,10,-1,.56),
  steppe_mangudai:at(archer,0,1,.95)+at(hat,-1,1,.9), nomad_horse_archer:horse+at(quiver,12,0,.58),
  royal_longbowman:archer+at(crown,0,-1,.65), repeater_crossbowman:at(archer,0,0,.93)+at(chevron,11,9,.66),
  carbine_dragoon:horse+flare, field_pioneer:at(worker,0,-1,.94)+at(hammer,12,10,.64),
  ward_official:at(person,0,1,.98)+at(book,11,12,.62), solar_captive_laborer:worker+at(sun,15,0,.52),
  trade_cart:cart, steppe_camp_wagon:wagon, horse_ore_cart:at(ore,5,-1,.73)+cart, steppe_herd_horse:horse, steppe_herd_sheep:sheep,
  fishing_boat:at(ship,0,0,.96)+at(fish,8,13,.74), war_galley:sail, transport_ship:at(ship,-1,1,1)+at(bag,15,10,.54),
  cannon_galleon:ship+flare, treasure_junk:ship+at(goods.gold,8,10,.67), fire_ship:ship+at(fire,13,0,.57),
  dromon_fire_ship:at(ship,0,2,.98)+at(fire,4,0,.78), demolition_raft:at(dock,1,4,.92)+at(sun,8,0,.5),
  mamluk_dhow:ship+at(pennant,11,0,.61), viking_longboat:ship+at(shield,10,12,.57),
  battering_ram:ram, mangonel:cartArm, bombard_cannon:boom, trebuchet:at(cartArm,3,3,.85,21)+at(wheel,15,17,.44),
  springald:at(ram,0,2,.96)+at(aim,8,0,.6), organ_gun:boom+flare, petard:at(bag,-1,1,.94)+at(fire,11,0,.65),
  'turret-boiling_oil':beacon, 'turret-cannon':tower+at(boom,8,5,.74), 'turret-springald':tower+at(aim,14,11,.57),
};
controls.slaughter = sheep + at(grain,0,3,.52,-20);
controls.idle = worker + at(plate('M4 4H13V28H4ZM18 4H27V28H18Z','gold'),17,0,.48);


// Technology uses combinations of familiar dies. Primary images match the
// activity, while the second figure distinguishes the innovation or its tier.
const pair = (a,b) => at(a,0,0,.84)+at(b,13,13,.61);
const gleam = a => at(a,0,2,.94)+flare;
const charter = plate('M6 6Q6 2 10 2H28Q24 3 24 7V25Q24 30 17 30H5L7 25Z')+
  plate('M2 24H19Q17 29 22 29H7Q2 29 2 24Z','gold') + line('M10 8H20M10 13H17M10 18H14','amber',1.7)+disc(21,20,4,'red');
const loom = line('M5 3V29M27 3V29','copper',3.3)+plate('M8 7H24V24H8Z')+
  line('M12 8V24M16 8V24M20 8V24','shade')+line('M3 6H29M3 24H29','gold',2.9)+plate('M3 18L7 15L26 12L30 15L25 17L7 20Z','blue');
const shafts = at(quiver,-11,2,.92,-12) + at(quiver,-5,2,.91,20);
const coin = disc(16,16,13)+disc(16,16,9,'amber')+at(star,6,6,.63)+line('M6 14Q8 6 16 6','light',1.8);
const cartWheel = plate('M1 6L8 7L11 12L30 11L25 21L14 22L10 28L7 27L10 21L5 11H1Z','copper')+
  line('M9 11L28 11M13 16H24','gold',2.2)+at(wheel,15,17,.47);
const collar = plate('M16 2C6 2 4 14 4 21Q4 30 12 29L13 23Q7 20 13 11Q16 7 19 11Q25 20 19 23L20 29Q28 30 28 21C28 13 25 2 16 2Z','gold')+
  line('M9 21Q9 8 16 6Q23 8 23 21','bone',2.1)+line('M6 24L12 25M20 25L26 24','amber',2.2);
const vial = plate('M10 3H22L20 7V14L29 26Q29 29 26 29H6Q3 29 3 26L12 14V7Z')+
  plane('M11 19H21L27 27H5Z','blue')+disc(18,21,2,'light')+line('M11 5H21','gold',3);
const arbor = plate('M4 29L11 9L16 6L20 11L23 4L29 2Q30 11 22 17L15 20L10 30Z','leaf')+
  plane('M7 26L24 8L19 15L13 17Z','deep')+line('M8 27L21 13','bone',1.6);
const drum = plate('M4 8Q16 2 28 8V24Q16 30 4 24Z','red')+plate('M4 8Q16 2 28 8Q16 14 4 8Z')+
  line('M5 10L11 23L16 12L22 23L27 10M4 24Q16 28 28 24','gold',2.1);
const plow = line('M3 4L13 22L27 25','copper',3.5)+plate('M3 23Q20 22 26 8Q31 21 23 27H5Z','steel')+
  line('M8 26H28','gold',2.1)+line('M6 8L24 15','bone',2);
const spool = plate('M6 5H26L23 10V22L26 27H6L9 22V10Z','bone')+line('M7 6H25M7 26H25','gold',3)+line('M9 13L23 11M9 18L23 15M9 22L23 19','blue',2);
const saw = plate('M2 21L24 4L29 9L26 15L22 13L21 18L17 17L16 22L12 21L11 26L8 25Z','steel')+line('M5 21L24 6','bone',2)+plate('M2 20L8 19L12 26L6 30Z','gold');
const armor = plate('M3 8L11 3Q16 11 21 3L29 8L25 15L23 14L25 27L16 30L7 27L9 14L7 15Z','steel')+
  plane('M17 10L22 6L26 8L22 13L23 26L16 28Z','slate')+line('M7 9L12 11M25 9L20 11M9 24L16 26L23 24','gold',2);
const crossMed = plate('M12 3H20V12H29V20H20V29H12V20H3V12H12Z','bone')+at(star,9,9,.45);
const lineRank = at(chevron,7,14,.58);
const promoted = a => at(a,1,0,.94)+lineRank;
const net = line('M3 7L20 24M13 5L27 19M8 17L22 3M13 23L28 8','gold',2.15)+waves;
const technology = {
  'age-dark': cottage, 'age-feudal': pair(keep, chevron),
  'age-castle': pair(fort, chevron), 'age-imperial': pair(fort, crown),
  loom, wheelbarrow:cartWheel, hand_cart:cart, horse_collar:collar, crop_rotation:pair(field,patrol), heavy_plow:plow,
  stone_mining:pair(mine,ore), gold_mining:pair(mine,ingot), stone_shaft_mining:promoted(ore), gold_shaft_mining:promoted(goods.gold),
  double_bit_axe:pair(tree,hammer), bow_saw:saw, two_man_saw:pair(log,saw), vein_refining:pair(ore,fire),
  log_sleds:pair(log,cartWheel), timber_sledges:pair(timber,cart), timber_framing:pair(cottage,hammer), ore_prospecting:gleam(ore),
  harvest_baskets:basket, imperial_harvest:pair(field,crown), field_rations:pair(bag,grain), mine_carts:units.horse_ore_cart,
  masonry:wall, master_masonry:gleam(wall), architecture:pair(arcade,hammer), pulley_scaffolding:pair(trestle,wheel),
  waterwheel_milling:wheel+waves, hydraulic_watermills:mill+waves, iron_axles:gleam(wheel), steam_rail_haulage:pair(railDepot,gear),
  coinage_charter:coin, bullion_standard:goods.gold, grand_merchant_guild:pair(guild,coin), guilds_tax:pair(bag,coin),
  chartered_ledgers:charter, merchant_exemptions:pair(charter,checkmark), caravan_ledgers:pair(wagon,book), urban_charters:pair(cottage,charter),
  imperial_bureaucracy:pair(town,quill), imperial_guild_charter:pair(charter,crown), burgage_crafts:pair(cottage,gear),
  royal_exchequer:pair(crown,bag), world_clearinghouse:pair(rows,coin), monumental_patronage:pair(arcade,coin),
  armed_caravans:pair(wagon,shield), heavy_caravans:pair(wagon,armor), armored_supply_bogies:pair(railDepot,shield),
  abbey_scriptorium:pair(steeple,quill), monastic_chronicles:pair(book,quill), illumination:gleam(book),
  house_of_wisdom_astronomy:pair(dome,star), fervor:pair(steeple,fire), sanctity:gleam(monk), sanctuary_alms:pair(steeple,bag),
  theocracy_tithe:pair(steeple,coin), herbal_medicine:pair(arbor,crossMed), chemistry:vial, hearth_kinship:pair(people,fire),
  town_watch:pair(keep,watch), town_patrol:pair(keep,patrol), frontier_signal_fires:beacon, signal_lantern_network:pair(keep,fire),
  arrowslits:pair(wall,watch), murder_holes:pair(tower,aim), fortified_casemates:pair(gate,armor), bastion_artillery_ports:pair(wall,boom),
  imperial_field_fortifications:pair(pickets,fort), village_militia_levy:pair(worker,helm), muster_roll_call:pair(charter,helm),
  forging:pair(anvil,hammer), iron_casting:pair(anvil,fire), blast_furnace:pair(fire,anvil), crucible_steel:pair(vial,fire),
  scale_mail_armor:armor, chain_mail_armor:pair(armor,spool), plate_mail_armor:gleam(armor), scale_barding:pair(horse,armor),
  chain_barding:pair(horse,spool), plate_barding:pair(knight,armor), bracer:pair(armor,quiver), thumb_ring:pair(quiver,collar),
  fletching:shafts, bodkin_arrow:pair(shafts,aim), heavy_crossbow_bolts:promoted(shafts), tempered_spearheads:pair(anvil,sword),
  bloodlines:pair(horse,people), husbandry:pair(horse,grain), pastoral_herding:pair(sheep,grain), steppe_nomadic_herds:pair(sheep,tent),
  man_at_arms:helm, long_swordsman:pair(helm,sword), champion:gleam(helm), pikeman:bannerGuard,
  halberdier:units.halberdier, crossbowman:crossbow, arbalester:gleam(crossbow), light_cavalry:horse, cavalier:knight,
  squires:pair(helm,controls.speed), forced_march_drums:drum, chivalric_tournaments:pair(knight,crown),
  royal_war_college:pair(arcade,helm), lionheart_cavalry_drills:pair(knight,chevron), sovereign_crusade:pair(shield,crown),
  gillnets:net, careening:pair(ship,hammer), dry_dock:dock, shipwright:pair(dock,quill), clinker_hulls:pair(ship,armor),
  naval_ram_prows:pair(ship,ram), coastal_chain_boom:pair(ship,spool), byzantine_greek_fire_siphons:pair(ship,fire),
  skaldic_war_chants:pair(horned,drum), siege_engineers:pair(cartArm,hammer), ironclad_rams:pair(ram,armor), arson:fire,
  heated_shot:pair(boom,fire), ballistics:controls.statRange, greased_torsion_springs:pair(cartArm,spool),
  granulated_powder:pair(vial,star), shrapnel_canisters:pair(boom,vial), ordnance_standardized_bore:pair(boom,gear),
  m21_hospital_stations:crossMed, m21_march_column:pair(formation([[7,6],[16,6],[25,6],[7,16],[16,16],[25,16]]),chevron),
  m21_remount_posts:pair(trestle,horse), m21_rider_barbs:pair(knight,quiver), m21_shock_saddles:pair(knight,collar),
  m21_siege_arrows:pair(cartArm,quiver), m21_trail_survey:pair(controls.compass,quill), m21_watch_districts:pair(town,watch),
  spec_heavy_bombardment:gleam(boom), spec_heavy_phalanx:pair(shield,controls.formationBox),
  spec_imperial_granaries:pair(store,crown), spec_rapid_engineering:pair(gear,controls.speed), spec_royal_mint:pair(coin,crown),
  spec_swift_raiders:pair(horse,controls.speed), volcanic_glass_tempering:pair(ore,vial),
  ut_arsenal_rotations:pair(armor,patrol), ut_berserk_horn:pair(horned,horn), ut_caravan_bonds:pair(wagon,charter),
  ut_cataphract_trample:pair(units.cataphract,chevron), ut_cistern_rolls:pair(gate,charter), ut_dawn_procession:pair(sun,pennant),
  ut_estate_lances:pair(estate,pennant), ut_furnace_gauges:pair(fire,gear), ut_golden_altar:pair(step,coin),
  ut_great_wall_masonry:pair(wall,hammer), ut_hearth_muster:pair(fire,helm), ut_heavy_barding:pair(knight,shield),
  ut_heavy_siegecraft:gleam(cartArm), ut_imperial_themes:pair(fort,charter), ut_iron_crenellations:pair(wall,anvil),
  ut_kurultai_spoils:pair(tent,bag), ut_nomadic_camp:pair(tent,wagon), ut_northern_raid:pair(horned,ship),
  ut_oasis_caravan:pair(camel,wagon), ut_obsidian_blades:pair(ore,sword), ut_repeating_trigger:pair(crossbow,gear),
  ut_siege_artillery:pair(cartArm,boom), ut_steel_gears:pair(anvil,gear), ut_wind_gallop:pair(horse,wings),
};


// A missing subject deliberately returns undefined so the HUD can keep the
// original generated PNG, bespoke portrait or era illustration.
const library = { controls, buildings, units, technology };
export function engraving(set, name, cls = 'hud-svg') {
  if (!Object.hasOwn(library, set)) return;
  const family = library[set];
  if (!Object.hasOwn(family, name)) return;
  return '<span class="' + cls + ' engraving" aria-hidden="true"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" focusable="false" fill="none" stroke="var(--cut-line)" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">' + family[name] + '</svg></span>';
}
