// A 32-unit engraving. A closed contour is silhouetted in ink, a facet has
// no outline, and a graver line can catch the light or cut into the surface.
// Assemble the dies once. Updates to the command card only select a string.
const fill = metal => 'var(--cut-' + metal + ')';
// One shared paint box: small reliefs in raking light, with separate ramps
// for worn brass, forged steel, stone, wood and cloth. The SVG fragment fills
// fall back to flat pigments outside a document (including HUD fixtures).
const washes = {
  bone: '#fff3ce #dfc391 #c4a177 #886446', shade: '#d8b57a #ae7746 #573529',
  gold: '#e1ab51 #ffe7a0 #e0a843 #a56b22 #f0c069', amber: '#d48e43 #9b5425 #59301e',
  copper: '#f3bd73 #b87742 #87502b #512c20', red: '#feaf66 #c45430 #82311f #4e231d',
  fruit: '#ffba75 #ee7052 #af342d #681d28',
  leaf: '#d5d683 #91a052 #465842', slate: '#b0c2cc #708398 #334658',
  steel: '#f0f0df #abbfc7 #edf3ed #7d90a0 #435260', rock: '#fff5d9 #c7d5d3 #708297',
  linen: '#fff4ca #dfc999 #b39563 #765638', hide: '#daa166 #a25d34 #753b28 #321f1a',
  blue: '#cfd8c8 var(--court-accent,#76a0ae) #4b6a71 #233442', deep: '#5c655e #36444c #181d29',
};
const paint = c => washes[c] ? 'url(#relief-' + c + ') ' + fill(c) : fill(c);
let palette;
function mountPaints() {
  if (palette?.isConnected || typeof document === 'undefined' || !document.body) return;
  palette = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  palette.setAttribute('class','engraving-paints');
  palette.setAttribute('aria-hidden','true');
  palette.setAttribute('width','0');
  palette.setAttribute('height','0');
  palette.innerHTML = '<defs>' + Object.entries(washes).map(([c, ramp]) => {
    const stops = ramp.split(' ').map((color, i, colors) =>
      '<stop offset="'+i/(colors.length-1)+'" stop-color="'+color+'"/>');
    return '<linearGradient id="relief-'+c+'" x2="58%" y2="93%">' + stops.join('') + '</linearGradient>';
  }).join('') + '</defs>';
  document.body.append(palette);
}
const plate = (d, c = 'bone') => '<path fill="' + paint(c) + '" d="' + d + '"/>';
const plane = (d, c = 'light') => '<path fill="' + paint(c) + '" stroke="none" d="' + d + '"/>';
const line = (d, c = 'line', w = 1.6) => '<path fill="none" stroke="' + fill(c) + '" stroke-width="' + w + '" d="' + d + '"/>';
const disc = (x, y, r, c = 'gold') => '<circle cx="' + x + '" cy="' + y + '" r="' + r + '" fill="' + paint(c) + '"/>';
const at = (art, x, y, scale = 1, angle = 0) => '<g transform="translate(' + x + ' ' + y + ') scale(' + scale + ') rotate(' + angle + ' 16 16)">' + art + '</g>';
const ray = n => Array.from({ length: n }, (_, i) => i * 360 / n);
const star = plate('M16 1L19.5 12.5L31 16L19.5 19.5L16 31L12.5 19.5L1 16L12.5 12.5Z', 'gold') + plane('M16 3V16H3L13 13ZM29 16H16V29L19 19Z');
const sun = ray(8).map(a => at(plane('M14.5 6L16 1L17.5 6Z', 'gold'), 0, 0, 1, a)).join('') + disc(16,16,9,'gold') + plane('M8 16Q10 7 18 8L13 12Z');
const grain = line('M9 30Q18 20 17 5','gold',2.1) + plate('M17 12Q12 10 16 2Q21 8 17 12ZM16 17Q9 15 10 7Q16 11 16 17ZM18 17Q17 11 25 7Q24 15 18 17ZM14 23Q7 20 8 13Q15 16 14 23ZM15 24Q16 17 24 16Q22 23 15 24Z','gold') + line('M10 8L14 14M22 10L19 15M17 8L16 3M9 16L12 20','light',1);
const apple = plate('M13 10Q10 4 15 3L16 8Q21 1 27 5Q24 12 16 10L16 13Z','leaf') +
  plate('M15 11C21 7 29 9 28 17C27 24 23 30 19 30L15 29C9 33 4 24 3 18C2 10 9 7 15 11Z','fruit') +
  plane('M26 14Q28 23 20 28L16 27Q24 26 26 14Z','amber') + line('M7 17Q7 13 11 13','light',2.5);
