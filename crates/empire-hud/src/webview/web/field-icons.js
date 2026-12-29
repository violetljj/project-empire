// Ink miniatures. No document-global ids: any number can appear at once.
import { victoryArt } from './victory-art.js';
const ink='#111111', lead='#393939', steel='#808080', silver='#bcbcbc', paper='#fafafa', gold='#dcb96f', glint='#ffe3a4';
const fill = (paint,d) => `<path fill="${paint}" d="${d}"/>`;
const line = (paint,w,d) => `<path fill="none" stroke="${paint}" stroke-width="${w}" d="${d}"/>`;
const mirror = face => face + `<g transform="translate(112 0) scale(-1 1)">${face}</g>`;
const turn = (deg,face) => `<g transform="rotate(${deg} 56 54)">${face}</g>`;
const cut = (x,y,s,face) => `<g transform="translate(${x} ${y}) scale(${s})">${face}</g>`;
const disc = (x,y,r,paint) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${paint}"/>`;
const frame = body => `<svg class="field-medal" viewBox="0 0 112 108" aria-hidden="true" focusable="false">
  <circle cx="56" cy="53" r="40" fill="#121212" opacity=".55"/>
  <circle cx="56" cy="53" r="40" fill="none" stroke="#d9b979" stroke-width="1.25" opacity=".7"/>
  <circle cx="56" cy="53" r="36" fill="none" stroke="#efefef" stroke-dasharray="1 4.65" opacity=".45"/>
  <g stroke-linejoin="round" stroke-linecap="round">${body}</g></svg>`;
const crown = frame(
  fill(ink,'M8 30 32 47 56 10 80 47 104 30 88 83 56 90 24 83Z') +
  fill(paper,'M11 33 34 50 56 15 78 50 101 33 86 75H26Z') +
  fill(steel,'M11 33 37 56 30 70 26 75ZM56 15 78 50 101 33 86 75H56Z') +
  fill(lead,'M25 50 39 62 56 32 73 62 87 50 81 71H31Z') +
  fill(silver,'M27 72H85V85Q56 80 27 85Z') + fill(paper,'M27 72H56V81L27 85Z') +
  line(gold,4,'M26 71H86M26 86Q56 80 86 86') +
  fill(gold,'M56 36 67 55 56 72 45 55Z') + fill(glint,'M56 36V58L45 55Z') +
  mirror(disc(11,32,5,gold)+disc(38,77,2,ink)) + disc(56,15,6,gold)+disc(54,13,2,paper));

const home = fill(ink,'M6 44 47 4 83 10 108 50 98 50V88L58 96 15 86V48Z') +
  fill(silver,'M16 46 47 16 62 49V87L16 81Z') + fill(steel,'M62 49 96 43V81L62 87Z') +
  fill(paper,'M16 46 47 16 62 49 16 61Z') + fill(lead,'M46 10 82 16 103 48 64 52Z') +
  line(silver,4,'M45 9 82 15 104 48M57 23 83 27M63 34 90 37') +
  line(paper,7,'M8 46 46 10 65 50') + line(ink,4,'M18 48V82M60 49V85M19 54 59 59 93 54') +
  fill(ink,'M30 83V68Q39 58 47 70V85ZM37 46V36H47V47ZM71 64 84 62V75L71 77Z') +
  fill(gold,'M33 82V69Q39 63 43 70V84ZM39 44V38H45V45ZM74 67 81 66V72L74 73Z');
const homes = frame(cut(38,5,.63,home) + cut(0,23,.79,home) + line(gold,3,'M12 92 48 97 91 90'));
const book = frame(
  fill(ink,'M7 28Q33 17 56 32 78 17 105 28V88Q75 78 56 94 37 78 7 88Z') +
  mirror(fill(steel,'M10 29Q33 19 56 33V90Q38 76 10 83Z') +
    line(gold,3,'M9 31V85Q36 78 53 90') +
    fill(paper,'M15 23Q37 16 56 31V83Q38 69 15 77Z') +
    fill(silver,'M37 22 56 31V83L47 74Z') +
    line(lead,3,'M22 37Q34 34 45 39M22 47Q34 44 45 49M22 57Q34 54 39 57')) +
  line(ink,3,'M56 33V84') + fill(gold,'M68 25 78 21V92L73 85 68 92Z') + fill(glint,'M68 25 72 23V83L68 92Z'));
const scroll = frame(turn(10,fill(silver,'M25 18H90L81 80H16Z') +
  fill(paper,'M25 18H76L67 80H16Z') + fill(lead,'M16 66H80L72 84H15Q3 74 16 66Z') +
  line(silver,5,'M15 70H72') + line(steel,3,'M32 37H68M30 47H64M29 57H48') +
  fill(steel,'M22 10H91V27H22Q11 19 22 10Z') + line(paper,5,'M22 14H91') +
  disc(91,19,9,gold) + disc(91,19,5,ink)) +
  fill(gold,'M52 70 67 79 89 57 81 99 70 90 55 101Z') + disc(71,68,16,ink) + disc(71,68,13,gold) +
  fill(glint,'M71 58 74 65 81 68 74 71 71 78 68 71 61 68 68 65Z'));
