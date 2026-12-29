// Silver dies for the hall. The helmet, book and castle match the field.
import { medal } from './field-icons.js';
import { engraving } from './engraving.js';

const ink = '#151515', lead = '#484848', silver = '#bdbdbd', white = '#fafafa', gold = '#e6c281';
const fill = (color, d) => `<path fill="${color}" d="${d}"/>`;
const line = (color, w, d) => `<path stroke="${color}" stroke-width="${w}" fill="none" d="${d}"/>`;
const pair = g => g + `<g transform="translate(112 0) scale(-1 1)">${g}</g>`;
const plate = mark => `<svg aria-hidden="true" class="field-medal" viewBox="0 0 112 108">
  <circle cx="56" cy="53" r="40" fill="#121212" opacity=".55" stroke="#d9b979" stroke-width="1.25"/>${mark}</svg>`;

const challenge = plate(
  pair(line(gold,6,'M29 32H9Q9 58 39 58')) +
  fill(silver,'M25 23H87Q84 61 61 70V79L80 87V95H32V87L51 79V70Q27 57 25 23Z') +
  fill(white,'M27 26H58V70Q31 63 27 26ZM33 87H79V91H33Z') +
  fill(lead,'M71 31H82Q80 53 64 61Z') + line(gold,7,'M20 22H92M45 77H67') +
  fill(ink,'M56 30 66 44 56 59 46 44Z') + fill(gold,'M56 36 62 44 56 53 50 44Z'));

const globe = plate(
  '<circle cx="56" cy="54" r="33" stroke="#fafafa" stroke-width="5" fill="#222"/>' +
  pair(line(silver,4,'M56 21C34 32 34 76 56 87M26 40Q39 46 56 46M30 71Q40 65 56 65')) +
  line(white,4,'M56 21V86') +
  line(ink,10,'M20 57Q-6 103 66 64Q122 31 93 36') +
  line(gold,5,'M20 57Q-6 103 66 64Q122 31 93 36') +
  fill(gold,'M91 25 100 35 91 45 82 35Z'));

const local = plate(
  line(gold,6,'M56 40V57M24 71V54H88V71') +
  pair(fill(white,'M4 62H46V87H28V91H38V95H12V91H21V87H4Z') +
    fill(lead,'M9 67H41V82H9Z') + fill(silver,'M10 68H27L17 81H10Z')) +
  fill(white,'M27 11H85V45H27Z') + fill(lead,'M33 17H79V39H33Z') +
  fill(silver,'M33 17H64L49 39H33Z') + fill(gold,'M56 44 65 54 56 63 47 54Z'));

export function inscribeModes(root) {
  const marks = { solo: medal('army'), guided: medal('book'), explore: medal('castle'),
    challenges: challenge, lan: local, public: globe };
  for (const button of root.querySelectorAll('.mode')) {
    const label = document.createElement('span');
    label.textContent = button.textContent.trim();
    button.setAttribute('aria-label', label.textContent);
    button.innerHTML = marks[button.id];
    button.append(label);
  }
}

const small = {
  human: fill('currentColor','M16 2a7 7 0 1 0 0 14a7 7 0 1 0 0-14ZM2 29L4 22 11 18 16 23 21 18 28 22 30 29Z'),
  knight: fill('currentColor','M9 2 14 5Q26 4 27 24H8Q8 19 15 14L9 15 6 18 2 14 10 6ZM10 9V12L14 9ZM5 26H29V30H5Z') +
    fill(gold,'M19 4Q29 5 31 21L27 17 25 10Z'),
  scales: fill('currentColor','M14 6 16 1 18 6H29V9H18V25H24L27 29H5L8 25H14V9H3V6Z') +
    line('currentColor',1.8,'M1 19 6 8 11 19M21 19 26 8 31 19') +
    fill(gold,'M0 18H12Q6 28 0 18ZM20 18H32Q26 28 20 18Z'),
  seed: fill('currentColor','M1 7 11 3 21 7 31 3V25L21 29 11 25 1 29ZM5 10V24L9 22V8ZM13 8V22L19 24V10ZM23 10V24L27 22V8Z'),
};
export const stamp = id => Object.hasOwn(small,id)
  ? `<svg class="hall-stamp" viewBox="0 0 32 32" aria-hidden="true" fill-rule="evenodd">${small[id]}</svg>`
  : engraving('controls',id);

export function matchMark({ seats, teamSize, freeForAll }) {
  if (seats === 2 || teamSize === 2 && seats === 4) {
    const n = seats / 2;
    return `<b>${n}</b>${stamp('swords')}<b>${n}</b>`;
  }
  return `${stamp(freeForAll ? 'councilCrown' : 'mixedRanks')}<b>${seats}</b>${freeForAll ? '国争霸' : '人'}`;
}

// Strategic cues, not a preview of the seed or undiscovered resources.
const terrain = {
  blackwood_pass: [['forestCover','林墙'],['guard','隘口'],['rally','牧场夺旗']],
  twin_river_crossings: [['ford','双河'],['mixedRanks','分兵'],['guard','守渡']],
  golden_basin_highlands: [['highGround','坡口'],['gold','金矿'],['retreat','撤路']],
  grass_sea: [['wood','伐木'],['scout','游骑'],['formationFlank','绕后']],
  longwater_demesne: [['ford','长河'],['lobby','分城'],['guard','王桥']],
  six_rivers: [['ford','六川'],['caravan','商埠'],['councilCrown','会盟原']],
};
export function fieldNotes(node, map, format, advice) {
  const mixed = format.freeForAll && map.id !== 'six_rivers';
  const message = mixed ? '六国各自为战，自由外交。与谁结盟，又向谁出兵？' : advice;
  const cuts = mixed ? [['scout','草原'],['realms','自由外交'],['councilCrown','六国争霸']] : terrain[map.id];
  if (!cuts) {
    node.textContent = message;
    node.removeAttribute('data-ink');
    node.removeAttribute('aria-label');
    return;
  }
  node.dataset.ink = message;
  node.setAttribute('aria-label', message);
  node.innerHTML = cuts.map(([id,name]) => `<span>${stamp(id)}${name}</span>`).join('');
}