const log = plate('M4 13L19 3Q26 1 29 10L29 14L13 24Q3 25 4 13Z','hide') +
  plane('M6 13L20 4L26 5L12 14ZM12 15L26 7L15 16Z','copper') + line('M13 20L27 11M18 19L28 13','amber',1.1) +
  disc(9,18,6.4,'linen') + line('M7 22Q3 17 8 15Q13 14 12 20Q10 23 8 20Q7 17 10 18','amber',1.4);
const ore = plate('M1 23L4 14L10 6L22 4L29 14L30 23L24 27L9 28Z','slate') +
  plane('M2 22L5 14L11 7L21 5L15 13L9 25ZM17 15L22 8L28 14L24 18Z','rock') +
  plane('M5 14L11 7L20 5L13 9ZM10 21L15 13L20 9L16 15ZM17 16L24 18L25 21ZM2 23L9 25L9 27Z','steel') +
  plane('M16 16L23 21L24 26L11 27ZM24 19L28 15L30 22L26 24Z','deep');
const ingot = plate('M2 20L5 11L18 7L27 10L30 18L14 24Z','gold') +
  plane('M14 18L26 12L29 18L14 23Z','amber') + plane('M6 12L18 8L25 10L14 14Z') + line('M5 12L14 15L27 10M14 15V23','amber',1.3);
const people = plate('M17 29V22L20 18L18 12Q17 5 24 5Q29 6 29 13L27 18L31 24V28Z','rock') +
  plane('M25 7L27 13L25 17L28 19L31 27L23 24Z','slate') +
  plate('M1 27L3 21L9 17L6 12Q4 4 11 3Q18 1 19 8L20 12L18 13L17 17L14 17L15 19Q23 21 23 29L5 30Z','bone') +
  plane('M7 11Q5 3 12 4L17 5L13 7L12 14L15 18L9 16Z','hide') + plane('M2 26L10 19L19 22L23 29H4ZM13 7L17 6L18 12L14 10Z','gold') + line('M5 23L11 20L17 23M15 7L17 8','light',1.5);
const goods = {
  food: at(grain,7,1,.87,13) + plate('M3 18Q1 9 7 9L13 11Q21 6 24 14Q27 20 20 28Q18 31 13 29Q7 32 3 22Z','fruit') +
    plane('M12 13Q3 9 2 5Q12 3 13 10Q13 3 19 2L15 9Z','leaf') + plane('M6 23Q13 30 21 19L19 26L14 28L9 27Z','red')+
    line('M7 19Q6 15 11 14M22 9L25 4','light',1.7),
  wood: at(log,0,0,.91,-5)+at(log,2,7,.95,4)+line('M15 8Q21 10 23 20','gold',1.9),
  gold: plate('M2 12V24C4 30 22 31 24 24V12Z','gold') + line('M3 17Q11 22 20 18M3 21Q11 26 20 22M3 25Q11 30 21 26','amber',1.55) +
    plate('M2 12C2 6 23 6 23 12C23 18 2 18 2 12Z','gold') + disc(21,12,9.7,'gold')+disc(21,12,7.4,'amber')+
    plane('M16 15L19 12L17 9L20 7L24 8L23 11L25 13L22 14L24 17H17Z','gold') + line('M14 9Q16 4 22 4M5 11L10 10','light',1.6),
  stone:ore+at(ore,15,16,.49), pop:people,
};
const shield = plate('M3 6Q10 6 16 2Q22 6 29 6L27 19Q25 26 16 31Q7 26 5 19Z','gold') +
  plate('M7 9L16 6L25 9L24 18Q23 23 16 27Q9 23 8 18Z','blue') +
  plane('M16 7V26Q22 22 23 17L24 10Z','deep') + plane('M6 7L15 4L10 7L6 16Z') +
  line('M16 7V25M8 13L23 13','gold',2.45)+disc(16,13,3.7,'gold')+disc(15.5,12.5,1.7,'steel');