const mallet = fill(ink,'M49 26H64V94L56 102 49 94Z') +
  fill(silver,'M51 29H61V93L56 98 51 93Z') + fill(lead,'M56 29H61V93L56 98Z') +
  line(gold,4,'M51 85H62M52 57H61') +
  fill(ink,'M17 13H74L100 34 75 31 65 41H17Z') +
  fill(silver,'M20 16H72L94 31 72 27H65V38H20Z') +
  fill(lead,'M21 26H65V38H21Z') + fill(paper,'M20 16H70L79 21H20Z') +
  fill(gold,'M30 16H38V38H30Z') + line(glint,3,'M30 18H38');
const hammer = frame(turn(39,mallet));
const work = frame(
  cut(-4,-3,.86,turn(34,mallet)) +
  fill(paper,'M12 57H100L83 72H70L75 84 87 89V95H26V89L39 83 44 73Q22 73 12 57Z') +
  fill(lead,'M28 64H90L80 71H64L70 85H45L51 69Z') + fill(steel,'M60 64H90L80 71H64L70 85H60Z') +
  line(silver,4,'M32 91H81') + line(gold,4,'M69 49 80 39M81 52 94 49M60 45 61 37'));

const ruin = frame(
  fill(ink,'M10 89 21 53 15 48V21H90V48L84 53 99 89Z') +
  fill(silver,'M16 22H26V33H36V22H46L38 49 49 46 29 86H14L23 52 16 48Z') +
  fill(paper,'M16 22H26V33H36V22H46L40 44H16Z') +
  fill(steel,'M58 22H68V33H79V22H91V48L83 53 95 86H43L65 41 52 43Z') +
  fill(silver,'M58 22H68V33H79V22H91V44H64L52 43Z') +
  fill(ink,'M56 85V71Q66 53 76 71V85ZM28 65V55H35V65Z') +
  fill(gold,'M39 83 59 48H48L58 10 36 55H48Z') +
  fill(silver,'M4 90 10 80 22 84 27 94ZM34 96 39 85 52 90 51 97ZM83 92 89 82 103 86 106 94Z'));

const banner = frame(
  fill(lead,'M7 92 23 78 45 72 58 77 82 70 103 91Z') +
  fill(silver,'M23 78 46 71 84 82 61 80 35 85 12 90Z') +
  line(paper,5,'M30 13V90') + fill(gold,'M30 3 37 14 30 23 23 14Z') +
  fill(paper,'M34 22Q48 14 68 22T104 22L89 39 102 53Q84 60 66 52T34 51Z') +
  fill(steel,'M61 19Q78 24 82 25L77 56 62 51Z') + fill(lead,'M38 27 53 22 57 41 37 46Z') +
  fill(gold,'M47 24 54 33 47 42 40 33Z') + line(gold,3,'M35 52Q46 44 66 53T101 54'));
const peace = frame(
  mirror(fill(silver,'M6 60 17 34 36 41 22 73Z') + fill(paper,'M13 58 20 38 30 42 21 67Z') +
    line(gold,5,'M29 44 20 66')) +
  fill(silver,'M34 43 52 38 82 61 64 79 52 79 25 65Z') +
  fill(paper,'M78 42 58 36 40 51Q40 59 49 57L59 51 77 67 87 63Z') +
  line(lead,3,'M44 60 64 77M55 58 70 71M63 56 78 66') +
  line(gold,3,'M30 27Q55 3 82 27') +
  fill(gold,'M56 7 64 17 56 28 48 17Z') + mirror(fill(steel,'M15 68Q14 86 39 92L30 82 22 79Z')));

const ear = fill(paper,'M56 9Q42 22 56 34 70 22 56 9Z') +
  [28,47,66].map(y=>mirror(fill(y === 47 ? silver : paper,`M37 ${y}q18 3 18 19-17 0-18-19Z`))).join('') +
  line(gold,3,'M56 31V97');
const food = frame(mirror(cut(4,20,.8,turn(-31,ear))) + ear + line(gold,5,'M34 82 76 89M38 91 74 83'));
const volume = frame(
  fill(paper,'M12 42H29L53 21V87L29 65H12Z') + fill(steel,'M12 54H53V87L29 65H12Z') +
  line(silver,5,'M66 39Q80 54 66 69') + line(gold,6,'M78 26Q104 54 78 82'));
const network = frame(
  fill(silver,'M45 89 54 39 61 39 72 89H64L56 58 52 89Z') + disc(56,39,8,gold) +
  mirror(line(paper,5,'M40 22Q24 38 40 56') + line(steel,5,'M29 12Q1 39 29 66')) +
  line(gold,4,'M38 90H77M50 75H62'));

const fromLedger = svg => svg.replace('class="heg-art"', 'class="field-medal"');
const plates = {
  crown, homes, book, scroll, hammer, work, food, peace, banner, ruin, volume, network,
  army: fromLedger(victoryArt.battle), market: fromLedger(victoryArt.economy), castle: fromLedger(victoryArt.diplomacy),
};
export const medal = name => Object.hasOwn(plates, name) ? plates[name] : '';