const sword = plate('M10 19L22 5L30 2L28 10L14 23Z','steel') + plane('M12 19L24 5L28 4L13 21Z') +
  plate('M5 14L10 15L18 23L18 28L14 25L11 23L7 28L4 25L9 20Z','gold') + disc(5,27,3,'copper');
const pennant = plate('M6 6Q11 2 18 4L23 7L31 5L27 12L30 18Q26 21 21 19L14 16L7 18Z','gold') +
  plane('M8 7Q13 3 18 6L22 9L28 7L25 12L28 17L23 18L15 14L7 16Z','blue')+
  plane('M14 5Q18 5 21 10L19 15L15 13ZM23 10L26 9L24 12L27 17L22 17Z','deep')+
  line('M6 3L8 30','copper',3.2)+line('M5 4L7 29M9 6L14 5L20 7M10 16L15 15L22 18','bone',1.45)+disc(6,3,2.5)+
  plate('M1 30L5 26L10 25L16 28L14 30Z','rock');
const bell = disc(13,5,4,'gold')+disc(13,5,1.7,'hide')+plate('M5 28L4 25Q10 23 6 16Q5 9 12 7Q20 4 23 13Q25 20 29 20L30 23Q20 29 5 28Z','gold') +
  plane('M16 7Q22 8 23 16L26 20L18 22Q21 15 16 7ZM7 17L10 23L7 24Z','amber')+
  plate('M6 27Q22 22 29 23Q23 30 6 27Z','hide')+disc(19,28,2.65)+
  line('M8 14L12 10L18 9M7 18Q8 23 12 24L25 20','amber',1.35)+line('M9 17Q9 12 13 12M6 26L15 23L27 20','light',1.65);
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
const worker = plate('M2 29L4 24L11 20L18 18L27 22L30 30L19 31L10 29Z','blue') +
  plane('M2 28L5 24L11 21L16 29L8 27ZM13 21L20 18L25 21L18 24Z','slate')+line('M8 22L14 28L22 21L27 23','gold',2.2) +
  plate('M7 12L21 10L23 16L20 19L20 22L14 25L9 21L8 18L6 17L8 14Z','linen')+
  plane('M8 13L21 11L23 15L20 20L17 20L16 15L14 15L13 19L9 19L11 17L11 14Z','hide')+line('M8 14L11 14M13 21L16 19','deep',1.1) +
  plate('M1 14L7 9L9 5L17 2L22 7L29 9L28 12L13 15Z','gold') + plane('M6 11L15 4L12 9ZM3 13L7 11L21 9Z') +
  line('M8 10L22 7M8 14L26 12','amber',1.75)+line('M11 6L17 3L20 6M2 13L8 11','bone',1.25);
const horse = plate('M7 30Q15 21 14 17L10 18L6 23L3 22L1 18L8 9L8 3L13 6L17 1L17 6Q26 5 30 23L30 29L23 28L17 31Z','hide') +
  plane('M2 18L10 7L14 8L15 5L15 9L18 12L16 15L13 16L12 13L6 19ZM10 29Q18 21 16 16L19 15Q24 22 14 29Z','shade') +
  plane('M14 7Q24 0 30 14L26 12L31 23L28 21L30 29L24 25Q22 10 14 7Z','deep') +
  line('M18 6Q24 5 28 12M21 9Q25 13 26 18L29 20M27 22L29 27','linen',1.45)+plane('M3 17L9 9L11 9L6 16L8 19L5 22Z','linen') +
  line('M6 14L10 18L17 9M10 19Q17 25 25 22','amber',2.5)+line('M6 14L10 17L17 8M10 19Q17 24 25 21','gold',1.25)+
  disc(10,18,1.95)+disc(11,11,1.4,'line')+line('M4 18L5 18','line',1.45);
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
const tower = plate('M6 29L9 14L4 11V4L9 5L10 8L14 9V5L19 4V8L23 7V3L28 2V11L25 14L27 27L17 30Z','rock') +
  plane('M5 6L8 6L9 9L15 10L16 6L17 12L6 11ZM10 14L17 15L17 29L7 27Z','linen') +
  plane('M18 11L27 9L26 12L24 14L26 26L18 29Z','slate')+plane('M9 28L10 20Q13 16 15 21V29ZM20 16L23 15V21L21 22Z','deep')+
  line('M5 11L17 13L27 10M9 15L17 16L24 14M17 6V12M18 27L26 24','gold',1.55);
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
  move:at(arrows,4,4,.8,-39), attackMove:plate('M7 18L18 16L18 10L31 19L21 30L20 25L10 26Z','fruit')+
    plane('M11 19L19 17L19 12L29 19L17 19L12 22Z','gold')+line('M20 12L29 19L22 27','gold',1.8)+at(sword,0,0,.83),
  attackGround:at(aim,0,7,.76)+at(arrows,10,2,.58,137), stop:plate('M9 3H23L29 9V23L23 29H9L3 23V9Z','red')+line('M8 16H24','bone',4),
  garrison:at(tower,5,0,.95)+plate('M1 18H11V13L21 20L11 28V24H1Z','gold')+plane('M2 19H12V15L19 20L2 21Z'), defend:shield+at(chevron,6,5,.62), shelter:tent+at(shield,16,15,.48),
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
const cottage = plate('M3 25L5 15L11 5L27 11L28 25L14 30Z','hide') + plane('M5 16L11 8L16 16L15 28L5 25Z','linen') +
  plane('M17 17L27 14L27 24L17 27Z','shade') + line('M4 16L16 19L27 16M11 9V17M17 17L16 28M18 19L26 24','line',1.35) +
  plate('M1 16L10 5L22 3L31 14L17 18L10 8L3 18Z','red') + plane('M12 6L22 4L29 13L18 16Z','red') +
  line('M2 16L10 5L23 3M11 5L18 16M16 10L25 8M18 13L27 11','copper',1.25)+plate('M19 8V2L23 1V9Z','rock')+
  plane('M7 26V21Q9 18 12 21V27Z','hide') + plane('M21 20L25 19V23L21 24Z','gold')+line('M5 15L11 7M12 11L15 16M19 3H23','light',1.1);
const shutters = line('M6 26V14M11 26V14M21 26V14M26 26V14','bone',3.6) + line('M7 26V15M22 26V15','shade',1.3);
const pediment = plate('M1 13L16 3L31 13Z','gold') + plane('M8 11L16 6L24 11Z','deep') + line('M3 14H29','bone',2);
const arcade = shutters + pediment + line('M5 26H27M2 29H30','gold',2.2);
const town = plate('M2 26V15L10 8L25 9L30 14L29 25L17 29Z','rock') + plate('M1 16L7 9L23 8L31 14L16 18Z','blue')+
  plane('M3 17L16 18L15 28L3 25Z','linen') + plate('M9 28V13L22 11V28L15 30Z','linen')+
  plane('M16 12L22 12V27L16 29ZM5 21H7V25H5ZM24 19H27V24H24Z','slate')+
  plate('M6 14L13 6L18 6L25 13L15 16Z','blue')+plane('M10 28L11 21Q13 18 15 21V29Z','deep')+
  line('M1 16L7 17M7 14L15 16L24 13M23 16L30 14M17 20L21 19M18 25L21 24','gold',1.6)+at(pennant,12,0,.47);
const fort = at(tower,-2,5,.74) + at(tower,10,5,.74) +
  plate('M10 28V11L16 6L22 11V28Z','gold') + plate('M7 12L16 4L25 12Z','blue') +
  plane('M13 28V21Q16 16 19 21V28Z','deep') + line('M13 14H19','bone',1.8) + foot;
const barn = plate('M3 27V16L7 9L16 4L25 9L29 16V27Z','copper') + plate('M9 28V16H23V28Z','deep') +
  line('M1 16L6 8L16 3L26 8L31 16','gold',2.6) + line('M9 16L23 27M23 16L9 27M12 11H20','bone',1.9) + foot;
const field = plate('M1 19L15 11L31 17L18 30L1 25Z','hide') + plane('M2 19L15 12L30 17L17 26L3 23Z','leaf') +
  line('M5 23L20 14M11 25L25 16M16 27L29 18','amber',1.6)+line('M3 21L17 13M8 24L23 15M14 26L27 17','gold',1.6) +
  at(grain,-2,2,.84,-17)+at(grain,6,0,.8,14)+line('M4 13L14 16L20 12','copper',1.6);
const mill = plate('M8 28L11 12L17 7L23 11L27 28Q20 31 8 28Z','linen')+plane('M19 13L23 11L26 28L21 29Z','shade')+
  plate('M9 12Q14 7 17 3L26 10L21 13Z','red')+line('M13 20L24 19M17 23V28','line',2.1) +
  [0,90,180,270].map(a=>at(plate('M15 17L13 14L9 2L16 1L17 15Z','linen')+line('M14 13L11 3L15 2M12 8L15 7','light',1.7)+line('M16 15L16 1','copper',1.9),.9,.9,.94,a+36)).join('') +
  disc(16,16,3.4,'hide')+disc(15.6,15.6,1.8);
const trestle = plate('M1 9L29 5L31 10L2 14Z','gold') + line('M5 12L4 27M26 10L27 27','copper',3.4);
const timber = at(tree,13,0,.57)+plate('M4 25L5 12L23 8L26 22Z','deep')+line('M5 12V25M24 10L26 24','copper',3) +
  plate('M1 14L9 5L23 6L30 12L16 16Z','slate')+plane('M10 6L22 7L28 11L16 14Z','shade')+
  line('M2 14L9 5L16 15L29 12M10 9L22 8','bone',1.5)+at(log,2,12,.64)+at(log,12,12,.68)+at(log,6,8,.6);
const mine = plate('M1 25L3 16L10 6L18 3L25 9L31 25L22 27Z','rock') +
  plane('M1 24L8 12L14 9L17 4L24 17L29 19L31 26L22 25Z','slate') + plane('M5 14L10 7L16 5L9 12ZM21 8L27 14L25 15Z')+
  plate('M5 25L8 14L19 10L24 24Z','line')+line('M6 25L9 13L19 12L23 25M6 13L22 11','copper',3)+
  line('M7 12L21 10M11 22L6 30M17 21L18 29','bone',1.45)+plane('M11 20L13 15L15 22L11 23Z','gold')+at(ore,19,18,.38);
const market = plate('M4 26L4 11L27 10L28 24L15 29Z','deep')+line('M5 15L5 25M17 12L17 25M26 14L27 22','copper',2.6)+
  plate('M2 20L16 22L29 19V25L16 29L2 26Z','hide')+line('M3 20L16 22L29 19M4 24L16 26L28 23','gold',1.65)+
  plate('M1 14L7 4L24 3L31 12L30 15L26 14L22 17L18 15L14 17L10 15L6 16L3 14Z','linen')+
  plane('M8 5L11 5L9 14L6 15L4 13ZM15 5L18 5V14L15 16L13 15ZM21 4L24 4L29 13L25 13Z','red')+line('M6 5L24 3M2 12L18 14L30 11','gold',1.45);
const waves = line('M2 26Q6 23 10 26Q14 29 18 26Q22 23 26 26L30 26','steel',2.3);
const ship = plate('M1 17L12 19L22 18L31 14L27 24L17 27L6 26Z','hide')+line('M1 17L13 20L24 18L30 15M6 23L17 24L26 21','gold',1.6)+
  line('M13 2L14 19','bone',1.8)+plate('M13 3L24 6Q29 11 26 15L16 17Q18 11 13 3Z','linen')+
  plane('M15 5L21 7L24 12L23 15L18 16Z','light')+plate('M11 6L11 17L2 15Z','red')+
  line('M19 5Q23 10 22 15M5 14L11 7','copper',1.4)+waves;
const dock = plane('M1 23L14 17L30 20L23 29L7 29Z','slate')+line('M6 15L6 26M19 18L20 29M29 12L29 23','shade',3.2) +
  plate('M3 18L16 11L30 15L18 23Z','copper') + line('M8 16L21 21M12 13L25 19M4 18L18 22','gold',1.4)+
  line('M13 2L13 18','bone',1.9)+plate('M14 2Q23 5 25 13L14 15Q17 8 14 2Z','linen')+plane('M2 13L11 5L10 14Z','red')+
  line('M2 25L8 27L13 25M19 27L24 25L30 26','steel',2.1);
const fire = plate('M15 30C4 28 2 16 9 9Q9 15 13 16C11 9 18 7 16 1Q24 4 22 15L26 10C30 17 29 27 19 30Z','red') +
  plane('M16 29C11 27 10 22 16 16Q16 20 21 19Q24 24 19 29Z','gold');
const anvil = plate('M1 11L10 12L14 9L30 11L28 17L22 18Q18 22 26 25L27 29L8 28L9 24Q14 22 12 19Q6 18 1 11Z','slate') +
  plane('M2 12L11 13L16 11L29 12L23 15L18 19L16 23L11 26L16 25L23 26L25 28L9 27L14 23L14 18Z','steel') +
  line('M3 11L11 12L15 10L29 11M9 26L20 25','light',1.35) + at(hammer,3,0,.51,78);
const keep = plate('M7 29L10 12L22 11L25 27L15 30Z','hide') + line('M9 27L21 15M11 15L23 26M15 16L15 29','shade',2.4) +
  plate('M5 15V9L23 6L27 13L26 17L16 19L6 17Z','deep')+line('M6 11V17L16 19L26 17V11M16 11V18','copper',2.4)+
  plane('M4 10L12 3L22 2L30 9L16 12Z','blue') + plane('M4 10L12 3L16 12Z','steel') +
  line('M3 10L16 12L29 9M4 16L16 18L28 15M9 12V15M21 12V15','gold',1.55);
const archery = line('M5 29L14 10M27 29L19 8','gold',3.2) + disc(16,13,11,'bone') + disc(16,13,7,'red') + disc(16,13,3);
const pickets = [0,1,2,3,4].map(i=>at(plate('M1 27V10L4 4L7 10V26Z','copper')+plane('M2 10L4 5V25L2 26Z','linen'),i*5.8,2-i*.8,1+(i%2)*.035)).join('') +
  line('M2 16L30 12M2 24L30 20','hide',3.3)+line('M2 15L29 11M2 23L29 19','gold',1.2);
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
const beacon = at(tower,2,6,.84) + at(fire,7,0,.57);
const camp = line('M2 27L12 9M22 10L31 25','shade',1.2)+plate('M3 26L12 8L22 9L30 25L16 29Z','linen')+
  plane('M12 9L20 12L29 24L17 28Z','red')+plane('M6 26L12 14L16 28ZM17 11L24 25L20 26Z','deep')+
  plane('M3 25L12 10L7 25ZM13 11L17 26L15 24Z')+line('M12 10V2M5 26L17 28L30 24','gold',1.6)+
  plate('M12 2Q19 4 24 2L21 5L24 7Q18 6 12 8Z','red');
const guild = at(arcade,-1,1,1) + at(wheel,15,14,.52);
const estate = at(cottage,1,2,.89) + at(tree,11,3,.69);
const basilica = at(tower,-2,6,.77) + at(tower,10,6,.77) + at(dome,4,0,.76) + foot;
const gate = wall+arch;
const buildings = {
  house:cottage, town_center:town, farm:field, mill, lumber_camp:timber, mining_camp:mine, granary:store,
  dock, market, neutral_market:market, monastery:steeple, university:arcade, blacksmith:anvil,
  barracks:camp, archery_range:archery, stable:at(barn,0,5,.88)+at(horse,6,0,.78), siege_workshop:at(trestle,0,0,.96)+at(wheel,8,10,.67),
  castle:fort, outpost:keep, watch_tower:at(keep,0,2,.95)+at(watch,9,-2,.54), keep_tower:tower,
  palisade_wall:palisade, stone_wall:wall, palisade_gate:pickets+arch, stone_gate:gate, field_stakes:at(pickets,2,2,.86,14),
  harbor_fort:at(fort,1,0,.92)+waves, wonder:at(basilica,0,2,.98)+at(star,9,0,.44),
  aqueduct_cistern:at(gate,0,-1,.99)+waves, aegis_hospital:steeple+at(shield,16,15,.5),
  arsenal:tower+at(shield,14,12,.58), guild_armory:at(wall,0,0,.89)+at(shield,9,4,.76),
  bellows_foundry:at(fire,3,0,.73)+at(anvil,0,6,.87), steam_foundry:barn+at(wheel,15,13,.55),
  caravanserai_palace:at(gate,1,5,.9)+at(dome,5,-1,.72), chapter_house:at(steeple,0,2,.96)+at(book,13,14,.59),
  estate_manor:estate, guild_hall:guild, imperial_academy:at(arcade,0,3,.93)+at(crown,8,0,.5),
  iron_rail_depot:railDepot, timber_rail_depot:railDepot+at(log,0,7,.51),
  jousting_arena:at(camp,0,4,.91)+at(horse,8,7,.76), khan_ger_fort:at(dome,0,2,.95)+at(pennant,12,.5,.62),
  madrasa_dome:dome, mead_hall:at(barn,0,2,.96)+at(grain,16,6,.59),
  oasis_well:at(trestle,0,0,.95)+at(wall,5,10,.7)+waves, obsidian_forge:anvil+at(fire,13,0,.55),
  olive_estate:estate+at(apple,15,11,.56), ovoo_pasture:field+at(pennant,8,.25,.63), sun_pyramid:step,
  pagoda_beacon:at(keep,0,4,.9)+at(keep,5,-1,.69), runestone_circle:at(ore,0,5,.9)+at(star,8,1,.6),
  steppe_pasture:field+at(horse,7,0,.59), steppe_slaughter_site:tent+at(apple,13,13,.63),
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
const helm = plate('M4 25L7 15L4 12Q5 3 14 2Q27 1 27 15L26 18L30 25L21 30L15 25L11 29Z','slate') +
  plane('M5 12Q6 3 15 3Q24 3 26 12L19 14L14 13ZM21 15L24 15L25 20L28 24L24 26Z','steel') +
  plane('M5 13L14 15L22 13L17 19L11 24L12 19L6 17Z','line') + plate('M14 17L22 14L21 20L16 26L12 24Z','steel') +
  line('M5 12L12 14L26 11M10 5L9 12L8 20M6 22L9 24M17 25L21 28','gold',1.9)+disc(22,13,2.1,'gold')+line('M7 9L11 5L16 4','light',1.4);
const hood = plate('M2 27L7 19L5 12L9 6L19 2L25 7L24 12L22 18L29 24L30 29L13 31Z','leaf') +
  plane('M9 7L18 3L12 9L10 12L6 15ZM7 22L16 26L25 22L21 26L11 28Z','linen')+
  plane('M6 15L12 10L17 9L21 16L17 21L9 22ZM17 7L23 6L22 16ZM16 28L26 25L29 29L18 30Z','deep') +
  plane('M7 18L10 14L16 13L14 17L16 16L14 20L10 21L10 19Z','copper')+
  line('M6 16L8 12L13 8L18 6M4 26L7 24L13 29L22 21','gold',1.7) + disc(17,25,2,'gold');
const plume = plate('M8 10Q7 0 21 1Q30 2 31 10Q27 6 24 9Q18 4 14 11Z','red') + line('M11 7Q15 1 24 5','gold',1.7);
const quiver = plate('M19 28L21 12L29 14L26 29Z','hide')+line('M22 15L27 16M24 13L26 4M26 12L30 6','gold',1.85)+
  plane('M24 8L24 3L28 1L27 7L25 10ZM27 10L29 5L31 4L31 9Z','linen');
const archer = quiver + at(hood,-1,2,.92);
const knight = horse + plate('M21 8Q29 8 31 18L29 17L31 27L19 31L13 27Q25 20 16 10Z','slate') +
  plane('M21 10L28 15L23 14L24 18L28 20L24 20L23 24L27 26L20 26L19 29L15 27L21 21Z','steel')+
  line('M19 10Q28 16 21 29M22 16L29 17M23 21L29 22M20 26H29','gold',1.6) +
  plate('M4 14L10 6L17 5L21 11L16 17L13 14L14 11L9 12L10 18Z','steel') +
  line('M5 14L12 6L19 8M17 10L16 15','gold',1.4)+plate('M14 6Q19 -1 26 2L31 8L26 6L28 9Q21 5 18 8Z','red');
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
const bannerGuard = at(helm,-1,5,.8)+at(pennant,14,.25,.56);
const crossbow = at(aim,0,1,.94)+at(arrows,10,3,.59,135);
const sail = at(ship,-1,2,1);
const units = {
  villager:worker, villager_female:hood+at(grain,14,6,.63), militia:helm, archer, spearman:bannerGuard,
  knight, scout_cavalry:horse, monk, king:at(person,0,4,.94)+at(crown,3,-2,.83),
  skirmisher:at(hood,-1,1,.95)+at(shield,13,10,.64), shield_swordsman:at(helm,-1,0,.94)+at(shield,14,12,.57),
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
const loom = line('M6 5L3 29M25 2L29 27M5 29L26 25','hide',4)+plate('M7 8L23 5L25 23L8 26Z','linen') +
  line('M10 8L11 25M14 7L15 24M18 6L19 24M22 6L23 23','shade',1.5)+
  plate('M7 17L24 14L25 25L7 28Z','red')+line('M8 20L11 21L15 18L19 20L23 17M8 25L25 22','gold',1.6)+
  line('M3 9L28 5M2 28L29 24','copper',3.4)+line('M3 8L28 4M2 27L29 23','bone',1.3)+plate('M3 13L9 11L30 12L24 15L9 15Z','blue');
const shafts = at(quiver,-11,2,.92,-12) + at(quiver,-5,.6,.9,20);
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
  mountPaints();
  return '<span class="' + cls + ' engraving" aria-hidden="true"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" focusable="false" fill="none" stroke="var(--cut-line)" stroke-width="1.12" stroke-linecap="round" stroke-linejoin="round">' + family[name] + '</svg></span>';
}
